# Copyright (c) 2026 Athena Decision Systems SAS.
"""hearts.arena: a player that hears the arena's lines chooses as it does at our own table.

Each game is played twice on the same deals: once by play_game, once with seat 1 behind hearts.arena.run, fed the
arena's lines by arena_referee.arena_lines, which referees from our own Game.  The events must be the same, card for
card.  arena/check.py does the same with the built WebAssembly programs.
"""
import gzip
import json
from pathlib import Path

import pytest

from arena_referee import play_both, strip
from hearts import DECK
from hearts.arena import ProtocolError, Seat, ours, read_rules, run, theirs
from hearts.players import BOT_KINDS
from hearts.players.base import Player

FIXTURES = Path(__file__).parent / "fixtures"


KINDS = sorted(BOT_KINDS)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("table", ["mirror", "mixed"])
def test_a_player_at_the_arena_chooses_as_at_home(kind, table):
    others = [kind] * 3 if table == "mirror" else [k for k in KINDS if k != kind][:3]
    while len(others) < 3:
        others.append(KINDS[0])
    for seed in (1, 2):
        home, away, result = play_both([kind] + others, seed)
        assert strip(away) == strip(home)
        assert result == home[-1]["totals"]


def test_cards_translate_both_ways():
    for card in DECK:
        assert ours(theirs(card)) == card
    assert theirs("S10") == "TS" and theirs("HQ") == "QH" and ours("2C") == "C2"


class Scripted(Player):
    """Plays what the arena's own bot played: the recorded transcript's answers."""

    def __init__(self, answers):
        super().__init__("scripted")
        self.answers = iter(answers)
        self.plays_forced_cards = True

    def pass_out(self, view):
        if not view["direction"]:
            return []
        return [ours(c) for c in next(self.answers).split()[1:]]

    def play(self, view):
        card = ours(next(self.answers).split()[1])
        assert card in view["legal"], (card, view["legal"])
        return card


def test_a_real_arena_transcript_reads_through():
    """A game from the arena's own runner (its random house bot at North): every card it played is one we find legal,
    every trick we rebuild is the arena's, and the final scores are the arena's."""
    with gzip.open(FIXTURES / "arena_transcript.json.gz", "rt") as f:
        recorded = json.load(f)
    lines = recorded["stdin"].splitlines()
    answers = recorded["stdout"].splitlines()
    out = []
    result = run(lambda s: Scripted(answers), iter(lines), out.append)
    assert out == answers
    assert result == [int(x) for x in lines[-1].split()[1:]]


STANDARD = {"pass": "left_right_across_hold", "jack_of_diamonds": "0", "moon": "others", "end": "100"}


@pytest.mark.parametrize("words, changed", [
    ("", {}),
    ("std-1", {}),
    ("std-2 anything", {}),
    ("std-1 moon=self end=50", {"moon": "self", "end": "50"}),
    ("std-1 jack_of_diamonds=-10", {"jack_of_diamonds": "-10"}),
    ("pass=left_right_across_hold jack_of_diamonds=0 moon=others end=100", {}),
    ("pass=none jack_of_diamonds=-10 moon=self end=50",
     {"pass": "none", "jack_of_diamonds": "-10", "moon": "self", "end": "50"}),
])
def test_the_rules_are_read_from_init(words, changed):
    log = []
    assert read_rules(words.split(), log.append) == {**STANDARD, **changed}
    assert log == []


def test_an_unknown_rule_is_logged_and_the_game_played_on():
    log = []
    assert read_rules("shape=round end=75 moon=self".split(), log.append) == {**STANDARD, "moon": "self"}
    assert len(log) == 2


@pytest.mark.parametrize("rules", ["", " std-1 moon=self end=50",
                                   " pass=left_right_across_hold jack_of_diamonds=0 moon=others end=100"])
def test_a_game_is_played_whatever_init_says(rules):
    with gzip.open(FIXTURES / "arena_transcript.json.gz", "rt") as f:
        recorded = json.load(f)
    lines, answers, out = recorded["stdin"].splitlines(), recorded["stdout"].splitlines(), []
    assert lines[0].startswith("INIT ")
    lines[0] = " ".join(lines[0].split()[:3]) + rules
    run(lambda s: Scripted(answers), iter(lines), out.append)
    assert out == answers


def test_a_trick_the_arena_sees_differently_fails_loudly():
    seat = Seat(Scripted([]))
    seat.start_hand(1, None)
    seat.start_trick()
    seat.played(2, "C2")
    with pytest.raises(ProtocolError):
        seat.end_trick(2, ["C3", "C4", "C5", "C6"])

