# Copyright (c) 2026 Athena Decision Systems SAS.
"""Expert v4 (expert-v4.rules): v3 judging each play-out by the score sheet.  The sheet reads as it should, the C of
arena/hrules.c gives what the Python does with it, and v4 plays whole arena games with no rule failing."""
import random

import pytest
from hearts.cards import DECK
from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.expert import RULES_V3, RULES_V4, playout
from test_expert_v3 import WEIGHTS, positions


@pytest.fixture(scope="module")
def hrules(compile_arena):
    module = compile_arena("hrules")
    module.set_sheet(playout.SHEET)
    return module


SCORES = ([0, 0, 0, 0], [40, 12, 55, 30], [10, 70, 85, 60], [88, 64, 91, 97], [30, 30, 30, 30])


def test_v4_is_v3_aiming_for_first_place():
    assert int(RULES_V4.parameters["ScoreSheet"]) == 1 and not int(RULES_V3.parameters.get("ScoreSheet", 0))
    assert {r.name for r in RULES_V3.rules} <= {r.name for r in RULES_V4.rules}
    assert all(RULES_V4.parameters[name] == RULES_V3.parameters[name] for name in playout.WEIGHTS)


def test_the_sheet_is_never_better_further_behind():
    sheet = playout.SHEET
    assert len(sheet) == 41 and all(len(row) == 26 for row in sheet)
    for j in range(26):
        column = [row[j] for row in sheet]
        assert column == sorted(column, reverse=True)
        assert all(0 <= x <= 1000 for x in column)


def test_outcomes_end_the_game_and_count_a_moon():
    # Ending the game: lowest wins outright, anyone else loses outright.
    assert playout.outcome([90, 95, 99, 98], [2, 6, 3, 15]) == 0
    assert playout.outcome([90, 80, 99, 98], [13, 0, 13, 0]) == 1000
    # Shooting from behind is worth more than taking nothing.
    behind = [60, 30, 35, 40]
    assert playout.outcome(behind, [0, 26, 26, 26]) < playout.outcome(behind, [0, 9, 8, 9])
    # Far behind, near the end, a few points more or less hardly matter.
    assert abs(playout.outcome([80, 20, 25, 30], [5, 7, 7, 7]) - playout.outcome([80, 20, 25, 30], [0, 9, 8, 9])) < 30


def test_the_c_costs_every_card_by_the_sheet_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    for k, request in enumerate(positions(40, seed=7)):
        request = request + (SCORES[k % len(SCORES)],)
        assert playout.costs(*request) == hrules.costs(*request)
    # Without scores, the costs are points, as in v3.
    request = next(positions(1, seed=7))
    assert hrules.costs(*request) == hrules.costs(*request, None) == playout.costs(*request)


def test_the_c_chooses_the_pass_by_the_sheet_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    for seed in range(5):
        mine = playout.mask(random.Random(seed).sample(DECK, 13))
        request = (mine, seed % 3 + 1, [2, 3], [9, 1], seed, WEIGHTS, SCORES[seed])
        chosen = playout.best_pass(*request)
        assert chosen == hrules.best_pass(*request)
        assert chosen & mine == chosen and chosen.bit_count() == 3


def test_v4_plays_whole_arena_games_as_decide_rebuilds_them(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", hrules)
    for seed in range(2):
        me = make_bot("expert-v4")
        played, play = [], me.play

        def recorded(view, play=play, played=played):
            card = play(view)
            played.append((view, card))
            return card

        me.play = recorded
        play_game([me, make_bot("network"), make_bot("expert"), make_bot("conservative", seed=seed)],
                  Game(seed=seed, rules="std-1"))
        assert not me.rule_errors
        fresh = make_bot("expert-v4")
        for view, card in played[:60]:
            assert fresh.decide(view)[0] == card
