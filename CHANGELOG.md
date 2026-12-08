<!-- Copyright (c) 2026 Athena Decision Systems SAS. -->

# Changelog

## [Unreleased]

### 2026-12-08

- **Heartthrob against Ava, Wren and Brooke, decision by decision** (`arena/ava.py`, `docs/design/arena-ava-study.md`
  §6). Each bot's arena decisions put to HeartsNet 2 from the same view; where they differ, both choices played out and
  judged by the chance of finishing first. Ava has no overall edge (−0.9 ± 0.6 first places per 100 games), Wren does
  (+2.6 ± 1.1, from following and leading), Brooke is within chance; all three lead better from the 8th trick on (about
  +1 each). `arena/lateleads.py`, the look-ahead extended to those leads: +0.9 ± 0.8 over 8,000 games at home. The
  69,500 games collected stay local (`arena/data/`).

### 2026-12-04

- **Maiko test suite: no claim that each test is reviewed by a person** (Harley). The suite's README, backlog and
  plan now say the tests were written by an AI and are checked by running them.

- **Maiko test suite, step 2: the instruction set** (github.com/athena-ceo/maiko-tests). The Medley project's
  own 84 opcode tests now run headless, each reported on its own; 81 pass on the emulator we use, and the 3 that
  fail failed in 2022 too (two BITBLT tests, one probably a test problem). A deliberately broken emulator build is
  caught by exactly the test for the broken instruction. `docs/design/maiko-test-suite.md` updated.

- **CI green again: `opentelemetry-api` capped below 1.46** (`backend/pyproject.toml`). Version 1.46.0,
  published 2026-12-04, changed a function FastAPI 0.165.1's own telemetry calls, so every request answered 500 and
  31 backend tests and the Docker smoke test failed on a docs-only push. Our code was not involved; the cap goes once a
  FastAPI release follows (188 backend tests pass with it).

- **Maiko: the URaid spin reported, a fix tested, and a test suite started.** Interlisp/medley#2826 filed by
  Harley (MEDLEY-ISSUES M14 links it); `docs/maiko-uraid-eof.patch` is the fix we built and tested (stock spins
  after SIGTERM, patched exits, URaid still works from a terminal); the issue draft gains the results. The plan
  for a Maiko test suite, `docs/design/maiko-test-suite.md`, agreed; its step 1 is published as
  github.com/athena-ceo/maiko-tests. `HANDOFF.md` points to both.

- **Heartthrob and Ava: a study, and a look-ahead for the end of the game** (`docs/design/arena-ava-study.md`). Over
  the 11,374 arena games since Heartthrob entered, Ava's lead is chance (head to head 496 to 514); the first places
  Heartthrob loses are at the end of the game. `hearts/players/search.py` (`make_bot("network-2-search")`, not
  entered): when the game can end this deal, HeartsNet 2's favourite cards are played out in deals of the hidden cards
  and judged by the chance of finishing first (`data/WINCHANCE.json`, fitted on the arena's games). At home, with no
  limit, +2.8 ± 1.3 first places per 100 games against three HeartsNet 2; within the arena's allowance (a budget in
  network calls that cannot be exceeded) +1.1 ± 1.0 so far.
- **The look-ahead's play-outs in C** (`hnet.playout`, held card for card to `Search.play_out` by
  `test_search.py`), and a faster `inference.feasible` (subset sums over the three opponents, equal to the old check on
  200,000 random cases). On the arena's runner a call costs about 0.8 M instructions (was 1.5 M); the budget is now
  1,750 calls a move and 9,000 a deal; eight runner games with the real allowance, no forfeit, at most 77% of a move's
  and of a deal's. At home, 8,000 games against three HeartsNet 2: +1.1 ± 0.5 first places (no limit: +1.4 ± 0.4).
