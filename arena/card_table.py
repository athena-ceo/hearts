# Copyright (c) 2026 Athena Decision Systems SAS.
"""Estimate Graybeard's card table from the arena games arena/collect.py collected (Harley, 2026-12-27).

    selfplay/.venv/bin/python arena/card_table.py        # writes backend/hearts/players/data/CARDTABLE.json, or the file named

Each number of the table belongs to one simple fact about a card a player could play (players/expert/playout.py names
them: PARTS), and says how much that fact speaks for the card.  They are chosen so that the card with the highest sum is
as often as possible the one that the arena's strong bots really played, in tricks 2 to 9 of its newest 24,000 games.
One game in 20 is held out, and the agreement on it is printed.  No network: a table of whole numbers, read by adding.
"""
import ctypes
import json
import subprocess
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "backend")]

from collect import GAMES  # noqa: E402
from hearts.players.expert.playout import CELLS, HEARTS, PARTS, SUIT, mask, points  # noqa: E402

OUT = HERE.parent / "backend" / "hearts" / "players" / "data" / "CARDTABLE.json"
NEWEST = 24000
BOTS = {239: "Wren", 305: "Ava", 399: "Deep-CFR", 549: "Heartthrob", 693: "Chimera", 780: "SortaHearts"}


def plays(path):
    """Every choice these bots had in tricks 2 to 9: hand, cards left, trick, its number of cards, top card, winner,
    points taken by each (the player first), the card played, the game."""
    import gzip

    from hearts.arena_record import RecordError, read
    from hearts.cards import INDEX
    try:
        with gzip.open(path, "rt") as f:
            game = read(json.load(f))
    except (RecordError, ValueError, KeyError, OSError):
        return None
    out = []
    for hand in game.hands:
        if len(hand.tricks) < 13:
            continue
        hands = [mask((set(d) - set(p)) | set(r)) for d, p, r in zip(hand.dealt, hand.passed, hand.received)]
        left, taken = (1 << 52) - 1, [0] * 4
        for number, trick in enumerate(hand.tricks[:9]):
            laid = top = winner = 0
            for n, name in enumerate(trick["cards"]):
                s, c = (trick["leader"] - 1 + n) % 4, INDEX[name]
                mine = hands[s]
                legal = (mine & SUIT[top // 13] or mine) if n else (mine & ~HEARTS or mine) if not HEARTS & ~left else mine
                if number and game.bot_ids[s] in BOTS and legal.bit_count() > 1:
                    out.append((mine, left, laid, n, top, (winner - s) % 4, *(taken[(s + i) % 4] for i in range(4)), c,
                                game.id))
                hands[s] &= ~(1 << c)
                left &= ~(1 << c)
                if not n or (c // 13 == top // 13 and c > top):
                    top, winner = c, s
                laid |= 1 << c
            taken[winner] += points(laid)
    return np.array(out, dtype=np.int64) if out else None


def compiled():
    target = Path(tempfile.mkdtemp()) / "card_table.so"
    subprocess.run(["cc", "-O3", "-shared", "-fPIC", str(HERE / "card_table.c"), "-o", str(target)], check=True)
    library = ctypes.CDLL(str(target))
    numbers, whole = np.ctypeslib.ndpointer(np.float64), np.ctypeslib.ndpointer(np.int64)
    library.fit.argtypes = [whole, ctypes.c_int64, whole, ctypes.c_int64, numbers, numbers, ctypes.c_double, numbers]
    library.test.argtypes = [whole, ctypes.c_int64, ctypes.c_int64, numbers, whole]
    return library


def main():
    paths = sorted(GAMES.glob("*/*.json.gz"), key=lambda p: -int(p.name.split(".")[0]))[:NEWEST]
    with Pool() as pool:
        rows = np.concatenate([r for r in pool.imap(plays, paths, chunksize=50) if r is not None])
    held = rows[:, -1] % 20 == 0
    taught, kept = np.ascontiguousarray(rows[~held]), np.ascontiguousarray(rows[held])
    library, rng = compiled(), np.random.default_rng(1)
    numbers, steps = np.zeros(CELLS), np.zeros(CELLS)
    for rate in (0.3, 0.1, 0.04):
        total = np.zeros(CELLS)
        library.fit(taught, taught.shape[1], rng.permutation(len(taught)), len(taught), numbers, steps, rate, total)
    table = np.round(100 * total / ((len(taught) + 63) // 64)).astype(int)
    hits = np.zeros(6, np.int64)
    library.test(kept, kept.shape[1], len(kept), table / 100, hits)
    parts = ",\n".join(f"  {json.dumps(name)}: {json.dumps(table[a:a + n].tolist(), separators=(',', ':'))}"
                       for name, a, n in PARTS)
    (Path(sys.argv[1]) if len(sys.argv) > 1 else OUT).write_text('{"about": "How the players in Expert v9\'s imagined deals choose a card: arena/card_table.py", '
                   '"parts": {\n' + parts + "\n}}\n")
    print(f"{len(taught)} plays; the bots' card found on held-out games: " + ", ".join(
        f"{name} {100 * hits[2 * i + 1] / hits[2 * i]:.1f}%" for i, name in enumerate(("leading", "following", "throwing"))))


if __name__ == "__main__":
    main()
