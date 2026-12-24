#!/usr/bin/env python3
# Copyright (c) 2026 Athena Decision Systems SAS.
"""Train HeartsNet 2 and 3 by self-play on whole games to 100 under the Hearts Bot Arena's rules (std-1), with no
search: masked policy, PPO, on the simulator (docs/design/heartsnet-2.md; Harley, 2026-11-30; HeartsNet 3, the hand
deductions: docs/design/arena-ava-study.md, Harley, 2026-12-04).

    selfplay/.venv/bin/python selfplay/train.py --name h2 --hours 12 --workers 12 \\
        --opponent out/imitate/HEARTSNET-AVA

The policy starts from a network file (--start, by default today's HeartsNet): its first layer gains the columns of
the inputs that network does not read (hearts/players/network_features.py), set to zero, so it plays exactly as that
network at first.  The value of a position is a separate network, trained alone for --value-warmup iterations before
the policy moves.  The new columns and the value network learn at --score-lr, the policy's trained weights at the
slower --lr.

A game is pure self-play (every seat learns) or one learning seat among opponents drawn seat by seat: its own past
versions, the frozen networks (--judge and each --opponent), and the simple duck and random bots.  Some games start
from a random score in mid-course, so that close endings come up often.  The reward is the margin of each deal, minus
(my score - the others' average) / 26, paid trick by trick with a correction at the end of the deal for moons, plus
--first-bonus at the end of the game for first place.  With --first-scale, each deal pays instead what it changed in my
chance of finishing first, read from the score sheet (Graybeard's, hearts/players/data/SCORESHEET.json) and certain when
the game ends, times --first-scale: what the arena counts, and nothing else (Harley, 2026-12-13); the tricks keep paying
the margin as they go, taken back at the end of the deal, so that they only guide.

With --fast the games are played in C (selfplay/fastplay.c), in threads: some twenty times as many for the same processor.
The network then keeps the inputs of the one it starts from, the duck and random bots stay away, and the reward is the
margin.  --rules omnibus or moon-26 trains for one of the arena's variants (its guide, "Rules"); in Omnibus the learning
network reads the jack of diamonds' score in the points taken, and the frozen ones, trained without it, don't.

    selfplay/.venv/bin/python selfplay/train.py --name o1 --fast --rules omnibus --workers 5 --games-per-task 100 \\
        --start backend/hearts/players/data/HEARTSNET-2 --judge backend/hearts/players/data/HEARTSNET-2 --lr 1e-4

Every --evaluate-every iterations: games on fixed seeds, the network greedy in each seat in turn against three of
--judge (HeartsNet by default, which comes first in exactly 25% of its own games).  Writes to out/selfplay/NAME: log.csv,
latest.pt (resumes from it), best (the best evaluation so far) and iter-N, in HeartsNet's file format.
"""
import argparse
import csv
import multiprocessing as mp
import random
import sys
import time
from multiprocessing.pool import ThreadPool
from pathlib import Path

import numpy as np
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fastplay  # noqa: E402
import hearts_sim as sim  # noqa: E402
from bots import DuckBot, RandomBot  # noqa: E402
from netfile import read_weights, write_weights  # noqa: E402

from hearts.players import network_features as features  # noqa: E402
from hearts.players.network import HIDDEN, weights_file  # noqa: E402
from hearts.players.expert.playout import outcome  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCALE = np.ones(features.SIZE, dtype=np.float32)
for _index, _value in features.SCALED.items():
    SCALE[_index] = _value
LAMBDA = 0.95


def mlp(inputs, outputs):
    return nn.Sequential(nn.Linear(inputs, HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, HIDDEN), nn.ReLU(),
                         nn.Linear(HIDDEN, outputs))


class Policy(nn.Module):
    """HeartsNet's shape, `hidden` units wide, its first layer in two parts so that the new columns (from `known` on,
    the inputs the starting network did not read) can learn faster than the rest, which starts trained."""

    def __init__(self, known, hidden=HIDDEN, size=features.SIZE):
        super().__init__()
        self.known = known
        self.old = nn.Linear(known, hidden)
        self.new = nn.Linear(size - known, hidden, bias=False)
        self.rest = nn.Sequential(nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU(), nn.Linear(hidden, 52))

    def forward(self, x):
        return self.rest(self.old(x[:, :self.known]) + self.new(x[:, self.known:]))

    def layers(self):
        first = torch.cat([self.old.weight, self.new.weight], 1)
        return [(w.detach().numpy().copy(), b.detach().numpy().copy())
                for w, b in [(first, self.old.bias)] + [(l.weight, l.bias) for l in self.rest[1::2]]]


