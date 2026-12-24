# Copyright (c) 2026 Athena Decision Systems SAS.
"""The fact behind Chimera v5's moon from mid-hand: which of my cards may still lose a trick."""
import pytest

from hearts.cards import DECK
from hearts.players.cardlib import Hand
from hearts.players.expert.vocabulary import _may_lose


class Me:
    def __init__(self, hand, out):
        self.hand = Hand(hand)
        self.history = type("History", (), {"cards_left": lambda _: list(hand) + list(out)})()


@pytest.mark.parametrize("hand, out, losing", [
    (["CA", "CK"], ["C2", "C3"], []),                       # as many top cards as cards left
    (["CA", "C2"], ["C3"], []),                             # the ace draws the last one, then the two wins
    (["CA", "C2"], ["C3", "C4"], ["C2"]),                   # one hand may hold both
    (["C10"], ["CJ"], ["C10"]),
    (["D2"], ["CA", "HK"], []),                             # no diamond left elsewhere
    (["SA", "SQ", "H5"], ["SK", "H4", "H6"], ["H5"]),       # each suit by itself
    ([], ["CA"], []),
])
def test_cards_that_may_lose_a_trick(hand, out, losing):
    assert _may_lose(Me(hand, out)) == losing


def test_a_whole_suit_never_loses():
    clubs = [c for c in DECK if c[0] == "C"]
    assert _may_lose(Me(clubs, [c for c in DECK if c[0] != "C"])) == []
