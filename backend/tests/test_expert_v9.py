# Copyright (c) 2026 Athena Decision Systems SAS.
"""Expert v9 (expert-v9.rules): v7 whose imagined players choose by the card table, and which judges each deal by prices
that depend on the score.  The C of arena/hrules.c gives what the Python does; without the two the play-outs are v7's;
and v9 plays whole games, in every variant, with no rule failing and no network."""
import random

import pytest
from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.expert import RULES_V7, RULES_V9, playout
from test_expert_v3 import positions


@pytest.fixture(scope="module")
def hrules(compile_arena):
    module = compile_arena("hrules")
    module.set_sheet(playout.SHEET)
    module.set_card_table(playout.CARD_TABLE)
    return module


def test_v9_is_v7_with_the_card_table_and_the_prices():
    new = {r.name for r in RULES_V9.rules} - {r.name for r in RULES_V7.rules}
    assert {r.name for r in RULES_V7.rules} < {r.name for r in RULES_V9.rules}
    assert new and all(name.startswith(("moon.", "points.")) for name in new)
    changed = {k: v for k, v in RULES_V9.parameters.items() if RULES_V7.parameters.get(k) != v}
    assert changed == {"CardTable": 1, "TheirMoonCosts": 42, "GameEndWorth": 13, "MostPositions": 6000000}


def asked(kind, scores, variant=None):
    """The prices the play-outs are judged at, for the first seat at these scores."""
    me = make_bot(kind)
    me.give_hand(["C2", "C3", "C4", "D5", "D6", "D7", "H2", "H3", "H4", "S2", "S3", "S4", "S5"], 1)
    me.pass_out({"direction": None, "scores": scores, "variant": variant}, replaying=True)
    return playout._prices(me, me.rules.parameters)


def test_the_prices_follow_the_score_and_go_to_the_right_opponents():
    assert asked("expert-v9", [40, 60, 20, 55]) == [3500, 4200, 1300, 0, 75, 20]
    assert asked("expert-v9", [10, 30, 25, 40]) == [1200, 4200, 1300, 25, 50, 50]
    assert asked("expert-v7", [40, 60, 20, 55]) is None


@pytest.mark.parametrize("variant", [{"moon": "1986", "jack": 0}, {"moon": "adds", "jack": -10}])
def test_the_variants_keep_the_score_sheet(variant):
    assert asked("expert-v9", [40, 60, 20, 55], variant) is None


def test_a_deal_is_priced_as_its_rules_say():
    prices = [2000, 4200, 1300, 50, 20, 0]
    assert playout.priced([10, 20, 30, 40], [5, 1, 20, 0], prices) == 500 - 50 - 400
    assert playout.priced([10, 20, 30, 40], [0, 26, 26, 26], prices) == -2000
    assert playout.priced([10, 20, 30, 40], [26, 0, 26, 26], prices) == 4200
    assert playout.priced([10, 20, 30, 90], [0, 0, 0, 26], prices) == -1300          # it ends with me first
    assert playout.priced([30, 20, 30, 90], [0, 0, 0, 26], prices) == 1300           # with someone else first
    assert playout.priced([20, 20, 30, 90], [0, 0, 0, 26], prices) == 0              # level: the game goes on


def test_the_c_prices_deals_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    r, differ = random.Random(4), 0
    for request in positions(80, seed=33):
        scores = [r.randrange(98) for _ in range(4)]
        prices = [r.randrange(4500), 4200, 1300, *(r.randrange(100) for _ in range(3))]
        judged = playout.costs(*request, scores, by_table=1, prices=prices)
        assert judged == hrules.costs(*request, scores, 0, 1000, 0, 0, 0, -1, 1, prices)
        differ += judged != hrules.costs(*request, scores, 0, 1000, 0, 0, 0, -1, 1)
    assert differ > 60
    with pytest.raises(ValueError):
        hrules.costs(*request, None, 0, 1000, 0, 0, 0, -1, 1, prices)


def test_the_parts_of_the_table_do_not_overlap():
    end = 0
    for _, start, size in playout.PARTS:
        assert start >= end
        end = start + size
    assert end <= playout.CELLS == len(playout.CARD_TABLE)


def test_the_c_plays_by_the_table_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    differ = 0
    for k, request in enumerate(positions(120, seed=21)):
        scores = [10, 20, 30, 40] if k % 2 else None
        by_table = playout.costs(*request, scores, by_table=1)
        assert by_table == hrules.costs(*request, scores, 0, 1000, 0, 0, 0, -1, 1)
        differ += by_table != hrules.costs(*request, scores)
    assert differ > 30  # the table does change the play


def test_without_the_table_the_play_outs_are_v7s(hrules):
    for request in positions(20, seed=5):
        hrules.costs(*request, None, 0, 1000, 0, 0, 0, -1, 1)  # leaves nothing behind
        assert hrules.costs(*request, None, 0, 1000, 0, 0, 0, -1, 0) == hrules.costs(*request)


def test_costly_last_tricks_stop_the_imagined_deals(hrules, monkeypatch):
    """Too many positions to search in the last tricks forfeited two arena games (2026-12-27): the deals played out by
    then decide, the same in C and in Python."""
    monkeypatch.setattr(playout, "_hrules", None)
    cut = 0
    for k, request in enumerate(positions(60, seed=8)):
        whole = playout.costs(*request, by_table=1)
        assert playout.costs(*request, by_table=1, most=10**9) == whole
        for most in (1, 300, 3000):
            some = playout.costs(*request, by_table=1, most=most)
            assert some == hrules.costs(*request, None, 0, 1000, 0, 0, 0, -1, 1, None, most)
            cut += some != whole
        *before, deals, exact, seed, weights = request  # any number of deals, brought up to as many as asked
        fewer = [playout.costs(*before, n, exact, seed, weights, by_table=1) for n in range(1, deals + 1)]
        assert some in [[t * deals // n for t in totals] for n, totals in enumerate(fewer, 1)]
    assert cut > 60


def test_every_seat_plays_a_legal_card():
    """Following when it can, and no heart led before hearts are broken."""
    hand = playout.mask(["C3", "CK", "H4", "HA", "S5"])
    assert set(playout.cells(hand, 1, playout.ALL, 1 << 5, 1, 5, 0, [0] * 4)) == {1, 11}
    assert set(playout.cells(hand, 0, playout.ALL, 0, 0, 0, 0, [0] * 4)) == {1, 11, 42}


@pytest.mark.parametrize("rules, end", [("std-1", 100), ("moon-26", 50), ("omnibus", 100)])
def test_v9_plays_whole_games_as_decide_rebuilds_them(hrules, monkeypatch, rules, end):
    monkeypatch.setattr(playout, "_hrules", hrules)
    me = make_bot("expert-v9")
    played, play = [], me.play

    def recorded(view):
        card = play(view)
        played.append((view, card))
        return card

    me.play = recorded
    play_game([me, make_bot("network"), make_bot("expert"), make_bot("conservative", seed=1)],
              Game(seed=1, rules=rules, over_score=end))
    assert not me.rule_errors
    fresh = make_bot("expert-v9")
    for view, card in played[:60]:
        assert fresh.decide(view)[0] == card
