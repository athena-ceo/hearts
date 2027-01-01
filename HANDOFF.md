# HANDOFF — HEARTS revival

Start-here orientation for anyone (a person or a coding agent) picking this project up. It
summarizes **where things stand, how to run and rebuild it, the conventions that keep it sane, what's
left, and the roadmap.** Details live in the linked docs; this file is the map.

*Written by Claude Code (Anthropic coding agent) with Harley Davis, 2026-08-22; Expert player
(Phase 2b) and headless test environment added 2026-09-26.*

---

## In progress (2026-12-22): the arena's rule variants (January 4, 2027)

- **What changes there:** from January 4 games are also played to 50, with Moon -26, and as Omnibus (J♦ -10); INIT names
  the rules by `key=value`. From **February 1** INIT no longer says `std-1`, and programs built before 2026-12-22 (but for
  Chimera v5 and later) stop with an error on it: Heartthrob and Graybeard must be replaced by then. A bot needs every
  variant to be in the arena's global ranking.
- **Uploaded** (the arena's hashes checked 2026-12-27): `network-2-bolder` (Heartthrob v8), `expert-v8` (Graybeard v5;
  CHANGELOG, 2026-12-22) and `chimera-v8` (Chimera; CHANGELOG, 2026-12-26). All three play the variants.
- **Graybeard v6 = `expert-v9`**, entered by Harley on 2026-12-27 (19:57 local) in place of `expert-v8`: `arena/out/expert-v9.wasm`,
  Expert v7/v8 with a table of fixed values playing the imagined deals and Chimera v8's score prices judging them; no
  network. CHANGELOG 2026-12-27. The checkout's `expert-v9` also limits the search that forfeited 2 of 4,964 games
  (CHANGELOG 2026-12-28): built, not entered.
- **Heartthrob v9**, `arena/out/heartthrob-v9.wasm` (v8 with the corrected look-ahead). Harley uploads it.
- **Memory is the tight limit:** Heartthrob's program needs about 62 of the arena's 64 MiB to start. Read the belief
  network first, and check a new program on the arena's runner (`arena/practice.py`), not only with `arena/check.py`,
  which sets no limit.
- **Not done:** the arena's runner we have plays Standard only; a newer kit may take the variants. The chance of finishing
  first and the score sheet are still those fitted on Standard games.

## In progress (2026-12-20): Chimera, to replace Narcissus at the arena

- **What** (Harley, 2026-12-19): a new architecture balancing explainability and strength — readable rules make every
  decision, networks only predict and assess, and a look-ahead (the "referee") vetoes a rule's card only past a margin.
  Success is two numbers: the share of cards chosen by rules a person can use at the table, and the strength given up.
  "Asking the network for its favourite card" is ruled out. Design and decisions: `docs/design/CHIMERA.md`.
