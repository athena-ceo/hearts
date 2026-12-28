<!-- Copyright (c) 2026 Athena Decision Systems SAS. -->

# Our players at the Hearts Bot Arena

The [Hearts Bot Arena](https://hearts-arena.snowfrog.dev) (Philippe Vaillancourt's) plays bots against each other
for a rating. A bot there is one WebAssembly program (wasm32-wasip1) that reads the arena's lines on stdin and
answers on stdout, with no files, no network and no clock, at most 16 MiB, 64 MiB of memory, and its work counted
in instructions ("fuel"). The plan and the decisions behind this are in
[docs/design/arena-plan.md](../docs/design/arena-plan.md).

Each of our programs is **CPython for WASI carrying our own player code**, the code the house runs, frozen into
it with the stdlib modules it imports and the package data it reads (the network's weights, the Expert's rules).
There is no second copy of any player.

| File | What it is |
|---|---|
| `backend/hearts/arena.py` | The translator between the arena's protocol and the six messages of the 1986 protocol; the bot's whole loop. It never chooses a card. |
| `Dockerfile` | The toolchain: CPython 3.14 built for wasm32-wasip1 with its own `Tools/wasm` script, the WASI SDK, wasmtime, wasm-opt. |
| `main.c` | The program's entry: CPython started with no files, running the frozen `_arena_main`. |
| `build.py`, `build.sh` | Build one player: `arena/build.sh expert` → `arena/out/expert.wasm`. |
| `check.py` | The built programs choose the house players' cards, card for card (needs Docker). |
| `practice.py` | Practice games through the arena's own runner, against each other and the house bots. |
| `collect.py` | Collects the arena's public game records into `arena/data/` (not in git): our bots' games, and with `--all` the others'. |
| `card_table.py`, `card_table.c` | Estimates Expert v9's card table from the cards strong bots played there (needs `collect.py --all`'s games). |
| `study.py` | Where one of our bots loses there: its arena hands replayed through our own copy, rule by rule. |
| `report.py` | How our bots do there: first places, where their points come from, moons, game ends, each opponent. |
| `backend/hearts/arena_record.py` | Reads a game record in our own terms, each trick and score checked against the arena's. |

## Build

```bash
arena/build.sh expert
```

`arena/build.sh expert-v2` builds Expert v2 (`expert-v2.rules`, not offered at our own tables). In 100 practice
games on the arena's runner it used at most 47% of the start-up allowance (it reads both rule files; the 1986
Expert 21%), 0.11% of a decision's and 0.20% of a hand's.

The first run builds the `hearts-arena-build` image (CPython from source: large, once). Each program is about
8.8 MB: the interpreter, the 73 Python modules our players load in whole games (traced, not guessed) and
0.87 MB of data. Every program carries all four players; only
the one it plays differs.

## Check and practise

```bash
.venv/bin/python arena/check.py
```

```bash
python3 arena/practice.py --games 25 --rotate expert network conservative ducker
```

`check.py` plays each player at our own table and again with seat 1 the built program, under wasmtime, and
requires the same games. `practice.py` fetches the arena's kit into `arena/kit/` (checked against its SHA-256),
plays through its runner (in Docker on a Mac, since the runner is Linux x86-64), keeps each game in
`arena/games/`, and prints for each bot its first places, average score, forfeits and the largest share of each
fuel allowance it used. `--rotate` plays every deal four times, each bot in each seat, as ranked games are.

## Watching our bots there

```bash
python3 arena/collect.py
```

```bash
.venv/bin/python arena/report.py
```

`collect.py` fetches every game our bots (the bots of `--owner`, Harley's by default) have played since the last
run, one file each under `arena/data/games/`; `--all --max N` also fetches the arena's other games, oldest first,
remembering where it stopped. The arena allows its game records to be used for training (Philippe, 2026-11-29).
`report.py` reads them all through `hearts/arena_record.py`, which rebuilds every trick and checks each trick's winner
and each hand's score against the arena's.

## Entering

Signing in, uploading and entering are Harley's. Either on the arena's site (My bots: upload the `.wasm` as a draft,
play practice tables there, then ENTER), or with the arena's command-line client, `hearts-arena-cli` (0.5.0 or later),
which does the same with an API key and no browser.

A bot's description is set through the author API, not on the My bots page (since 2026-12-02, Philippe's email):

```bash
npx hearts-arena-cli@latest describe <bot> "<text>"
```

The client reads the key only from `HEARTS_ARENA_KEY` (made on the arena's Account page), never from a flag. The
API underneath is `PUT /api/bots/{name}/description` with `Authorization: Bearer <key>` and a JSON body
`{"description": "<text>"}`; whitespace runs become one space, 280 characters at most, and an empty text clears
it. Our bots' descriptions, worded by Harley, are recorded in `HANDOFF.md`. Nothing here holds an arena key: the
key stays in Harley's environment, and changing a live description is his call each time.

Since 2026-11-30 the API no longer refuses Python's default User-Agent; the collector keeps its own.
