#!/usr/bin/env python3
# Copyright (c) 2026 Athena Decision Systems SAS.
"""Teach HeartsNet another bot's choices, from that bot's games at the Hearts Bot Arena (Harley, 2026-11-29).

    selfplay/.venv/bin/python selfplay/imitate.py data Ava 3 out/imitate/ava.npz
    selfplay/.venv/bin/python selfplay/imitate.py train out/imitate/ava.npz out/imitate/HEARTSNET-AVA

`data` rebuilds every decision of that bot (that version) in the games arena/collect.py collected, as the network sees
it (hearts/players/network_features.py): each play with more than one legal card, and each of the three steps of a
pass, the target being any of its passed cards not yet chosen.  Games whose id ends in 0 are held out.

`train` starts from HeartsNet's own weights (backend/hearts/players/data/HEARTSNET) and lowers the cross-entropy of
the bot's choices, with a pull back toward HeartsNet's own preferences (KL, --anchor) so that it changes only where the
bot disagrees.  After each epoch it prints, on the held-out games, how often it plays the bot's card; it writes the best
epoch in HeartsNet's file format (big-endian float32, each layer's weights by rows, then its biases).
"""
import argparse
import sys
from array import array
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "arena"), str(ROOT / "backend")]

from hearts import DECK, INDEX  # noqa: E402
from hearts.players.network import SHAPES, weights_file  # noqa: E402
from hearts.players.network_features import SCALED, SIZE, encode  # noqa: E402

SCALE = np.ones(SIZE, dtype=np.float32)
for _index, _value in SCALED.items():
    SCALE[_index] = _value


def rows_of(view, targets, selected=()):
    """(inputs, legal mask, target mask) of one decision."""
    x, legal = encode(view, selected)
    raw = np.zeros(SIZE, dtype=np.uint8)
    for index, value in x.items():
        raw[index] = value
    legal_mask = np.zeros(52, dtype=bool)
    legal_mask[legal] = True
    target = np.zeros(52, dtype=bool)
    target[[INDEX[c] for c in targets]] = True
    return raw, legal_mask, target


def decisions(record, bot, version):
    """Every decision of the bot in one game record, as (inputs, legal, target)."""
    from hearts.arena_record import read
    from hearts.game import Deal
    game = read(record)
    seat = game.seat_of(bot)
    if not seat or game.forfeit or game.versions[seat - 1] != version:
        return []
    out, totals = [], [0, 0, 0, 0]
    for hand in game.hands:
        if hand.points is None or len(hand.tricks) < 13:
            break
        deal = Deal(hand.dealt, hand.direction, hand.number, totals, moon="adds")
        if hand.direction:
            view = deal.view(seat)
            passed = hand.passed[seat - 1]
            chosen = []
            for _ in range(3):
                out.append(rows_of(view, [c for c in passed if c not in chosen], chosen))
                # The order the bot chose its three cards in isn't known: any card not yet chosen counts.
                chosen.append(next(c for c in passed if c not in chosen))
            for s in range(1, 5):
                deal.submit_pass(s, hand.passed[s - 1])
        for trick in hand.tricks:
            for card in trick["cards"]:
                if deal.to_play == seat:
                    view = deal.view(seat)
                    if len(view["legal"]) > 1:
                        out.append(rows_of(view, [card]))
                deal.submit_play(deal.to_play, card)
        totals = [a + b for a, b in zip(totals, hand.points)]
    return out


def _decisions(args):
    return args[0]["gameId"], decisions(*args)


def make_data(bot, version, path):
    from multiprocessing import Pool
    from collect import stored
    records = [r for r in stored() if any(s["bot"] == bot and s.get("version") == version for s in r["seats"])]
    with Pool() as pool:
        results = pool.map(_decisions, [(r, bot, version) for r in records], chunksize=8)
    x, legal, target, held = [], [], [], []
    for game_id, rows in results:
        for a, b, c in rows:
            x.append(a)
            legal.append(b)
            target.append(c)
            held.append(game_id % 10 == 0)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, x=np.array(x), legal=np.array(legal), target=np.array(target), held=np.array(held))
    print(f"{len(records)} games, {len(x)} decisions ({sum(held)} held out) -> {path}")


