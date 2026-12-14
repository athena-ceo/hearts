# Copyright (c) 2026 Athena Decision Systems SAS.
"""Expert v5 (expert-v5.rules): v4 suspecting a moon sooner, and imagining the suspect going for it in the play-outs.
The C of arena/hrules.c gives what the Python does with a suspect; with none, the play-outs are v4's; a suspect plays
for every trick; and v5 plays whole arena games with no rule failing."""
import pytest
from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.expert import RULES_V4, RULES_V5, playout
from test_expert_v3 import positions


@pytest.fixture(scope="module")
def hrules(compile_arena):
    module = compile_arena("hrules")
    module.set_sheet(playout.SHEET)
    return module


def test_v5_is_v4_with_two_rules_and_the_imagined_shooter():
    added = {r.name for r in RULES_V5.rules} - {r.name for r in RULES_V4.rules}
    assert added == {"ote.many.points.alone", "ote.late.points.alone"}
    assert int(RULES_V5.parameters["ImaginedShooter"]) == 1 and not int(RULES_V4.parameters.get("ImaginedShooter", 0))


def test_the_c_imagines_a_shooter_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    for k, request in enumerate(positions(30, seed=11)):
        scores = [10, 20, 30, 40] if k % 2 else None
        for suspect in (0, 1, 2, 3):
            assert playout.costs(*request, scores, suspect) == hrules.costs(*request, scores, suspect)


def test_with_no_suspect_the_play_outs_are_v4s(hrules):
    for request in positions(20, seed=5):
        assert hrules.costs(*request, None, 0) == hrules.costs(*request)


def test_a_shooter_takes_what_it_can_and_throws_low_non_points():
    hand = (1 << 51) | (1 << 40) | (1 << 30) | (1 << 2)  # A♠, 3♠, 6♥, 4♣
    assert playout.shoot(hand, playout.ALL, 1, 45) == 51  # over the 8♠ with the ace, not playing last
    assert playout.shoot(hand, playout.ALL, 3, 45) == 51  # last: the cheapest card over it, here the same ace
    assert playout.shoot(hand, playout.ALL, 1, 38) == 30  # under the ace of hearts: its low heart
    assert playout.shoot(hand, playout.ALL, 2, 20) == 40  # void in diamonds: its lowest card that is not a point


def test_v5_plays_whole_arena_games_as_decide_rebuilds_them(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", hrules)
    me = make_bot("expert-v5")
    played, play = [], me.play

    def recorded(view):
        card = play(view)
        played.append((view, card))
        return card

    me.play = recorded
    play_game([me, make_bot("network"), make_bot("expert"), make_bot("conservative", seed=1)], Game(seed=1, rules="std-1"))
    assert not me.rule_errors
    fresh = make_bot("expert-v5")
    for view, card in played[:60]:
        assert fresh.decide(view)[0] == card


def test_a_share_of_the_play_outs_imagines_the_shooter_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    for request in positions(16, seed=23):
        for chance in (0, 330, 1000):
            assert playout.costs(*request, None, 2, chance) == hrules.costs(*request, None, 2, chance)
    request = next(positions(1, seed=29))
    assert hrules.costs(*request, None, 2, 0) == hrules.costs(*request)
