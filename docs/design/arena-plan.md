# Entering our players in the Hearts Bot Arena — plan (for approval)

Draft, 2026-11-28. Harley chose option A on 2026-11-28; the trial and the build are done (see the end). Source: the arena's guide (one document at
hearts-arena.snowfrog.dev/guide/start-here) and its API description, read in full except the npm page of the
command-line client, which refuses automated reads.

## What the arena is

- **A bot is one WebAssembly program** (WASI preview 1, the kind Rust, C, Zig, TinyGo and AssemblyScript all
  build) that reads lines and answers lines. No files, no network, no clock, one thread; randomness comes from a
  seed the arena sends, so every game replays exactly.
- **Limits:** the program at most 16 MiB, memory at most 64 MiB. No wall-clock limit: work is counted in machine
  instructions — 2 billion per decision, 10 billion per hand, 6 billion at start-up (about 0.5 s, 2.5 s and 1.5 s
  on a mid-range phone). Running over, an illegal card, a malformed line or a crash forfeits the game at once,
  costs about three losses of rating, and five forfeits in a row retire the bot.
- **The game:** standard Hearts to 100, lowest wins, passing left / right / across / hold. Two differences from
  1986: a moon gives the others 26 each (1986: the shooter −26), and the game ends at 100 rather than past it.
  The legal-card rules are exactly ours.
- **What counts:** only first place. Each ranked deal is played four times, one per seating; rating is shown
  as 1750 ± 70, "NEW" until about 170 games, settled around 1000. House bots: random, lowball, highball, ducker,
  dumper.
- **Practice:** a local runner plays our program against the house bots (and against any other program we
  have), not rated, not stored. Signed-in authors can also play practice tables on the site against anyone's
  active bot.