- **State (2027-01-01):** `chimera-v9` is live, entered by Harley on 2027-01-01 (08:00 local, the arena's version 5): v8
  whose last word is the chance of finishing first. +2.9 ± 1.2 first places in 100 over v8 at home; not seen at the arena
  after 3,285 games (-1.4 ± 2.5, 2634 ± 50): compare again at 8,000 games (CHANGELOG 2026-12-31).
- **Before (2026-12-26):** `chimera-v8`: v7 with prices that follow the score (14 rules) and the corrected
  look-ahead, +3.6 ± 1.2 first places in 100 over v7 (CHANGELOG 2026-12-26). `arena/out/chimera-v8.wasm` is live at
  the arena (its hash checked 2026-12-27), in place of `chimera-v7`. **Bar for a new upload** (Harley, 2026-12-22): stronger than the current
  Chimera in real games, explainable, ideally better than Graybeard.
- **Judge changes at an arena-like table**, with copies of the arena's bots: the house tables flattered Chimera. The
  harness and the scripts that made v7's two networks are in `out/pilot/chimera-v7-training/` (local; they need the
  Heartthrob work's `hnet.c`, which draws cards by chance).
- **Tools (local, `out/pilot/`):** `passgap*.py` (pass gap analysis: every single-card exchange rated by `passref.rate`),
  `passvar2.py`/`passvar5.py` (pass rule variants), `qs4.py` (targeted hands). Play: a scratch harness compared
  variants rules-only at a table of three expert-v2 (a table of HN2 hides rule differences) and with the referee on.
- **Next:** Heartthrob v7 was 6.6 ± 3.2 first places in 100 above the price table alone (before the look-ahead's
  correction, which both now have). The gap is in the rules' first choice of card, most clearly when leading.

## In progress (2026-11-29): our players at the Hearts Bot Arena — entered (Heartthrob, Narcissus, Graybeard)

- **What:** Philippe Vaillancourt's arena (hearts-arena.snowfrog.dev) rates WebAssembly bots in whole games to 100
  against a mix of opponents, the two things our benchmark notes list as untested. Plan and decisions:
  `docs/design/arena-plan.md`; how to build, check and practise: `arena/README.md`.
- **Built:** `arena/build.sh <kind>` makes `arena/out/<kind>.wasm` for the Expert, the network, the Conservative
  (and the Clown): CPython 3.14 for wasm32-wasip1 carrying our own player code, 8.8 MB of the 16 MiB allowed.
  `backend/hearts/arena.py` is the one translator from the arena's lines to the 1986 messages.
- **Proved:** `arena/check.py` (the built programs choose the house players' cards in 16 whole games);
  `backend/tests` 139 (with and without numpy installed), frontend 105; 100 practice games on the arena's runner, no
  forfeit, first places network 67%, Expert 21%, Conservative 7%, ducker 5% (`arena/practice.py`; the plan).
- **Correspondence:** the drafts Harley sends Philippe are kept in `docs/drafts/` (latest: 2026-12-02, the renaming
  and a request that the arena let a bot be renamed).
- **Decided:** Python inside the program rather than a port (Harley, 2026-11-28); the network computes in plain
  Python everywhere, and the backend no longer needs numpy.
- **2026-11-29:** Harley signed in; the three programs are uploaded as private drafts (Expert 1986, Neural
  network, Conservative 1986; SHA-256 equal to `arena/out`'s) and played one practice game on the arena's server,
  no forfeit. Entered on 2026-11-29 with Harley's go-ahead, names and descriptions his: **Expert1986** ("An expert
  system from 1986: 97 if-then rules for playing Hearts, originally written in Lisp on Xerox workstations."),
  **HeartsNet** ("A neural network that mastered Hearts only by playing against itself."), **Conservative1986** ("A
  rule-of-thumb Hearts player from 1986, originally written in Lisp."). Rated, "NEW" until about 170 games each;
  no forfeit in their first 30. A new version means a new draft and ENTER as the next version (rating reset).
  Nothing here holds an arena key. Descriptions are set with `hearts-arena-cli describe <bot> "<text>"` (0.5.0, key in
  `HEARTS_ARENA_KEY`) or `PUT /api/bots/{name}/description`, no longer on the My bots page (`arena/README.md`).
- **Watching them:** `python3 arena/collect.py` then `.venv/bin/python arena/report.py` (see `arena/README.md`);
  the collected games stay local, in `arena/data/`.
- **Where they lose:** `.venv/bin/python arena/study.py Expert1986` replays the collected hands through our own copy
  (`docs/design/expert-arena-study.md`). The 1986 Expert's moon attempts, 20% of its hands, cost it about a point a
  hand.
- **Expert v2** (`expert-v2.rules`, `make_bot("expert-v2")`, not entered): shoots less, never goes for a moon that
  would end the game with someone else ahead, and adds Shortening. +3 to +6 points of first places over 1986 at three
  tables of our bots (`arena/compare.py`); against three HeartsNets both win about 4%. Its program is built and
  checked (`arena/build.sh expert-v2`, `arena/check.py expert-v2`; 100 practice games, no forfeit). Entered on 2026-11-30 as
  **Expert2026** ("The 1986 expert system for Hearts, retuned in 2026: it shoots the moon less and plays to finish
  first."), module SHA-256 8966c9…1788; Conservative1986 retired to free the third slot (an author has three).
- **HeartsNet 2** (`HEARTSNET-2`, `make_bot("network-2")`; Harley kept it on 2026-12-01): HeartsNet retrained on
  whole games to 100, reading the game's score. Ahead of HeartsNet at all three judging tables, clearly against
  networks, within chance at the table with the Experts ([docs/design/heartsnet-2.md](docs/design/heartsnet-2.md)).
  Built and checked (`arena/build.sh network-2`, `arena/check.py network-2`; 100 practice games, no forfeit, 49% of
  the start-up allowance; one practice game on the arena's server).
- **Our bots since 2026-12-02 (Harley: fun names for all of them):** **Heartthrob** = HeartsNet 2 (291e20…4c20),
  **Narcissus** = HeartsNet's program (e7ab65…8356), **Graybeard** = Expert2026's program (8966c9…1788), each entered
  as a new bot, so their ratings start over. Expert1986, HeartsNet and Expert2026 are retired (their ratings,
  2164 / 2542 / 2181, stay as history; HeartsNet was 2nd of the table). The arena can't rename a bot yet: a new name is
  retire and enter again. Philippe plans renaming (rating, games and versions kept, old name reserved, once per
  30 days, API and client first) after every API answer gains a permanent bot id (his email of 2026-12-02). Descriptions: Narcissus and Graybeard kept HeartsNet's and Expert2026's; Heartthrob's is
  "Narcissus's successor: a neural network that taught itself Hearts, then learned to read the scoreboard and play the
  whole game to finish first." `arena/study.py` knows every name (`KINDS`).

## In progress (2026-12-04): a look-ahead for Heartthrob at the end of the game

- **Why:** Ava overtook Heartthrob in the arena's table; the study (`docs/design/arena-ava-study.md`) found that to be
  chance, and the first places Heartthrob loses to be at the end of the game (last-deal moons, discards that end a game
  it is losing).
- **Built, not entered:** `make_bot("network-2-search")` (`hearts/players/search.py`): HeartsNet 2, looking ahead when
  the game can end this deal. `arena/build.sh network-2-search` builds it; the network's arithmetic is in C there
  (`arena/hnet.c`), play-outs included. Its work is budgeted in network calls (`per_move` 1,750, `per_deal` 9,000),
  measured on the arena's runner at about 0.8 million instructions a call with what goes with it; the most used in
  eight runner games: 77% of a move's allowance, 77% of a deal's, no forfeit. Re-measure after any change to the
  search (a probe build printing calls per move to stderr, fitted against `fuel_used`).
- **Measured:** at home, 8,000 games against three HeartsNet 2: +1.1 ± 0.5 points of first places within the
  allowance, +1.4 ± 0.4 with no limit on the same deals. The allowance is no longer the limit; the search is.
- **Entered 2026-12-04 by Harley as Heartthrob v2** (module 513645…3a2f, 9,813,072 bytes = `arena/out/network-2-search.wasm`
  as tested; rating restarted, "calibrating").
- **HeartsNet 3, training (Harley's go-ahead, 2026-12-04):** option C of the study. 352 more inputs
  (`network_features.DEDUCED` on: for each opponent, the unseen cards it cannot hold and those it surely holds, its
  fewest and most cards of each suit, whether it surely holds a suit's highest unseen card; which seat has taken every
  point so far), computed only for a network that reads them, held to the real hands by
  `tests/test_network_deductions.py`. Run `out/selfplay/h3` (`h3.log`, pid in `h3.pid`, resumable), restarted
  16:55 local with `--new-lr 1e-4` (the first try, `h3-try1`, fell to 19–21% in half an hour with the new columns at
  1e-3), 24 hours: from HeartsNet 2, judged against three HeartsNet 2 (25% = level), opponents HeartsNet and
  the Ava-trained net, bonus 1, 12 workers, about 600,000 games an hour. Not entered without Harley's ask. The
  look-ahead's C play-outs now fill all 991 inputs (2026-12-05, held to the Python by `test_search.py`); a play-out
  costs 15–27% more time at home, so the arena allowance must be measured on a build before a look-ahead version of
  HeartsNet 3 or 4 is offered (per move 1,750 and per hand 9,000 calls were sized for 0.8 M instructions a call).
- **h4 judged (2026-12-06):** alone, about one point of first places over HeartsNet 2 (no better than `h3`). Looking
  ahead (`network-4-search`, `data/HEARTSNET-4` = `h4/final`, budget 1,400 calls a move and 7,200 a hand: at 1,750/9,000
  it used 95% of a move's fuel), against Heartthrob v2 at home: +1.3 ± 0.8 at three HeartsNet 2, +0.5 ± 0.9 at the Ava
  replicas; on the arena's runner at most 76% of a move's fuel and 79% of a hand's (24 games). Built
  `arena/out/network-4-search.wasm` (sha256 bad8f052…7839); entering is Harley's.
- **Ideas to pass Ava, tried in turn (Harley, 2026-12-06):** (1) looking ahead in every deal (`Search(every_deal=True)`):
  +1.5 ± 1.2 alone with HeartsNet 2 (margin 0.02), nothing on top of HeartsNet 4. (3) a wider network: files may have
  384 or 512 hidden units (`network.shape_of`, `hnet.c` up to 512, `train.py --hidden` widens the start so it plays as
  before); run `h5` (384 units from `h4/final`, `out/selfplay/h5-run.sh`, 18 hours from 15:28 local). A play-out costs
  1.9× at 384 units, 3.4× at 512. `h5` judged (2026-12-07): +0.2 ± 0.8 / −0.3 ± 0.8 against `h4/final` alone, +0.2 ± 0.9
  looking ahead at half the calls: no gain. (2) run `h6` from the Ava replica (`out/selfplay/h6-run.sh`), 18 hours from
  18:25 local on 2026-12-07; the replica plays below HeartsNet 2 at home. `h6` judged: −0.5 / −0.4 ± 0.8 against `h4`.
- **Which inputs matter (2026-12-08):** removing each group from `h4` (2,000 games each): who has points, my hand,
  cards played, legal, the trick and its count carry the play (−8 to −17 first places); every new input alone ≈ 0, all
  of them together −1.2 ± 0.7.
- **Decision by decision (2026-12-08):** each arena play where a bot's card differs from HeartsNet 2's, played out twice
  from the real hands (HeartsNet 2 for every seat after). Per 100 games: Ava −1.0, Wren (v6) +4.0, Brooke (v3) +1.2,
  Heartthrob v2 (control: only the look-ahead's overrides) +1.3. Wren gains mostly mid and late hand and on leads,
  most per decision around the queen; it passes differently (same three cards 38% of the time). Proposed next: learn
  from Wren (read its better decisions; train on those where its card beats ours).
- **Next run queued (Harley, 2026-12-05):** `out/selfplay/h4-queue.sh` starts `h4` when `h3` ends: 18 hours from
  `h3/final` plus 119 new inputs (`network_features.RELATIVE` on: my cards against the cards still out, and the queen
  of spades; `--new-lr 1e-4`), the Ava replicas (`out/imitate/HEARTSNET-AVA`, `-AVA2`) four of the five frozen opponents, judged against
  HeartsNet 2. Why: Ava beats Heartthrob head to head (1,037 to 967) through the queen of spades, which Heartthrob
  keeps until it must lead it at the end of the hand; better passing, Expert passing and a queen look-ahead were
  all tested at home and gained nothing (study notes in the thread of 2026-12-05).
- **Heartthrob v3 live (entered by Harley 2026-12-09, 23:13 local):** `arena/out/network-2-search-3.wasm` (sha256 54f5fbd2…c3bc6a3, 8,998,261 bytes; the first 11.2 MB build was refused at upload, cause unknown (the limit is 16 MiB, `GET /api/rules-of-entry`); `build.py` now packs only the networks the kind reads): HeartsNet 2's
  look-ahead in every deal, plus leads and more deals from trick 8, made affordable by single-precision vector
  play-outs (fuel 2.5× less). +2.5 ± 0.7 / +2.9 ± 0.7 over v2 at home; 81% of a move's fuel at most on the arena's
  runner. Next
  candidates: the same on HeartsNet 4 (`network-4-search-3`, +3.5 ± 1.0 at home, build and fuel check pending; its
  `data/HEARTSNET-4` is still an untracked copy of `h4/final`). Context from the arena (2026-12-09): Wren is ISMCTS
  with several small networks; Ava v5 is score aware, better at stopping moons and now uses look-ahead fuel, so the
  Ava replicas understate it.
- **v3's first night (2026-12-10):** 1,844 games, 35.4% firsts, no forfeit; Wren 2650, Ava 2649, v3 2628.
- **What the hidden hands are worth, and guessing them better (2026-12-10):** more look-ahead adds nothing (2, 4 and 10
  times the budget: +0.5 ± 1.0, +0.5 ± 1.1, +0.4 ± 1.6), but seeing the real hands would give v3 +19.5 ± 4.3 first
  places per 100 against the Ava replicas. Measured on 300 arena games with Wren and Ava, as the log-chance given to the
  real holder of a card (games held out): v3's deals −0.880; nine weighted rules of thumb −0.870; the cards played read
  by HeartsNet 2 −0.829; the belief network −0.772. Harley's 0/1 model (a variable per card and player), solved exactly
  on 400 positions, agrees with `inference.py` on all 23,778 questions; the two certain facts left out (a heart led
  unbroken, a point card on the first trick) come up in under 1% of positions. A low spade led with the queen out: the
  leader holds the queen 17% of the time.
- **Heartthrob v4, `network-2-belief`, entered by Harley 2026-12-10, 15:20 local** (`players/belief.py`): v3 plus the belief network plus the reading of
  the cards played. Home, over v3, 3,000 new games each:
  +6.5 ± 1.6 first places per 100 against the Ava replicas, +8.0 ± 1.7 against three HeartsNet 2.
  Fuel on the arena's runner, 36 games: at most 70% of a move's and 87% of a hand's, no forfeit. `arena/out/network-2-belief.wasm`,
  10,955,225 bytes, sha256 1382fa31…608c (copy in ~/Downloads/heartthrob-v4.wasm); same cards as at home (`check.py`). To train the belief network
  again: `selfplay/belief.py` (data in `out/belief/`, about an hour). A larger one, on more games, is in v5 below.
  Not tried yet: the reading with HeartsNet 4.
- **Expert v3, entered by Harley as Graybeard v2 (2026-12-11, 11:01 local):** `make_bot("expert-v3")`, `arena/out/expert-v3.wasm`
  (8,267,306 bytes, sha256 c99b45629a3f48788b7104e141600cb7e439e9749371dbce3d711e1f0a828165; copy in ~/Downloads/graybeard-v2.wasm), same cards as at home (`check.py`). What it
  is: CHANGELOG and the head of `expert-v3.rules`. How it was found: judged against HeartsNet 2's choices from the real
  hands, v2 lost 8.3 points a game on leads, 6.7 following, 3.8 discarding. Rules that weigh a card's facts with fitted
  weights gained about 3 first places per 100; exact search of the last five tricks alone, 1 to 2; playing each card
  out by plain rules, 6 to 8; the pass played out, 4 to 7 more. More deals, a fitted play-out policy that agrees with
  HeartsNet 2 on 62% of cards, and weights taken from HeartsNet 2's judgement gained nothing on top, so nothing in v3
  comes from a network. Without the evidence rules it gains 1 to 3 less. It needs `_hrules` on PYTHONPATH for
  thousands of games, as below.
- **Graybeard v3 and v4 (2026-12-12/13):** v3 = `expert-v4` (plays out deals by the score sheet's chance of finishing
  first, `data/SCORESHEET.json` from `arena/score_sheet.py`), v4 = `expert-v7` (200 imagined deals a card), both entered
  by Harley. v4 settled at 2482 ± 46 (7th), level with v3. Shelved with no gain: `expert-v5` (moon spotting),
  `expert-v6` (network-taught tie-breaks), deal spending, `MyMoonPlan`. Harley and Claude agree (2026-12-14) that more
  rule refinement is not worth a Graybeard v5: the learned bots fill the top five.
  Tried all the same on 2026-12-15 (Harley): evidence refitted on 79,610 games about +0.5 ± 0.6, twice the deals
  −0.2 ± 1.0 (CHANGELOG); Graybeard stays at v4 unless Harley decides otherwise.
- **Arena scheduling (Philippe, 2026-12-14):** the arena plays a bot only until its rating is settled ("Resting"); a new
  entry starts games again.
- **Heartthrob, playing for first (2026-12-13/14):** `train.py --first-scale 4`, run `out/selfplay/f1`, gave HeartsNet 5
  (+1.1 / +1.5 alone over HeartsNet 4), but inside the guessing look-ahead (`network-5-belief`) it is level with
  Heartthrob v4 at equal fuel. Heartthrob v4 stays. A deeper search (my later cards searched inside each play-out; opponents drawing from the network's chances) gained nothing at home even unlimited (CHANGELOG, 2026-12-15; patch in `out/selfplay/deeper-search.patch`). The lever was the guess at the hidden hands: see v5.
- **Heartthrob v5, `network-2-belief-3`, entered by Harley 2026-12-15, 15:45 local** (sha256 fe9527d2…240d; copy in
  ~/Downloads/heartthrob-v5.wasm): v4 with a bigger belief network
  (`data/BELIEF-3`, trained on 79,610 arena games) and its leads searched from trick 3. Over v4 at home: +2.7 ± 1.3 (Ava
  replicas), +5.4 ± 1.3 (three HeartsNet 2). `arena/out/network-2-belief-3.wasm`, 14.1 MB (the arena takes 16); at most
  80% of a hand's fuel. Not kept: searching tricks 1-2, and a taught pass (`out/selfplay/passing.py`, labels in
  `out/passing/`, local). Not tried: using the 20% of fuel still free, and reading the cards with another network.
- **Heartthrob v6, `network-2-belief-5` (2026-12-17), ready for Harley to upload:** v5 with a belief network taught
  further on 120,000 home games with the real Ava v5 and Wren v6 (`data/BELIEF-5`); about +1.3 ± 1.0 over v5. More games
  no longer help, and teaching the playing network from the search didn't either (CHANGELOG).
- **Heartthrob v7, `network-2-rivals` (2026-12-23), live at the arena until 2026-12-25** (`arena/out/heartthrob-v7.wasm`, sha256
  1d8811d8…d5b7; 1st at 2721 ± 57 after 2,146 games on 2026-12-24): v6 with copies of Wren v9, Ava v11 and Deep-CFR, which it recognises from the cards they played and imagines
  as themselves; it also plays the arena's variants. +3 first places in 100 over v6 when its copies match the bots, about
  +1 (within chance) when they are a version off, nothing against others (CHANGELOG). So the copies want teaching again
  when those bots change: `out/heartthrob-v7-training/` (local; `clonedata.py`, `clone3.py`, `quant.py`), from the newest games
  of `arena/collect.py --bot`. Fuel: `drive.py` and `fuel3.py` there, on fixed seeds.
- **Heartthrob v8, `network-2-bolder` (2026-12-25), live at the arena since that evening** (`arena/out/heartthrob-v8.wasm`,
  sha256 fd68ef35…): v7, but in a deal it begins with less than 22% chance of finishing first, a network trained for first
  place alone plays our seat. +1.65 ± 1.48 first places in 100 over v7. **v9 (2026-12-26)** is the same kind with the
  corrected look-ahead, +0.95 ± 0.65 over v8 (`arena/out/heartthrob-v9.wasm`, sha256 9c24f7f2…), ready for Harley to upload.
  Shooting more often from behind was tried a dozen ways and gained nothing (CHANGELOG, 2026-12-26). The network's file is made by
  `quant2.py` in `out/heartthrob-v7-training/` (local).
- **Shared bots (2026-12-15):** authors can share a version's module; Harley shared Heartthrob v5, Narcissus v1 and
  Graybeard v4. The arena's guide lets others play, train against, take apart and imitate a shared bot, never pass it on
  or enter it, so modules stay out of the repository. Wren v6 is in `arena/out/wren-v6.wasm` (local); the adapter that
  seats it at our own table is `out/belief/rules-fit/wrenbot.py` and `wrentable.py` (local; it needs a container named
  `wrenbox` holding the module compiled by wasmtime). Results in the CHANGELOG. Ava v5 likewise: `arena/out/ava-v5.wasm`, class `Ava`; both modules are kept in `out/shared/`.
- **Arena memory:** a program has 64 MiB (`budget.json`, `memory_pages` 1024); a crash at INIT with `MemoryError` is
  that. Networks keep no Python copy unless it is read.
- **Testing at home with the C routines:** compile `arena/hnet.c` (and `arena/hrules.c`, as
  `_hrules`) for the local Python with `-ffp-contract=off` and put it on `PYTHONPATH` as `_hnet`; `Weights` uses it when it can import it (`.venv` does not have it; a look-ahead game without it takes minutes instead of a second). `tests/test_search.py` builds its own and expects none on `PYTHONPATH`. Without it, the search is too slow for
  thousands of games.

## In progress (2026-12-08): what Ava, Wren and Brooke do better than Heartthrob

- **Study:** `arena/ava.py <bot> --version N` (needs `_hnet` on `PYTHONPATH`; the games from `arena/collect.py`, which
  stay local) puts each of a bot's arena decisions to HeartsNet 2 and plays both choices out where they differ;
  `arena/ava.py rows.jsonl.gz` reports. Results in `docs/design/arena-ava-study.md` §6: Ava no edge, Wren +2.6 ± 1.1
  first places per 100 games (following, leading), Brooke within chance; all three lead better from trick 8 on.
- **Remedy tried:** `arena/lateleads.py`, the look-ahead on late leads in every hand: +0.9 ± 0.8 over 8,000 games;
  other settings not run, the arena's allowance not measured.
- **Only on the MacBook Pro (2026-12-08):** the input-sensitivity study and the Ava replica, not yet
  committed; the learning runs continue there.

## In progress (2026-11-19): one Medley at several tables — deployed; Maiko findings

- **Proved on 2026-11-18:** `tests/courier/tables.lisp` with 1, 2, 4 and 8 web visitors at once
  (12 of 12 each, no call refused, no stand-in move); `tests/run-resident.sh` (14 of 14, and the web
  visitor's checks); `tests/run-all.sh` (all green but `netguide`'s 5,000-character pipe line,
  which fails only with sixteen Medleys running at once and passes alone); `backend/tests` 126,
  frontend 105.
- **Time of a deal** at the 1986 table's 2-second trick pause: 26 s with one game, 27 with two, 28
  with four, 31 with eight. The game on show sets the pace and the others barely slow it, so the
  planned fallback (a Courier stream per table) is not needed. The resident pauses 1 s: about 16 s.
- **Fixed on the way:** the Expert's Thoughts window is its own prompt window, and Medley's
  `GETPROMPTWINDOW` re-attached a closed one to itself ("Attempt to create a loop in window
  attachment"), so calls for games not on show were refused (`playhearts.lisp` advice); `CLEARW`
  on a quiet window is skipped (`hcourier.lisp`); `NP.Think` drew though its game was quiet.
- **Deployed** by Harley on 2026-11-18. **Not proved:** a person clicking a tab on the control
  screen (VNC input injected from here does not reach Medley); Harley clicks one once.
- **Maiko findings, 2026-11-19:** why `(RESTART.ETHER)` can't rejoin the hub (a Maiko bug,
  MEDLEY-ISSUES M12, one-line fix proved with `tests/run-rejoin.sh` on a patched emulator) and why
  the cmake build crashed (a typo in Maiko's `CMakeLists.txt`, M13). Decided 2026-11-26: we run no
  patched emulator of our own; M12 is fixed upstream (Interlisp/medley#2821; M13 is #2820, both
  opened by Harley on 2026-11-27). `tests/run-rejoin.sh` and
  `tests/courier/rejoin.lisp` are kept, not committed (code: Harley's word), to check that fix when
  it lands; then the resident and players' Medleys can call `(RESTART.ETHER)` instead of restarting.
- **Stopping a Medley (2026-12-04):** LOGOUT, then `kill -KILL`, never a plain `kill`/`pkill`. Maiko answers
  SIGTERM by entering URaid, which with no terminal spins at 100% CPU for ever (MEDLEY-ISSUES M14; reported upstream
  as Interlisp/medley#2826 on 2026-12-04; fix tested locally, `docs/maiko-uraid-eof.patch`).
- **Maiko's own tests (2026-12-04):** a separate public repository, github.com/athena-ceo/maiko-tests
  (`~/Development/maiko-tests`, written by an AI, not reviewed test by test, MIT), runs any Maiko build headless and checks it
  as a program; the plan is `docs/design/maiko-test-suite.md`. Step 1 (14 tests) is published: on Medley 260810
  only #2826 and #2821 fail. #2821 shows only through a proxy (Docker's port forwarding), which is why we saw it
  in Docker.
  Step 2 is published too: the Medley project's 84 opcode tests (fetched from Interlisp/test at run time, never
  copied: no licence) pass 81, the 3 others failing since 2022. Next in the plan: the comparison corpus.
- **A rule learned:** a field of a record declared in `hcourier.lisp` must be fetched as
  `(fetch (HCGAME Winners) of Game)`: HEARTS has records with the same field names (`Game` has
  `Winners`), and the short form fails with "fetch is an undefined function".
- **Decided by Harley on 2026-11-15:** several tables on one Medley, not a pool of Medleys; a
  tabbed way to choose the table on the resident's screen, bringing its players' Thoughts windows
  with it; the same 2-minute rule for a table still waiting for players.

## Direction since 2026-11-14

**The 1986 port is finished and kept as it is** (Harley, 2026-11-14): git tag `revival-1986`. From
here the product is improved without having to stay an update of 1986. `transcription/` stays
faithful as before, and the 1986 distribution in `dist/` keeps working.

**Online, everyone meets at the house's tables, over Courier** (built 2026-11-14, on Nick Briggs's
advice to use Medley's own Courier packages in place of `HNET`'s relay and its remote evaluation):

- **The house is the Python platform.** Its backend runs a NetHub and speaks XNS on it
  (`backend/hearts/xns.py`, `backend/hearts/courier.py`). A Medley's players sit at its tables
  through two Courier programs, `HEARTSHOUSE` and `HEARTSPLAYERS` (`medley/hcourier.lisp`, on the
  stock `COURIERSERVE`): typed calls, nothing evaluated. People in a browser sit at the same tables.
- **The protocol is new** (ARCHITECTURE §4.2): every event to every seat that may see it, and
  requests that carry the legal cards. The 1986 players are behind an adapter in `hcourier.lisp`.
- **The resident Medley offers its players to the house**, so a person in a browser can play the
  1986 Expert as it runs on Medley. PlayHearts' online seat opens a table at the house.
- **The resident's players are held only while someone is at their table** (Harley, 2026-11-15):
  a browser with the table open in the last 2 minutes (`HEARTS_MEDLEY_HOLD`), or a Medley that sat
  its own players. Otherwise they go home and are offered again; the game is kept for a person to
  come back to, with stand-ins, and ends (`abandoned`) if no one can. A table still waiting for
  players gives them back too, as open seats. `backend/tests/test_presence.py`.
- **Proved:** `backend/tests/test_courier.py`; `tests/run-courier.sh` (a headless Medley's players,
  a game to 100); `tests/run-resident.sh` (a web visitor and a PlayHearts Medley against the
  resident's players); and the same game from the emulator built on an Apple Silicon Mac.
- **The released emulators have no NetHub support.** `docker/Dockerfile` rebuilds Maiko with it for
  the images, and `./hearts.sh maiko-nethub` beside a local Medley release. Until the Medley
  project ships it, every Medley user who wants to play online builds one.
- **Not done:** a person playing from a Medley on a real screen; encryption on the NetHub; more
  than one game at a time on one Medley. The limits are listed in `TODO.md`.
- **Next, to plan with Harley (his message of 2026-11-14):** redesign the Medley players for the
  new protocol, fix obvious bugs, improve the rules, and improve the screens of the game, the
  human player and the computer players.
- **The 1986 way is retired** (Harley, 2026-11-14: one live version, the improved one). `HNET`, its
  relay and their tests are gone from `main` and kept at tag `revival-1986`.

## TL;DR

The **entire HEARTS system — including the KEE Expert player — runs on current Medley
Interlisp.** Clown, Conservative and Human players play on the Aug-2026 release (260810) over X11
on macOS. The **Expert** (Phase 2b) runs its *original* 1986 code and all 97 *original* rules on
**KEELOOPS**, a small KEE compatibility layer built on Xerox LOOPS; it passes, plays, models its
opponents with certainty factors, and switches between minimizing, shooting and eclipsing. It is
verified in the **headless Docker Medley** ([docker/](docker/)): full four-Expert and Expert-vs-
Conservative games (every play legal, no rule errors), and a replay of the 1986 overview's worked
examples that reproduces the paper's rule firings and certainty factors. It has not yet been
played interactively on the Mac.

The network game runs too: see "Direction since 2026-11-14" above. A modern Common Lisp
port is a future phase.

See it in action: [docs/hearts-game.png](docs/hearts-game.png).

---

## Current state

| Piece | Status |
|---|---|
| Transcription of the 1986 listing | ✅ complete, balance-checked ([transcription/](transcription/)) |
| Architecture spec | ✅ [ARCHITECTURE.md](ARCHITECTURE.md) |
| Loads on Medley | ✅ `(FILESLOAD CLIPBOARD ACTIVEREGIONS HEARTS)` clean on 260810/X11 |
| **Clown** player | ✅ plays |
| **Conservative** player | ✅ plays (one fixed *minimizing* strategy in Lisp; non-adaptive) |
| **Human** player | ✅ plays — name prompt, hand window, cards chosen by clicking |
| Card artwork (suit pips) | ✅ recovered & rendering ([tools/readbitmap-decode.py](tools/readbitmap-decode.py)) |
| ACTIVEREGIONS (clickable regions) | ✅ reimplemented ([medley/activeregions.lisp](medley/activeregions.lisp)) |
| Host clipboard / keyboard / SEdit | ✅ working on **X11** (not SDL — see MEDLEY-ISSUES) |
| Distribution package | ✅ [dist/](dist/) — `ACTIVEREGIONS` + `HEARTS` + `KEELOOPS` + `EXPERT` + README (fresh-image `FILESLOAD` fixed: HEARTS-BUGS H4) |
| **KEE Expert** player | ✅ runs headlessly — original `EP.*` code + 97 original rules on KEELOOPS/LOOPS ([medley/keeloops.lisp](medley/keeloops.lisp), [medley/expert-kb.lisp](medley/expert-kb.lisp)); tests in [tests/](tests/). Not yet tried interactively on the Mac. |
| Headless test Medley | ✅ [docker/](docker/) + [tools/medley-headless](tools/medley-headless) |
| **Neural network player** (`NP`, 2026) | ✅ runs in pure Lisp; beat the Expert by 3.09 points per deal on 2,800 held-out deals ([docs/benchmarks/](docs/benchmarks/README.md)). See "Benchmarks, rule experiments and the neural network" below. Not yet tried on the Mac. |
| **LLM player** (`LP`, 2026) | 🟡 complete games pass on a stub and through the real SDK against a mock server ([tests/llmplayer.lisp](tests/llmplayer.lisp)), and a short game has run against the real API on Haiku. See "The LLM player" below for what has not been run. |
| Online play | ✅ at the house's tables, over Courier on its NetHub (`HCOURIER`). See "Direction since 2026-11-14". |
| Modern CL / Python ports | 🔜 planned (Phases 3–4) |

Original 1986 bugs found and fixed, plus every revival patch, are in [HEARTS-BUGS.md](HEARTS-BUGS.md).
Every Medley/Maiko issue hit (and how it resolved) is in [MEDLEY-ISSUES.md](MEDLEY-ISSUES.md). The
narrative of the whole revival is [REVIVAL-LOG.md](REVIVAL-LOG.md).

---

## How to run it (the working setup)

Environment on this machine: repo at `~/Development/hearts`, Medley at `~/medley-260810` (note the
**space-free path** — the launcher breaks on spaces, MEDLEY-ISSUES M7), files loaded from the
connected dir `~/il`.

```bash
./hearts.sh medley        # copies dist/ to ~/il, then: open -a XQuartz; OSTYPE=darwin ./medley --apps --interlisp --noscroll
```

`./hearts.sh help` lists the rest: the web platform, the resident Medley, the NetHub emulator
(`maiko-nethub`) and the headless tests (`medley-test`).

Then, in the Interlisp Exec:

```
(FILESLOAD CLIPBOARD ACTIVEREGIONS HEARTS)
(LHearts '(HP CP CP CP))
```

For the **Expert**, also load `EXPERT` (after HEARTS) — it needs LOOPS, which isn't in the Medley
release: `git clone https://github.com/Interlisp/loops ~/medley-260810/loops` once, and EXPERT loads
it itself (or set `LOOPSDIR`). Then e.g. `(LHearts '(HP EP EP CP) T)` — `T` = open hands, so each
Expert's window narrates its strategy and reasons.

The friendlier front door is **`(FILESLOAD PLAYHEARTS)` then `(PlayHearts)`**
([medley/playhearts.lisp](medley/playhearts.lisp), built into `dist/PLAYHEARTS`): menus for the
players and options, a Start Game / Setup… / Tidy / Exit menu bar on the card table, the players' windows laid out around it (`PH.Tidy`; it advises `GETBOXREGION`, active only while `PH.Placing` is bound), games in their own
process, and Exit closes every Hearts window; closed-hand Experts narrate in their own
"Thoughts of …" windows. It only adds `PH.*` functions plus two pieces of *advice* (not
redefinitions) that act only on those Thoughts windows — `Open.RemakeWindow` draws no cards there,
`Open.Print` starts each message on a new line; `(UNADVISE 'Open.RemakeWindow)` /
`(UNADVISE 'Open.Print)` remove them. The 1986 `LHearts` (which starts at once and loops until
Ctrl-E) and all 1986 definitions are untouched.

Full setup (XQuartz tuning, leave-X-running, auto-load via `rem.cm`, quit with `(LOGOUT)` /
`pkill ldex`) is in [medley/MEDLEY-SETUP-NOTES.md](medley/MEDLEY-SETUP-NOTES.md) §1a. How to play is
in [USER-MANUAL.md](USER-MANUAL.md); first-time-on-Medley steps are in [dist/README.md](dist/README.md).

**Use X11, not SDL.** The SDL backend (`--maikoprog ldesdl`) gives a native window with no XQuartz
and the game plays, but on the current build it has no clipboard, an incomplete keyboard map, and
SEdit wedges. X11 has all three. (Root causes: MEDLEY-ISSUES M2/M3/M8.)

---

## The LLM player

[medley/llmplayer.lisp](medley/llmplayer.lisp) (built into `dist/LLMPLAYER`) is a `Type=Lisp` player
like the Conservative, so the core is untouched: one piece of advice on `H.MakePlayer` adds the seat
code `LP`. For each decision it writes what its seat knows to a JSON file and runs
[medley/llm_player.py](medley/llm_player.py), which calls the API and prints one S-expression line.
The helper adds the bookkeeping (points so far, unseen cards, known voids) and asks for structured
output. The model's plan is carried from move to move within a deal. How to use it and what it costs:
[USER-MANUAL.md](USER-MANUAL.md).

Design choices worth keeping:

- **Requests go through a file,** because long stdin writes lose bytes (MEDLEY-ISSUES M10).
- **Lisp validates every answer** against `H.GetLegals`, because the game loop doesn't, and falls back
  to a safe card rather than ever stopping the game.
- **Two API paths in the helper, chosen by `LP.Provider`:** `anthropic` (Messages API, adaptive
  thinking, effort) and `openai` (Chat Completions). The second is deliberately forgiving because
  servers vary: it sends no token limit or effort, retries once without `response_format` on a 400,
  and reads JSON out of `<think>` reasoning or a code fence.
- **The output schema is fixed** (all 52 cards) rather than narrowed to each decision's legal cards,
  because every new schema pays a compile on first use. An illegal answer gets one retry.
- **[tests/check_llm_log.py](tests/check_llm_log.py) lists the allowed request fields exactly,** to
  guard against leaking another seat's cards. Adding a field means editing that list deliberately.

Refusal fallback (`fallbacks: "default"`) is on for the models that accept it. The real API has
been called once in a short game (2026-11-05, `claude-haiku-5-5`, low effort, one deal to a 10-point
limit): 10 calls, no fallbacks, 27,065 input and 6,632 output tokens, about $0.006, and 5 seconds a
move on average (12 at most). The OpenAI path has played the same short game on a real server, local
Ollama 0.6.0 with `mistral:latest` (12 calls, no fallbacks), and passed `tests/real_api_check.py` with
`gemma2:latest`. Not yet done: anything on OpenAI's own API or a hosted OpenAI-compatible service, a
game on the Mac, a game on Opus, a full game to 100, and any measurement of how well it plays.

**Testing against the real API.** Two checks spend real money and stay out of `tests/run-all.sh`.
Both default to `claude-haiku-5-5` at low effort. Keep the key in a private file outside the repo
and pass it on the command line of the one command that needs it:

```bash
ANTHROPIC_API_KEY="$(cat ~/.config/hearts/anthropic-key)" python3 tests/real_api_check.py
```

```bash
ANTHROPIC_API_KEY="$(cat ~/.config/hearts/anthropic-key)" tools/medley-headless --timeout 900 tests/llm-real-game.lisp
```

The first asks for one play and one pass, with no Medley. The second plays a short game in headless
Medley, with the model's reasoning in `out/llm-real-game.jsonl`. `tools/medley-headless` also passes
`ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `LP_PROVIDER` and
`LP_MODEL` through.

For the OpenAI path, a local Ollama is a free real server. Inside Docker its address is
`host.docker.internal` rather than `127.0.0.1`:

```bash
OPENAI_BASE_URL=http://127.0.0.1:11434/v1 python3 tests/real_api_check.py --provider openai --model mistral:latest
```

```bash
LP_PROVIDER=openai LP_MODEL=mistral:latest OPENAI_BASE_URL=http://host.docker.internal:11434/v1 tools/medley-headless --timeout 900 tests/llm-real-game.lisp
```

In Claude Code, use this form rather than setting the key in `env` in `settings.json`, or exporting
it in the shell Claude Code starts from: Claude Code reads `ANTHROPIC_API_KEY` and
`ANTHROPIC_BASE_URL` for its own API calls too. Don't paste the key into chat.

---

## Benchmarks, rule experiments and the neural network

**The benchmark** ([bench/](bench/)): `bench/run.py` plays one player in seat 1 against three Experts, on
fixed deals ([bench/deals.lisp](bench/deals.lisp), 6,000 shuffles, from `bench/make_deals.py`), in one long
game with the over score out of reach and the table's trick pause off. `bench/report.py` writes
[docs/benchmarks/](docs/benchmarks/); `bench/compare.py` compares variants by points and by margin (points
minus the average of the other three). The Expert is deterministic on fixed deals: an unchanged run
matched on all 1,000 deals, so only deals a change actually touches differ, which makes rule tests sensitive.

Deals are split so results stay honest: 1-200 are the pilot, 201-1200 are for trying things,
1201-2000 and 2001-4000 are held out for a final test of a candidate, once. `x-combo` and the network have used
those. 4001-6000 tested `x-sr-combo`, `x-sr-plus`, `x-combo` and the network, so a new candidate needs fresh deals.

**Rule experiments** ([bench/rules/](bench/rules/)): each `x-*.lisp` gives seat 1 alone its own rules or
thresholds (`bench/rules/epx.lisp`), leaving the 1986 rule base and the other Experts untouched. `x-combo`
(no setting out to shoot, no eclipsing, more spade protection, play high when you must win anyway) scored
-1.21 of margin on the training deals, then -0.46 on 800 unseen deals and -0.79 on 2,000 fresh ones, -0.70
over both. The shooting threshold of 15 comes from one example player in the 1986 overview, and applying it
to every Expert is our assumption, so that gain may partly reflect our reconstruction.

**The network** ([selfplay/](selfplay/)):

- `hearts_sim.py` is a fast loop of deals and of whole std-1 games on the backend's own rules
  (`hearts/rules.py`). `test_sim.py` replays real Medley logs through it, so a rule mismatch fails loudly. It
  needs benchmark logs in `out/bench/`.
- `backend/hearts/players/network_features.py` turns a request into 520 numbers, for training and play alike
  (the copy `selfplay/features.py` is gone): HeartsNet reads the first 512, HeartsNet 2 also the game's score
  before the deal. `Network` reads a file of either size.
- `train.py` (since 2026-11-30) trains HeartsNet 2 by self-play with PPO on whole games to 100 under std-1,
  starting from HeartsNet's weights, in a local virtual environment (`python3 -m venv selfplay/.venv`, then
  `pip install numpy torch`); the plan and results are in
  [docs/design/heartsnet-2.md](docs/design/heartsnet-2.md). It writes HeartsNet-format files, which
  `arena/compare.py net:PATH` seats. The 1986 single-deal trainer that made HeartsNet, and `overnight.py`, are in
  git history before that date.
- `nn_helper.py` plays a network through the LLM player's seat, in pure Python, to test it against the
  real Expert before any Lisp is involved: `python3 bench/run.py nn:out/selfplay/a/best.json`.
- `export_lisp.py` writes the weights for [medley/nnplayer.lisp](medley/nnplayer.lisp), seat `NP`, which
  needs nothing outside Medley: `python3 bench/run.py np:PATH`. `NP.Features` must stay the exact twin of
  the first 512 inputs of `network_features.py`. To check them, play the same deals both ways and compare `deals.jsonl`: on 300 deals every
  score matched. A move takes about 10 ms because `NP.Layer` and `NP.Scores` are compiled when the file loads.
  Layers are arrays of raw float blocks because `\ALLOCBLOCK` rows read straight off the file with `\BINS`.
- `dist/HEARTSNET` is seed `a`, `out/selfplay/a/final.json`, after 10 hours of training. It scored -3.09 points
  per deal against the Expert (-3.55 to -2.65) on the 2,800 held-out deals, in pure Lisp, so those deals are now
  spent for this network. A new candidate needs fresh deals: raise `COUNT` in `bench/make_deals.py`, which keeps
  the earlier deals as they are. The results and their limits are in
  [docs/benchmarks/README.md](docs/benchmarks/README.md).

**Comparing the two** ([docs/benchmarks/differential.md](docs/benchmarks/differential.md)):

- `bench/diff_positions.py` asks a network about each position in a traced Expert game. `bench/diff_shooting.py` and
  `bench/mine_rules.py` describe the differences, `bench/moon_stats.py` pairs traced games, and
  `bench/void_leads.py` relates leads to what propagation knows.
- `bench/rules/hy.lisp` is a hybrid seat: the Expert, playing the network's card for chosen kinds of decision, through
  `x-hy-*.lisp`. `x-hy-all` must score exactly as the network does.
- `bench/rules/pr.lisp` is constraint propagation in Lisp, the method in section 3.4 of the 1986 report.
  `bench/propagate.py` is the Python version (a linear program) and `backend/hearts/players/expert/knowledge.py` the closed form both use. To check them, run `x-pr-check`
  with `--trace`, then `bench/propagate_check.py`. It needs every seat to be an Expert.
- `x-sr-*.lisp`, `x-pr-*.lisp` and `x-or-voids.lisp` are the rules tried. `selfplay/.venv` also needs `scikit-learn` for
  `bench/mine_rules.py`.

**A Python version** is proposed in [docs/design/python-platform.md](docs/design/python-platform.md), with
[mockups](docs/design/mockups/index.html). Nothing is built yet.

---

## The Python platform

`backend/hearts` (game, bots, tables, web), `backend/rulebook` (the rule language), `frontend/` (React), run with
`hearts.sh`. Conventions follow the sibling repos advent, xcape and golden-path. Design: `docs/design/python-platform.md`;
backlog: `TODO.md`.

- **Tests:** `.venv/bin/python -m pytest backend/tests -q`, `cd frontend && npm test && npm run build`.
- **The Expert:** `players/expert/expert.rules` is the rules, `vocabulary.py` is what they can say, `player.py` is the EP.*
  handlers. Change behaviour in a variant, in `variants/`, as `x-sr-plus.rules` does, and leave `expert.rules` as 1986.
- **The proof it is the 1986 Expert:** `python3 bench/run.py --run conform --deals 6000 --trace expert conservative-table
  mixed-table`, then `.venv/bin/python scripts/medley_conformance.py out/bench/conform/expert`. Exit 0 means no mismatch in
  cards, passes, reasons, scores or rules fired. Fixtures cut from these runs keep the check in CI without Medley.
- **Not proven by running:** `ote.dump.non.point`, `pass.any.non.winner` and `pass.lowest` never fire, in Medley or here,
  so their conditions are checked by reading only. `elead.lead.h`, `highest.pick` and `pass.loser.h` fire only in the
  stress runs. Personalities are the revival's reconstruction, so this is a match with the revival, not with 1986.
- **Known differences from Medley:** a shooter passing with only spades left raises `Shouldnt` where Medley opens a break
  window. Game winners are the seats with the lowest total, not the odd list `Game.Winner` builds.
- **Not done:** real deployment; a real touch drag on a device; a full game to 100 in a browser.

## How to rebuild the loadable files

The loadable `HEARTS` is **generated** from the faithful transcription — never hand-edit it. Edit the
source, then rebuild:

```bash
cd ~/Development/hearts
python3 medley/build-loadfile.py          # writes medley/HEARTS (dev) + dist/HEARTS + dist/ACTIVEREGIONS
python3 medley/build_expert.py            # writes medley/EXPERT (dev) + dist/EXPERT + dist/KEELOOPS
cp dist/HEARTS dist/ACTIVEREGIONS dist/KEELOOPS dist/EXPERT dist/PLAYHEARTS dist/LLMPLAYER dist/llm_player.py ~/il/    # stage where Medley loads them
```

Then reload in Medley (`(FILESLOAD ACTIVEREGIONS HEARTS)`), or relaunch.

- **Source of truth:** [transcription/hearts-core.lisp](transcription/hearts-core.lisp) (assembled
  from [transcription/parts/](transcription/parts/)) + [medley/activeregions.lisp](medley/activeregions.lisp).
- **Build script:** [medley/build-loadfile.py](medley/build-loadfile.py) — does mechanical transforms
  (`←`→`_`, strip our annotations, stub the lost icon bitmaps) and injects **documented revival
  patches** (missing definitions + original-bug fixes). It emits two builds: `medley/HEARTS`
  (self-contained, ACTIVEREGIONS inlined — handy for one-file dev loads) and `dist/` (two files:
  `HEARTS` `(FILESLOAD ACTIVEREGIONS)`s the separate module — the community distribution).
- **Sanity tools:** [tools/interlisp-balance.py](tools/interlisp-balance.py) (whole-file bracket
  balance) and [tools/interlisp-lint.py](tools/interlisp-lint.py) (per-top-level-form, catches
  super-bracket slips that mask each other).

---
- **Expert:** [medley/build_expert.py](medley/build_expert.py) reads the two KEE transcriptions
  (re-splicing the rules page that was bound into the EXPERT listing), applies revival patches
  K0–K16, re-emits the rules as `KEE.DEFRULE` data, and checks every definition's structure
  (including `LET`s closed too early — the class of OCR slip bracket linters can't see).
  Hand-written sources: [medley/keeloops.lisp](medley/keeloops.lisp) (KEE on LOOPS + the rule
  interpreter) and [medley/expert-kb.lisp](medley/expert-kb.lisp) (the reconstructed KB).

## How to test (headless Medley in Docker)

```bash
tools/medley-headless --build                                   # once
tools/medley-headless tests/smoke.lisp                          # harness self-test
tools/medley-headless --loops tests/expert-load.lisp            # KB wiring, pass/pass-in
tools/medley-headless --loops tests/expert-examples.lisp        # the 1986 worked examples
tools/medley-headless --loops tests/playhearts.lisp             # the PlayHearts front end
tools/medley-headless --loops --timeout 1500 tests/expert-game.lisp   # two full games (~12 min)
tools/medley-headless --timeout 900 tests/llmplayer.lisp        # the LLM player: stub + mock API, no key needed
python3 tests/test_llm_player.py                                # its Python helper, on your own SDK
tools/medley-headless --timeout 900 tests/nnplayer.lisp         # the neural network player, in pure Lisp
python3 selfplay/test_sim.py                                    # the simulator, against real Medley logs
python3 tests/real_api_check.py                                 # the real API: costs money, needs a key (see "The LLM player")
tests/courier/run.sh                                            # two Medleys call each other over Courier (stock packages)
tests/run-courier.sh                                            # HEARTS over Courier: a Medley's players at the house
tests/run-resident.sh                                           # the house and the resident, with a web visitor and a Medley visitor
tests/run-all.sh                                                # everything, with a summary
tools/medley-headless --loops --timeout 2700 tests/expert-soak.lisp  # 3 more games, rare-situation hunt
```

Scripts are Interlisp forms; `HT.CHECK` gives PASS/FAIL lines, `HT.SNAP` screenshots the virtual
display. Output in `out/medley/`. Details and the Medley automation traps it works around:
[docker/README.md](docker/README.md).

**Python dependencies are not locked** (`backend/pyproject.toml` gives lower bounds), so CI and a fresh Docker
image install the newest releases. On 2026-12-04 `opentelemetry-api` 1.46.0 broke FastAPI's telemetry and every
request answered 500; it is capped below 1.46 until FastAPI follows. A red CI on a push that changed no code is
usually this: compare the versions installed by the last green run and the red one.


## Conventions (please keep these)

1. **Faithful transcription stays faithful.** [transcription/](transcription/) matches the 1986 paper
   listing, warts (original bugs, OCR-verified `[`/`(`) and all. Fixes and reconstructions go in
   `build-loadfile.py` as labeled revival patches — never by editing the master. This keeps "what
   they wrote" separate from "what we changed to run it."
2. **Two bug trackers, by audience.** [HEARTS-BUGS.md](HEARTS-BUGS.md) = HEARTS's own bugs (for us);
   [MEDLEY-ISSUES.md](MEDLEY-ISSUES.md) = Medley/Maiko upstream issues (for the Interlisp community).
3. **Verify OCR against the scans.** For any `[`/`(` or packed-bitmap question, the 300-DPI scan is
   ground truth (`pdftoppm -r 300` + a tight crop). Don't guess.
4. **Interlisp is case-sensitive.** `LHearts` ≠ `LHEARTS`. Watch this in both the code and when
   reaching HEARTS symbols from a Common Lisp exec (`IL::|LHearts|`).
5. **Commit messages** end with the `Co-Authored-By` trailer; keep the trackers/docs updated in the
   same commit as the change they describe.
6. **Write Interlisp as Interlisp** (Harley, 2026-11-14). New Lisp uses the iterative statement
   (`for … collect`, `bind … while`, `until`, `thereis`, `always`), `if … then … else`, records
   (`create`, `fetch`, `replace`) and `LET`, not a `PROG` with labels and `GO`. A `PROG` loop is for
   the rare case nothing else expresses. Older code of ours has such loops: rewrite them when
   touching them.
   Write Interlisp, not Common Lisp (Harley, 2026-11-18): `NLSETQ`/`ERSETQ` to catch an error
   and `ERRORMESS` to word it (Medley has no `ERRORN` any more), `RESETLST`/`RESETSAVE` to clean
   up, a `LET` with `(DECLARE (SPECVARS …))` to bind special variables, `READ` from an
   `OPENSTRINGSTREAM`, `ADDTOVAR GLOBALVARS`. Common Lisp only where Interlisp has no form, with
   a comment saying so: packages (`CL:FIND-PACKAGE`, `*PACKAGE*`), and `CL:COMPILE`, because
   Interlisp's `COMPILE` asks its questions at the terminal.
7. **`HT.CHECK` with an expected value of NIL checks only that the form is true.** To check for
   NIL, wrap both: `(HT.CHECK "…" (LIST form) (QUOTE (NIL)))`. A check written the first way passed
   while the call it tested was failing (2026-11-14).
8. **`medley/hcourier.lisp` and `backend/hearts/courier.py` define the same two Courier programs.**
   Change the numbers, procedures and types in both, and run `tests/run-courier.sh`.
9. **On Medley, build the Medley way** (Harley, 2026-11-18, after the relay, a child process started
   with `CREATE-PROCESS-STREAM` and Python doing a Medley's networking, proved the wrong choice).
   Before writing anything for a Medley, look for what the system already has: the library and
   LispUsers sources, the manuals, and every likely spelling of a name (`REMOTEVAL` was
   `REMOTEEVAL`). Use it, and write the rest in Lisp on top of it: Courier programs, processes and
   monitors, records, windows and menus. A Unix child process or a program in another language doing
   a Medley's work is the last resort. Where one is used, the code and the report say what was
   looked for in Medley and why it did not serve. Still outside this rule today: the LLM player's
   helper (`medley/llmplayer.lisp` starts `llm_player.py` for the HTTPS call, since the release has
   no TCP from Lisp). The house being Python is a different case: it is the web product, and it
   speaks Medley's protocols to a Medley that runs only stock Courier.

---
10. **No quoting people, no criticism put in their mouths** (Harley, 2026-11-19). Acknowledge the
   help of people outside the project by name. Do not quote what they said or wrote (email, list,
   meeting), and never attribute a negative comment to anyone, without their permission. Record
   what we found ourselves.

## Follow-ups (near-term, concrete)

- **Contribute ACTIVEREGIONS upstream.** It's a clean, reusable stand-in for the lost INTERMEZZO
  library — worth a PR to the community `lispusers` collection. Compile with `(MAKEFILE 'ACTIVEREGIONS)`
  then `(TCOMPL 'ACTIVEREGIONS)` and ship the `.DCOM` alongside source.
- **Report the confirmed Medley/Maiko issues** to the Maiko/Medley project: M2 (the `unixcomm`
  helper is forked only by the `lde` kickstarter, so a direct `ldesdl` launch has no
  subprocess/clipboard), M3 (SDL region-sweep wedge), M7 (launcher breaks on spaces), M8 (SDL
  keyboard map). All have file:line evidence in [MEDLEY-ISSUES.md](MEDLEY-ISSUES.md).
- **Announce it** — interlisp.org Zulip / the Interlisp community, and Ramana. The
  [docs/hearts-game.png](docs/hearts-game.png) screenshot is the hook.
- **Finish U2** (minor): replaying `(LHearts …)` still leaves per-player *thought* and *hand* windows
  stacked (only the card table is now closed on re-init). Track and close them too if it bothers you.
- **Optional:** recover or redraw the 50×50 desktop icon bitmaps (currently stubbed) if you want the
  `H.MakeIcon` desktop icon back.

---
- **Play the Expert on the Mac.** Clone LOOPS beside Medley, load EXPERT, and play
  `(LHearts '(HP EP EP EP) T)`; watch the narration. Only the headless runs have been done.
- **Tune the reconstructed personality** ([medley/expert-kb.lisp](medley/expert-kb.lisp)) —
  four values are from the 1986 overview, TriggerHappiness is inferred, the rest are guesses.


## Roadmap

- **Phase 0 — Transcription.** ✅ Done.
- **Phase 1 — Architecture spec.** ✅ Done ([ARCHITECTURE.md](ARCHITECTURE.md)).
- **Phase 2 — Medley revival (non-KEE).** ✅ **Done** — Clown, Conservative, Human all play on
  current Medley/X11.
- **Phase 2b — The KEE Expert player.** ✅ **Runs** (headless-verified; interactive Mac play still
  to do). KEE is gone, so instead of re-writing the rules we re-provided the part of KEE they use:
  **KEELOOPS** maps KEE units/slots/message handlers onto LOOPS objects and interprets the KEE rule
  language (backward chaining by weight, `THE … OF … IS …` patterns, unstructured facts, EMYCIN
  certainty factors). The original `EP.*` code and all 97 rules run from the transcription; the lost
  KB (unit classes, handler wiring, personality thresholds) is reconstructed from the code and the
  1986 overview. See REVIVAL-LOG Challenges 17–20 and HEARTS-BUGS section K.
- **Phase 2c — Networking, the 1986 way. ✅ proved 2026-11-12, retired 2026-11-14 (tag `revival-1986`; what follows describes that tag).** The original Ethernet transport (`EVALSERVER`/PUP/XNS)
  is dead, so `HNET` (medley/hnet.lisp) rebuilds `REMOTEVAL` and `EVALSERVER` on a WebSocket relay
  (medley/hnetrelay.py) that each Medley reaches through a child process (medley/hnetlink.py, stdlib
  only). The 1986 HNET code runs unchanged apart from 1986 bugs H6 and H7. A full game to 100 between two headless
  Medleys passes, and both tables end on the same score (`tests/run-hnet.sh`). Each machine
  evaluates only `HNET.Allowed` calls. For apps.athenadecisions.com, `docker-compose.server.yml` adds the relay
  and a **resident Medley** (docker/resident.lisp) that is always in room `athena` offering an
  Expert, the network and a Conservative, with its screen in the browser to watch (public) or control
  (nginx login): [docs/medley-server.md](docs/medley-server.md); tested locally by
  `tests/run-resident.sh`. Deployed 2026-11-13 (`./hearts.sh deploy prod`, `./hearts.sh nginx-install`). Not done: PlayHearts menu items, and a try on two real Macs. Guide for the Medley community:
  [docs/medley-networking.md](docs/medley-networking.md).
- **Phase 3 — Modern Common Lisp port.** Build against the language-neutral contract in
  [ARCHITECTURE.md](ARCHITECTURE.md) (six-message protocol, dispatch, data model, game loop).
- **Phase 4 — Python port.** Same contract, for broad distribution.

---

## Repo map

```
README.md            Project intro (origin story) + "play it today" + doc index
HANDOFF.md           This file
ARCHITECTURE.md      Language-neutral spec — the contract for every port
REVIVAL-LOG.md       Narrative field log of the whole revival (Challenges 1–16)
HEARTS-BUGS.md       HEARTS's own bugs (original 1986 + revival patches)
MEDLEY-ISSUES.md     Medley/Maiko upstream issues (for the community)
USER-MANUAL.md       How to play a hand
docs/hearts-game.png Screenshot of a game in progress
original/            The scanned source PDFs (starting assets)
transcription/       Faithful text recovered from the scans (+ parts/, docs/, KEE files)
tools/               interlisp-lint.py, interlisp-balance.py, readbitmap-decode.py, medley-headless
medley/              build-loadfile.py, activeregions.lisp, HEARTS (dev build), MEDLEY-SETUP-NOTES.md,
                     build_expert.py, keeloops.lisp, expert-kb.lisp, EXPERT (dev build), playhearts.lisp,
                     llmplayer.lisp + llm_player.py (the LLM player)
dist/                Community distribution: ACTIVEREGIONS, HEARTS, KEELOOPS, EXPERT, PLAYHEARTS, LLMPLAYER,
                     llm_player.py, HCOURIER, README.md
backend/ frontend/   The Python platform: the house (game, players, tables, web, the Courier door) and its web pages
docker/              Headless Medley (Maiko + Xvfb + LOOPS) for scripted tests
tests/               Headless test scripts (tools/medley-headless ...)
attic/               Superseded work kept for the record (the first Expert attempt)
modern-lisp/         Phase 3 (planned)
python/              Phase 4 (planned)
```

GitHub: <https://github.com/athena-ceo/hearts>
