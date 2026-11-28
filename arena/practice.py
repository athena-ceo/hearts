# Copyright (c) 2026 Athena Decision Systems SAS.
"""Practice games on this machine, through the arena's own runner, as the arena plays them.

    python3 arena/practice.py --games 20 expert network lowball ducker
    python3 arena/practice.py --games 20 --rotate expert network conservative lowball

A seat is one of our programs (arena/out/<name>.wasm, from arena/build.sh) or a house bot of the arena's kit (random,
lowball, highball, ducker, dumper).  --rotate plays each game four times on the same seed, every bot in every seat
once, as the arena's ranked games are played.  It prints, for each bot, its first places (the only thing the arena's
rating counts), its average final score, its forfeits and why, and the largest share of each fuel allowance it used.

The kit (runner, budget, house bots) is fetched from the arena into arena/kit/ the first time, checked against the
arena's SHA-256, and refreshed with --fetch-kit.  The runner is a Linux x86-64 program: elsewhere it runs in Docker.
Games are written to arena/games/, one NDJSON file each, as the runner writes them.
"""
import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import tarfile
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from os import cpu_count
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE / "kit"
OUT = HERE / "out"
GAMES = HERE / "games"
SITE = "https://hearts-arena.snowfrog.dev/api/downloads/hearts-arena-kit.tar.gz"
HOUSE = ("random", "lowball", "highball", "ducker", "dumper")


def download(url):
    """The arena turns away urllib's own User-Agent."""
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "hearts-practice/1"})) as r:
        return r.read()


def fetch_kit():
    archive = download(SITE)
    expected = download(SITE + ".sha256").decode().split()[0]
    if hashlib.sha256(archive).hexdigest() != expected:
        raise SystemExit("the kit's SHA-256 isn't the one the arena publishes")
    if KIT.exists():
        shutil.rmtree(KIT)
    KIT.mkdir(parents=True)
    tarball = KIT / "kit.tar.gz"
    tarball.write_bytes(archive)
    with tarfile.open(tarball) as tar:
        tar.extractall(KIT, filter="data")
    tarball.unlink()


def kit_dir():
    if not (KIT / "hearts-arena-kit" / "hearts-arena").exists():
        fetch_kit()
    return KIT / "hearts-arena-kit"


def module_for(seat, kit):
    """The module's file name inside the kit directory, which is all the runner's container sees."""
    if seat in HOUSE:
        return f"{seat}.wasm"
    source = Path(seat) if seat.endswith(".wasm") else OUT / f"{seat}.wasm"
    if not source.exists():
        raise SystemExit(f"no program {source}: build it with arena/build.sh")
    shutil.copy(source, kit / f"ours-{source.name}")
    return f"ours-{source.name}"


def runner(kit, args):
    native = platform.system() == "Linux" and platform.machine() == "x86_64"
    command = ["./hearts-arena", *args]
    if not native:
        command = ["docker", "run", "--rm", "--platform", "linux/amd64", "-v", f"{kit}:/kit", "-w", "/kit", "debian:12",
                   *command]
    return subprocess.run(command, cwd=kit, capture_output=True, text=True)


def play(kit, modules, seed, path):
    args = ["local", "--budget", "budget.json", *modules] + (["--seed", seed] if seed else [])
    done = runner(kit, args)
    if done.returncode != 0:
        raise SystemExit(f"the runner failed ({done.returncode}): {done.stderr}")
    path.write_text(done.stdout)
    named = [line.split()[-1] for line in done.stderr.splitlines() if line.startswith("hearts-arena: seed")]
    seed = named[0] if named else seed  # The runner names the seed only when it picked it.
    return seed, [json.loads(line) for line in done.stdout.splitlines()]


def measure(events, budget):
    """Per seat: the largest share used of the init, decision and hand allowances."""
    fuel = budget["fuel"]
    init = [0.0] * 4
    decision = [0.0] * 4
    hand_left = defaultdict(lambda: fuel["per_hand"])
    for e in events:
        if e["ev"] == "init":
            init[e["seat"]] = e["fuel_used"] / fuel["init"]
        elif e["ev"] == "pass":
            for s, used in enumerate(e["fuel_used"]):
                decision[s] = max(decision[s], used / fuel["per_decision"])
        elif e["ev"] == "play":
            s = e["seat"]
            decision[s] = max(decision[s], e["fuel_used"] / fuel["per_decision"])
            key = (e["hand"], s)
            hand_left[key] = min(hand_left[key], e["fuel_left"]["hand"])
    hand = [0.0] * 4
    for (_, s), left in hand_left.items():
        hand[s] = max(hand[s], 1 - left / fuel["per_hand"])
    return init, decision, hand


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("seats", nargs=4, help="North, East, South, West: our program's name or a house bot")
    parser.add_argument("--games", type=int, default=1)
    parser.add_argument("--rotate", action="store_true", help="each game four times, every bot in every seat")
    parser.add_argument("--seed", help="the first game's seed, to replay it")
    parser.add_argument("--fetch-kit", action="store_true")
    parser.add_argument("--jobs", type=int, default=max(1, (cpu_count() or 2) // 2))
    args = parser.parse_args()
    if args.fetch_kit:
        fetch_kit()
    kit = kit_dir()
    budget = json.loads((kit / "budget.json").read_text())
    modules = [module_for(s, kit) for s in args.seats]
    GAMES.mkdir(exist_ok=True)

    def one_game(g):
        """A game, or four on one seed with the seats rotated: [(bots in seat order, events)]."""
        seed = args.seed if g == 0 else None
        tables = []
        for r in range(4 if args.rotate else 1):
            order = [(i + r) % 4 for i in range(4)]
            seed, events = play(kit, [modules[i] for i in order], seed, GAMES / f"game-{g:04d}-{r}.ndjson")
            tables.append(([args.seats[i] for i in order], events, seed))
        return tables

    with ThreadPoolExecutor(args.jobs) as pool:
        results = [t for tables in pool.map(one_game, range(args.games)) for t in tables]

    names = list(dict.fromkeys(args.seats))
    stats = {n: {"games": 0, "first": 0, "score": 0, "forfeits": defaultdict(int), "init": 0.0, "decision": 0.0,
                 "hand": 0.0} for n in names}
    for bots, events, seed in results:
        result = events[-1]
        init, decision, hand = measure(events, budget)
        forfeit = result.get("forfeit")
        for s, name in enumerate(bots):
            st = stats[name]
            st["games"] += 1
            st["score"] += result["final_scores"][s]
            st["first"] += result["winner"] == s and not forfeit
            if forfeit and forfeit["seat"] == s:
                st["forfeits"][forfeit["reason"]] += 1
                print(f"forfeit: {name} in seat {s}, seed {seed}: {forfeit}")
            for key, value in (("init", init[s]), ("decision", decision[s]), ("hand", hand[s])):
                st[key] = max(st[key], value)
    print(f"{len(results)} games; fuel is the largest share of each allowance used in any of them")
    print(f"{'bot':16} {'games':>5} {'first':>6} {'avg score':>9} {'forfeits':>9} {'init':>6} {'decision':>8} {'hand':>6}")
    for name, st in stats.items():
        n = st["games"]
        forfeits = sum(st["forfeits"].values())
        print(f"{name:16} {n:5} {st['first'] / n:6.0%} {st['score'] / n:9.1f} {forfeits:9} {st['init']:6.1%} "
              f"{st['decision']:8.2%} {st['hand']:6.2%}")


if __name__ == "__main__":
    main()
