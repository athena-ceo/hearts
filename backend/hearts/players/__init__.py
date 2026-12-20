# Copyright (c) 2026 Athena Decision Systems SAS.
"""The players, each answering the six messages of the 1986 protocol.  See base.py."""
from .base import Player, Thought
from .belief import BeliefSearch, shared_belief
from .chimera import RULES_CHIMERA_V1, RULES_CHIMERA_V2, RULES_CHIMERA_V3, RULES_CHIMERA_V4, Chimera
from .clown import Clown
from .conservative import Conservative
from .expert import RULES_V2, RULES_V3, RULES_V4, RULES_V5, RULES_V6, RULES_V7, Expert
from .network import Network, shared_weights
from .search import Search

BOT_KINDS = {cls.kind: cls for cls in (Expert, Conservative, Network, Clown)}

# Players made for benchmarks and the Hearts Bot Arena, not offered at our tables: Expert v2 is the Expert with
# expert-v2.rules, which plays the end of the game (2026-11-29), and Expert v3 adds expert-v3.rules, beliefs and a look
# ahead without a network (2026-12-10), and Expert v4 plays them out for first place by a score sheet (2026-12-12); HeartsNet 2 reads the game's score (2026-12-01,
# docs/design/heartsnet-2.md); HeartsNet 2 looking ahead when the game can end (2026-12-04,
# docs/design/arena-ava-study.md); HeartsNet 5 is HeartsNet 4 retrained on the chance of finishing
# first (run f1, 2026-12-14).
EXPERIMENTS = {"chimera-v0": lambda name: Chimera(name or "Chimera v0"),
               "chimera-v1": lambda name: Chimera(name or "Chimera v1", rules=RULES_CHIMERA_V1),
               "chimera-v2": lambda name: Chimera(name or "Chimera v2", rules=RULES_CHIMERA_V2),
               "chimera-v3": lambda name: Chimera(name or "Chimera v3", rules=RULES_CHIMERA_V3),
               "chimera-v4": lambda name: Chimera(name or "Chimera v4", rules=RULES_CHIMERA_V4),
               "expert-v2": lambda name: Expert(name or "Expert v2", rules=RULES_V2),
               "expert-v3": lambda name: Expert(name or "Expert v3", rules=RULES_V3),
               "expert-v4": lambda name: Expert(name or "Expert v4", rules=RULES_V4),
               "expert-v5": lambda name: Expert(name or "Expert v5", rules=RULES_V5),
               "expert-v6": lambda name: Expert(name or "Expert v6", rules=RULES_V6),
               "expert-v7": lambda name: Expert(name or "Expert v7", rules=RULES_V7),
               "network-2": lambda name: Network(name or "HeartsNet 2", weights=shared_weights("HEARTSNET-2")),
               "network-2-search": lambda name: Search(name or "HeartsNet 2, looking ahead",
                                                       weights=shared_weights("HEARTSNET-2")),
               "network-2-search-3": lambda name: Search(name or "HeartsNet 2, looking ahead in every deal",
                                                         weights=shared_weights("HEARTSNET-2"), per_move=4200,
                                                         per_deal=21600, every_deal=True, margin=0.02,
                                                         tricks=(2, 12), late=7, late_deals=200),
               "network-2-belief": lambda name: BeliefSearch(name or "HeartsNet 2, guessing the hands",
                                                             weights=shared_weights("HEARTSNET-2"), per_move=4200,
                                                             per_deal=21600, every_deal=True, margin=0.02,
                                                             tricks=(2, 12), late=7, late_deals=200),
               "network-2-belief-3": lambda name: BeliefSearch(name or "HeartsNet 2, guessing the hands better",
                                                               weights=shared_weights("HEARTSNET-2"),
                                                               belief=shared_belief("BELIEF-3"), per_move=4200,
                                                               per_deal=20400, every_deal=True, margin=0.02,
                                                               tricks=(2, 12), leads=True, late=7, late_deals=200),
               "network-2-belief-5": lambda name: BeliefSearch(name or "HeartsNet 2, taught by Ava's and Wren's games",
                                                               weights=shared_weights("HEARTSNET-2"),
                                                               belief=shared_belief("BELIEF-5"), per_move=4200,
                                                               per_deal=20400, every_deal=True, margin=0.02,
                                                               tricks=(2, 12), leads=True, late=7, late_deals=200),
               "network-4-search-3": lambda name: Search(name or "HeartsNet 4, looking ahead in every deal",
                                                         weights=shared_weights("HEARTSNET-4"), per_move=4200,
                                                         per_deal=21600, every_deal=True, margin=0.02,
                                                         tricks=(2, 12), late=7, late_deals=200),
               "network-5-search-3": lambda name: Search(name or "HeartsNet 5, looking ahead in every deal",
                                                         weights=shared_weights("HEARTSNET-5"), per_move=4200,
                                                         per_deal=21600, every_deal=True, margin=0.02,
                                                         tricks=(2, 12), late=7, late_deals=200),
               "network-5-belief": lambda name: BeliefSearch(name or "HeartsNet 5, guessing the hands",
                                                             weights=shared_weights("HEARTSNET-5"),
                                                             reader=shared_weights("HEARTSNET-2"), per_move=3400,
                                                             per_deal=17400, every_deal=True, margin=0.02,
                                                             tricks=(2, 12), late=7, late_deals=200),
               "network-4-search": lambda name: Search(name or "HeartsNet 4, looking ahead",
                                                       weights=shared_weights("HEARTSNET-4"), per_move=1400, per_deal=7200)}


def make_bot(kind, name=None, seed=None):
    """A new automated player of this kind.  Only the kinds with a random choice take the seed."""
    if kind in EXPERIMENTS:
        return EXPERIMENTS[kind](name)
    cls = BOT_KINDS[kind]
    return cls(name, seed=seed) if kind in ("clown", "conservative") else cls(name)


__all__ = ["BOT_KINDS", "EXPERIMENTS", "Player", "Thought", "BeliefSearch", "Clown", "Conservative", "Expert", "Network", "Search",
           "make_bot"]