- **The network's arithmetic in C in the arena programs** (`arena/hnet.c`, built in by `build.py` and `main.c`):
  the same doubles as the Python, to the last bit (Python's compensated `sum` reproduced, no fused multiply-adds), so a
  move costs 0.3% of its allowance instead of 10%. At home the network still computes in plain Python.
- **One hand deduction for the Expert and the network:** `hearts/players/inference.py`, moved from the Expert's
  `knowledge.py` unchanged (plus a check skipped when no suit is barred), and readable from any play request.
  `network_features.Public` keeps the record of a deal's tricks that `encode` reads, so a play-out adds a trick
  instead of re-reading the history.

- **Medley stopped with SIGKILL, never a plain kill.** `medley/run-load.sh` killed a VM that outlived its LOGOUT
  with SIGTERM, which Maiko answers by entering URaid; with no terminal, URaid's read loop spins at 100% CPU for
  ever and ignores further SIGTERMs (an `ldex` was found at 99% after weeks). It now sends SIGKILL, and matches the
  X11 `ldex` as well as `ldesdl`. MEDLEY-ISSUES M14 records the Maiko bug; an upstream issue is drafted in
  `docs/maiko-issue-draft-uraid-spin.md`, not filed.

- **Bot descriptions through the arena's API.** `arena/README.md` and `HANDOFF.md` now set a description with
  `hearts-arena-cli describe <bot> "<text>"` (client 0.5.0, key in `HEARTS_ARENA_KEY`) or
  `PUT /api/bots/{name}/description`, instead of the My bots page; `HANDOFF.md` notes Philippe's planned renaming.
  No live description changed.

- **Shared working rules refreshed** (`.claude/rules/general.md`, generated from `working-rules`): no pull requests, work on
  `main`; derive a fact rather than copy it; the server is the source of truth for reads; a new screen is mocked up
  first; routine operations through the project's script.

- **Two drafted e-mails to Philippe kept.** `docs/drafts/reply-to-philippe-2026-11-29.md` (the reply after entering
  our first three bots) and `docs/drafts/note-to-philippe-2026-12-02.txt` (the renaming, and a suggestion that the
  arena let a bot be renamed), beside the earlier drafts; drafts only, sending stays Harley's.

### 2026-12-02

- **Our arena bots renamed, HeartsNet 2 entered.** Heartthrob (HeartsNet 2, `arena/build.sh network-2`, SHA-256
  291e20…4c20), Narcissus (HeartsNet's program, e7ab65…8356) and Graybeard (Expert2026's, 8966c9…1788) entered as
  new bots; Expert1986, HeartsNet and Expert2026 retired, since the arena can't rename a bot. `arena/study.py` maps
  every name of ours, old and new, to its player (`KINDS`; Expert2026 was missing).

### 2026-12-01

- **HeartsNet 2 kept (not entered).** The trainer's run continued to 24 hours (24.4 million games); its weights,
  `hearts/players/data/HEARTSNET-2`, win more first places than HeartsNet at all three judging tables (+2.1 ± 1.1
  against three HeartsNets, +0.7 ± 1.3 with HeartsNet, Expert v2 and the Expert, +1.3 ± 1.1 against three Ava-trained
  nets; `docs/design/heartsnet-2.md`). `make_bot("network-2")` plays it ("HeartsNet 2", an experiment, not offered at
  our tables); `shared_weights(name)` reads each network file once per process and `Weights(name=...)` reads a
  package file by name. `arena/build.sh network-2` builds its program; `arena/check.py network-2` (6 games, card for
  card) and 100 practice games on the arena's runner (no forfeit; at most 49% of the start-up allowance, 11.5% of a
  decision's, 10.8% of a hand's). Test: `tests/test_network_score.py`.

### 2026-11-30

- **HeartsNet 2's trainer (experiment).** `docs/design/heartsnet-2.md`. The network's inputs gain the game's score
  before the deal: the four totals relative to the seat deciding (scaled by 1/100) and its place, one of four
  (`network_features.SCORE`, `PLACE`; 520 inputs). HeartsNet reads the first 512 and plays as before. `Network` /
  `Weights` read a file of either size (`network.inputs_of`, `shapes`). `selfplay/hearts_sim.py` takes the legal
  cards, the trick's winner and the scores from `hearts/rules.py` and plays whole std-1 games (`play_game`).
  `selfplay/features.py`, a copy of the encoder, is removed; training, `nn_helper.py`, `test_sim.py` and
  `bench/diff_positions.py` use the backend's. `selfplay/train.py` now trains on whole games to 100 under std-1, from
  HeartsNet's weights (the score columns at zero), with a separate value network warmed up first. It plays against
  itself, its past versions, HeartsNet, any `--opponent` network file and the simple bots, starting some games from a
  random mid-game score. The reward is each deal's margin plus `--first-bonus` for first place. It writes
  HeartsNet-format files (`selfplay/netfile.py`, shared with `imitate.py`), evaluated against three HeartsNets. The
  1986 single-deal trainer and `selfplay/overnight.py` are removed. `arena/compare.py` seats `net:PATH`. Tests:
  `tests/test_network_score.py`, and whole games and the warm start in `selfplay/test_sim.py`.