class Net(nn.Module):
    """The policy and a value network beside it."""

    def __init__(self, known, hidden=HIDDEN, size=features.SIZE):
        super().__init__()
        self.policy = Policy(known, hidden, size)
        self.value = mlp(size, 1)

    def start_from(self, layers, seed=0):
        """The policy's weights from a network file, the columns it lacks at zero.  If this policy is wider, the extra
        units get small random weights in and none out, so it plays exactly as the file's network and they can learn."""
        (w, b), rest = layers[0], layers[1:]
        narrow = w.shape[0]
        g = torch.Generator().manual_seed(seed)
        with torch.no_grad():
            for layer in (self.policy.old, *self.policy.rest[1::2]):
                layer.weight.copy_(torch.randn(layer.weight.shape, generator=g) * 0.01)
                layer.bias.zero_()
            self.policy.old.weight[:narrow].copy_(torch.tensor(w))
            self.policy.old.bias[:narrow].copy_(torch.tensor(b))
            self.policy.new.weight.zero_()
            second, last = self.policy.rest[1], self.policy.rest[3]
            (w2, b2), (w3, b3) = rest
            second.weight[:, narrow:] = 0          # the new first-layer units feed nothing yet
            second.weight[:narrow, :narrow].copy_(torch.tensor(w2))
            second.bias[:narrow].copy_(torch.tensor(b2))
            last.weight.copy_(torch.zeros_like(last.weight))   # nor do the new second-layer units
            last.weight[:, :narrow].copy_(torch.tensor(w3))
            last.bias.copy_(torch.tensor(b3))

    def forward(self, x):
        return self.policy(x), self.value(x).squeeze(-1)

    def value_layers(self):
        return [(l.weight.detach().numpy().copy(), l.bias.detach().numpy().copy()) for l in self.value[::2]]


def forward_numpy(layers, x):
    (w1, b1), (w2, b2), (w3, b3) = layers
    h = np.maximum(w1 @ x[:w1.shape[1]] + b1, 0)
    h = np.maximum(w2 @ h + b2, 0)
    return w3 @ h + b3


class NetPlayer:
    """Samples moves from the policy, or takes the best when greedy, and records if given a value network."""

    def __init__(self, policy, rng, value=None, greedy=False):
        self.policy, self.rng, self.value, self.greedy = policy, rng, value, greedy
        self.obs, self.actions, self.logps, self.values, self.rewards = [], [], [], [], []
        self.pending = 0.0

    def forced(self):
        pass

    def add_reward(self, reward):
        if self.rewards:
            self.rewards[-1] += reward
        else:
            self.pending += reward

    def decide(self, request, selected=()):
        encoded, legal = features.encode(request, selected, inputs=self.policy[0][0].shape[1])
        raw = np.zeros(features.SIZE, dtype=np.uint8)
        for index, value in encoded.items():
            raw[index] = value
        x = raw * SCALE
        legal_logits = forward_numpy(self.policy, x)[legal]
        if self.greedy:
            choice = int(np.argmax(legal_logits))
            logp = 0.0
        else:
            legal_logits = legal_logits - legal_logits.max()
            probabilities = np.exp(legal_logits)
            probabilities /= probabilities.sum()
            choice = int(self.rng.choice(len(legal), p=probabilities))
            logp = float(np.log(probabilities[choice] + 1e-12))
        action = legal[choice]
        if self.value is not None:
            self.obs.append(raw)
            self.actions.append(action)
            self.logps.append(logp)
            self.values.append(forward_numpy(self.value, x).item())
            self.rewards.append(self.pending)
            self.pending = 0.0
        return sim.DECK[action]

    def choose_pass(self, request):
        selected = []
        for _ in range(3):
            selected.append(self.decide(request, selected))
        return selected

    def choose_play(self, request):
        return self.decide(request)


def margin(scores, seat):
    return scores[seat] - sum(s for i, s in enumerate(scores) if i != seat) / 3


def first(totals, seat):
    """First place at the end of a std-1 game: the lowest total, unique by the rule that ends it."""
    return totals[seat] == min(totals)


def first_chance(before, scores, seat):
    """What a deal with these scores, from these totals, changed in this seat's chance of finishing first (1 when the
    game ends with it first, 0 when it ends otherwise), by the score sheet."""
    order = [seat] + [i for i in range(4) if i != seat]
    totals, got = [before[i] for i in order], [scores[i] for i in order]
    return (outcome(totals, [0, 0, 0, 0]) - outcome(totals, got)) / 1000


