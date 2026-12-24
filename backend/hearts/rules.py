# Copyright (c) 2026 Athena Decision Systems SAS.
"""The exact rules of the 1986 code: H.GetLegals, Trick.Winner, H.Deal and Deal.SetScore."""
from .cards import PASS_OFFSET, RANK_OF


def legal_cards(hand, trick_cards, hearts_broken, first_trick):
    if trick_cards:
        suit = trick_cards[0][0]
        follow = [c for c in hand if c[0] == suit]
        if follow:
            return follow
        if first_trick:
            return [c for c in hand if c[0] != "H" and c != "SQ"] or list(hand)
        return list(hand)
    if first_trick:
        return ["C2"]
    if hearts_broken:
        return list(hand)
    return [c for c in hand if c[0] != "H"] or list(hand)


def trick_winner(leader, cards):
    """The seat that played the highest card of the led suit."""
    suit = cards[0][0]
    best = max((i for i, c in enumerate(cards) if c[0] == suit), key=lambda i: RANK_OF[cards[i]])
    return (leader - 1 + best) % 4 + 1


MOON_RULES = ("1986", "adds")
JACK = "DJ"

# What the arena's variants change in the scoring (its guide, "Rules", 2026-12-21), as a player reads it in its view's
# "variant": the moon rule of deal_scores, and what taking the jack of diamonds scores (Omnibus: -10).  A view without
# one is scored as Standard.
STANDARD = {"moon": "adds", "jack": 0}


def deal_scores(taken, moon="1986", jack=0, holder=None):
    """A deal's scores from the points each seat took.  Shooting the moon (all 26): by the 1986 rule, Deal.SetScore,
    the shooter scores -26 and the others keep what they took (nothing); by "adds", the rule of most tables and of the
    Hearts Bot Arena, the shooter scores 0 and each of the others 26 (Harley, 2026-11-28: a scoring variant).  `jack` is added to the
    score of `holder`, the seat that took the jack of diamonds; it is no part of a moon."""
    if moon not in MOON_RULES:
        raise ValueError(f"unknown moon rule {moon!r}")
    if 26 not in taken:
        scores = list(taken)
    elif moon == "1986":
        scores = [-26 if t == 26 else t for t in taken]
    else:
        scores = [0 if t == 26 else 26 for t in taken]
    if jack and holder:
        scores[holder - 1] += jack
    return scores


def jack_holder(history):
    """The seat that took the jack of diamonds in these finished tricks, or None."""
    return next((t["winner"] for t in history if JACK in t["cards"]), None)


def pass_target(seat, direction):
    return (seat - 1 + PASS_OFFSET[direction]) % 4 + 1
