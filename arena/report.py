# Copyright (c) 2026 Athena Decision Systems SAS.
"""How our bots do at the Hearts Bot Arena, from the games arena/collect.py collected.

    .venv/bin/python arena/report.py                 # Harley's bots, every collected game
    .venv/bin/python arena/report.py --min-games 10  # opponents met at least 10 times

For each of our bots: games, first places (the only thing the arena's rating counts), average place and final score,
its latest rating; where its points come from in a hand (the queen of spades, hearts, moons shot against it), the
moons it shot; how its games end (ended by its own score passing 100, lost on the last hand while lowest before it);
and, against each opponent it met, both sides' first places and average scores.  Forfeits are listed apart.
"""
import argparse
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "backend")]

from collect import bot_id, our_bots, stored  # noqa: E402
from hearts.arena_record import read  # noqa: E402
from hearts.cards import points  # noqa: E402

QUEEN = "SQ"


def pct(a, b):
    return f"{a / b:5.0%}" if b else "    -"


def avg(a, b):
    return f"{a / b:6.1f}" if b else "     -"


def study(games, bot):
    """The figures of one bot, by its permanent id, over the games it played."""
    s = defaultdict(float)
    against = defaultdict(lambda: defaultdict(float))
    forfeits = []
    rating = None
    for g in games:
        seat = g.seat_of(bot)
        if seat is None:
            continue
        if g.forfeit:
            forfeits.append((g.id, g.forfeit))
            continue
        s["games"] += 1
        place = g.place(seat)
        s["first"] += place == 1
        s["place"] += place
        s["score"] += g.final[seat - 1]
        if g.ratings[seat - 1] and g.ratings[seat - 1].get("after") is not None:
            rating = g.ratings[seat - 1]["after"]
        totals = [0, 0, 0, 0]
        for i, hand in enumerate(g.hands):
            if hand.points is None:
                continue
            last = i == len(g.hands) - 1
            if last:
                before = list(totals)
                low = min(before)
                if before[seat - 1] == low and before.count(low) == 1 and place != 1:
                    s["lost_last_hand"] += 1
            totals = [a + b for a, b in zip(totals, hand.points)]
            s["hands"] += 1
            s["points"] += hand.points[seat - 1]
            taken = hand.taken(seat)
            if hand.moon == seat:
                s["moons_shot"] += 1
                continue
            if hand.moon is not None:
                s["moons_against"] += 1
                s["points_moons"] += hand.points[seat - 1]
                continue
            s["queen"] += QUEEN in taken
            s["points_queen"] += 13 * (QUEEN in taken)
            s["points_hearts"] += sum(points(c) for c in taken if c[0] == "H")
        if g.final[seat - 1] >= 100:
            s["ended_by_us"] += 1
        for other in range(1, 5):
            if other != seat:
                a = against[g.bot_ids[other - 1]]
                a["name"] = g.bots[other - 1]  # its name in the latest game collected
                a["games"] += 1
                a["our_first"] += place == 1
                a["their_first"] += g.place(other) == 1
                a["our_score"] += g.final[seat - 1]
                a["their_score"] += g.final[other - 1]
    return s, against, forfeits, rating


def report(games, bots, min_games):
    for bot in bots:
        s, against, forfeits, rating = study(games, bot["botId"])
        n, hands = int(s["games"]), int(s["hands"])
        print(f"\n## {bot['bot']}  ({n} games, {hands} hands; rating {rating if rating is not None else 'not yet'})")
        if not n:
            continue
        print(f"First places {pct(s['first'], n)}   average place {s['place'] / n:.2f}   "
              f"average final score {s['score'] / n:.1f}")
        print(f"Points a hand {s['points'] / hands:.2f}: queen of spades {s['points_queen'] / hands:.2f} "
              f"(taken in {pct(s['queen'], hands).strip()} of hands), hearts {s['points_hearts'] / hands:.2f}, "
              f"others' moons {s['points_moons'] / hands:.2f}")
        print(f"Moons shot {int(s['moons_shot'])}, against it {int(s['moons_against'])}   "
              f"games it ended by passing 100: {int(s['ended_by_us'])}   "
              f"lost on the last hand while lowest before it: {int(s['lost_last_hand'])}")
        if forfeits:
            print(f"Forfeits: {len(forfeits)}: " + ", ".join(f"game {i} ({f.get('reason')})" for i, f in forfeits))
        met = sorted(((k, v) for k, v in against.items() if v["games"] >= min_games), key=lambda kv: -kv[1]["games"])
        if met:
            print(f"\n{'opponent':18} {'games':>5} {'our 1st':>7} {'their 1st':>9} {'our avg':>7} {'their avg':>9}")
            for _, a in met:
                g = a["games"]
                print(f"{a['name']:18} {int(g):5} {pct(a['our_first'], g):>7} {pct(a['their_first'], g):>9} "
                      f"{avg(a['our_score'], g):>7} {avg(a['their_score'], g):>9}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--owner", default="Harley")
    parser.add_argument("--bots", nargs="*", help="these bots instead of the owner's")
    parser.add_argument("--min-games", type=int, default=3, help="list opponents met at least this often")
    args = parser.parse_args()
    bots = [{"bot": name, "botId": bot_id(name)} for name in args.bots] if args.bots else our_bots(args.owner)
    games = [read(r) for r in stored()]
    print(f"# Our bots at the Hearts Bot Arena: {len(games)} games collected")
    report(games, bots, args.min_games)


if __name__ == "__main__":
    main()