def mid_game(rng):
    """A random score in mid-course, no one at 100 yet, and the deal number it would be at."""
    top = rng.randint(20, 95)
    return [rng.randint(0, top) for _ in range(4)], rng.randint(2, 12)


def rollout(task):
    """Games with one set of weights: returns the learners' (obs, actions, logps, advantages, returns), games."""
    policy, value, pool, frozen, games, seed, mid_share, bonus, first_scale = task
    rng = np.random.default_rng(seed)
    python_rng = random.Random(seed)
    batches = []

    def opponent():
        draw = python_rng.random()
        if draw < 0.35 and pool:
            return NetPlayer(python_rng.choice(pool), rng)
        if draw < 0.9:
            return NetPlayer(python_rng.choice(frozen), rng)
        return DuckBot(python_rng) if draw < 0.97 else RandomBot(python_rng)

    for _ in range(games):
        if python_rng.random() < 0.4:
            players = [NetPlayer(policy, rng, value) for _ in range(4)]
            learners = [0, 1, 2, 3]
        else:
            seat = python_rng.randrange(4)
            players = [opponent() for _ in range(4)]
            players[seat] = NetPlayer(policy, rng, value)
            learners = [seat]
        totals, number = mid_game(python_rng) if python_rng.random() < mid_share else ([0, 0, 0, 0], 1)
        potential = [0.0, 0.0, 0.0, 0.0]

        def on_trick(taken, _totals):
            for s in learners:
                now = -margin(taken, s) / 26
                players[s].add_reward(now - potential[s])
                potential[s] = now

        def on_deal(scores, totals):
            before = [t - g for t, g in zip(totals, scores)]
            for s in learners:
                paid = first_scale * first_chance(before, scores, s) if first_scale else -margin(scores, s) / 26
                players[s].add_reward(paid - potential[s])
                potential[s] = 0.0

        final = sim.play_game(players, python_rng, totals, number, on_trick, on_deal)
        for s in learners:
            player = players[s]
            player.add_reward(bonus if first(final, s) and not first_scale else 0.0)
            count = len(player.actions)
            if not count:
                continue
            advantages = np.zeros(count, dtype=np.float32)
            running = 0.0
            for t in reversed(range(count)):
                next_value = player.values[t + 1] if t + 1 < count else 0.0
                delta = player.rewards[t] + next_value - player.values[t]
                running = delta + LAMBDA * running
                advantages[t] = running
            batches.append((np.stack(player.obs), np.array(player.actions, dtype=np.int8),
                            np.array(player.logps, dtype=np.float32), advantages,
                            advantages + np.array(player.values, dtype=np.float32)))
    return [np.concatenate([b[i] for b in batches]) for i in range(5)], games


def fast_rollout(task):
    """rollout, in C: the same mix of games, but for the simple bots."""
    policy, value, pool, frozen, games, seed, mid_share, bonus, rules = task
    rng = random.Random(seed)
    nets = [(policy, True)] + [(n, True) for n in pool] + [(n, False) for n in frozen]
    seats, learn, starts, numbers = [], [], [], []
    for _ in range(games):
        if rng.random() < 0.4:
            seats.append([0] * 4)
            learn.append(15)
        else:
            four = [rng.randint(1, len(pool)) if pool and rng.random() < 0.38 else
                    rng.randint(len(pool) + 1, len(pool) + len(frozen)) for _ in range(4)]
            mine = rng.randrange(4)
            four[mine] = 0
            seats.append(four)
            learn.append(1 << mine)
        totals, number = mid_game(rng) if rng.random() < mid_share else ([rng.choice((0, 50))] * 4, 1)
        starts.append(totals)
        numbers.append(number)
    _, _, parts, _ = fastplay.play(nets, seats, learn=learn, value=value, seed=seed, totals=starts, numbers=numbers,
                                   rules=rules, bonus=bonus)
    return parts, games


def fast_evaluation(pool, policy, judge, workers, games, rules):
    """run_evaluation, in C."""
    nets = [(fastplay.load(policy), True), (judge, False)]

    def some(seat):
        seats = np.ones((games, 4), np.uint8)
        seats[:, seat] = 0
        first_seat, final, _, _ = fastplay.play(nets, seats, seed=10**6, rules=rules, greedy=True)
        return (first_seat == seat).mean(), 1 + (final < final[:, [seat]]).sum(1).mean()

    parts = pool.map(some, range(4))
    return float(np.mean([p[0] for p in parts])), float(np.mean([p[1] for p in parts]))