def read_weights(raw):
    values = np.frombuffer(raw, dtype=">f4").astype(np.float32)
    layers, at = [], 0
    for rows, columns in SHAPES:
        w = values[at:at + rows * columns].reshape(rows, columns)
        at += rows * columns
        b = values[at:at + rows]
        at += rows
        layers.append((w, b))
    assert at == len(values)
    return layers


def write_weights(layers, path):
    out = array("f")
    for w, b in layers:
        out.extend(np.asarray(w, dtype=np.float32).ravel().tolist())
        out.extend(np.asarray(b, dtype=np.float32).tolist())
    if sys.byteorder == "little":
        out.byteswap()
    Path(path).write_bytes(out.tobytes())


def train(data, out, epochs, lr, anchor, batch):
    import torch
    from torch import nn
    d = np.load(data)
    x = torch.tensor(d["x"].astype(np.float32) * SCALE)
    legal = torch.tensor(d["legal"])
    target = torch.tensor(d["target"])
    held = torch.tensor(d["held"])
    layers = [nn.Linear(c, r) for r, c in SHAPES]
    with torch.no_grad():
        for layer, (w, b) in zip(layers, read_weights(weights_file())):
            layer.weight.copy_(torch.tensor(w))
            layer.bias.copy_(torch.tensor(b))
    model = nn.Sequential(layers[0], nn.ReLU(), layers[1], nn.ReLU(), layers[2])
    with torch.no_grad():
        base = torch.cat([model(x[i:i + 65536]) for i in range(0, len(x), 65536)])
    base_logp = torch.log_softmax(base.masked_fill(~legal, -1e9), -1)

    def evaluate(idx):
        with torch.no_grad():
            logits = model(x[idx]).masked_fill(~legal[idx], -1e9)
            pick = logits.argmax(-1)
            hit = target[idx].gather(1, pick[:, None]).squeeze(1).float().mean().item()
            basepick = base[idx].masked_fill(~legal[idx], -1e9).argmax(-1)
            basehit = target[idx].gather(1, basepick[:, None]).squeeze(1).float().mean().item()
        return hit, basehit

    train_idx = torch.nonzero(~held).squeeze(1)
    test_idx = torch.nonzero(held).squeeze(1)
    hit, basehit = evaluate(test_idx)
    print(f"held out: HeartsNet plays the bot's card {basehit:.1%}")
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    best = (hit, None)
    for epoch in range(1, epochs + 1):
        perm = train_idx[torch.randperm(len(train_idx))]
        total = 0.0
        for i in range(0, len(perm), batch):
            idx = perm[i:i + batch]
            logp = torch.log_softmax(model(x[idx]).masked_fill(~legal[idx], -1e9), -1)
            imitation = -torch.logsumexp(logp.masked_fill(~target[idx], -1e9), -1).mean()
            p_base = base_logp[idx].exp()
            kl = (p_base * (base_logp[idx] - logp)).masked_fill(~legal[idx], 0).sum(-1).mean()
            loss = imitation + anchor * kl
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total += loss.item() * len(idx)
        hit, _ = evaluate(test_idx)
        print(f"epoch {epoch}: loss {total / len(perm):.4f}, held out plays the bot's card {hit:.1%}", flush=True)
        if hit > best[0]:
            best = (hit, [(l.weight.detach().numpy().copy(), l.bias.detach().numpy().copy()) for l in layers])
    if best[1] is None:
        print("no epoch beat HeartsNet on the held-out games; nothing written")
        return
    write_weights(best[1], out)
    print(f"best {best[0]:.1%} -> {out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("data")
    p.add_argument("bot")
    p.add_argument("version", type=int)
    p.add_argument("out")
    p = sub.add_parser("train")
    p.add_argument("data")
    p.add_argument("out")
    p.add_argument("--epochs", type=int, default=8)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--anchor", type=float, default=0.5)
    p.add_argument("--batch", type=int, default=512)
    args = parser.parse_args()
    if args.command == "data":
        make_data(args.bot, args.version, args.out)
    else:
        train(args.data, args.out, args.epochs, args.lr, args.anchor, args.batch)


if __name__ == "__main__":
    main()
