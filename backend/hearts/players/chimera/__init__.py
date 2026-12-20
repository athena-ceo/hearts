# Copyright (c) 2026 Athena Decision Systems SAS.
"""Chimera (docs/design/CHIMERA.md): readable rules make every decision; networks only answer questions the rules ask
by name.  Its rules are expert-v2.rules plus chimera-v*.rules, in the language of the rulebook package."""
from .player import RULES_CHIMERA_V0, RULES_CHIMERA_V1, RULES_CHIMERA_V2, RULES_CHIMERA_V3, RULES_CHIMERA_V4, Chimera

__all__ = ["Chimera", "RULES_CHIMERA_V0", "RULES_CHIMERA_V1", "RULES_CHIMERA_V2", "RULES_CHIMERA_V3", "RULES_CHIMERA_V4"]
