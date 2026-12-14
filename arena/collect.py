# Copyright (c) 2026 Athena Decision Systems SAS.
"""Collect finished games from the Hearts Bot Arena's public records into arena/data/ (kept out of git).

    python3 arena/collect.py                      # every new game our bots played (the bots of --owner)
    python3 arena/collect.py --all --max 2000     # also the arena's other games, oldest first, from where it stopped
    python3 arena/collect.py --bot Ava --max 3000 # also another bot's newest games
    python3 arena/collect.py --refresh-ids        # download again the games kept before seats carried a botId

Each game is one file, arena/data/games/<thousands>/<id>.json.gz: the game's record with its replay (the shape of
an item of GET /api/games/export), as backend/hearts/arena_record.py reads it.  A game already collected isn't
fetched again, and --all keeps its place in arena/data/export-cursor, so a run collects only what is new.  A bot is
known by its botId, a whole number the arena keeps through versions and renames (2026-12-11); games collected before
that carry none until --refresh-ids downloads them again.  It reads
the arena's public API, one request at a time; it needs no sign-in.
"""
import argparse
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://hearts-arena.snowfrog.dev/api"
DATA = Path(__file__).resolve().parent / "data"
GAMES = DATA / "games"
CURSOR = DATA / "export-cursor"
REFRESH_CURSOR = DATA / "refresh-cursor"
PAUSE = 0.2  # seconds between requests


def get(path):
    """The arena turns away urllib's own User-Agent."""
    request = urllib.request.Request(API + path, headers={"User-Agent": "hearts-collector/1"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                time.sleep(PAUSE)
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503) or attempt == 3:
                raise
        except urllib.error.URLError:
            if attempt == 3:
                raise
        time.sleep(5 * (attempt + 1))


def path_of(game_id):
    return GAMES / f"{game_id // 1000:04d}" / f"{game_id}.json.gz"


def have(game_id):
    return path_of(game_id).exists()


def keep(record):
    path = path_of(record["gameId"])
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with gzip.open(temporary, "wt") as f:
        json.dump(record, f, separators=(",", ":"))
    temporary.replace(path)


def stored():
    """Every collected record, by game id."""
    for path in sorted(GAMES.glob("*/*.json.gz"), key=lambda p: int(p.name.split(".")[0])):
        with gzip.open(path, "rt") as f:
            yield json.load(f)


def our_bots(owner):
    """The owner's bots, active and retired, as {"bot": name, "botId": id}."""
    page = get(f"/owners/{urllib.parse.quote(owner)}")
    return [{"bot": b["bot"], "botId": b["botId"]} for b in page.get("active", []) + page.get("retired", [])]


def bot_id(name):
    """The permanent id of the bot that holds this name, or held it before a rename."""
    return get(f"/bots/{urllib.parse.quote(name)}")["header"]["botId"]


def collect_bot(bot, most=None):
    """Every game of this bot not collected yet, or the `most` newest of them: its listing, newest first, then each
    game and its replay."""
    new, page = 0, 1
    while most is None or new < most:
        listing = get(f"/bots/{urllib.parse.quote(bot)}?page={page}")["games"]
        for item in listing["items"]:
            game_id = item["gameId"]
            if have(game_id):
                continue
            record = get(f"/games/{game_id}")
            record["replay"] = get(f"/games/{game_id}/replay")
            keep(record)
            new += 1
            if new == most:
                return new
        if page >= listing.get("pages", 1):
            return new
        page += 1
    return new


def collect_all(most):
    """The arena's games, oldest first, from the saved cursor, at most `most` of them."""
    cursor = CURSOR.read_text().strip() if CURSOR.exists() else None
    new = 0
    while new < most:
        query = f"?limit={min(100, most - new)}" + (f"&after={urllib.parse.quote(cursor)}" if cursor else "")
        batch = get("/games/export" + query)
        for record in batch["items"]:
            if not have(record["gameId"]):
                keep(record)
                new += 1
        if not batch.get("next") or not batch["items"]:
            break
        cursor = batch["next"]
        CURSOR.write_text(cursor)
    return new


def refresh_ids(most):
    """The arena's games again, oldest first, from where the last refresh stopped: each kept game whose seats carry no
    botId is replaced by the export's record.  At most `most` games are rewritten in a run."""
    cursor = REFRESH_CURSOR.read_text().strip() if REFRESH_CURSOR.exists() else None
    rewritten = 0
    while rewritten < most:
        batch = get("/games/export?limit=100" + (f"&after={urllib.parse.quote(cursor)}" if cursor else ""))
        for record in batch["items"]:
            if have(record["gameId"]):
                with gzip.open(path_of(record["gameId"]), "rt") as f:
                    old = json.load(f)
                if all("botId" in s for s in old["seats"]):
                    continue
                keep(record)
                rewritten += 1
        if not batch.get("next") or not batch["items"]:
            break
        cursor = batch["next"]
        REFRESH_CURSOR.write_text(cursor)
    return rewritten


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--owner", default="Harley", help="whose bots' games to collect (default: Harley)")
    parser.add_argument("--bot", action="append", default=[],
                        help="also this bot's games, newest first, at most --max new ones (repeatable)")
    parser.add_argument("--all", action="store_true", help="also the arena's other games, oldest first")
    parser.add_argument("--refresh-ids", action="store_true",
                        help="download again, from the export, the kept games whose seats carry no botId")
    parser.add_argument("--max", type=int, default=1000, help="with --bot or --all, at most this many new games in this run")
    args = parser.parse_args()
    if args.refresh_ids:
        print(f"{refresh_ids(10 ** 9)} games downloaded again with their bots' ids")
    for bot in our_bots(args.owner):
        print(f"{bot['bot']}: {collect_bot(bot['bot'])} new games")
    for bot in args.bot:
        print(f"{bot}: {collect_bot(bot, args.max)} new games")
    if args.all:
        print(f"the arena: {collect_all(args.max)} new games")
    print(f"{sum(1 for _ in GAMES.glob('*/*.json.gz'))} games in {DATA.relative_to(DATA.parent.parent)}")


if __name__ == "__main__":
    main()