- **Expert2026 entered at the arena.** Expert v2's program (`arena/build.sh expert-v2`, SHA-256 8966c9…1788) entered
  as a new bot, Expert2026, with Harley's description; Conservative1986 retired to free the slot (three per author).

### 2026-11-29

- **Expert v2, for the arena's conditions (experiment, not entered).** `hearts/players/expert/expert-v2.rules`: the
  1986 rules copied, with changes and new rules each marked `note "v2: ..."`. It shoots the moon less: 19 face points
  to try before or after the pass (1986: 15), and no switching to the moon in mid-hand (`te.go.for.it` now needs
  `MidHandMoon`, 0). It never goes for a moon that would end the game with someone else ahead, and has one new
  strategy, Shortening, whose rule classes fall back on Minimizing's (`STRATEGIES`, `Expert._first`). The Expert reads
  the game score from its view, with phrases for it (`my score`, `the total of {opponent}`, `the leader`, `the points
  still out`...); the rule language adds `plus` and `minus`. `hearts/players/expert/knowledge.py`: what is certain
  about the opponents' hands (Hall's bounds, moved from `bench/hall.py`, which is removed) and where each card's
  points probably go (sampled consistent deals), with phrases. An Extending strategy that directed points with it lost
  first places in every test and is removed. `make_bot("expert-v2")` (`EXPERIMENTS`, not offered at our tables).
  `Game(rules="std-1")`: the arena's moon and end of game. `arena/compare.py` compares two players by first places in
  games to 100. Measured, 1,200 games a table, paired: +3.2, +6.1 and +3.9 points of first places over the 1986
  Expert at three tables of our bots (`docs/design/expert-endgame.md`, `docs/design/expert-arena-study.md`).
  `expert.rules` is unchanged but for a comment naming it the 1986 Expert. Tests: `tests/test_expert_v2.py`, and a
  std-1 game test in `tests/test_core.py`. Its arena program: `arena/build.sh expert-v2` (the module trace now plays the
  `EXPERIMENTS` too; the sampled deals are seeded without zlib, which the arena's Python lacks), checked card for card
  and in 100 practice games, no forfeit, at most 47% of the start-up fuel. Not entered.
- **Where our bots lose at the arena.** `arena/study.py` replays a bot's collected arena hands through our own copy
  of it, checking every card against the arena's: points a hand by strategy, the rules by what HeartsNet's card would
  have saved (each hand played out both ways from the true hands), and how each bot comes to take the queen of
  spades. First findings in `docs/design/expert-arena-study.md`. Tests: `tests/test_arena_study.py`.
  `arena/collect.py --bot NAME --max N` also collects another bot's newest games.
- **Ava studied, and HeartsNet taught its choices (not kept).** Ava, the arena's top bot, plays like HeartsNet:
  same points a hand, queen, moons, passes and leads; its small edge is mostly in leads
  (`docs/design/expert-arena-study.md`). `selfplay/imitate.py` turns a bot's arena decisions into training data and
  fine-tunes HeartsNet toward them; the result plays Ava's card more often (66% against 62%) but wins fewer games
  (−2.6 and −3.6 points of first places at two tables), so HeartsNet is unchanged.
- **Watching our bots at the arena.** `arena/collect.py` collects the arena's public game records into
  `arena/data/` (git-ignored): every new game of our bots, and with `--all` the arena's other games, oldest first,
  resuming where it stopped. `arena/report.py` reports, for each of our bots, first places, average place and score,
  where its points come from (queen, hearts, others' moons), its moons, how its games end, and each opponent.
  `backend/hearts/arena_record.py` reads a record in our terms and checks every trick's winner and every hand's score
  against the arena's (93 games so far). `deal_scores` takes the moon rule as a setting, `moon="1986"` (the default)
  or `"adds"` (the arena's: 26 to each of the others), per Harley's decision of 2026-11-28; the house's games still
  score the 1986 way. Tests: `tests/test_arena_record.py`, on two real games.
- **Arena programs: 8.8 MB instead of 11.9** (`arena/build.py`). The build packs the Python modules our players
  actually load in whole games, traced under the referee's games, not every module an import statement can reach
  (73 instead of 177): the first build was over the 10 MB a browser upload takes. `check.py` 16 of 16 the same;
  12 practice games, no forfeit. The three programs are uploaded to the arena as private drafts, and played a
  practice game on its server without a forfeit. Entered as Expert1986, HeartsNet and Conservative1986 (Harley,
  2026-11-29), with descriptions that assume no knowledge of this project.

### 2026-11-28

- **test: can a Medley rejoin the house's hub after a deploy?** `tests/run-rejoin.sh` stops and restarts the house while a Medley is on its hub, and `tests/courier/rejoin.lisp` (the Medley's side) tries `(RESTART.ETHER)` without restarting Medley; results in `out/courier-rejoin.txt`.
- **ops: instant rollback, and a deploy that clears out old builds** (Harley, 2026-11-28). Before it builds, `deploy prod` tags the images the stack runs as `<image>:rollback`; `./hearts.sh rollback prod` (new) puts them back (`compose up -d --no-build`) — no git, no build — after a yes, then checks health. Once a deploy's health check passes, every image of this stack but the running ones and the rollback is removed (found by Compose's project label, so the shared server's other projects are untouched) and the build cache is capped at `BUILD_CACHE_KEEP` (20 GB), newest kept; `prune-images` (new) does the same on demand. The data stays as the newer build left it. Same mechanism as golden-path's and xcape's scripts; the functions were run against a live stack under this script's shell settings.
- **Our players as Hearts Bot Arena programs** (hearts-arena.snowfrog.dev). `arena/`: `build.sh <kind>` makes
  `arena/out/<kind>.wasm`, CPython 3.14 for wasm32-wasip1 with our own player code frozen into it (no second copy of
  any player), 11.9 MB of the arena's 16 MiB; `check.py` proves the built programs choose the house players' cards
  (16 games, card for card); `practice.py` plays practice games through the arena's own runner and reports first
  places, scores, forfeits and fuel. `backend/hearts/arena.py` translates the arena's line protocol into the six
  messages of the 1986 protocol. On the way: `seat_view` (one function for a seat's position, used by `Deal.view`
  and the arena seat), `Player.card_for` (the forced-card rule, from `play_game`), the Expert's rules and the
  network's weights read as package data (`pkgutil.get_data`), and the network computes in plain Python, so the
  backend no longer depends on numpy: the same card as numpy's on 125,752 positions, 1.3 ms a decision instead of
  0.03, held by `test_network_chooses_as_it_did_with_numpy` (12,095 recorded choices). Tests: `tests/test_arena.py`.
  Plan: `docs/design/arena-plan.md`.
- **Backlog: the Expert plays the end of the game** (docs only). `TODO.md`: shooting the moon and points near 100,
  chosen by who would win the game (Harley, 2026-11-28).

### 2026-11-27

- **The two Maiko bugs are reported upstream** (docs only). MEDLEY-ISSUES M12 is Interlisp/medley#2821 and M13
  is #2820; the draft texts are removed.
- **CI: a presence test no longer depends on the machine's speed** (test only).
  `test_a_medley_that_left_one_game_is_not_asked_about_it_from_its_next` left the second game's table closed while
  it played a deal at the first; on a slow runner that took longer than the test's 0.4 s hold, and the house
  rightly sent the resident's players home. The second game's player now has her table open throughout.

### 2026-11-26

- **Medley rejoining the hub: waiting on upstream** (docs only). No patched emulator of our own: the fix for
  MEDLEY-ISSUES M12 is made in Maiko upstream, and the rejoin trial (`tests/run-rejoin.sh`, kept
  uncommitted) will check it. `HANDOFF.md` and `TODO.md` say so.

### 2026-11-19

- **Backlog: accounts a person can look after themselves** (docs only). `TODO.md`: an email on each account,
  "forgot my password", and changing password and email (Harley, 2026-11-19). The Courier door, live since
  2026-11-14, is no longer listed as to do.
- **Two Maiko bugs root-caused** (docs only). MEDLEY-ISSUES M12: Maiko keeps a
  hub connection the hub has closed, so `(RESTART.ETHER)` can't rejoin; a one-line fix in
  `recvPacket()` makes it rejoin. M13: the cmake build crashes in the garbage collector with gcc
  because `CMakeLists.txt` tests a variable that doesn't exist (`CMAKE_COMPILER_ID`) and drops
  `-fno-strict-aliasing`. People outside the project are thanked by name, never quoted, and no
  criticism is attributed to them without their permission (Harley, 2026-11-19; `HANDOFF.md`
  convention 10).

### 2026-11-18

- **One Medley plays at several tables: proved** (not deployed). The resident offers its players
  at up to eight tables (`RESIDENT_TABLES`) and shows one game, chosen from a row of tabs.
  - Trials: `tests/courier/tables.lisp` with 1, 2, 4 and 8 visitors (12 of 12, no refused call, no
    stand-in move); a deal takes 26 s with one game and 31 s with eight at the 1986 2-second trick
    pause, so tables do not hold each other up. `tests/run-resident.sh` 14 of 14.
  - Fixed: calls for games not on show were refused (REJECT 65535) because `GETPROMPTWINDOW`
    re-attached a closed Expert's Thoughts window to itself; `PLAYHEARTS` now advises it to return
    the Thoughts window. `HCOURIER` skips `CLEARW` on a quiet window; `NP.Think` and `NP.Best` draw
    only when thoughts are on. `docker/resident.lisp`: an unbalanced `R.Lost` had stopped the
    resident offering; status window shows the players' kinds on one line; `R.Loop` prints a
    step's error in the Exec.
  - Interlisp, not Common Lisp (`HANDOFF.md` convention 6): `NLSETQ` and `ERRORMESS` for
    `CL:HANDLER-CASE`, `RESETLST`/`RESETSAVE` for `CL:UNWIND-PROTECT`, a `LET` with `SPECVARS` for
    `CL:PROGV` and `CL:PROCLAIM`, `READ` of `OPENSTRINGSTREAM` for `CL:WITH-INPUT-FROM-STRING`,
    `GETD`/`MACRO-FUNCTION` for `CL:FBOUNDP`, `bind … until` for a `PROG`/`GO` loop, in `medley/`,
    `docker/` and `tests/`; `dist/` rebuilt. Packages and `CL:COMPILE` stay Common Lisp, with a
    comment saying why.
  - `tests/resident_visitor.py` uses `tests/house_client.py`; docs (`docs/medley-server.md`,
    `USER-MANUAL.md`, `TODO.md`) describe several tables and `HC.Offer`'s forms.
- **Convention: on Medley, build the Medley way** (Harley, 2026-11-18). `HANDOFF.md`, convention 9:
  look first for what Medley has and build in Lisp on it; a child process or another language
  doing a Medley's work is the last resort and is justified where it is used.

### 2026-11-15

- **CI: three house tests no longer depend on the machine's speed.** Run 22 failed on GitHub's
  runner with tests that pass on a fast machine; each fails on one busy core. Tests only, no change
  to the house.
  - `play_until_end_of_deal` (`test_web.py`) answered the same decision twice when it came in the
    snapshot and again in the turn's announcement before the house had read the first answer, and
    the house refused the second ("seat 1 can't pass now"). It now answers a decision once.
  - `test_one_medleys_players_are_at_several_tables_at_once…` opened its three tables one after the
    other, so the second and third had nobody at them for longer than the wait and their players
    went home, as the product intends. The three people now have their tables open together.
  - `test_a_stand_in_plays_for_a_medley…` looked at `door.links` the moment the Medley closed its
    connection; it now waits for the house to see it (`until`, moved to `test_courier.py`).
  - `backend/tests`: 126 passed, four times running on one core shared with six busy processes.
- **One Medley plays at several tables (in progress; committed to change computers, not deployed).**
  Asked by Harley on 2026-11-15, in place of a pool of resident Medleys. Both Courier programs are
  now version 2: every `HEARTSPLAYERS` call names its table first, `OFFER` says how many tables the
  players can be at at once, and `LEAVE` names a table or, with an empty name, all of them
  (ARCHITECTURE §4.2). There is one version: a Medley with the old `HCOURIER` is rejected.
  - House (`backend/hearts/courier.py`): a `Link` holds `games`, one per table; players offered to
    everyone stay on offer until the Medley is at `capacity` tables; its calls still go one at a
    time, because the 1986 Expert's rules share one working memory. Fixed on the way: a seat
    waiting for the answer of a Medley whose connection closed during the call waited for ever.
  - Medley (`medley/hcourier.lisp`): a game is an `HCGAME` record and `HC.Games` is the list of
    them; the globals `HC.Players`, `HC.Playing`, `HC.Winners`, `HC.Scores` and the use of
    `Player.Array`, `HNET.MyPlayers` and `HNET.CardTable` are gone. `HC.Offer` takes forms that
    make players, and they are made fresh for each table.
  - One game is on show (`HC.Shown`, `HC.Show`, `HC.Pick`). Tried on Medley 260810: any drawing in
    a covered or closed window brings it to the top, so games not on show draw nothing (their
    players' windows are closed and marked `HC.Quiet`, `ThinkFlag?` and `NP.Thoughts?` are bound to
    NIL around their players' calls) and `HC.CatchUp` redraws a card table when its game takes the
    screen.
  - Resident (`docker/resident.lisp`): one standing offer for `RESIDENTTABLES` tables (8), and a
    row of tabs under the status window, one for each game.
  - Proved so far: `backend/tests` 126 passed; `tests/run-courier.sh` (a whole game on a headless
    Medley) 20 of 20. **Not yet run:** `tests/run-resident.sh` with the new resident and its tabs;
    `VISITORS=4 LOOPS=1 tests/run-courier.sh tests/courier/tables.lisp` (several tables at once,
    switching the game on show); timings with 1, 2 and 8 games. `tests/resident_visitor.py` is
    still to be moved onto `tests/house_client.py`. See HANDOFF, "In progress".
- **A Medley's offered players are held only while someone is at their table.** Seen on the live
  server: a visitor left after one deal and the resident's players played the game out against
  stand-ins, unavailable to anyone else for about 5 minutes; a browser player who closed a table
  with no move timer held them until the next restart. Now a table knows who is there
  (`Table.present`, `backend/hearts/tables.py`): a person with the table open in a browser, or
  who had it open or moved within `HEARTS_MEDLEY_HOLD` seconds (120), or a Medley that sat its own
  players. When nobody is (`Table.unattended`), the players a Medley offered to everyone go home
  (`Door.vacate`: `GAME.OVER` with no winner, stand-ins in their seats) and can be offered again.
  The game is kept if a person can come back to it. If no one can, because its only people were on
  a Medley that has left, it ends there with the new status `abandoned`, and a restart does not
  bring it back. A table still waiting for players follows the same rule (Harley, 2026-11-15): the
  offered players' seats are open again and the Medley's offer stands, since it was told nothing
  of a table that never started.
  - Web: a seat carries `stand_in`; the table says that the Medley's players have left and a
    stand-in is playing for them, and tells someone watching that a game ended because its players
    left (EN/FR).
  - Fixed on the way: a Medley that had left one game and begun another could be asked for a card
    by the first, where the seat number was the same (`MedleySeat` now checks the table).
  - Tests: `backend/tests/test_presence.py`, a matrix over who the people were, how they went, what
    else was at the table and when, for games and for waiting tables (23 cases). `tests/resident_visitor.py` walks away from a game
    with the real resident and comes back to finish it.

### 2026-11-14

- **The 1986 port is boxed.** Tag `revival-1986` marks the finished revival; `HANDOFF.md` has the
  direction from here.
- **HEARTS over Courier.** Medleys and browsers now meet at the same tables. The house (the web
  backend) runs a NetHub (`HEARTS_NETHUB_PORT`, 3333 on the server) and speaks XNS on it:
  `backend/hearts/xns.py` (IDP, SPP, Courier, written against Medley's sources) and
  `backend/hearts/courier.py` (the door: Courier programs `HEARTSHOUSE` 19860 and `HEARTSPLAYERS`
  19861, seats of kind `medley`, a stand-in for a Medley that goes away, limits on connections
  and tables, `HEARTS_OFFER_KEY`). The hub passes no frame between machines. The protocol is new:
  every event to every seat that may see it, and requests that carry the legal cards
  (ARCHITECTURE §4.2).
  - Medley: `medley/hcourier.lisp` (`dist/HCOURIER`) defines both programs on the stock
    `COURIERSERVE` and adapts the calls to the 1986 players. `PLAYHEARTS`' online seat now opens a
    table at the house (`PH.RunOnline`); its relay code is gone.
  - `backend/hearts/tables.py`: Medley seats pass in their own time beside people; `StandIn`;
    `Tables.opponents` lists players a Medley offers; a recorded pass is found whatever order the
    passes came in, so a game with Medley seats replays after a restart.
  - The resident Medley (`docker/resident.lisp`, `docker/resident-run`) offers its Expert, network
    and Conservative to the house instead of sitting in the relay's room, waits for the NetHub
    before it starts, and logs out to rejoin when the house has gone.
  - Web: offered players are in the seat menus; if they were just taken, the lobby says so (EN/FR)
    and asks again who is offered. `/health` reports `medleys` and `offered`.
  - `docker/Dockerfile` rebuilds the release's Maiko with `-DMAIKO_ENABLE_NETHUB` for every Medley
    image; `./hearts.sh maiko-nethub` does the same beside a local Medley release (run on an Apple
    Silicon Mac, where a whole game passed), and `./hearts.sh medley` then starts Medley on the
    house's NetHub. `MEDLEY_NETHUB` in `docker/medley-run` and `tools/medley-headless`.
  - Revival patch 2q (HEARTS-BUGS H8): HEARTS no longer asks for its PUP host number as it loads,
    which never returned on a NetHub.
  - Tests: `backend/tests/test_courier.py` (the door, with a stand-in for Medley),
    `tests/run-courier.sh` (a headless Medley's players play a game to 100 at the house),
    `tests/run-resident.sh` (a web visitor, then a PlayHearts Medley, play the resident's
    players), two lobby tests.
- **The 1986 relay way is retired** (Harley: one live version, the improved one). Removed:
  `medley/hnet.lisp`, `hnetlink.py`, `hnetrelay.py`, `dist/HNET`, the `relay` service, its nginx
  location, `./hearts.sh relay`, and the tests `run-hnet.sh`, `test_hnet.py`, `hnet-*.lisp`. They
  are at tag `revival-1986`. On the server the `/hearts/hnet/` location stays in nginx until
  `./hearts.sh nginx-install` is run again.
- **Online play is quicker.** Measured on the live server: the line and the house cost one round
  trip a call (7 ms). Two delays were elsewhere. A Medley's first call to the house waited 8
  seconds for a router that isn't there: the house now answers Medley's routing information
  request (`backend/hearts/xns.py`), and the first call is immediate, also after five idle
  minutes. And the resident's card table held each trick for 2 seconds, most of a deal's 29:
  `HC.TrickPause` (`medley/hcourier.lisp`) sets it, and the resident uses 1 second.
- **`./hearts.sh nginx-install` installs the web game too**: the page, its API and its health
  address, with the resident's screens, between new `hearts` markers; it replaces a copy from the
  earlier `hearts-medley` markers (`scripts/nginx_install.py`, `backend/tests/test_nginx_install.py`).
  Until now the game's own addresses had to be pasted by hand, and on the server they never were.
- **Courier trial.** Two headless Medleys on a NetHub call each other with the stock
  `COURIERSERVE` / `COURIEREVALSERVE` and a restricted `COURIERPROGRAM` of our own:
  `tests/courier/run.sh` (10 checks pass) and `tools/nethub.py` (a minimal hub).
- **`docs/medley-networking.md` corrected.** `REMOTEEVAL` is in the release (LispUsers), and XNS
  through a NetHub works; the Courier way is now the recommended one.
