#!/usr/bin/env python3
# Copyright (c) 2026 Athena Decision Systems SAS.
"""Train the belief network (backend/hearts/players/belief.py): who holds each unseen card, from what one seat has seen.

    selfplay/.venv/bin/python selfplay/belief.py data out/belief/hands.npz
    selfplay/.venv/bin/python selfplay/belief.py train out/belief/hands.npz out/belief/b1.pt --epochs 6
    selfplay/.venv/bin/python selfplay/belief.py export out/belief/b1.pt backend/hearts/players/data/BELIEF

`data` keeps every complete hand of the games arena/collect.py collected, every bot's.  `train` learns from all of them
but the held-out games (one id in 20, and those listed in --held, a JSON list of game ids).  The network reads the deal
as a sequence and sees only what came before, so one pass scores all 53 moments of a hand from one seat.  It prints the
average log of the chance given to the real holder, over the cards whose holder isn't certain, on held-out games, after
3-5, 6-8, 9-11 and 12 tricks and over all of them (a deal at random among the consistent ones scores about -0.88 over
all).  `export` writes the file belief.py reads: matrices as signed bytes with one step a row.
"""
import argparse
import gzip
import json
import struct
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "arena"), str(ROOT / "backend")]


def hands_of(path):
    """Each complete hand of a game: (game, pass offset, totals before, who holds each card after the pass, who passed
    it (4: nobody), the 52 cards in the order played, who played each)."""
    from hearts.arena_record import read
    from hearts.cards import INDEX, PASS_OFFSET
    with gzip.open(path, "rt") as file:
        game = read(json.load(file))
    out, totals = [], [0] * 4
    for hand in game.hands:
        if hand.points is None or len(hand.tricks) < 13 or any(len(t["cards"]) < 4 for t in hand.tricks):
            break
        holder, passer = np.zeros(52, np.uint8), np.full(52, 4, np.uint8)
        for seat in range(4):
            for card in [c for c in hand.dealt[seat] if c not in hand.passed[seat]] + hand.received[seat]:
                holder[INDEX[card]] = seat
            for card in hand.passed[seat]:
                passer[INDEX[card]] = seat
        cards = [INDEX[c] for t in hand.tricks for c in t["cards"]]
        who = [(t["leader"] - 1 + i) % 4 for t in hand.tricks for i in range(4)]
        out.append((game.id, PASS_OFFSET.get(hand.direction, 0), list(totals), holder, passer, cards, who))
        totals = [a + b for a, b in zip(totals, hand.points)]
    return out


def make_data(path):
    from multiprocessing import Pool
    from collect import GAMES
    with Pool() as pool:
        rows = [r for rows in pool.imap(hands_of, sorted(GAMES.glob("*/*.json.gz")), chunksize=50) for r in rows]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    names = ("gid", "dir", "tot", "hold", "frm", "cards", "who")
    np.savez(path, **{n: np.array(column, np.int64 if n == "gid" else np.uint8) for n, column in zip(names, zip(*rows))})
    print(len(rows), "hands")


def network(width, layers, heads, dropout=0.05):
    import torch
    from torch import nn

    class Belief(nn.Module):
        def __init__(self):
            super().__init__()
            self.card, self.state, self.seat = nn.Embedding(52, width), nn.Embedding(4, width), nn.Embedding(4, width)
            self.slot, self.turn, self.dir = nn.Embedding(52, width), nn.Embedding(4, width), nn.Embedding(4, width)
            self.sc = nn.Linear(4, width)
            self.layers = nn.ModuleList(nn.TransformerEncoderLayer(width, heads, 4 * width, dropout, "gelu",
                                                                   batch_first=True, norm_first=True)
                                        for _ in range(layers))
            self.norm, self.out = nn.LayerNorm(width), nn.Linear(width, 156)
            self.register_buffer("k", torch.arange(52))
            self.register_buffer("mask", torch.triu(torch.ones(53, 53, dtype=torch.bool), 1))

        def forward(self, direction, score, state, cards, rel):
            known = (self.card.weight[None] + self.state(state)).mul((state > 0)[..., None]).sum(1) / 4
            head = self.dir(direction) + self.sc(score) + known
            x = self.card(cards) + self.seat(rel) + self.slot(self.k) + self.turn(self.k % 4)
            x = torch.cat([head[:, None], x], 1)
            for layer in self.layers:
                x = layer(x, src_mask=self.mask)
            return self.out(self.norm(x)).view(len(direction), 53, 52, 3)

    return Belief()


