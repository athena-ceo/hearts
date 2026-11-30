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


__all__ = ["POOR_SPADES", "RULES_1986", "RULES_V2", "STRATEGIES", "VOCABULARY", "WEAKEST_SUIT", "variant"]
