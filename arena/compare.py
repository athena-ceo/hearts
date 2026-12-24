# Copyright (c) 2026 Athena Decision Systems SAS.
"""Which of two players wins more games to 100 under the Hearts Bot Arena's rules, on our own engine.

    .venv/bin/python arena/compare.py expert expert-v2 --games 500 --against network conservative expert

Each player in turn sits at a table with the same three opponents, on the same deals, once in each of the four seats,
as the arena's ranked games are played: --games deals sets, so four times as many games for each player.  It counts
first places (the only thing the arena's rating counts), average place and average final score.  Games use
Game(rules="std-1"): a moon adds 26 to each of the others, and the game ends at 100 with a unique lowest total.
--rules moon-26 or omnibus, and --end 50, play the arena's variants of January 2027.  A player "blind:KIND" is that kind
told nothing of them: it plays every game as Standard to 100.  "jack:KIND" is that kind with omnibus.rules added, "jack:KIND@FILE" with
that file of rules instead; "taught:FILE:KIND" plays, or looks ahead, by that network where the jack scores.
A player or opponent "net:PATH" is a network file (HeartsNet's format), such as a checkpoint of selfplay/train.py.
"""
import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from hearts.game import Game  # noqa: E402
from hearts.players import make_bot  # noqa: E402
from hearts.players.base import play_game  # noqa: E402
from hearts.players.expert import with_omnibus  # noqa: E402
from hearts.players.network import Network, Weights  # noqa: E402

_networks = {}
_omnibus = {}


def blind(bot, ahead):
    """The player, told neither the variant nor that the game ends early (Game.next_deal adds `ahead` to the totals)."""
    def hidden(view):
        view = {**view, "scores": [t - ahead for t in view["scores"]]}
        view.pop("variant", None)
        return view

    pass_out, play = bot.pass_out, bot.play
    bot.pass_out = lambda view, *rest: pass_out(hidden(view), *rest)
    bot.play = lambda view: play(hidden(view))
    return bot


def player(kind, seed, ahead=0):
    """make_bot's kinds, blind:KIND, and net:PATH for a network file, read once per process."""
    if kind.startswith("blind:"):
        return blind(player(kind[6:], seed), ahead)
    if kind.startswith("taught:"):
        _, path, kind = kind.split(":", 2)
        bot = player(kind, seed)
        if path not in _networks:
            _networks[path] = Weights(path)
        getattr(bot, "search", bot).omnibus = _networks[path]
        return bot
    if kind.startswith("jack:"):
        _, _, kind = kind.partition(":")
        kind, _, extra = kind.partition("@")
        bot = player(kind, seed)
        if (kind, extra) not in _omnibus:
            _omnibus[kind, extra] = with_omnibus(bot.standard_rules, extra or None)
        bot.omnibus_rules = _omnibus[kind, extra]
        return bot
    if kind.startswith("net:"):
        path = kind[4:]
        if path not in _networks:
            _networks[path] = Weights(path)
        return Network(Path(path).name, weights=_networks[path])
    return make_bot(kind, seed=seed)


def place(totals, seat, winners):
    if seat in winners:
        return 1
    return 1 + sum(1 for s in range(1, 5) if s != seat and (s in winners or totals[s - 1] < totals[seat - 1]))


def one(job):
    """(player, seed, seat): the player's place and final score in that game."""
    kind, others, seed, seat, rules, end = job
    kinds = list(others)
    kinds.insert(seat - 1, kind)
    players = [player(k, seed * 4 + i, 100 - end) for i, k in enumerate(kinds)]
    game = play_game(players, Game(seed=seed, rules=rules, over_score=end))
    end = game.events[-1]
    return kind, place(end["totals"], seat, end["winners"]), end["totals"][seat - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("players", nargs=2)
    parser.add_argument("--against", nargs=3, default=["network", "conservative", "expert"])
    parser.add_argument("--games", type=int, default=200, help="deal sets; each player plays 4 games on each")
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--rules", default="std-1", choices=("std-1", "moon-26", "omnibus"))
    parser.add_argument("--end", type=int, default=100, help="the score that ends a game (default 100)")
    parser.add_argument("--jobs", type=int, help="processes (default: every core)")
    args = parser.parse_args()
    jobs = [(kind, tuple(args.against), seed, seat, args.rules, args.end)
            for seed in range(args.first_seed, args.first_seed + args.games) for seat in range(1, 5)
            for kind in args.players]
    with Pool(args.jobs) as pool:
        results = pool.map(one, jobs, chunksize=8)
    print(f"against {', '.join(args.against)}: {args.games * 4} games each, rules {args.rules}, to {args.end}")
    print(f"{'player':14} {'first':>7} {'avg place':>9} {'avg score':>9}")
    for kind in args.players:
        mine = [(p, s) for k, p, s in results if k == kind]
        n = len(mine)
        first = sum(p == 1 for p, _ in mine)
        print(f"{kind:14} {first / n:7.1%} {sum(p for p, _ in mine) / n:9.2f} {sum(s for _, s in mine) / n:9.1f}")
    a = [p == 1 for k, p, _ in results if k == args.players[0]]
    b = [p == 1 for k, p, _ in results if k == args.players[1]]
    diffs = [y - x for x, y in zip(a, b)]
    mean = sum(diffs) / len(diffs)
    sd = (sum((d - mean) ** 2 for d in diffs) / (len(diffs) - 1)) ** 0.5
    print(f"{args.players[1]} - {args.players[0]}: {mean:+.1%} first places, ± {1.96 * sd / len(diffs) ** 0.5:.1%} "
          f"(95%, paired on the same deals and seats)")


if __name__ == "__main__":
    main()
