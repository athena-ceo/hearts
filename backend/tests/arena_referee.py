# Copyright (c) 2026 Athena Decision Systems SAS.
"""The arena's side of its line protocol, refereed by our own Game, for tests/test_arena.py and arena/check.py.

`arena_lines` speaks to seat 1 as the arena would; the other seats are our players, sent the six messages as play_game
sends them.  The arena deals hands sorted and passes left, right, across, hold: `deals` makes deals that way, so that
the same game can be played at our own table too and the two compared.
"""
import random

from hearts import DECK
from hearts.arena import ours, run, theirs
from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game

ARENA_ORDER = {s: i for i, s in enumerate("CDSH")}
CYCLE = ["Left", "Right", "Across", None]
WORD = {"Left": "left", "Right": "right", "Across": "across", None: "hold"}
RANK = {r: i for i, r in enumerate(["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"])}


def arena_sorted(hand):
    return sorted(hand, key=lambda c: (ARENA_ORDER[c[0]], RANK[c[1:]]))


def deals(seed, n=40):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        deck = list(DECK)
        rng.shuffle(deck)
        out.append(([arena_sorted(deck[k * 13:(k + 1) * 13]) for k in range(4)], CYCLE[i % 4]))
    return out


def rel(seat):
    return str(seat - 1)


# What INIT says after the seed, by the rules of our Game and the score that ends it: Standard's own line until February
# 2027, and only what differs from it.
WORDS = {"std-1": "", "moon-26": " moon=self", "omnibus": " jack_of_diamonds=-10"}


def init_words(rules, end):
    return "std-1" + WORDS.get(rules, "") + (f" end={end}" if end != 100 else "")


def arena_lines(game, others, answers, seed):
    """The arena's side of the protocol for seat 1, refereed by our Game; the other seats are our players, sent the six
    messages as play_game sends them.  It reads seat 1's answers from `answers`, which run's write appends to."""
    def wait(prompt):
        before = len(answers)
        yield prompt
        assert len(answers) == before + 1, "the bot answered more or less than once"
        return answers[-1].split()

    yield f"INIT 0 {seed} {init_words(game.rules, game.over_score)}"
    seats = {2: others[0], 3: others[1], 4: others[2]}
    while not game.finished:
        deal = game.next_deal()
        yield f"HAND {deal.number} {WORD[deal.direction]}"
        yield "CARDS " + " ".join(theirs(c) for c in deal.dealt[0])
        yield "SCORES " + " ".join(str(t) for t in game.totals)
        for s, p in seats.items():
            p.give_hand(deal.dealt[s - 1], s)
        if deal.direction:
            words = yield from wait("PASS_REQUEST 2000000000 10000000000")
            assert words[0] == "PASS"
            game.submit_pass(1, [ours(c) for c in words[1:]])
        for s, p in seats.items():
            cards = p.pass_out(deal.view(s))
            if deal.direction:
                game.submit_pass(s, cards)
        if deal.direction:
            yield "RECEIVED " + " ".join(theirs(c) for c in deal.received[0])
            for s, p in seats.items():
                p.pass_in(deal.received[s - 1])
        for number in range(1, 14):
            yield f"TRICK {number}"
            for _ in range(4):
                s = deal.to_play
                if s == 1:
                    words = yield from wait("YOUR_TURN 2000000000 10000000000")
                    assert words[0] == "PLAY"
                    game.submit_play(1, ours(words[1]))
                else:
                    card = seats[s].card_for(deal.view(s))
                    game.submit_play(s, card)
                    yield f"PLAYED {rel(s)} {theirs(card)}"
            trick = deal.history[-1]
            for p in seats.values():
                p.trick(trick)
            yield f"TRICK_END {rel(trick['winner'])} " + " ".join(theirs(c) for c in trick["cards"])
        yield "HAND_END " + " ".join(str(x) for x in deal.scores)
        for p in seats.values():
            p.results(list(game.totals))
    yield "GAME_END " + " ".join(str(t) for t in game.totals)


def bot(kind, seed):
    return make_bot(kind, seed=seed)


def play_both(kinds, seed, seat_one=None, rules="1986", end=100):
    """(events at our table, events with seat 1 at the arena, the final scores seat 1 read).  seat_one(lines, answer)
    plays seat 1 from the arena's lines, calling answer with each line it writes, and returns the final scores; by
    default it is hearts.arena.run in this process, with the player of kinds[0]."""
    fixed = deals(seed)
    home = Game(deals=fixed, rules=rules, over_score=end)
    play_game([bot(k, seed + i) for i, k in enumerate(kinds)], home)

    away = Game(deals=fixed, rules=rules, over_score=end)
    answers = []
    lines = arena_lines(away, [bot(k, seed + i + 1) for i, k in enumerate(kinds[1:])], answers, seed)
    if seat_one is None:
        result = run(lambda s: bot(kinds[0], s), lines, answers.append)
    else:
        result = seat_one(lines, answers.append)
    return home.events, away.events, result


def strip(events):
    return [{k: v for k, v in e.items() if k != "thought"} for e in events]