def batch(tables, rows, seats, device):
    """What these seats saw of these hands, and who held each card: 0-2 relative to the seat, -1 its own."""
    import torch
    direction, totals, hold, passer, cards, who = (tables[k][rows] for k in ("dir", "tot", "hold", "frm", "cards", "who"))
    me, count = seats[:, None], len(rows)
    mine = hold == me
    state = torch.zeros(count, 52, dtype=torch.long)
    state[mine] = 1
    state[mine & (passer != 4) & (passer != me)] = 2
    gave = (passer == me) & (hold != me)
    state[gave] = 3
    score = torch.gather(totals, 1, (torch.arange(4)[None] + me) % 4).float() / 100
    played = torch.full((count, 52), 99)
    played.scatter_(1, cards, torch.arange(52).expand(count, 52))
    suit = cards // 13
    lead = suit[:, (torch.arange(52) // 4) * 4]
    return [x.to(device) for x in (direction, score, state, cards, (who - me) % 4, (hold - me) % 4 - 1, played, suit,
                                   lead, gave)]


def log_chances(net, data):
    """The log of the chance given to each card's holder at each moment, and which of them count: unseen, not mine."""
    import torch
    import torch.nn.functional as F
    direction, score, state, cards, rel, target, played, suit, lead, gave = data
    z, count, device = net(direction, score, state, cards, rel), len(direction), direction.device
    moment = torch.arange(53, device=device)
    live = (played[:, None] >= moment[None, :, None]) & (target[:, None] >= 0)
    void = torch.zeros(count, 53, 4, 4, dtype=torch.bool, device=device)
    shown = F.one_hot(rel, 4).bool()[..., None] & F.one_hot(lead, 4).bool()[:, :, None] & (suit != lead)[..., None, None]
    void[:, 1:] = shown.int().cumsum(1) > 0
    barred = void[:, :, 1:][:, :, :, torch.arange(52, device=device) // 13].transpose(2, 3)
    logs = F.log_softmax(z.masked_fill(barred, -1e4), -1)
    logs = logs.gather(-1, target.clamp(min=0)[:, None, :, None].expand(-1, 53, -1, -1))[..., 0]
    return torch.where(gave[:, None] & live, torch.zeros_like(logs), logs), live


def train(data, out, width, layers, heads, epochs, size, held):
    import torch
    from torch import nn
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    loaded = np.load(data)
    tables = {k: torch.tensor(loaded[k].astype(np.int64)) for k in ("dir", "tot", "hold", "frm", "cards", "who")}
    apart = loaded["gid"] % 20 == 0
    if held:
        apart |= np.isin(loaded["gid"], json.loads(Path(held).read_text()))
    rows, test = torch.tensor(np.where(~apart)[0]), torch.tensor(np.where(apart)[0])
    torch.manual_seed(0)
    net = network(width, layers, heads).to(device)
    steps = int(epochs * len(rows) * 4 / size)
    optimizer = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=0.01)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, 1e-3, steps, pct_start=0.05)
    print(f"{sum(p.numel() for p in net.parameters())} weights, {len(rows)} hands, {steps} steps", flush=True)

    def check():
        net.eval()
        total, count = torch.zeros(13), torch.zeros(13)
        generator = torch.Generator().manual_seed(1)
        some = test[torch.randperm(len(test), generator=generator)[:8000]]
        with torch.no_grad():
            for i in range(0, len(some), size):
                part = some[i:i + size]
                logs, live = log_chances(net, batch(tables, part, torch.randint(0, 4, (len(part),), generator=generator),
                                                    device))
                total += (logs * live)[:, 0:52:4].sum((0, 2)).cpu()
                count += live[:, 0:52:4].sum((0, 2)).cpu()
        net.train()
        return [round(float(total[a:b].sum() / count[a:b].sum()), 3)
                for a, b in ((2, 5), (5, 8), (8, 11), (11, 12), (2, 12))]

    best, start = -9, time.time()
    for step in range(1, steps + 1):
        part = rows[torch.randint(0, len(rows), (size,))]
        logs, live = log_chances(net, batch(tables, part, torch.randint(0, 4, (size,)), device))
        loss = -(logs * live).sum() / live.sum()
        optimizer.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        optimizer.step()
        schedule.step()
        if step % 1000 == 0 or step == steps:
            found = check()
            print(step, f"{time.time() - start:.0f}s", found, flush=True)
            if found[-1] > best:
                best = found[-1]
                torch.save({"shape": (width, layers, heads), "weights": net.state_dict()}, out)


def export(source, out):
    """The file of belief.BeliefNet, its tensors in the order read_file reads them."""
    import torch
    saved = torch.load(source, map_location="cpu")
    if "shape" not in saved:  # the first one trained, before the shape was kept with the weights
        saved = {"shape": (192, 4, 8), "weights": saved}
    width, layers, heads = saved["shape"]
    weights = {k: v.float().numpy() for k, v in saved["weights"].items()}
    parts = [struct.pack(">3H", width, layers, heads)]

    def put(*names):
        for name in names:
            values = weights[name]
            if values.ndim == 1:
                parts.append(values.astype(">f4").tobytes())
                continue
            for row in values:
                step = np.float32(max(abs(row).max() / 127, 1e-12))
                parts.append(struct.pack(">f", step) + np.clip(np.rint(row / step), -127, 127).astype(np.int8).tobytes())

    put("card.weight", "state.weight", "seat.weight", "slot.weight", "turn.weight", "dir.weight", "sc.weight", "sc.bias")
    for i in range(layers):
        put(*(f"layers.{i}.{name}" for name in (
            "self_attn.in_proj_weight", "self_attn.in_proj_bias", "self_attn.out_proj.weight", "self_attn.out_proj.bias",
            "linear1.weight", "linear1.bias", "linear2.weight", "linear2.bias", "norm1.weight", "norm1.bias",
            "norm2.weight", "norm2.bias")))
    put("norm.weight", "norm.bias", "out.weight", "out.bias")
    Path(out).write_bytes(b"".join(parts))
    print(f"{out}: {sum(map(len, parts)):,} bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("data")
    one.add_argument("out")
    two = commands.add_parser("train")
    two.add_argument("data")
    two.add_argument("out")
    two.add_argument("--width", type=int, default=192)
    two.add_argument("--layers", type=int, default=4)
    two.add_argument("--heads", type=int, default=8)
    two.add_argument("--epochs", type=float, default=6)
    two.add_argument("--batch", type=int, default=512)
    two.add_argument("--held", help="a JSON list of game ids to hold out as well")
    three = commands.add_parser("export")
    three.add_argument("source")
    three.add_argument("out")
    args = parser.parse_args()
    if args.command == "data":
        make_data(args.out)
    elif args.command == "train":
        train(args.data, args.out, args.width, args.layers, args.heads, args.epochs, args.batch, args.held)
    else:
        export(args.source, args.out)


if __name__ == "__main__":
    main()
