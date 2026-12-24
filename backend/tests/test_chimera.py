# Copyright (c) 2026 Athena Decision Systems SAS.
"""Chimera (docs/design/CHIMERA.md): the rules choose, the look-ahead only vetoes past a margin."""
from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.chimera import RULES_CHIMERA_V4, Chimera
from hearts.players.expert.vocabulary import _given_up


class Stub:
    def __init__(self, outlook, chosen):
        self._o, self.chosen = outlook, chosen

    def outlook(self):
        return self._o


def test_every_version_loads_and_v4_keeps_a_one_point_margin():
    for kind in ("chimera-v0", "chimera-v1", "chimera-v2", "chimera-v3", "chimera-v4", "chimera-v5", "chimera-v6",
                 "chimera-v7"):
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
