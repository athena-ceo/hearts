# Copyright (c) 2026 Athena Decision Systems SAS.
"""Where another bot's choices differ from Heartthrob's at the Hearts Bot Arena, and which side wins by it.

    PYTHONPATH=<dir with _hnet> python3 arena/ava.py Ava --version 3 [--games N] [--out rows.jsonl.gz]

For every decision the bot made in its collected games (arena/collect.py), passes included: the same position is put
to Heartthrob (HeartsNet 2, `make_bot("network-2")`), from the bot's own view only.  Where the two choose differently,
the hand is played out twice from the true cards, HeartsNet 2 in every seat after the choice, once after each, and
each ending is judged by the bot's chance of finishing first (`search.WinChance`, exact when the hand ends the game)
and by its points in the hand.  The difference is "gain": what the bot's own choice was worth over Heartthrob's, for
one way the hand could go on.  Summed over thousands of positions it says where the bot's choices are better.

Caveats: one play-out per choice, with HeartsNet 2's continuation, which favours a choice HeartsNet 2 itself would
follow up; and the other seats play as HeartsNet 2, not as the bots who really sat there.
"""
import argparse
import copy
import gzip
import json
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "backend")]

from collect import GAMES  # noqa: E402
from hearts.arena_record import RecordError, read  # noqa: E402
from hearts.cards import points  # noqa: E402
from hearts.game import Deal  # noqa: E402
from hearts.players import make_bot  # noqa: E402
from hearts.players.search import WinChance, first_place_value  # noqa: E402

_net = _chance = None


def setup():
    global _net, _chance
    _net, _chance = make_bot("network-2"), WinChance()


def ending(deal, totals, seat):
    """Play the deal out with HeartsNet 2 in every seat: (chance of first for `seat`, its points in the hand)."""
    while deal.phase == "play":
        s = deal.to_play
        deal.submit_play(s, _net.decide(deal.view(s))[0])
    scores = deal.scores
    after = [t + p for t, p in zip(totals, scores)]
    return first_place_value(after, seat, _chance), scores[seat - 1]


def pass_rest(deal, seat, totals, mine, hand):
    """The deal from the pass on, the seat passing `mine` and the others what they really passed; played out."""
    deal = copy.deepcopy(deal)
    for s in range(1, 5):
        deal.submit_pass(s, mine if s == seat else hand.passed[s - 1])
    return ending(deal, totals, seat)


def situation(view, totals, seat):
    trick = view["trick"]["cards"]
    hand = view["hand"]
    if not trick:
        kind = "lead"
    elif any(c[0] == trick[0][0] for c in hand):
        kind = "follow"
    else:
        kind = "discard"
    lowest = totals[seat - 1] == min(totals)
    return {"kind": kind, "endgame": max(totals) + 26 >= 100, "lowest": lowest,
            "queen_unplayed": not any("SQ" in t["cards"] for t in view.get("history") or [])}


def study_game(path):
    with gzip.open(path, "rt") as f:
        record = json.load(f)
    bot, version = ARGS
    try:
        game = read(record)
    except RecordError:
        return []
    seat = game.seat_of(bot)
    if seat is None or game.forfeit or (version and game.versions[seat - 1] != version):
        return []
    rows, totals = [], [0, 0, 0, 0]
    for hand in game.hands:
        if hand.points is None or len(hand.tricks) < 13:
            break
        deal = Deal(hand.dealt, hand.direction, hand.number, totals, moon="adds")
        base = {"game": game.id, "hand": hand.number, "seat": seat, "totals": list(totals),
                "place": game.place(seat), "hand_points": hand.points[seat - 1]}
        if hand.direction:
            view = deal.view(seat)
            theirs = _net.decide(view)[0]
            mine = hand.passed[seat - 1]
            row = dict(base, decision="pass", card=sorted(mine), other=sorted(theirs), trick=0,
                       kind="pass", endgame=max(totals) + 26 >= 100, lowest=totals[seat - 1] == min(totals))
            if sorted(theirs) != sorted(mine):
                (a, ap), (b, bp) = pass_rest(deal, seat, totals, mine, hand), pass_rest(deal, seat, totals, theirs, hand)
                row.update(gain=a - b, pts=bp - ap, mine_value=a, other_value=b)
            rows.append(row)
            for s in range(1, 5):
                deal.submit_pass(s, hand.passed[s - 1])
        for number, trick in enumerate(hand.tricks, 1):
            for card in trick["cards"]:
                if deal.to_play == seat and len(deal.view(seat)["legal"]) > 1:
                    view = deal.view(seat)
                    shares = _net.weights.shares(view)
                    theirs = max(shares, key=shares.get)
                    row = dict(base, decision="play", card=card, other=theirs, trick=number,
                               share=round(shares.get(card, 0), 4), legal=len(view["legal"]),
                               **situation(view, totals, seat))
                    if theirs != card:
                        a = copy.deepcopy(deal)
                        a.submit_play(seat, card)
                        b = copy.deepcopy(deal)
                        b.submit_play(seat, theirs)
                        (av, ap), (bv, bp) = ending(a, totals, seat), ending(b, totals, seat)
                        row.update(gain=av - bv, pts=bp - ap, mine_value=av, other_value=bv)
                    rows.append(row)
                deal.submit_play(deal.to_play, card)
        totals = [t + p for t, p in zip(totals, hand.points)]
    return rows


