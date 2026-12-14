# Copyright (c) 2026 Athena Decision Systems SAS.
"""Count Graybeard's score sheet from the arena games arena/collect.py collected (Harley, 2026-12-12).

    .venv/bin/python arena/score_sheet.py        # writes backend/hearts/players/data/SCORESHEET.json

The sheet says how often a player finished first from a position between deals, by two numbers: their total minus the
lowest of the other three totals (rows of 5 points, from -100 to +100), and the highest of the four totals (columns of 5
points, from 0 to 125).  Each finished game counts every seat at every position between its deals, the first one aside.
The counts are smoothed over neighbouring cells, a little evened out where they are few, and made never better further
behind nor worse further ahead.  Expert v4 (expert-v4.rules, ScoreSheet) plays out each card by what the deal does to
that chance instead of by its points.  No network: a table of counted frequencies, as could have been kept in 1986.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "backend")]

from collect import GAMES  # noqa: E402

OUT = HERE.parent / "backend" / "hearts" / "players" / "data" / "SCORESHEET.json"
ROWS, COLUMNS, STEP, LOWEST = 41, 26, 5, -100
FIRST_GAME = 60000  # Before it, the arena's tables were mostly its house bots.


def cell(totals, seat):
    gap = totals[seat] - min(t for i, t in enumerate(totals) if i != seat)
    return min(ROWS - 1, max(0, round(gap / STEP) - LOWEST // STEP)), min(COLUMNS - 1, max(totals) // STEP)


def positions(path):
    """(row, column, finished first) for every seat at every position between the deals of one finished game."""
    import gzip

    from hearts.arena_record import RecordError, read
    try:
        with gzip.open(path, "rt") as f:
            game = read(json.load(f))
    except (RecordError, ValueError, KeyError, OSError):
        return []
    if game.forfeit or game.winner is None:
        return []
    out, totals = [], [0, 0, 0, 0]
    for hand in game.hands:
        if hand.points is None or len(hand.tricks) < 13:
            break
        if max(totals):
            out += [(*cell(totals, s), s + 1 == game.winner) for s in range(4)]
        totals = [a + b for a, b in zip(totals, hand.points)]
    return out


def smooth(a, sigma=1.0, radius=4):
    """A Gaussian blur along both axes, the edge cells repeated beyond the edges."""
    k = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        padded = np.pad(a, [(radius, radius) if i == axis else (0, 0) for i in (0, 1)], mode="edge")
        a = np.apply_along_axis(lambda v: np.convolve(v, k, mode="valid"), axis, padded)
    return a


def sheet(rows):
    won, seen = np.zeros((ROWS, COLUMNS)), np.zeros((ROWS, COLUMNS))
    for i, j, first in rows:
        seen[i, j] += 1
        won[i, j] += first
    chance = (smooth(won) + 0.25) / (smooth(seen) + 1)
    level = -LOWEST // STEP
    for j in range(COLUMNS):  # Never better further behind, never worse further ahead.
        chance[level:, j] = np.minimum.accumulate(chance[level:, j])
        chance[:level + 1, j] = np.maximum.accumulate(chance[:level + 1, j][::-1])[::-1]
    return chance, int(seen.sum())


def main():
    paths = [p for p in GAMES.glob("*/*.json.gz") if int(p.name.split(".")[0]) >= FIRST_GAME]
    with Pool() as pool:
        rows = [r for part in pool.imap_unordered(positions, paths, chunksize=50) for r in part]
    chance, n = sheet(rows)
    OUT.write_text(json.dumps({"about": "Graybeard's score sheet: arena/score_sheet.py", "positions": n,
                               "step": STEP, "lowest_gap": LOWEST,
                               "rows": [[int(round(1000 * x)) for x in row] for row in chance]}) + "\n")
    print(f"{n} positions from {len(paths)} games -> {OUT.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
