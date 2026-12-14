# Copyright (c) 2026 Athena Decision Systems SAS.
"""Expert v3 (expert-v3.rules and expert/playout.py): its evidence rules read what opponents' plays say, the C of
arena/hrules.c gives what the Python does, and it plays whole arena games, with no network and no rule failing."""
import random

import pytest
from hearts.cards import DECK, INDEX
from hearts.game import Game
from hearts.players import BOT_KINDS, EXPERIMENTS, make_bot
from hearts.players.base import play_game
from hearts.players.expert import RULES_V2, RULES_V3, Expert, playout

WEIGHTS = [int(RULES_V3.parameters[name]) for name in playout.WEIGHTS]


@pytest.fixture(scope="module")
def hrules(compile_arena):
    return compile_arena("hrules")


@pytest.fixture
def quick(monkeypatch):
    """Few deals, for the plain Python."""
    for name, value in (("ImaginedHands", 3), ("ExactTricks", 2), ("PassFirstDeals", 1), ("PassSecondDeals", 1),
                        ("PassLastDeals", 1), ("PassFirstKept", 4), ("PassSecondKept", 2)):
        monkeypatch.setitem(RULES_V3.parameters, name, value)


def test_v3_keeps_every_v2_rule_and_says_which_are_its_own():
    old = {(r.rule_class, r.name): r for r in RULES_V2.rules}
    new = {(r.rule_class, r.name): r for r in RULES_V3.rules}
    assert all(new[k] is rule for k, rule in old.items())
    assert all((new[k].text.note or "").startswith("v3") for k in set(new) - set(old))
    assert "expert-v3" in EXPERIMENTS and "expert-v3" not in BOT_KINDS


HAND = ["C3", "C9", "D4", "D8", "DQ", "S3", "S5", "S9", "H2", "H7", "H9", "HJ", "HK"]


def after(*tricks, received=None):
    """Seat 1 after these finished tricks (leader, cards, winner)."""
    me = Expert("probe", rules=RULES_V3)
    me.give_hand(HAND, 1)
    me.pass_out({"direction": None})
    if received:
        me.pass_dir = "Left"
        me.pass_in(received)
    for leader, cards, winner in tricks:
        me.trick_number += 1
        me.trick({"leader": leader, "cards": cards, "winner": winner})
    assert not me.rule_errors
    return me


FIRST = (2, ["C2", "C5", "CK", "C9"], 4)


def test_leading_a_spade_below_the_queen_says_no_queen():
    me = after(FIRST, (2, ["S4", "S6", "S8", "S3"], 4))
    assert me.left.odds["SQ"] == pytest.approx(0.29 * 0.75)
    assert me.left.odds["D2"] == pytest.approx(1.31)
    # Not once she has gone: then only what any lead says.
    me = after(FIRST, (3, ["SQ", "SA", "S3", "S2"], 4), (2, ["S4", "S6", "S8", "S5"], 4))
    assert me.left.odds["SK"] == pytest.approx(0.38 * 0.75)


def test_ducking_says_nothing_between_and_the_queen_would_have_gone_under_the_king():
    me = after(FIRST, (2, ["SK", "S4", "S6", "S3"], 2))
    assert me.across.odds["S10"] == pytest.approx(0.38)
    assert me.across.odds["S2"] == pytest.approx(0.73)
    assert me.across.odds["SA"] == pytest.approx(0.64)
    assert me.across.odds["SQ"] == pytest.approx(0.17 * 0.38)


def test_failing_to_follow_without_the_queen_and_throwing_a_heart():
    me = after(FIRST, (2, ["D2", "H5", "D6", "D4"], 4))
    odds = me.across.odds
    assert odds["SQ"] == pytest.approx(0.36)
    assert odds["H10"] == pytest.approx(0.45) and odds["H3"] == pytest.approx(0.84)


def test_the_passer_kept_fewer_cards_above_what_it_passed():
    me = after(received=["DK", "D10", "S2"])
    odds = me.right.odds
    assert odds["DA"] == pytest.approx(0.44 ** 2) and odds["DJ"] == pytest.approx(0.44 * 0.57)
    assert "C5" not in odds and not me.left.odds


