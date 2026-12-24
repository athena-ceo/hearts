# Copyright (c) 2026 Athena Decision Systems SAS.
"""The referee as a gauge on Chimera's rules (Harley, 2026-12-20): every decision Chimera makes, passes included, is
judged by the look-ahead, and each one where the rules' choice gives up more than a margin is flagged, with the rule
that made it, so that new rules can be derived from sets of flagged decisions.

    .venv/bin/python arena/gauge.py home --games 200            # Chimera v4 against three HeartsNet 2, at home
    .venv/bin/python arena/gauge.py arena --games 100           # Chimera's own arena games, replayed
    .venv/bin/python arena/gauge.py home --passes-only          # the passes alone (much faster)
    .venv/bin/python arena/gauge.py report out/gauge/home.jsonl # the flags, by rule, with examples

Playing: the outlook (the play referee) rates every legal card by its chance of finishing first; a play is flagged when
the rules' card gives up more than --play-margin points of that chance (the overrule margin of Chimera v4 is 1).  At
the arena the referee also overrules those plays; flagged or not, the rules' card is what is recorded.
Passing: the pass referee (Chimera.pass_neighbours, too costly to run at the arena) rates the rules' pass against each
pass that swaps one of its cards for a card kept, never against the network's choice; the best swap is checked again
on fresh deals, and a pass is flagged when it leaves more than --pass-margin points a deal fewer there.

Each decision is one line of out/gauge/<source>.jsonl (not in git): the position, the rule, both choices, the cost.
"""
import argparse
import json
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "backend")]

from hearts.game import Deal, Game  # noqa: E402
from hearts.players import make_bot  # noqa: E402
from hearts.players.base import play_game  # noqa: E402
from hearts.players.chimera import RULES_CHIMERA_V4, Chimera  # noqa: E402

OUT = HERE.parent / "out" / "gauge"
SUITS = "CDSH"


def show(cards):
    """Cards by suit, highest first: "C: A 10 4  D: -  S: Q 3  H: 9"."""
    rank = "2 3 4 5 6 7 8 9 10 J Q K A".split()
    by = {s: sorted((c[1:] for c in cards if c[0] == s), key=rank.index, reverse=True) for s in SUITS}
    return "  ".join(f"{s}: {' '.join(by[s]) or '-'}" for s in SUITS)


class Gauged(Chimera):
    """Chimera v4, writing down each decision with the referee's opinion of it."""

    def __init__(self, name, pass_deals, rows, where, plays=True):
        super().__init__(name, rules=RULES_CHIMERA_V4)
        self.pass_deals, self.rows, self.where = pass_deals, rows, where
        if not plays:  # Passes only: no look-ahead in play, so no referee and no overrule (the rules play alone).
            self.search.tricks = (99, 99)

    def pass_out(self, view, replaying=False):
        hand = list(view["hand"])
        cards = super().pass_out(view, replaying)
        if view.get("direction") and len(cards) == 3 and self.pass_deals:
            mine, swap, theirs = self.pass_neighbours(hand, view["direction"], list(cards), self.pass_deals)
            self.rows.append({**self.where(), "kind": "pass", "direction": view["direction"],
                              "hand": show(hand), "scores": view.get("scores"),
                              "rule": self.thought.rule if self.thought else None,
                              "rules": sorted(cards), "referee": swap,
                              "out": sorted(set(cards) - set(swap)), "in": sorted(set(swap) - set(cards)),
                              "cost": round(mine - theirs, 3)})
        return cards

    def play(self, view):
        card = super().play(view)
        rated = self._outlook
        if rated and self.chosen in rated:
            best = max(rated, key=rated.get)
            trick = view["trick"]
            self.rows.append({**self.where(), "kind": "play", "trick_number": len(view.get("history") or []) + 1,
                              "hand": show(view["hand"]), "trick": list(trick["cards"]),
                              "leading": not trick["cards"], "scores": view.get("scores"),
                              "rule": self.chosen_rule, "rules": self.chosen, "referee": best,
                              "played": card, "cost": round(100 * (rated[best] - rated[self.chosen]), 2),
                              "legal": len(view["legal"]), "outlook": {c: round(v, 4) for c, v in rated.items()},
                              "view": {k: view.get(k) for k in ("seat", "hand", "history", "trick", "scores",
                                                                 "direction", "passed", "received", "legal")}})
        return card


def home_game(args):
    seed, pass_deals, plays = args
    rows, me = [], None
    where = lambda: {"source": "home", "game": seed}  # noqa: E731
    me = Gauged("Chimera", pass_deals, rows, where, plays)
    players = [make_bot("network-2", seed=seed * 4 + i) for i in range(3)]
    players.insert(seed % 4, me)
    play_game(players, Game(seed=seed, rules="std-1"))
    return rows