def evaluate(task):
    """Greedy, in each seat in turn against three HeartsNets, on fixed seeds: first places and average place."""
    policy, opponents, seeds = task
    firsts = places = count = 0
    for seed in seeds:
        for seat in range(4):
            players = [NetPlayer(opponents, None, greedy=True) for _ in range(4)]
            players[seat] = NetPlayer(policy, None, greedy=True)
            final = sim.play_game(players, random.Random(seed))
            firsts += first(final, seat)
            places += 1 + sum(1 for i in range(4) if final[i] < final[seat])
            count += 1
    return firsts, places, count


def run_evaluation(pool, policy, heartsnet, workers, games):
    seeds = list(range(10**6, 10**6 + games))
    chunks = [seeds[i::workers] for i in range(workers)]
    parts = pool.map(evaluate, [(policy, heartsnet, c) for c in chunks if c])
    count = sum(p[2] for p in parts)
    return sum(p[0] for p in parts) / count, sum(p[1] for p in parts) / count


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True)
    parser.add_argument("--hours", type=float, default=12)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--start", help="network file to start from (default: HeartsNet)")
    parser.add_argument("--hidden", type=int, help="hidden units (default: the starting network's)")
    parser.add_argument("--judge", help="network file to evaluate against, also a frozen opponent (default: HeartsNet)")
    parser.add_argument("--opponent", action="append", default=[], help="another frozen network file to play against")
    parser.add_argument("--games-per-task", type=int, default=16)
    parser.add_argument("--first-bonus", type=float, default=2.0, help="reward for first place, in deals' margins / 26")
    parser.add_argument("--first-scale", type=float, default=0.0,
                        help="pay each deal its change in my chance of finishing first, times this (0: the margin)")
    parser.add_argument("--mid-game", type=float, default=0.3, help="share of games started from a random score")
    parser.add_argument("--lr", type=float, default=3e-5, help="for the policy's trained weights")
    parser.add_argument("--score-lr", type=float, default=1e-3, help="for the value network, and the new columns")
    parser.add_argument("--new-lr", type=float, help="for the new columns, if not --score-lr: with many inputs active "
                        "at once (HeartsNet 3's deductions), --score-lr moves the policy too fast")
    parser.add_argument("--entropy", type=float, default=0.002)
    parser.add_argument("--value-warmup", type=int, default=20, help="iterations in which only the value learns")
    parser.add_argument("--evaluate-every", type=int, default=20)
    parser.add_argument("--evaluate-games", type=int, default=400, help="deal seeds; four games on each")
    parser.add_argument("--fast", action="store_true", help="play the games in C (see above)")
    parser.add_argument("--rules", default="std-1", choices=("std-1", "moon-26", "omnibus"), help="with --fast")
    args = parser.parse_args()
    if args.rules != "std-1" and not args.fast or args.fast and args.first_scale:
        parser.error("the variants need --fast, and --fast pays the margin only")
    out = ROOT / "out" / "selfplay" / args.name
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(args.seed)
    torch.set_num_threads(4)
    heartsnet = read_weights(Path(args.judge).read_bytes()) if args.judge else read_weights(weights_file())
    frozen = [heartsnet] + [read_weights(Path(f).read_bytes()) for f in args.opponent]
    start = read_weights(Path(args.start).read_bytes()) if args.start else heartsnet
    size = start[0][0].shape[1] if args.fast else features.SIZE
    scale = torch.from_numpy(SCALE[:size])
    model = Net(start[0][0].shape[1], args.hidden or start[0][0].shape[0], size)
    model.start_from(start, args.seed)
    slow = list(model.policy.old.parameters()) + list(model.policy.rest.parameters())
    new_lr = args.new_lr or args.score_lr
    optimizer = torch.optim.Adam([{"params": slow, "lr": args.lr, "base": args.lr},
                                  {"params": list(model.value.parameters()), "lr": args.score_lr, "base": args.score_lr},
                                  {"params": list(model.policy.new.parameters()), "lr": new_lr, "base": new_lr}])
    state = {"iteration": 0, "games": 0, "seconds": 0.0, "best": -1.0, "pool": []}
    checkpoint = out / "latest.pt"
    if checkpoint.exists():
        saved = torch.load(checkpoint, weights_only=False)
        model.load_state_dict(saved["model"])
        optimizer.load_state_dict(saved["optimizer"])
        state = saved["state"]
    log_path = out / "log.csv"
    new_log = not log_path.exists()
    log_file = log_path.open("a", newline="")
    log = csv.writer(log_file)
    if new_log:
        log.writerow(["iteration", "hours", "games", "samples", "policy_loss", "value_loss", "entropy",
                      "first", "place"])
    limit = args.hours * 3600
    started = time.monotonic() - state["seconds"]
    py_rng = random.Random(args.seed * 7919 + state["iteration"])
    if args.fast:
        fast_frozen = [fastplay.load(n) for n in frozen]
        fast_past = [fastplay.load(n) for n in state["pool"]]
    with ThreadPool(args.workers) if args.fast else mp.get_context("spawn").Pool(args.workers) as pool:
        while time.monotonic() - started < limit:
            fraction = min((time.monotonic() - started) / limit, 1.0)
            for group in optimizer.param_groups:
                group["lr"] = group["base"] * (1 - 0.8 * fraction)
            warming = state["iteration"] < args.value_warmup
            policy, value = model.policy.layers(), model.value_layers()
            nets = ((fastplay.load(policy), fastplay.load(value), fast_past, fast_frozen) if args.fast else
                    (policy, value, state["pool"], frozen))
            tasks = [(*nets, args.games_per_task, py_rng.randrange(2**31), args.mid_game, args.first_bonus,
                      args.rules if args.fast else args.first_scale) for _ in range(args.workers)]
            results = pool.map(fast_rollout if args.fast else rollout, tasks)
            obs, actions, logps, advantages, returns = [np.concatenate([r[0][i] for r in results]) for i in range(5)]
            state["games"] += sum(r[1] for r in results)
            obs_t = torch.from_numpy(obs.astype(np.float32)) * scale
            actions_t = torch.from_numpy(actions.astype(np.int64))
            logps_t = torch.from_numpy(logps)
            advantages_t = torch.from_numpy(advantages)
            advantages_t = (advantages_t - advantages_t.mean()) / (advantages_t.std() + 1e-8)
            returns_t = torch.from_numpy(returns)
            masks = obs_t[:, features.LEGAL:features.LEGAL + 52] > 0
            losses = []
            for _epoch in range(3):
                order = torch.randperm(len(obs_t))
                for begin in range(0, len(order), 8192):
                    batch = order[begin:begin + 8192]
                    logits, values = model(obs_t[batch])
                    value_loss = ((values - returns_t[batch]) ** 2).mean()
                    log_probs = torch.log_softmax(logits.masked_fill(~masks[batch], -1e9), dim=-1)
                    new_logp = log_probs.gather(1, actions_t[batch].unsqueeze(1)).squeeze(1)
                    entropy = -(log_probs.exp() * log_probs.clamp(min=-30)).sum(-1).mean()
                    ratio = (new_logp - logps_t[batch]).exp()
                    adv = advantages_t[batch]
                    policy_loss = -torch.min(ratio * adv, ratio.clamp(0.8, 1.2) * adv).mean()
                    loss = value_loss if warming else policy_loss + 0.5 * value_loss - args.entropy * entropy
                    optimizer.zero_grad()
                    loss.backward()
                    nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                    optimizer.step()
                    losses.append((policy_loss.item(), value_loss.item(), entropy.item()))
            state["iteration"] += 1
            state["seconds"] = time.monotonic() - started
            row = [state["iteration"], round(state["seconds"] / 3600, 3), state["games"], len(obs_t),
                   *[round(float(np.mean([l[i] for l in losses])), 4) for i in range(3)]]
            if state["iteration"] % args.evaluate_every == 0:
                policy = model.policy.layers()
                if args.fast:
                    rate, place = fast_evaluation(pool, policy, fast_frozen[0], args.workers, args.evaluate_games, args.rules)
                    fast_past = (fast_past + [fastplay.load(policy)])[-20:]
                else:
                    rate, place = run_evaluation(pool, policy, heartsnet, args.workers, args.evaluate_games)
                row += [round(rate, 4), round(place, 3)]
                if rate > state["best"] and not warming:
                    state["best"] = rate
                    write_weights(policy, out / "best")
                write_weights(policy, out / f"iter-{state['iteration']}")
                state["pool"] = (state["pool"] + [policy])[-20:]
                torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(), "state": state},
                           checkpoint)
                print(*row, flush=True)
            log.writerow(row)
            log_file.flush()
    write_weights(model.policy.layers(), out / "final")
    torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(), "state": state}, checkpoint)
    print("finished", state["iteration"], "iterations", state["games"], "games", flush=True)


if __name__ == "__main__":
    main()
