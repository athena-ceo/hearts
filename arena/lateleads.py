# Copyright (c) 2026 Athena Decision Systems SAS.
"""Experiment (2026-12-08): HeartsNet 2 with the look-ahead also on its leads late in every hand, against arena/compare.py.

    PYTHONPATH=<dir with _hnet> python3 arena/lateleads.py network-2-search late7-0.0 --against network-2 network-2 network-2 --games 2000

late<F>-<M>: leads from trick F+1 on searched (every hand), another card only if better by M.  Not a player we ship.
"""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "backend")]
from hearts.players import EXPERIMENTS
from hearts.players.network import shared_weights
from hearts.players.search import Search, Thought, distinct

class LateLeads(Search):
    def __init__(self, name=None, weights=None, first=7, margin=0.0, **kw):
        super().__init__(name, weights, **kw)
        self.first, self.lead_margin = first, margin

    def play(self, view):
        done = len(view.get("history") or [])
        if view["trick"]["cards"] or done < self.first or len(view["legal"]) < 2:
            return super().play(view)
        shares = self.weights.shares(view)
        mine = max(shares, key=shares.get)
        candidates = distinct(sorted(view["legal"], key=shares.get, reverse=True), view)[:self.top]
        found = self.evaluate(view, candidates) if len(candidates) > 1 else None
        self.thought = Thought(text="late lead")
        if not found:
            return mine
        values, _ = found
        best = max(values, key=values.get)
        return best if values[best] > values[mine] + self.lead_margin else mine

for first in (7, 9):
    for m in (0.0, 0.02):
        EXPERIMENTS[f"late{first}-{m}"] = (lambda f, mm: lambda name: LateLeads(name or "late", weights=shared_weights("HEARTSNET-2"), first=f, margin=mm))(first, m)

if __name__ == "__main__":
    import compare
    compare.main()
