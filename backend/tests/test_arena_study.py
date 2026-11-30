# Copyright (c) 2026 Athena Decision Systems SAS.
"""arena/study.py replays our bots' arena hands through our own copies of them: on two real games, the Expert plays
every card it played at the arena, each play names its rule, and asked at the same positions the Expert's own `decide`
agrees with it everywhere, so nothing is "saved"."""
import gzip
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "arena"))

from study import cost, strategy_of, study_game  # noqa: E402


def records():
    with gzip.open(FIXTURES / "arena_games.json.gz", "rt") as f:
        return json.load(f)["records"]


def test_the_expert_replays_its_arena_hands_card_for_card():
    for record in records():
        hands, left_out = study_game((record, "Expert1986", "expert"))
        assert left_out == 0 and hands
        for hand in hands:
            plays = hand["plays"]
            assert [p["trick"] for p in plays] == list(range(1, 14))
            assert all(p["rule"] for p in plays)
            assert all(p["other"] == p["card"] and p["saved"] == 0 for p in plays)
            if hand["moon"] is None:
                assert sum(p["points"] for p in plays) == hand["points"]
            assert strategy_of(hand)


def test_where_heartsnet_differs_the_hand_is_played_out_both_ways():
    hands, _ = study_game((records()[0], "Expert1986", "network"))
    plays = [p for h in hands for p in h["plays"]]
    assert any(p["other"] != p["card"] for p in plays)
    assert all(p["saved"] == 0 for p in plays if p["other"] == p["card"])
    assert all(-26 <= p["saved"] <= 26 for p in plays)


def test_a_moon_costs_the_others_26():
    assert cost([26, 0, 0, 0], 1) == 0 and cost([26, 0, 0, 0], 2) == 26 and cost([3, 13, 10, 0], 2) == 13