- **Entering:** sign-in is by e-mailed link, **invite-only** (by writing to the arena's address). An upload is a
  private draft (5 at most); entering it makes it a public bot (3 active per author), with a public description
  of up to 280 characters. A new version starts from a fresh rating.
- **What becomes public:** every rated game, with each bot's full transcript, readable by anyone and usable for
  anything, including training. The program itself stays private by the maintainer's promise, which the guide
  calls "a promise, not a technical guarantee". The guide says nothing about who owns an entry.

## Which players

| Player | Worth entering? | Size of the program | Work per decision |
|---|---|---|---|
| Neural network | Yes — our strongest | the weights are 0.8 MB | tiny: one small network evaluation |
| Expert, 1986 | Yes — the historical one | small | the 97 rules; to be measured |
| Conservative | Yes — fills the third slot, a 1986 baseline | small | tiny |
| Clown (random) | No — the arena already has a random house bot | | |

Three players, three slots.

## The one real choice: how our Python players become WebAssembly

**A. Run our own Python inside the program.** The program carries a Python interpreter and our actual player
code. One implementation of each player: what plays on the site is exactly what plays at
apps.athenadecisions.com, and every fix lands in both. Unknowns, to settle by trial: whether the interpreter
plus our code fit in 16 MiB, whether start-up fits its allowance (the Expert reads its 97 rules at start), and
the Expert's cost per hand. The network's arithmetic library is not available there, so the network's one
calculation would be written once in plain Python and used both at home and in the arena (the house's
network becomes somewhat slower; measured before deciding).

**B. Rewrite each player in Rust.** Fast, small, no risk with the limits. But it is a second copy of each player,
kept equal to the first by a test that plays both on thousands of positions and requires identical cards. The
network and the Conservative are small rewrites; the Expert (its rule language, 97 rules and its memory of the
opponents) is a large one.

**RECOMMENDED: A, decided by a small trial first** — build the interpreter with the network and the Clown,
measure size and instructions on the local runner, then the Expert. If one player breaks a limit, that player
alone goes to B. Reason: one implementation is our standing rule, and the trial is cheap compared with
rewriting the Expert.

## The shared machinery (built once, used by every entry)

1. **One translator** between the arena's lines and the position our players already decide from: cards
   (`TH` ↔ `H10`), seats relative to us, the trick so far, the tricks before, what we passed and received,
   hearts broken, first trick. Every entry uses it; it never chooses a card.
2. **One build** that turns any of our players into its arena program, named after the player.
3. **A local practice harness:** runs N games of any mix — our programs and the house bots — through the
   arena's own runner (on this Mac via Docker, since the runner is Linux-only), and reports wins, average
   scores, forfeits, and the largest share of each instruction allowance used. That gives Harley the
   mixed-table, whole-game numbers the benchmark notes list as untested, before anything is entered.
4. **Tests:** the translator on the guide's example transcript and on generated games; the program choosing
   the same cards as the house player on the same positions (thousands, every player); no forfeit and a
   comfortable margin on every allowance over a few hundred local games.

Sizes: translator and harness small; option A's build medium (the trial says how medium); per player, small
under A. Under B the Expert alone is large.

## Open questions for Harley

1. **How our players become WebAssembly** — see above. RECOMMENDED: A after the trial.
2. **Enter them as they played in 1986, or adapt them to "only first place counts" and the new moon
   scoring?** RECOMMENDED: as they are; that is the comparison Philippe offers, and tuning is a later, separate
   question once we see the ratings.
3. **Making transcripts public.** Every rated game shows each card our network chose, usable to train against
   it. RECOMMENDED: accept; the network's choices are already visible to anyone who plays it on our site.
4. **Who uploads and enters.** RECOMMENDED: Harley gets the invite and signs in himself; the build leaves the
   three programs ready, and he uploads and enters them on the site. No arena key is stored anywhere of ours.
   (If he later wants uploads scripted, he makes a key himself and keeps it in an untracked local file.)
5. **Names and descriptions** (3–16 letters, digits, `-` `_`). RECOMMENDED: `Expert1986`, `HeartsNet`,
   `Conservative1986`, with descriptions drafted for his approval.

Not affected: no AI calls, no cost; nothing on apps.athenadecisions.com changes, except the network's
calculation under option A, if the trial keeps it.

## Trial and build, 2026-11-28

Option A works for all three players, so none goes to Rust.

- **Size:** each program is 8.8 MB of the 16 MiB (Python itself 6.5 MB, the 73 Python modules our players load in
  whole games 2.4 MB, the network's weights and the Expert's rules 0.9 MB). The first build packed every module an
  import statement could reach, 177 of them and 11.9 MB, over the 10 MB a browser upload here allows.
- **Work:** starting Python and reading the Expert's rules use about a fifth of the start-up allowance. Per decision,
  the Expert uses at most 0.1% of the allowance, the Conservative less, the network about 10%.
- **Same player as at home:** the built programs, playing seat 1 against our own players, chose the same cards as
  the house players in 16 whole games; the translator alone, in the backend tests, in 16 more.
- **Practice, 2026-11-28:** 100 games on the arena's own runner (25 deals, each played four times with the seats
  rotated, as ranked games are), the network, the Expert, the Conservative and the house bot "ducker", to 100 points.
  First places: network 67%, Expert 21%, Conservative 7%, ducker 5%. Average final score: 42.0, 70.5, 83.9, 95.3.
  No forfeit. The most any of ours used: 23.5% of the start-up allowance, 10.6% of a decision's, 10.0% of a hand's.
- **The network without numpy** chooses the same card in all 125,752 positions of 200 self-play games, about fifty
  times slower (1.3 ms a decision against 0.03 ms).

- **One network calculation, plain Python, at home too.** Nothing in the house runs the network in bulk: a bot's
  move takes 1.3 ms instead of 0.03, and the review's replay of one deal about 65 ms. So, as the plan said, one
  calculation, measured before deciding: the house no longer needs numpy. A test holds the network to the
  12,095 choices the numpy version made in 20 self-play games.

## Decisions relayed from Harley, 2026-11-28