def arena_game(args):
    """Chimera's own hands in one arena game, replayed from the arena's cards; a hand where the replay doesn't play
    the arena's cards is left out (there should be none: the program is the same code)."""
    record, pass_deals, plays = args
    from hearts.arena_record import read
    from study import IDS
    game = read(record)
    seat = game.seat_of(IDS["Chimera"])
    if seat is None or game.forfeit:
        return []
    rows, totals = [], [0, 0, 0, 0]
    for hand in game.hands:
        if hand.points is None or len(hand.tricks) < 13:
            break
        where = lambda: {"source": "arena", "game": game.id, "hand_number": hand.number}  # noqa: E731
        me = Gauged("Chimera", pass_deals, rows, where, plays)
        deal = Deal(hand.dealt, hand.direction, hand.number, totals, moon="adds")
        me.give_hand(list(hand.dealt[seat - 1]), seat)
        mark = len(rows)
        passed = me.pass_out(deal.view(seat))
        ok = True
        if hand.direction:
            ok = sorted(passed) == sorted(hand.passed[seat - 1])
            for s in range(1, 5):
                deal.submit_pass(s, hand.passed[s - 1])
            me.pass_in(list(deal.received[seat - 1]))
        for trick in hand.tricks if ok else []:
            for card in trick["cards"]:
                if deal.to_play == seat and me.card_for(deal.view(seat)) != card:
                    ok = False
                    break
                deal.submit_play(deal.to_play, card)
            if not ok:
                break
            me.trick(deal.history[-1])
        if not ok:
            del rows[mark:]
        totals = [a + b for a, b in zip(totals, hand.points)]
    return rows


def gather(source, games, pass_deals, first_seed, plays=True):
    OUT.mkdir(parents=True, exist_ok=True)
    if source == "home":
        jobs, work = [(s, pass_deals, plays) for s in range(first_seed, first_seed + games)], home_game
    else:
        from collect import stored
        from study import IDS
        records = [r for r in stored() if any(s.get("botId") == IDS["Chimera"] for s in r["seats"])]
        jobs, work = [(r, pass_deals, plays) for r in records[-games:]], arena_game
    path = OUT / f"{source}{'' if plays else '-passes'}.jsonl"
    with Pool() as pool, path.open("w") as out:
        for rows in pool.imap_unordered(work, jobs):
            for row in rows:
                out.write(json.dumps(row) + "\n")
    return path


def report(path, play_margin, pass_margin, examples):
    rows = [json.loads(line) for line in Path(path).open()]
    for kind, margin in (("pass", pass_margin), ("play", play_margin)):
        mine = [r for r in rows if r["kind"] == kind]
        if not mine:
            continue
        flagged = [r for r in mine if r["cost"] > margin]
        unit = "points a deal" if kind == "pass" else "points of chance of finishing first"
        print(f"\n## {kind.title()}: {len(flagged)} of {len(mine)} decisions flagged ({100 * len(flagged) / len(mine):.1f}%;"
              f" the rules' choice gives up more than {margin} {unit})\n")
        by = defaultdict(list)
        for r in mine:
            by[r["rule"]].append(r)
        order = sorted(by, key=lambda k: -sum(r["cost"] for r in by[k] if r["cost"] > margin))
        print(f"{'rule':40s} {'decisions':>9s} {'flagged':>8s} {'cost of flags':>14s}")
        for rule in order:
            f = [r for r in by[rule] if r["cost"] > margin]
            if f:
                print(f"{str(rule):40s} {len(by[rule]):9d} {len(f):8d} {sum(r['cost'] for r in f):14.1f}")
        for rule in order[:5]:
            f = sorted((r for r in by[rule] if r["cost"] > margin), key=lambda r: -r["cost"])[:examples]
            if not f:
                continue
            print(f"\n### {rule}: the costliest flags\n")
            for r in f:
                if kind == "pass":
                    print(f"- passing {r['direction']}, hand {r['hand']}: rules pass {' '.join(r['rules'])}; the referee "
                          f"keeps {' '.join(r['out'])} and passes {' '.join(r['in'])} (saves {r['cost']:.2f})")
                else:
                    trick = " ".join(r["trick"]) or "(leading)"
                    print(f"- trick {r['trick_number']}, hand {r['hand']}, trick so far {trick}: rules play {r['rules']},"
                          f" the referee {r['referee']} (gives up {r['cost']:.1f})")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", choices=["home", "arena", "report"])
    parser.add_argument("path", nargs="?", help="for report: the .jsonl file")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--first-seed", type=int, default=9900001)
    parser.add_argument("--pass-deals", type=int, default=24, help="the pass referee's deals (0: plays only)")
    parser.add_argument("--play-margin", type=float, default=1.0)
    parser.add_argument("--pass-margin", type=float, default=0.5)
    parser.add_argument("--examples", type=int, default=5)
    parser.add_argument("--passes-only", action="store_true", help="judge only the passes (the rules play alone)")
    args = parser.parse_args()
    if args.source == "report":
        report(args.path, args.play_margin, args.pass_margin, args.examples)
    else:
        path = gather(args.source, args.games, args.pass_deals, args.first_seed, not args.passes_only)
        print(f"written {path}")
        report(path, args.play_margin, args.pass_margin, args.examples)


if __name__ == "__main__":
    main()
