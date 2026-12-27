# Copyright (c) 2026 Athena Decision Systems SAS.
"""Chimera (docs/design/CHIMERA.md): the rules choose, the look-ahead only vetoes past a margin."""
import pytest

from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.chimera import RULES_CHIMERA_V4, Chimera
from hearts.players.chimera.foresight import FIXED, Forecast, Prices
from hearts.players.expert.vocabulary import _given_up


class Stub:
    def __init__(self, outlook, chosen):
        self._o, self.chosen = outlook, chosen

    def outlook(self):
        return self._o


def test_every_version_loads_and_v4_keeps_a_one_point_margin():
    for kind in ("chimera-v0", "chimera-v1", "chimera-v2", "chimera-v3", "chimera-v4", "chimera-v5", "chimera-v6",
                 "chimera-v7", "chimera-v8"):
        assert make_bot(kind).rules.rules
    assert RULES_CHIMERA_V4.parameters["OverruleMargin"] == 1.0


def test_the_chance_given_up_by_the_rules_card():
    assert _given_up(Stub({"C2": 0.30, "C9": 0.25}, "C9")) == 100 * (0.30 - 0.25)
    assert _given_up(Stub({"C2": 0.30, "C9": 0.25}, "C2")) == 0.0
    # A card the look-ahead dropped after its first deals is rejected, not waved through.
    assert _given_up(Stub({"C2": 0.30, "C9": 0.25}, "CK")) == 100.0
    assert _given_up(Stub({}, "C2")) == 0.0


def test_a_whole_game_against_the_house_players():
    players = [Chimera("Chimera", rules=RULES_CHIMERA_V4)] + [make_bot("expert") for _ in range(3)]
    play_game(players, Game(seed=7, rules="std-1"), deals=1)
    assert players[0].rules is RULES_CHIMERA_V4


def prices(kind, scores, seat=1, variant=None):
    """What this Chimera's rules say things are worth at these scores."""
    bot = make_bot(kind)
    bot.give_hand(["C2", "C3", "C4", "C5", "D2", "D3", "D4", "D5", "S2", "S3", "S4", "H2", "H3"], seat)
    bot.pass_out({"direction": None, "scores": scores, "variant": variant})
    assert not bot.rule_errors
    return bot.search.prices


LEVEL, CHASING, LATE, CLOSING, LEADING = (.25, .2, 0), (.5, .2, 0), (.75, .2, 0), (.9, .2, 0), (.5, .25, .5)


@pytest.mark.parametrize("scores, moon, opponents", [
    ([0, 0, 0, 0], 18, LEVEL),
    ([19, 10, 30, 40], 18, LEVEL),
    ([20, 10, 30, 40], 25, CHASING),      # ten points behind
    ([29, 10, 30, 40], 25, CHASING),
    ([30, 10, 30, 40], 27, CHASING),      # twenty
    ([20, 10, 30, 50], 32, LATE),         # someone has fifty: the game is half over
    ([49, 10, 30, 40], 27, CHASING),
    ([50, 10, 30, 40], 35, LATE),         # even if it is me
    ([50, 45, 60, 73], 18, LATE),
    ([10, 20, 30, 49], 12, LEADING),      # ten points ahead
    ([10, 20, 30, 50], 6, LEADING),
    ([11, 20, 30, 50], 18, LATE),
    ([60, 40, 70, 74], 45, LATE),         # a moon ends the game, and wins it
    ([60, 34, 70, 75], 0, CLOSING),       # it ends the game with someone else first
    ([10, 34, 70, 75], 45, LEADING),
    ([80, 60, 65, 70], 35, CLOSING),      # my own score is not what a moon of mine adds to
])
def test_v8_prices_depend_on_the_score(scores, moon, opponents):
    assert prices("chimera-v8", scores) == Prices(moon, 16, 1, opponents)
    for seat in (2, 3, 4):  # whoever sits where
        turned = scores[1:seat] + scores[:1] + scores[seat:]
        assert prices("chimera-v8", turned, seat) == Prices(moon, 16, 1, opponents)


def test_a_moon_that_lowers_my_score_never_ends_the_game():
    assert prices("chimera-v8", [60, 34, 70, 75], variant={"moon": "1986", "jack": 0}).moon == 35
    assert prices("chimera-v8", [60, 34, 70, 75], variant={"moon": "adds", "jack": -10}).moon == 0


def test_v7_keeps_the_same_prices_at_any_score():
    assert prices("chimera-v7", [80, 10, 30, 40]) == prices("chimera-v7", [0, 0, 0, 0]) == FIXED


def test_a_forecast_costs_what_its_prices_say():
    seen = dict(moon=0.5, their_moon=0.25, points=4.0, rival=2.0)
    assert Forecast(**seen).cost == 4 + 26 * 0.25 - 0.3 * 2
    priced = Forecast(**seen, prices=Prices(20, 16, 1, (0.5, 0.2, 0.0)))
    assert priced.cost == 4 + 16 * 0.25 - 2 - 20 * 0.5
    assert ((priced + priced) / 2).cost == priced.cost


def test_the_opponents_points_count_by_their_place_in_the_score():
    search = make_bot("chimera-v8").search
    view = {"scores": [30, 50, 10, 20], "seat": 1}
    search.prices = Prices(20, 16, 1, (0.5, 0.2, 0.1))
    assert search.worth(view, [5, 1, 8, 12], None).rival == pytest.approx(0.5 * 8 + 0.2 * 12 + 0.1 * 1)
    assert search.worth(view, [0, 26, 0, 0], None).rival == 0  # a moon is priced on its own
    search.prices = FIXED
    assert search.worth(view, [5, 1, 8, 12], None).rival == 8
