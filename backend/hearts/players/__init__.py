# Copyright (c) 2026 Athena Decision Systems SAS.
"""The players, each answering the six messages of the 1986 protocol.  See base.py."""
from .base import Player, Thought
from .clown import Clown
from .conservative import Conservative
from .expert import RULES_V2, Expert
from .network import Network

BOT_KINDS = {cls.kind: cls for cls in (Expert, Conservative, Network, Clown)}

# Players made for benchmarks and the Hearts Bot Arena, not offered at our tables: Expert v2 is the Expert with
# expert-v2.rules, which plays the end of the game (2026-11-29).
EXPERIMENTS = {"expert-v2": lambda name: Expert(name or "Expert v2", rules=RULES_V2)}


def make_bot(kind, name=None, seed=None):
    """A new automated player of this kind.  Only the kinds with a random choice take the seed."""
    if kind in EXPERIMENTS:
        return EXPERIMENTS[kind](name)
    cls = BOT_KINDS[kind]
    return cls(name, seed=seed) if kind in ("clown", "conservative") else cls(name)


__all__ = ["BOT_KINDS", "EXPERIMENTS", "Player", "Thought", "Clown", "Conservative", "Expert", "Network", "make_bot"]
