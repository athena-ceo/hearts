# Copyright (c) 2026 Athena Decision Systems SAS.
"""Chimera v6: the look-ahead says what happens after each card, and readable rules decide on that."""
import pytest

from hearts.players import make_bot
from hearts.players.chimera import Chimera, ForesightSearch
from hearts.players.chimera.foresight import Forecast


@pytest.mark.parametrize("taken, queen, moon, theirs, points, rival", [
    ([0, 5, 21, 0], 0, 0, 0, 0, 5),
    ([14, 2, 10, 0], 1, 0, 0, 14, 2),
    ([26, 0, 0, 0], 0, 1, 0, 0, 0),
    ([0, 0, 26, 0], 0, 0, 1, 0, 0),
    ([0, 26, 0, 0], 0, 0, 1, 0, 0),      # the lowest opponent's own moon isn't points sent to them
])
def test_what_a_deal_is_worth(taken, queen, moon, theirs, points, rival):
    found = ForesightSearch.worth(ForesightSearch, {"scores": [30, 10, 40, 50], "seat": 1}, taken, 0)
    assert (found.queen, found.moon, found.their_moon, found.points, found.rival) == (queen, moon, theirs, points, rival)


@pytest.mark.parametrize("holder, points, rival", [(0, 3, 5), (1, -7, 5), (2, 3, -5), (3, 3, 5)])
def test_the_jack_counts_for_me_and_for_the_rival_only_where_it_scores(holder, points, rival):
    view = {"scores": [30, 10, 40, 50], "seat": 1}
    omnibus = {**view, "variant": {"moon": "adds", "jack": -10}}
    found = ForesightSearch.worth(ForesightSearch, omnibus, [3, 5, 18, 0], holder)
    assert (found.points, found.rival) == (points, rival)
    found = ForesightSearch.worth(ForesightSearch, view, [3, 5, 18, 0], holder)
    assert (found.points, found.rival) == (3, 5)


def test_forecasts_add_up_from_zero_and_average():
    total = 0.0
    for one in (Forecast(points=4), Forecast(points=8, queen=1)):
        total += one
    assert ((total / 2).points, (total / 2).queen) == (6, 0.5)
    assert Forecast(points=2) > Forecast(points=5)


def choice(forecasts, chosen="C9"):
    """(rule, card) for Chimera v6's last word on these forecasts."""
    rules = make_bot("chimera-v6").rules
    me = Chimera("test", rules=rules)
    me.chosen, me._outlook = chosen, forecasts
    rule, card = me.session.first("outlook.play", "PlayCard")
    return rule and rule.name, card


@pytest.mark.parametrize("name, forecasts, rule, card", [
    ("level", {"C9": Forecast(points=5), "C2": Forecast(points=4.5)}, None, None),
    ("points", {"C9": Forecast(points=5), "C2": Forecast(points=4)}, "foresight.fewer.points", "C2"),
    ("queen", {"C9": Forecast(points=8, queen=0.4), "C2": Forecast(points=4, queen=0.1)}, "foresight.not.the.queen", "C2"),
    ("their moon", {"C9": Forecast(points=1, their_moon=0.2), "C2": Forecast(points=3)}, "foresight.stop.their.moon", "C2"),
    ("my moon", {"C9": Forecast(points=5, moon=0.1), "C2": Forecast(points=9, moon=0.5)}, "foresight.my.moon", "C2"),
    ("stay", {"C9": Forecast(points=9, moon=0.5), "C2": Forecast(points=2, moon=0.5)},
     "foresight.stay.with.the.moon", "C9"),
    ("rival", {"C9": Forecast(points=5, rival=0), "C2": Forecast(points=5, rival=5)}, "foresight.fewer.points", "C2"),
    ("unknown", {}, None, None),
    ("rules' card not rated", {"C2": Forecast(), "C3": Forecast(points=9)}, None, None),
])
def test_the_rules_decide_on_the_forecasts(name, forecasts, rule, card):
    assert choice(forecasts) == (rule, card)
