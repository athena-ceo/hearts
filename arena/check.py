# Copyright (c) 2026 Athena Decision Systems SAS.
"""The built programs choose as the house players do: each game is played at our own table, and again with seat 1 the
WebAssembly program (arena/out/<kind>.wasm, under wasmtime in the arena/Dockerfile image), fed the arena's lines by
backend/tests/arena_referee.py.  The two games must be the same, card for card.

    .venv/bin/python arena/check.py                 # every program, mirror and mixed tables, 2 games each
    .venv/bin/python arena/check.py expert --games 5
    .venv/bin/python arena/check.py expert-v8 --rules omnibus --end 50    # one of the arena's variants

It runs under the house's own Python (the repository's .venv, with numpy), as tests/test_arena.py does for the source.
It needs Docker, so it is not part of backend/tests; it exits 1 on any difference.
"""
import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "backend" / "tests")]

from arena_referee import play_both, strip  # noqa: E402
from hearts.players import BOT_KINDS  # noqa: E402

PROMPTS = ("PASS_REQUEST", "YOUR_TURN")


def program(kind):
    """seat_one for play_both: the built program, talking over pipes as the arena's runner does."""
    def seat_one(lines, answer):
        process = subprocess.Popen(
            ["docker", "run", "--rm", "-i", "-v", f"{REPO}:/work", "hearts-arena-build", "wasmtime", "run",
             f"/work/arena/out/{kind}.wasm"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        final = None
        for line in lines:
            process.stdin.write(line + "\n")
            if line.startswith(PROMPTS):
                process.stdin.flush()
                reply = process.stdout.readline()
                if not reply:
                    raise SystemExit(f"{kind} stopped: {process.stderr.read()}")
                answer(reply.strip())
            elif line.startswith("GAME_END"):
                final = [int(x) for x in line.split()[1:]]
        process.stdin.close()
        if process.wait() != 0:
            raise SystemExit(f"{kind} failed: {process.stderr.read()}")
        return final
    return seat_one


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kinds", nargs="*", default=sorted(BOT_KINDS))
    parser.add_argument("--games", type=int, default=2)
    parser.add_argument("--rules", default="std-1", choices=("std-1", "moon-26", "omnibus"))
    parser.add_argument("--end", type=int, default=100, help="the score that ends a game (default 100)")
    args = parser.parse_args()
    kinds = sorted(BOT_KINDS)
    failed = 0
    for kind in args.kinds:
        for table in ("mirror", "mixed"):
            others = [kind] * 3 if table == "mirror" else ([k for k in kinds if k != kind] + kinds)[:3]
            for seed in range(1, args.games + 1):
                home, away, result = play_both([kind] + others, seed, program(kind), args.rules, args.end)
                same = strip(away) == strip(home) and result == home[-1]["totals"]
                cards = sum(e["type"] == "card" for e in home)
                print(f"{kind:12} {table:6} seed {seed}: {'same' if same else 'DIFFERENT'} ({cards} cards)")
                failed += not same
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
