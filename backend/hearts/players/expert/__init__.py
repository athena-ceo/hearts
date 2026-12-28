# Copyright (c) 2026 Athena Decision Systems SAS.
"""The 1986 Expert in Python.  Its rules are text, in expert.rules, in the language of the rulebook package, and the
phrases they can use are in vocabulary.py.  Expert v2 is the same player with expert-v2.rules, and Expert v3
adds expert-v3.rules to those: beliefs about the opponents' cards and a look ahead (playout.py)."""
from .player import Expert
from .rulebase import RULES_1986, RULES_V2, RULES_V3, RULES_V4, RULES_V5, RULES_V6, RULES_V7, RULES_V9, variant, with_omnibus

__all__ = ["Expert", "RULES_1986", "RULES_V2", "RULES_V3", "RULES_V4", "RULES_V5", "RULES_V6", "RULES_V7", "RULES_V9", "variant", "with_omnibus"]
