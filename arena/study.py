# Copyright (c) 2026 Athena Decision Systems SAS.
"""Where one of our bots loses at the Hearts Bot Arena: its arena hands replayed through our own copy of it.

    .venv/bin/python arena/study.py Expert1986                       # its strategies, its rules, the queen of spades
    .venv/bin/python arena/study.py Expert1986 --other expert-v2     # another of our players, at the same positions

Each hand the bot played (from the games arena/collect.py collected) is played again, message by message, by a new
player of its kind, from the arena's real cards; a hand where it plays a card the arena didn't see is left out and
counted (the arena's program is the same code, so there should be almost none).  At each of its plays it records the
rule that chose the card (the Expert's), its strategy, what the trick cost it, and the card the other player (default
HeartsNet) would have played in the same position.  Where the two differ, the rest of the hand is played out twice
from the true hands, HeartsNet in every seat, once after each card, and the difference in the bot's points for the
hand is "saved": what the other card would have saved, for one way the hand could go on.

The reports: points a hand by strategy, against the other three's average; the rules, by points the other card would
have saved; how each of our bots comes to take the queen of spades.  docs/design/expert-arena-study.md has the first.
"""
import argparse
import copy
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "backend")]

from collect import stored  # noqa: E402
from hearts.arena_record import read  # noqa: E402
from hearts.cards import points  # noqa: E402
from hearts.game import Deal  # noqa: E402
from hearts.players import make_bot  # noqa: E402

# Our bots at the arena, by name, and the player each one is (renamed on 2026-12-02: Narcissus is HeartsNet's program,
# Graybeard Expert2026's).  A game is searched by the bot's permanent id, which a rename doesn't change (2026-12-11).
KINDS = {"Expert1986": "expert", "HeartsNet": "network", "Expert2026": "expert-v2", "Narcissus": "network",
         "Graybeard": "expert-v2", "Heartthrob": "network-2", "Chimera": "chimera-v4"}
IDS = {"Expert1986": 450, "HeartsNet": 451, "Conservative1986": 452, "Expert2026": 483, "Heartthrob": 549,
       "Narcissus": 550, "Graybeard": 551, "Chimera": 693}
QUEEN = "SQ"


def finish(deal, card, player):
    """The points each seat takes this hand if the seat to play plays this card and `player` plays every card after."""
    deal = copy.deepcopy(deal)
    deal.submit_play(deal.to_play, card)
    while deal.phase == "play":
        seat = deal.to_play
        deal.submit_play(seat, player.decide(deal.view(seat))[0])
    return deal.taken


def cost(taken, seat):
    """This seat's points for the hand under the arena's rule: a moon by someone else costs 26, its own costs 0."""
    if 26 in taken:
        return 0 if taken[seat - 1] == 26 else 26
    return taken[seat - 1]


def replay_hand(hand, seat, totals, kind, other, finisher):
    """The bot's plays in this hand, or None if the replay doesn't play the arena's cards."""
    me = make_bot(kind)
    deal = Deal(hand.dealt, hand.direction, hand.number, totals, moon="adds")
    me.give_hand(list(hand.dealt[seat - 1]), seat)
    passed = me.pass_out(deal.view(seat))
    if hand.direction:
        if sorted(passed) != sorted(hand.passed[seat - 1]):
            return None
        for s in range(1, 5):
            deal.submit_pass(s, hand.passed[s - 1])
        me.pass_in(list(deal.received[seat - 1]))
    rows = []
    for number, trick in enumerate(hand.tricks, 1):
        for card in trick["cards"]:
            if deal.to_play == seat:
                view = deal.view(seat)
                if me.card_for(view) != card:
                    return None
                theirs = other.decide(view)[0] if len(view["legal"]) > 1 else card
                row = {"trick": number, "card": card, "other": theirs, "legal": len(view["legal"]),
                       "rule": me.thought.rule if me.thought else None, "strategy": getattr(me, "strategy", None),
                       "saved": 0}
                if theirs != card:
                    row["saved"] = cost(finish(deal, card, finisher), seat) - cost(finish(deal, theirs, finisher), seat)
                rows.append(row)
            deal.submit_play(deal.to_play, card)
        me.trick(deal.history[-1])
        mine = rows[-1]
        mine["points"] = sum(points(c) for c in trick["cards"]) if trick["winner"] == seat else 0
        mine["queen"] = QUEEN in trick["cards"] and trick["winner"] == seat
    return rows


def study_game(args):
    """(hands, plays, hands left out) for this bot in one game record."""
    record, bot, other_kind = args
    game = read(record)
    seat = game.seat_of(IDS[bot])
    if seat is None or game.forfeit:
        return [], 0
    other, finisher = make_bot(other_kind), make_bot("network")
    hands, left_out, totals = [], 0, [0, 0, 0, 0]
    for hand in game.hands:
        if hand.points is None or len(hand.tricks) < 13:
            break
        rows = replay_hand(hand, seat, totals, KINDS[bot], other, finisher)
        if rows is None:
            left_out += 1
        else:
            mine = hand.points[seat - 1]
            hands.append({"game": game.id, "hand": hand.number, "plays": rows, "points": mine,
                          "margin": mine - (sum(hand.points) - mine) / 3, "moon": hand.moon, "seat": seat})
        totals = [a + b for a, b in zip(totals, hand.points)]
    return hands, left_out


