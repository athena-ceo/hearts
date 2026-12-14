# Copyright (c) 2026 Athena Decision Systems SAS.
"""hearts.arena_record reads the arena's public game records in our terms, checked against the arena's own figures:
two real games, one with a moon, and the moon rule of deal_scores."""
import copy
import gzip
import json
from pathlib import Path

import pytest

from hearts import DECK
from hearts.arena_record import RecordError, read
from hearts.cards import points
from hearts.rules import deal_scores

FIXTURES = Path(__file__).parent / "fixtures"


def records():
    with gzip.open(FIXTURES / "arena_games.json.gz", "rt") as f:
        return json.load(f)["records"]


def test_real_games_read_whole_and_agree_with_the_arena():
    games = [read(r) for r in records()]
    assert any(h.moon for g in games for h in g.hands)
    for g in games:
        totals = [0, 0, 0, 0]
        for hand in g.hands:
            assert len(hand.tricks) == 13
            assert sorted(c for t in hand.tricks for c in t["cards"]) == sorted(DECK)
            assert all(len(d) == 13 for d in hand.dealt)
            if hand.direction:
                assert all(len(p) == 3 for p in hand.passed)
            taken = [sum(points(c) for c in hand.taken(s)) for s in range(1, 5)]
            assert sum(taken) == 26
            assert deal_scores(taken, moon="adds") == hand.points
            totals = [a + b for a, b in zip(totals, hand.points)]
        assert totals == g.final
        assert g.place(g.winner) == 1
        assert sorted(g.place(s) for s in range(1, 5))[0] == 1


def test_the_first_trick_is_led_with_the_two_of_clubs_by_its_holder():
    for g in map(read, records()):
        for hand in g.hands:
            first = hand.tricks[0]
            assert first["cards"][0] == "C2"
            holder = next(s for s in range(1, 5)
                          if "C2" in [c for c in hand.dealt[s - 1] if c not in hand.passed[s - 1]]
                          + hand.received[s - 1])
            assert first["leader"] == holder


def test_a_record_that_disagrees_with_the_rules_is_refused():
    record = copy.deepcopy(records()[0])
    for entry in record["replay"]["log"]["entries"]:
        if entry["ev"] == "trick_end":
            entry["winner"] = (entry["winner"] + 1) % 4
            break
    with pytest.raises(RecordError):
        read(record)


def test_the_moon_rules():
    assert deal_scores([26, 0, 0, 0]) == [-26, 0, 0, 0]
    assert deal_scores([0, 26, 0, 0], moon="adds") == [26, 0, 26, 26]
    assert deal_scores([3, 13, 10, 0], moon="adds") == [3, 13, 10, 0] == deal_scores([3, 13, 10, 0])
    with pytest.raises(ValueError):
        deal_scores([26, 0, 0, 0], moon="sun")


def test_a_bot_is_found_by_its_permanent_id_whatever_its_name():
    """The arena keeps a bot's id through versions and renames (2026-12-11): a game is searched by id, and a renamed
    bot's earlier games, which may carry the former name, are still its own."""
    record = copy.deepcopy(records()[0])
    for i, seat in enumerate(record["seats"]):
        seat["botId"] = 700 + i
    record["seats"][2]["bot"] = "a former name"
    game = read(record)
    assert game.bot_ids == [700, 701, 702, 703]
    assert game.seat_of(702) == 3
    assert game.seat_of("a former name") is None
    assert game.seat_of(999) is None


def test_a_game_collected_before_bots_had_ids_reads_with_no_id():
    record = copy.deepcopy(records()[0])
    for seat in record["seats"]:
        seat.pop("botId", None)
    assert read(record).bot_ids == [None] * 4
