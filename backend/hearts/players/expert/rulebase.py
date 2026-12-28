# Copyright (c) 2026 Athena Decision Systems SAS.
"""The knowledge base as it runs in Medley, and the variants of it.  Variants of the rules are .rules files in variants/."""
import pkgutil
from pathlib import Path

from rulebook import load, load_text

from ..cardlib import RuleError
from .vocabulary import POOR_SPADES, VOCABULARY, WEAKEST_SUIT

HERE = Path(__file__).resolve().parent
# Read as package data, so that it loads inside an arena program too, where there are no files (hearts/arena.py).
RULES_1986 = load_text(pkgutil.get_data(__package__, "expert.rules").decode(), VOCABULARY, failure=RuleError,
                       path=HERE / "expert.rules")

# Expert v2 (Harley, 2026-11-29): the 1986 rules with marked changes, and two new strategies for the end of the game.
RULES_V2 = load_text(pkgutil.get_data(__package__, "expert-v2.rules").decode(), VOCABULARY, failure=RuleError,
                     path=HERE / "expert-v2.rules")

# Expert v3 (Harley, 2026-12-10): v2 with beliefs about the opponents' cards and a look ahead (playout.py).
RULES_V3 = load_text(pkgutil.get_data(__package__, "expert-v3.rules").decode(), VOCABULARY, RULES_V2, failure=RuleError,
                     path=HERE / "expert-v3.rules")

# Expert v4 (Harley, 2026-12-12): v3 judging each play-out by the score sheet, for first place rather than points.
RULES_V4 = load_text(pkgutil.get_data(__package__, "expert-v4.rules").decode(), VOCABULARY, RULES_V3, failure=RuleError,
                     path=HERE / "expert-v4.rules")

# Expert v5 (Harley, 2026-12-12): v4 seeing a moon coming sooner, after Killer Hearts.
RULES_V5 = load_text(pkgutil.get_data(__package__, "expert-v5.rules").decode(), VOCABULARY, RULES_V4, failure=RuleError,
                     path=HERE / "expert-v5.rules")

# Expert v6 (Harley, 2026-12-12): v4 choosing between equally good cards as HeartsNet 2 does.
RULES_V6 = load_text(pkgutil.get_data(__package__, "expert-v6.rules").decode(), VOCABULARY, RULES_V4, failure=RuleError,
                     path=HERE / "expert-v6.rules")

# Expert v7 (Harley, 2026-12-13): v4 imagining twice as many deals for each card.
RULES_V7 = load_text(pkgutil.get_data(__package__, "expert-v7.rules").decode(), VOCABULARY, RULES_V4, failure=RuleError,
                     path=HERE / "expert-v7.rules")


def with_score_prices(rules):
    """These rules with the ones that say what a moon and the opponents' points are worth at each score."""
    return load_text(pkgutil.get_data(__package__, "score-prices.rules").decode(), VOCABULARY, rules, failure=RuleError,
                     path=HERE / "score-prices.rules")


# Expert v9 (Harley, 2026-12-27): v7 imagining the others' cards by a table of fixed values, and judging each deal by
# prices that depend on the score.  (Expert v8 is v7 with the rules for Omnibus.)
RULES_V9 = load_text(pkgutil.get_data(__package__, "expert-v9.rules").decode(), VOCABULARY, with_score_prices(RULES_V7),
                     failure=RuleError, path=HERE / "expert-v9.rules")


def with_omnibus(rules, path=None):
    """These rules with the ones for the jack of diamonds (omnibus.rules, or a file), for games where it scores -10."""
    text = Path(path).read_text() if path else pkgutil.get_data(__package__, "omnibus.rules").decode()
    return load_text(text, VOCABULARY, rules, failure=RuleError,
                     path=HERE / "omnibus.rules")


# The strategies: the rule classes each asks, in order, for passing and for playing in each mode.  The 1986 strategies
# have one class each.  Expert v2's Shortening has its own rules first and the Minimizing rules after them, so it holds
# only what differs from Minimizing; the 1986 rules never adopt it.
_MINIMIZING = {"pass": ("minimizing.passout",), "Lead": ("lead.play",), "FollowSuit": ("follow.play",),
               "Dump": ("dump.play",)}
STRATEGIES = {
    "Minimizing": _MINIMIZING,
    "Shooting": {"pass": ("shooting.passout",), "Lead": ("shoot.lead",), "FollowSuit": ("shoot.follow",),
                 "Dump": ("shoot.dump",)},
    "Eclipsing": {"Lead": ("eclipse.lead",), "FollowSuit": ("eclipse.follow",), "Dump": ("eclipse.dump",)},
    "Shortening": {mode: (f"shorten.{name}",) + _MINIMIZING[mode]
                   for mode, name in (("pass", "pass"), ("Lead", "lead"), ("FollowSuit", "follow"), ("Dump", "dump"))},
}


def variant(name_or_path):
    """A variant of the 1986 rules, from variants/NAME.rules or a path."""
    path = Path(name_or_path)
    if not path.suffix:
        path = HERE / "variants" / f"{name_or_path}.rules"
    return load(path, VOCABULARY, RULES_1986)


__all__ = ["POOR_SPADES", "RULES_1986", "RULES_V2", "RULES_V3", "RULES_V4", "RULES_V5", "RULES_V6", "RULES_V7", "RULES_V9", "STRATEGIES", "VOCABULARY", "WEAKEST_SUIT", "variant",
           "with_omnibus", "with_score_prices"]