7. **The moon rule is a scoring variant, not a reason to change how our players play.** The arena gives the
   others 26 each; 1986 gives the shooter −26. Neither the 1986 code nor our engine offers the choice today:
   `Deal.SetScore` (medley/HEARTS) and `deal_scores` (backend/hearts/rules.py) both score −26 for the shooter, with
   no setting. Nothing in the arena programs depends on it: they read the arena's own scores, and none of our
   players looks at the scoring rule. Where it will matter is the tuning below, which should play our own games
   under the arena's rule: then the moon rule (and "100 ends the game" against "past 100") becomes a setting of
   our engine, with the 1986 rule the default, not a fork. Small. The Expert's end-of-game strategy is a separate,
   later improvement, in TODO.md; the Expert plays at the arena as it is.
8. **Later phase: tune the network against other bots.** Once the arena's runner works locally (it does), tune
   the network further by playing it against the arena's five house bots and any other bots we can get, through
   the local runner (`arena/practice.py`). Only if there aren't enough other bots, the fallback is data from the
   arena itself, public game transcripts or practice games on Philippe's server; playing on his server is
   Harley's to approve. The 1986 Expert and Conservative stay as they were; only the network is tuned.
   To plan when this phase starts: how self-play training (selfplay/) takes WebAssembly opponents, and the
   scoring setting in 7.

## Philippe's answers, 2026-11-29

- **Ownership:** entered bots remain entirely their authors' property; nobody may copy a module for personal or
  commercial use without its author's permission (the guide's Entering page, "Your bot and your data").
- **Other authors' bots for training:** possible, but some would be reluctant. He plans a Discord server for the
  arena's participants, the place to ask; perhaps later a setting letting an author allow a download for training.
- **Arena data:** the details of the arena's games can be downloaded through its API and used for training, as
  others, himself included, do. That is the tuning phase's first source after the house bots (point 8).
- **Seen on the site:** "your bots never play each other" in rated games; drafts, practice games, stderr and
  forfeit breakdowns are private to their author.

## Entered, 2026-11-29

Harley signed in and approved the entries. Names and public descriptions, worded so that a reader needs to know
nothing about this project (Harley, 2026-11-29):

- **Expert1986:** "An expert system from 1986: 97 if-then rules for playing Hearts, originally written in Lisp on
  Xerox workstations."
- **HeartsNet:** "A neural network that mastered Hearts only by playing against itself."
- **Conservative1986:** "A rule-of-thumb Hearts player from 1986, originally written in Lisp."

They took the three slots and started rated games at once; no forfeit in their first 30 games.

## Collecting the arena's games, 2026-11-29

`arena/collect.py` and `arena/report.py` (Harley asked for them on 2026-11-29). They gather the material for point 8:
our bots' games show where each loses, and the arena's other games show the strategies HeartsNet will meet. The
moon rule of point 7 is now a setting of the engine's scoring (`deal_scores`), used so far only to read the arena's
games; the house's tables still score the 1986 way.

## HeartsNet under the arena's conditions (Harley, 2026-11-29: "maybe retrain HeartsNet with this new rule and the new conditions")

Not planned in detail yet. What it involves, from what exists:

- **The network can't see the game score.** Its 512 inputs describe the hand only. Playing for first place in a game
  to 100 needs the scores (each player's, and the distance to 100) among its inputs: a new input layer, so a new
  network trained from the start or from the current one with the new inputs added.
- **The training rewards points per hand.** `selfplay/` plays single deals with every score at zero and rewards the
  margin over the others' average. The new objective is winning whole games to 100 under the arena's rules (the moon
  adding 26 to the others, the end at 100): whole-game episodes and a reward for first place.
- **Its own copy of the rules.** `selfplay/hearts_sim.py` has its own legal cards, trick winner and scoring, a second
  implementation the TODO already plans to retire ("Move bench/ and selfplay/ experiments onto the Python engine").
  Retraining under the new conditions is the moment to do it, so the moon and end-of-game settings exist once.
- **Opponents:** the arena's house bots (their programs are in the kit), the Expert v2 once it exists, the arena's
  public games (point 8), and past versions of itself.

Size: large. No money: training runs on this Mac.