ARGS = None


def describe(card):
    """A card in the words of the report: the queen, a high or low spade, a heart, or another suit's high or low card."""
    if card == "SQ":
        return "queen of spades"
    rank = "23456789TJQKA".index(card[1:].replace("10", "T"))
    height = "high" if rank >= 9 else "low" if rank <= 4 else "middle"
    return {"S": "spade", "H": "heart"}.get(card[0], "club/diamond") + " " + height


def report(path):
    """Where the bot's choices differ from Heartthrob's, and what they gain, by situation."""
    rows = [json.loads(line) for line in gzip.open(path, "rt")]
    games = len({r["game"] for r in rows})
    print(f"{games} games, {len(rows)} decisions with a choice, "
          f"{sum(r['card'] != r['other'] for r in rows) / len(rows):.0%} differ from Heartthrob's")
    print("gain: the bot's choice over Heartthrob's, in first places per 100 games (one play-out each, ± one s.e.)\n")

    def table(title, key):
        groups = defaultdict(list)
        for r in rows:
            k = key(r)
            if k is not None:
                groups[k].append(r)
        print(f"{title:44}{'decisions':>10}{'differ':>8}{'gain':>8}{'± se':>7}{'pts/100g':>9}")
        for k, group in sorted(groups.items(), key=lambda kv: -sum(r.get("gain", 0) for r in kv[1])):
            diff = [r for r in group if "gain" in r]
            g = [r["gain"] for r in diff]
            total = sum(g) / games * 100
            if len(g) > 1:
                mean = sum(g) / len(g)
                se = (sum((x - mean) ** 2 for x in g) / (len(g) - 1)) ** 0.5 * len(g) ** 0.5 / games * 100
            else:
                se = 0
            pts = sum(r["pts"] for r in diff) / games * 100
            print(f"{str(k)[:44]:44}{len(group):10}{len(diff) / len(group):8.0%}{total:8.2f}{se:7.2f}{pts:9.1f}")
        print()

    table("all", lambda r: "all")
    table("decision", lambda r: r["kind"])
    table("decision, game can end this hand", lambda r: (r["kind"], "can end" if r["endgame"] else "-"))
    table("can end: lowest total or not",
          lambda r: (r["kind"], "lowest" if r["lowest"] else "not lowest") if r["endgame"] else None)
    table("trick", lambda r: r["trick"])
    table("play: the bot's card / Heartthrob's",
          lambda r: (describe(r["card"]), describe(r["other"])) if r["decision"] == "play" and "gain" in r else None)
    table("pass: queen passed by the bot / by Heartthrob",
          lambda r: ("SQ" in r["card"], "SQ" in r["other"]) if r["decision"] == "pass" else None)
    table("pass: hearts passed, bot / Heartthrob",
          lambda r: (sum(c[0] == "H" for c in r["card"]), sum(c[0] == "H" for c in r["other"]))
          if r["decision"] == "pass" and "gain" in r else None)
    table("pass: spades passed, bot / Heartthrob",
          lambda r: (sum(c[0] == "S" for c in r["card"]), sum(c[0] == "S" for c in r["other"]))
          if r["decision"] == "pass" and "gain" in r else None)


def init(args):
    global ARGS
    ARGS = args
    setup()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bot", help="the bot's name, or a rows file (.jsonl.gz) to report on")
    parser.add_argument("--version", type=int)
    parser.add_argument("--games", type=int, help="at most this many of the bot's games, newest first")
    parser.add_argument("--first", type=int, default=0, help="only game ids from this one on")
    parser.add_argument("--out", default="ava-rows.jsonl.gz")
    args = parser.parse_args()
    if args.bot.endswith(".jsonl.gz"):
        return report(args.bot)
    paths = sorted(GAMES.glob("*/*.json.gz"), key=lambda p: -int(p.name.split(".")[0]))
    paths = [p for p in paths if int(p.name.split(".")[0]) >= args.first]
    count = 0
    with Pool(initializer=init, initargs=((args.bot, args.version),)) as pool, gzip.open(args.out, "wt") as out:
        for rows in pool.imap_unordered(study_game, paths, chunksize=8):
            if not rows:
                continue
            count += 1
            for row in rows:
                out.write(json.dumps(row) + "\n")
            if count % 200 == 0:
                print(f"{count} games", flush=True)
            if args.games and count >= args.games:
                pool.terminate()
                break
    print(f"{count} games of {args.bot} studied, rows in {args.out}")


if __name__ == "__main__":
    main()
