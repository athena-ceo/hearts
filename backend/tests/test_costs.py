# Copyright (c) 2026 Athena Decision Systems SAS.
"""Chimera v7: two networks say what will happen after each hand kept and each card, and the rules decide on that."""
import random
from itertools import combinations

import pytest

from hearts.cards import DECK, INDEX
from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.chimera import RULES_CHIMERA_V7, Chimera, SteadySearch, costs
from hearts.players.chimera.foresight import Forecast

HAND = ["C2", "C9", "CK", "D4", "D8", "DQ", "H3", "H10", "HA", "S5", "SJ", "SQ", "SA"]


def test_every_pass_has_a_forecast():
    found = costs.after_each_pass(HAND, "Left")
    assert set(found) == set(combinations(sorted(HAND, key=INDEX.get), 3))
    for one in found.values():
        assert 0 <= one.queen <= 1 and 0 <= one.moon <= 1 and -5 < one.points < 30
    low, high = found[("C2", "D4", "H3")], found[("H10", "HA", "SQ")]
    assert low.points > high.points


@pytest.mark.parametrize("which", [costs.CARDS, costs.HANDS])
def test_the_compiled_networks_give_the_same_numbers(which, monkeypatch):
    built = costs.CostNet(*which)
    with monkeypatch.context() as patch:
        patch.setattr(costs, "_hcost", None)
        plain = costs.CostNet(*which)
    r = random.Random(1)
    for _ in range(5):
        places = sorted(r.sample(range(which[1][0]), 20))
        values = [r.random() for _ in places]
        found = plain.outputs(places, values)
        assert len(found) == which[1][-1] and found == built.outputs(places, values)


def test_the_imagined_deals_refine_the_networks_forecast():
    seen, expected = Forecast(queen=1, points=10, rival=4), Forecast(queen=0, points=2)
    mixed = SteadySearch.blend(seen, expected, 0.25)
    assert (mixed.queen, mixed.points, mixed.rival) == (0.25, 4, 4)
    assert SteadySearch.blend(seen, expected, 1).points == 10


@pytest.mark.parametrize("scores, taken, ending", [
    ([10, 50, 60, 70], [5, 7, 7, 7], 0),       # nobody reaches 100
    ([10, 50, 60, 95], [5, 7, 7, 7], 1),       # it ends, and I'm first
    ([60, 50, 10, 95], [5, 7, 7, 7], -1),      # it ends, and I'm not
    ([90, 50, 60, 70], [26, 0, 0, 0], 0),      # my moon adds 26 to the others
    ([10, 80, 60, 70], [26, 0, 0, 0], 1),
])
def test_the_end_of_the_game_is_seen_coming(scores, taken, ending):
    search = SteadySearch.__new__(SteadySearch)
    found = search.worth({"scores": scores, "seat": 1}, taken, 0)
    assert found.ending == ending


def first_of(rule_class, goal, **facts):
    me = Chimera("test", rules=RULES_CHIMERA_V7)
    for name, value in facts.items():
        setattr(me, name, value)
    rule, chosen = me.session.first(rule_class, goal)
    return rule and rule.name, chosen


A, B = ("C2", "C3", "C4"), ("SQ", "SK", "SA")


@pytest.mark.parametrize("mine, other, rule", [
    (Forecast(points=5), Forecast(points=4.7), None),
    (Forecast(points=5), Forecast(points=4), "foresight.pass.fewer.points"),
    (Forecast(points=5, queen=.4), Forecast(points=4, queen=.2), "foresight.pass.against.the.queen"),
    (Forecast(points=5, their_moon=.1), Forecast(points=5, their_moon=.05), "foresight.pass.against.their.moon"),
    (Forecast(points=5), Forecast(points=5.5, moon=.1), "foresight.keep.the.moon"),
])
def test_the_pass_changes_for_a_reason(mine, other, rule):
    assert first_of("outlook.pass", "Pass", passes={A: mine, B: other}, rules_pass=A) == (rule, B if rule else None)


def test_a_card_that_ends_the_game_in_first_place():
    facts = {"C9": Forecast(points=5), "C2": Forecast(points=5, ending=.5)}
    assert first_of("outlook.play", "PlayCard", chosen="C9", _outlook=facts) == ("foresight.end.in.first", "C2")


@pytest.mark.parametrize("direction", ["Left", "Right", "Across"])
def test_a_changed_pass_leaves_the_hand_and_the_receivers_cards_right(direction):
    changed, r = 0, random.Random(4)
    for _ in range(12):
        hand = sorted(r.sample(DECK, 13), key=INDEX.get)
        me = make_bot("chimera-v7", seed=1)
        me.give_hand(list(hand), 1)
        given = me.pass_out({"seat": 1, "hand": hand, "direction": direction, "scores": [0] * 4, "deal": 1,
                             "decision": "pass"})
        assert len(set(given)) == 3 and set(given) <= set(hand)
        assert set(me.hand.cards()) == set(hand) - set(given)
        receivers = [op for op in me._opponents() if op.hand_cards]
        assert len(receivers) == 1 and sorted(receivers[0].hand_cards) == sorted(given)
        changed += me.thought.rule.startswith("foresight.")
        assert me.passes is None
    assert changed


def test_a_deal_of_chimera_v7():
    players = [make_bot("chimera-v7", seed=1)] + [make_bot("expert") for _ in range(3)]
    players[0].search.per_move, players[0].search.per_deal = 40, 200
    play_game(players, Game(seed=7, rules="std-1"), deals=1)


def test_where_the_jack_scores_no_forecast_gives_away_what_is_kept_for_it():
    r, changed = random.Random(5), 0
    for _ in range(25):
        hand = sorted(["DJ", "DK"] + r.sample([c for c in DECK if c not in ("DJ", "DK")], 11), key=INDEX.get)
        view = {"seat": 1, "hand": hand, "direction": "Left", "scores": [0] * 4, "deal": 1, "decision": "pass"}
        passes = {}
        for kind in ("chimera-v7", "chimera-v7-omnibus"):
            for variant in (None, {"moon": "adds", "jack": -10}):
                me = make_bot(kind, seed=1)
                me.give_hand(list(hand), 1)
                passes[kind, bool(variant)] = me.pass_out({**view, "variant": variant} if variant else dict(view))
        assert passes["chimera-v7", False] == passes["chimera-v7-omnibus", False]
        assert not {"DJ", "DK"} & set(passes["chimera-v7-omnibus", True])
        changed += passes["chimera-v7-omnibus", True] != passes["chimera-v7", True]
    assert changed