def test_the_last_tricks_are_played_for_the_lowest_cost():
    """I lead from SQ and C3, and the left must take the queen with its king."""
    deal = [["SQ", "C3"], ["SK", "C4"], ["D2", "D3"], ["D4", "D5"]]
    last = playout.LastTricks([playout.mask(h) for h in deal])
    everything = playout.mask(sum(deal, []))
    assert last.tricks(everything, 0, playout.SPLIT) == [0, 13, 0, 0]
    # A player with every point so far ends with a moon, unless it is stopped.
    assert last.tricks(everything, 1, 1) != [0, 13, 0, 0]


def positions(count, seed=1):
    """Requests as cards_by_cost makes them, with made-up odds."""
    rng = random.Random(seed)
    for k in range(count):
        tricks = rng.randrange(4, 11)
        laid = rng.randrange(4)
        deck = list(range(52))
        rng.shuffle(deck)
        size = 13 - tricks
        mine = sum(1 << c for c in deck[:size])
        others = deck[size:]
        need = [size, size, size]
        table = [others.pop() for _ in range(laid)]
        leader = -laid % 4
        for i in range(laid):
            need[leader + i - 1] -= 1
        unseen, odds = others[:sum(need)], [0.0] * 156
        holders = [o for o in range(3) for _ in range(need[o])]
        for c, holder in zip(unseen, holders):
            for o in range(3):
                odds[52 * o + c] = rng.choice((0.0, 0.17, 0.5, 1.0, 1.31)) if o != holder else rng.choice((0.4, 1.0))
        legal = [c for c in deck[:size] if table and c // 13 == table[0] // 13] or deck[:size]
        taken = rng.choice(([0, 0, 0, 0], [0, 7, 0, 0], [3, 0, 2, 0], [5, 0, 0, 0]))
        yield (mine, odds, tuple(need), (0, 0, 0), table, leader, taken, legal, 4, min(3, size - 1), k + 99, WEIGHTS)


def test_the_c_costs_every_card_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    for request in positions(60):
        assert playout.costs(*request) == hrules.costs(*request)
    nowhere = list(next(positions(1)))
    nowhere[1] = [0.0] * 52 + nowhere[1][52:]  # The left can hold nothing, and must.
    assert playout.costs(*nowhere) is None and hrules.costs(*nowhere) is None


def test_the_c_chooses_the_pass_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    for seed in range(6):
        mine = playout.mask(random.Random(seed).sample(DECK, 13))
        request = (mine, seed % 3 + 1, [2, 3], [9, 1], seed, WEIGHTS)
        chosen = playout.best_pass(*request)
        assert chosen == hrules.best_pass(*request)
        assert chosen & mine == chosen and chosen.bit_count() == 3


def test_deals_fit_what_is_certain_and_follow_the_odds():
    """One card twice as likely on the left as on the others, among equals: it lands there twice as often."""
    unseen = list(range(9))
    odds = [1.0 if c < 9 else 0.0 for _ in range(3) for c in range(52)]
    odds[0] = 2.0
    odds[52 + 8] = 0.0
    rng = playout.Random(4)
    hands = playout.first_deal(odds, (3, 3, 3), unseen, rng)
    found = [0, 0, 0]
    for _ in range(6000):
        playout.swaps(odds, unseen, 27, hands, rng)
        assert [h.bit_count() for h in hands] == [3, 3, 3] and not hands[1] >> 8 & 1
        found[next(o for o in range(3) if hands[o] & 1)] += 1
    assert 1.7 < 2 * found[0] / (found[1] + found[2]) < 2.3


def test_v3_plays_whole_arena_games_as_decide_rebuilds_them(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", hrules)
    for seed in range(3):
        me = make_bot("expert-v3")
        played, play = [], me.play

        def recorded(view, play=play, played=played):
            card = play(view)
            played.append((view, card))
            return card

        me.play = recorded
        play_game([me, make_bot("network"), make_bot("expert"), make_bot("conservative", seed=seed)],
                  Game(seed=seed, rules="std-1"))
        assert not me.rule_errors
        fresh = make_bot("expert-v3")
        for view, card in played[:60]:
            assert fresh.decide(view)[0] == card


def test_v3_plays_in_plain_python(quick, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    me = make_bot("expert-v3")
    play_game([me, make_bot("expert"), make_bot("conservative", seed=1), make_bot("expert")], Game(seed=3, rules="std-1"))
    assert not me.rule_errors


def test_the_indices_are_the_decks():
    assert DECK[playout.QUEEN] == "SQ" and INDEX["H2"] == 26 and DECK[0] == "C2"