def study(records, bot, other_kind="network", processes=None):
    """Every hand of this bot replayed: (hands, hands left out)."""
    jobs = [(r, bot, other_kind) for r in records]
    with Pool(processes) as pool:
        results = pool.map(study_game, jobs, chunksize=4)
    return [h for hands, _ in results for h in hands], sum(n for _, n in results)


def strategy_of(hand):
    """How the hand was played: Shooting from the start or from mid-hand, else Eclipsing or Minimizing, and whether
    somebody else shot the moon."""
    strategies = [p["strategy"] for p in hand["plays"]]
    if "Shooting" in strategies:
        return "Shooting from the start" if strategies[0] == "Shooting" else "Shooting from mid-hand"
    other_moon = hand["moon"] is not None and hand["moon"] != hand["seat"]
    main = "Eclipsing" if "Eclipsing" in strategies else strategies[0] or "-"
    return f"{main}, {'someone else shot' if other_moon else 'nobody else shot'}"


def report_strategies(hands):
    groups = defaultdict(list)
    for hand in hands:
        groups[strategy_of(hand)].append(hand)
    print(f"{'how the hand was played':40}{'hands':>6}{'share':>7}{'own pts':>8}{'vs others':>10}{'own moons':>10}")
    for name, group in sorted(groups.items()):
        n = len(group)
        print(f"{name:40}{n:6}{n / len(hands):7.0%}{sum(h['points'] for h in group) / n:8.2f}"
              f"{sum(h['margin'] for h in group) / n:10.2f}{sum(h['moon'] == h['seat'] for h in group):10}")


def report_rules(hands, other_kind, top=25):
    by_rule = defaultdict(list)
    for hand in hands:
        for play in hand["plays"]:
            by_rule[play["rule"]].append(play)
    saved = sum(p["saved"] for plays in by_rule.values() for p in plays)
    print(f"\nWhat {other_kind}'s card would have saved: {saved / len(hands):.2f} points a hand in all")
    print(f"{'rule':34}{'plays':>6}{'pts/trick':>10}{'queens':>7}{'differs':>8}{'saved':>7}{'a play':>7}")
    rows = sorted(by_rule.items(), key=lambda kv: -sum(p["saved"] for p in kv[1]))
    for rule, plays in rows[:top]:
        choices = [p for p in plays if p["legal"] > 1]
        differs = sum(p["other"] != p["card"] for p in choices) / len(choices) if choices else 0
        total = sum(p["saved"] for p in plays)
        print(f"{str(rule)[:34]:34}{len(plays):6}{sum(p['points'] for p in plays) / len(plays):10.2f}"
              f"{sum(p['queen'] for p in plays):7}{differs:8.0%}{total:7}{total / len(plays):7.2f}")


def queen_counts(games, bot):
    """For the hands with a pass in which the bot was dealt the queen, by spades dealt: hands, queen passed, queen
    taken; and, for every hand in which it passed the queen, how often it took it back."""
    by_length, back = defaultdict(Counter), Counter()
    for game in games:
        seat = game.seat_of(IDS[bot])
        if not seat or game.forfeit:
            continue
        for hand in game.hands:
            if hand.points is None or not hand.direction or QUEEN not in hand.dealt[seat - 1]:
                continue
            length = min(7, sum(c[0] == "S" for c in hand.dealt[seat - 1]))
            took = hand.taker_of(QUEEN) == seat
            row = by_length[length]
            row["hands"] += 1
            row["took"] += took
            if QUEEN in hand.passed[seat - 1]:
                row["passed"] += 1
                back["passed"] += 1
                back["took"] += took
    return by_length, back


def report_queen(games, bots):
    print("\nThe queen of spades, in hands with a pass where it was dealt: by spades dealt, passed it / took it")
    print(f"{'spades':>6}" + "".join(f"{b:>22}" for b in bots))
    counts = {b: queen_counts(games, b) for b in bots}
    for length in range(1, 8):
        cells = []
        for b in bots:
            row = counts[b][0][length]
            cells.append(f"{row['passed'] / row['hands']:9.0%} {row['took'] / row['hands']:5.0%} of {row['hands']:4}"
                         if row["hands"] else f"{'-':>22}")
        print(f"{length if length < 7 else '7+':>6}" + "".join(f"{c:>22}" for c in cells))
    print(f"{'back':>6}" + "".join(f"{counts[b][1]['took'] / max(1, counts[b][1]['passed']):>22.0%}" for b in bots)
          + "   (took back the queen it passed)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bot", choices=sorted(KINDS))
    parser.add_argument("--other", default="network", help="the player of ours to ask at the same positions")
    args = parser.parse_args()
    records = list(stored())
    hands, left_out = study(records, args.bot, args.other)
    print(f"{args.bot}: {len(hands)} hands replayed, {left_out} left out (the replay played another card)\n")
    report_strategies(hands)
    report_rules(hands, args.other)
    report_queen([read(r) for r in records], sorted(KINDS) + ["Conservative1986"])


if __name__ == "__main__":
    main()
