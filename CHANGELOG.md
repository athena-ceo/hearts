<!-- Copyright (c) 2026 Athena Decision Systems SAS. -->

# Changelog

## [Unreleased]

### 2026-12-31

- **Chimera v9: the last word goes to the chance of finishing first** (`make_bot("chimera-v9")`, `chimera-v9.rules`;
  entered by Harley on 2027-01-01, the arena's version 5). v8's rules choose a card and may change it for a forecast, now
  the card network's alone. Then the look-ahead imagines the hidden cards, each opponent playing as the arena's bot it most resembles (`RivalSearch`, from
  Heartthrob), and two new rules change the card for a clearly better chance of finishing first: 2 points in 100, or 8% of
  my chance when it began the deal below 22%. No network is asked for its favourite card.
  - *Why:* Heartthrob v9 was 8.0 ± 1.2 first places in 100 above v8, nearly all in the play of the cards. Its forecasts alone
    or its judgement alone gave Chimera little; the two together gave +3.9 ± 1.1, at twice the arena's allowance.
  - *Measured over v8, whole games, same deals and seats, with copies of the arena's bots (95%):* +2.9 ± 1.2 first places in
    100 on 10,000 games not used to choose it (49.7% against 46.8%), after +2.1 ± 1.2 on the 10,000 used to choose among four
    versions. Moon -26 to 50: +5.2 ± 2.1 (3,000 games). In Omnibus it plays v8's way.
  - *At the arena (2027-01-01, 3,285 games):* 5th at 2634 ± 50, no forfeit; v8 ended at 2614. Against the same opponents as
    v8, -1.4 ± 2.5 first places in 100: the gain at home doesn't show so far. The opponents at home are copies v9 recognises.
  - *Two more rules tried and dropped* (when to lead spades, by where the leader sits): -0.1 ± 0.3 and -0.1 ± 0.4 on 10,000
    games.
  - *Tried and left out:* two look-aheads at half the allowance (-2.4 ± 1.2); one set of imagined deals read both ways
    (+1.6 ± 1.2), also with half the margins (+1.7 ± 1.2); the plain rules without v8's forecasts, two full look-aheads
    being too costly (-0.6 ± 1.2).
  - *Arena program:* 15,688,985 bytes; no forfeit in 12 games (24 seats) on the arena's runner, at most 83% of the start-up
    allowance, 75% of a decision's and 82% of a deal's. `arena/check.py`: the same cards as at home in Standard, Omnibus
    and Moon -26 to 50.

### 2026-12-28

- **Graybeard v6 forfeited 2 of its first 4,964 arena games: the search of the last tricks now stops in time** (parameter
  `MostPositions` in `expert-v9.rules`; built, not entered).
  - *The cause*, found by replaying the hands (games 202477 and 203140, and v5's 189779): with five or six cards left, most
    points still out and few suits to follow, searching the last four tricks exactly in all 200 imagined deals takes 9.6 to
    11.1 million positions. The arena's allowance for one decision covers about 8.7 million.
  - *The fix:* after 6 million positions no more deals are played out, and those done decide (about 110 and 125 of the 200 in
    the hands that forfeited). Every other card is chosen as before: 300 hands out of 300 the same.
  - *The January variants:* Omnibus goes over 4 million positions about 30 times as often as Standard (70 in 100,000 cards against
    2), since the jack of diamonds leaves more to search. Without the limit the costliest card of 3,000 games took 8.4 million:
    no forfeit, but no room left. With it, 3 to 4 cards in 100,000 are cut short. Moon -26 to 50 is no worse than Standard.
  - *At the arena* (2026-12-28, 06:20 local): v6 is 7th at 2475 ± 43; +3.0 ± 2.1 first places in 100 over v5 at the same tables.

### 2026-12-27

- **Expert v9, entered by Harley as Graybeard v6 (2026-12-27): fixed values estimated in advance, and no network** (Harley: "Maybe
  estimating fixed values in a purely symbolic way"; `make_bot("expert-v9")`, `expert-v9.rules`), ready for Omnibus and
  Moon -26. Two things change in Graybeard v5's look-ahead (`expert-v7`, `expert-v8` with the Omnibus rules):
  - *The card table* (parameter `CardTable`, `data/CARDTABLE.json`): in the imagined deals every seat plays the card whose
    whole numbers add up to the most, instead of following the ten plain rules. The numbers go with simple facts about a card
    (cards out above and below it, length of its suit, where the queen is, who has the points) and were estimated from
    the cards strong bots played at the arena (`arena/card_table.py`). On cards it wasn't estimated from, it finds the real
    one in 56% of leads, 75% of follows and 62% of throws; the plain rules in 46%, 65% and 62%.
  - *Prices that follow the score:* Chimera v8's fourteen rules, moved from `chimera-v8.rules` to
    `expert/score-prices.rules` so that both players read the same ones. An opponent's moon costs 42 here and 16 in
    Chimera: 42, 26 and 16 are level within 0.1 in 100 a hand (20,000 hands).
  - The pass keeps the plain rules and the score sheet; Moon -26 keeps the score sheet; Omnibus plays as `expert-v8`.
  - *Measured over v5, same deals and seats (95%), with copies of the arena's bots:* chance of first +0.44 ± 0.21 in 100
    a hand (20,000 new hands). Whole games, first places in 100: +5.5 ± 1.4 (6,000 games, 21.7% to 27.2%), and +4.3 ±
    1.7 at a weaker mixed table (4,000 games). The prices are +1.1 ± 0.8 of it over the table alone (18,000 games). With the
    real Wren v6 and Ava v5, chance of first +0.20 ± 0.26 in 100 a hand (12,000 hands): no loss seen, no gain
    proven.
  - *Tried and left out:* the table in the pass, or for our seat alone; Chimera's or HeartsNet 2's pass; a margin before changing
    the rules' card; the prices in the pass.
  - *Arena program:* 8,442,819 bytes. No forfeit in 12 games (24 seats) on the arena's runner, at most 80% of the start-up allowance,
    42% of a decision's and 32% of a deal's. Plays whole games in 60 MiB. `arena/check.py`: the same cards as at home in
    Standard, Omnibus and Moon -26 to 50.

- **Why Graybeard fell** (2442 on 2026-12-27): not Chimera. In 85,493 arena games with one of our bots, none has two of
  them. v5 wins about as often as v4 did at tables of the same strength (22.4% against 22.7% with one strong opponent,
  15.9% against 19.0% with two), and plays Standard exactly as v4: mostly the ordinary swings of a rating.

### 2026-12-26

- **Chimera v8: what a point and a moon are worth depends on the score** (Harley: "coming in 4th is not worse than coming
  in 2nd"; `make_bot("chimera-v8")`, `chimera-v8.rules`), ready for Omnibus and Moon -26. Fourteen rules set three prices at
  the start of each deal: my moon (0 to 45 points), and an opponent's point for the lowest, the next and the highest score;
  an opponent's moon costs 16. The forecasts are compared at those prices in the play; the pass keeps v7's.
  - *Where the prices come from:* read off the chance of finishing first at thousands of real scores, then rounded to a
    table. Boldness about the moon alone, in the pass or the play, gained nothing in several trials.
  - *Measured over v7, first places in 100, same deals and seats (95%):* +3.6 ± 1.2 with copies of the arena's bots (10,000
    games, 46.5% against 42.9%; the table alone +1.8 ± 1.2). With the real Wren v6 and Ava v5, chance of first +0.25 ±
    0.18 in 100 a hand (12,000 hands). Both with the look-ahead's correction below, which v7 at the arena doesn't have.
  - *The look-ahead's correction* (`distinct` in `players/search.py`, shared with Heartthrob): with the card winning the
    trick between two of mine, the two were taken for one card, and ducking was never compared with taking the trick. On top of the table,
    +0.17 ± 0.07 in 100 a hand. Every Chimera built from now on has it, `chimera-v7` included.
  - *In the January variants, over `chimera-v7-omnibus`* (1,200 games each, against two `network-2-omnibus` and `expert-v8`):
    Omnibus +2.3 ± 2.8, Moon -26 +0.8 ± 3.2: no loss seen, no gain proven.
  - *Arena program:* 14,998,255 bytes, plays whole games in 60 MiB; no forfeit in 12 games (24 seats) on the arena's
    runner, at most 78% of the start-up allowance, 77% of a decision's and 80% of a deal's. `arena/check.py`: the same
    cards as at home in Standard, Omnibus and Moon -26 to 50.

- **Heartthrob v8 and v9: bolder when behind, and the look-ahead corrected** (Harley: "There is 1 winner and 3 losers";
  `make_bot("network-2-bolder")`, `BolderSearch` in `players/rivals.py`). v8 was entered by Harley on 2026-12-25; v9 is v8
  with the correction to `distinct` described under Chimera v8, built and not entered yet.
  - *v8:* in a deal that begins with less than 22% chance of finishing first, a network trained for first place alone
    (HeartsNet 5, run `f1`, now `data/RIVAL-FIRST`, 337 KB) passes, proposes the cards and plays our seat in the
    play-outs, and another card needs to be better by 8% of that chance instead of by 0.02. Every other deal, and any
    game where the jack of diamonds scores, is v7's.
  - *Measured, first places in 100, same deals and seats (95%), with the real Wren v6 and Ava v5:* v8 over v7 +1.65 ± 1.48
    (4,000 games); v9 over v8 +0.95 ± 0.65 (8,000 games).
  - *At the arena* (2026-12-26, 08:00 local): v8 3rd, 2697 ± 52 after 2,812 games, no forfeit; at the same tables as v7
    +1.1 ± 2.5.
  - *More moons don't win more games.* SortaHearts, which leads the table, tries a moon in 7.6% of hands, v8 in 5.3%.
    Passes that keep more high cards when behind took v8 to 8.1% of hands from behind, and its moons there from 4.0% to
    5.2%: +0.06 ± 0.17 in 100 a hand (6,000 hands). Bolder still, -0.15 ± 0.23; imitating SortaHearts' pass, -0.38 ±
    0.35. None is kept.
  - *Arena programs:* v8 16,028,226 bytes, v9 16,028,731, within 16 MiB; no forfeit in 48 games each on the arena's
    runner; at most 85% of a decision's allowance and 79% of a deal's for v8, 72% and 80% for v9. `arena/build.py` halves
    the C stack to 8 MiB, to make room for the network in the 64 MiB.

### 2026-12-23

- **Heartthrob v7: the look-ahead that knows its rivals** (Harley; `make_bot("network-2-rivals")`, `players/rivals.py`), entered
  by Harley on 2026-12-23. It carries a copy of Wren v9, Ava v11 and Deep-CFR (`data/RIVAL-*`, 216 KB each):
  networks of HeartsNet 2's shape taught those bots' choices, first (Wren, Ava) on 48,000 home games with the shared
  Wren v6 and Ava v5, then on the arena's public games. On games kept aside they predict 77.9% of Wren v9's choices and
  77.6% of Ava v11's; HeartsNet 2 predicts 77.4% and 72.7% (passes included).
  - *Who sits where:* the arena doesn't say. After each deal, every hand being known, each network is asked how likely it
    was to play the cards each opponent played; nine times in ten that tells after three deals.
  - *The look-ahead:* each guessed deal is played out with every opponent as one of its likely bots, and its past cards
    are read as the likeliest one's. Where the jack of diamonds scores it plays exactly as `network-2-omnibus`.
  - *Measured over v6, first places in 100, same deals and seats:* with copies of the very bots it met (the real Wren v6
    and Ava v5) +3.0 ± 1.3 (6,400 games, the prototype) and +3.1 ± 2.0 (3,200, this code; half of the same deals); with
    today's copies against those older bots +1.1 ± 1.9 (3,200); at two tables of bots it has no copy of -0.8 ± 2.3 and
    -0.1 ± 2.2 (2,400 each). Never measured at home against Wren v9 or Ava v11 themselves.
  - *At the arena* (2026-12-24, 07:30 local): 1st, 2721 ± 57 after 2,146 games, 34.5% first places, no forfeit; Wren v9 2710 ± 38,
    Ava v11 2692 ± 41; v6 ended at 2685 after 2,564.
  - *Not kept:* one copy pooled from the whole field, and copies 512 wide (no better than 256).
  - *Arena program:* 15,687,474 bytes, starts within the 64 MiB, no forfeit in 48 games on the arena's runner, at most
    71% of a move's fuel and 83% of a deal's. One late move had used 89%, so late moves stop at 3,000 network calls
    (`LATE_CALLS`): no card changed in 2,608. `arena/check.py`: the same cards as at home in Standard, Omnibus to 50,
    Moon -26 and games to 50.
  - `arena/hnet.c`: a light network in single precision only (`load_light`, `scores32`), and play-outs with a network per
    seat. `arena/build.py`: a program carries `CHIMERA-*` and `RIVAL-*` files only when its player reads them.

- **Chimera v7: the first readable Chimera stronger than v5** (Harley; `make_bot("chimera-v7")`, `chimera-v7.rules`,
  `chimera/costs.py`, `SteadySearch` in `chimera/foresight.py`). Two small networks say what will happen (my points, the
  queen, my moon, an opponent's) after each hand I could keep (`data/CHIMERA-HANDS`) and after each legal card
  (`data/CHIMERA-CARDS`); neither chooses. They were taught by outcomes: every choice played out once in the real deal.
  - *The play:* each card's forecast starts from the network's, counted as 50 imagined deals, and v6's imagined deals
    refine it from the third trick on. A deal that ends the game counts 13 points for or against. The rules change their
    card for 0.3 points (v6: 0.8).
  - *The pass:* the passing rules choose first; one of four rules (`outlook.pass`) changes the pass when that saves at
    least 0.4 points, and says why: the moon, an opponent's moon, the queen, or fewer points.
  - *Who decides* (100 games): 53 of the first rules 75% of the contested cards, six forecast rules the rest; the first
    rules' own pass stands in 47% of deals.
  - *Measured against v5, first places in 100, on deals not used to choose anything (95%):* +6.2 ± 2.3 with copies of
    Ava v10, Wren v9 and Deep-CFR (3,000 games); +5.1 ± 3.7 with the real Wren v6 and Ava v5 (800); +4.7 ± 2.6 with three
    HEARTSNET-2 (2,000); +11.9 ± 3.1 with three expert-v2 (1,500). Graybeard (expert-v7) against v5 at the same tables but the
    HEARTSNET-2 one: -10.4 ± 2.2, -12.6 ± 3.3 and +13.1 ± 3.3.
  - *Arena program:* `arena/hcost.c` runs the two networks (the same doubles as the Python, `tests/test_costs.py`).
    14,968,979 bytes, plays in 60 MiB, at most 79% of a fuel allowance, no forfeits in 12 practice games.

- **Chimera v7 ready for the rule variants** (`make_bot("chimera-v7-omnibus")`), in place of `chimera-v5-omnibus`: v7 with
  `omnibus.rules` where the jack of diamonds scores, and no forecast may pass a card those rules keep back for it (the
  networks were taught in Standard games). In Standard it plays v7's cards (40 games, 20,540 cards). Against
  `chimera-v5-omnibus` on fresh deals, at two HEARTSNET-2-OMNIBUS and Expert v2 with the jack's rules: Omnibus +7.2 ± 3.7
  first places in 100 (800 games; v7 without the rules +4.9 ± 3.5), Omnibus to 50 +5.5 ± 4.3 and Moon -26 +7.0 ± 5.2 (600 each).
  Ignoring the networks' forecasts in Omnibus, or keeping the rules' own pass, was no better.
- **v7 at the arena** (Chimera's version 3, entered by Harley 2026-12-23, 05:50 UTC): 2649 ± 120 after 258 games, 2499 ± 86 after
  643, 2588 ± 64 (4th) after 1,540; v5 ended at 2512 after 4,864.

### 2026-12-22

- **Chimera v5** (`chimera-v5.rules`; version 2 of Chimera at the arena): rules found by reading where the look-ahead
  disagrees with the rules (`arena/gauge.py`), tried on those positions first (`arena/whatif.py`), most of them about moons
  that come together in mid-hand. Against v4: +2.2 ± 0.9 first places in 100 with three HEARTSNET-2, +1.1 ± 0.9 at a mixed table.
- **Chimera v6** (`chimera-v6.rules`, `chimera/foresight.py`; not entered at the arena): the look-ahead forecasts what
  happens after each card and readable rules decide on that, in place of the overrule. Weaker than v5 (-4.0 ± 1.1 and
  -2.9 ± 1.0); v7 is built on it.
- **Three players ready for the arena's rule variants of January 4, 2027** (Harley; `expert-v8`, `network-2-omnibus`,
  `chimera-v5-omnibus`): games to 50, Moon -26 (the shooter takes 26 off, nobody else gets points) and Omnibus (the jack of diamonds
  scores -10). In Standard games they play as `expert-v7`, `network-2-belief-5` and `chimera-v5` do.
  - *The rules of a game* reach a player as `view["variant"]`, only when they differ from Standard (`rules.STANDARD`);
    `Game(rules="moon-26" | "omnibus", over_score=50)` plays them at our table, `arena.Seat` takes them from INIT, and a
    game to 50 is told to a player as one to 100 with 50 already on every total, which it is.
  - *Every look-ahead scores them:* the last-tricks solver, plain play and the pass play-outs (`playout.py` and its twin
    `hrules.c`), and the network's play-outs (`Search.worth(view, taken, holder)`, `hnet.c` says who took the jack).
  - *Omnibus rules* (`expert/omnibus.rules`, added by `with_omnibus(rules)`, used only where the jack scores): six, among
    them two new classes naming cards the other rules may not choose from (`keep.back`, `keep.back.passing`). Alone, on
    Expert v2's rules: 6.5% to 19% first places. Twelve other ideas gained nothing or lost.
  - *Omnibus network* (`HEARTSNET-2-OMNIBUS`, 4.6 million games from HEARTSNET-2, run o1): reads the jack in the points
    taken. In Heartthrob +7.1 ± 5.0 first places in 100 over the correct scoring alone. As Chimera's adviser it lost
    7.8 ± 5.5, so Chimera keeps HEARTSNET-2.
  - *Measured in Omnibus* against the same player told nothing (240 games each, at two HeartsNet 2 and Expert v2):
    Chimera +39.6 ± 7.6, Heartthrob +31.2 ± 7.7, Graybeard +16.2 ± 7.1. Moon -26 and games to 50: no difference beyond
    the noise (Heartthrob and Chimera, 320 games each, ± 4 to 5).
- **Self-play in C** (`selfplay/fastplay.c`, `train.py --fast --rules ...`), with the arena programs' own network code;
  `selfplay/test_fastplay.py` replays its games through `hearts.game`.
- **Arena programs keep one copy of their network files** (`arena/build.py`): each is read when asked for and let go.
  With a second playing network Heartthrob's program needed 70 MiB of the arena's 64 to start.
- **`arena/compare.py --rules --end`**, with the players `blind:KIND`, `jack:KIND` and `taught:FILE:KIND`;
  `arena/check.py --rules --end`.

### 2026-12-20

- **Chimera, a neuro-symbolic player: readable rules choose, a look-ahead only vetoes** (Harley; `docs/design/CHIMERA.md`,
  `hearts/players/chimera/`, `make_bot("chimera-v4")`). Built on Expert v2's rules, with advisers the rules read by name
  (`outlook`: every legal card played out over imagined deals by Heartthrob v6's look-ahead; `hands`: the belief network's
  chances that an opponent holds a card or is void in a suit). The rules play first; the look-ahead overrules a card only
  when it gives up more than `OverruleMargin` (1 point of chance of finishing first), and it always plays the rules' card
  out to the end against its best alternative. At margin 1 the rules choose about 82% of contested cards (trick 3 on, with
  a choice), every pass and every first trick, at the look-ahead's strength within the noise (−0.7 ± 2.2). Versions:
  v1 passes hearts from the 8 (+3.2 ± 1.7 over v0); v2 adds two play rules; v3 the veto with a margin; v4 three passing
  rules found by rating every single-card exchange between Chimera's pass and the network's with a pass referee (keep high
  hearts with two low ones; keep the high cards of a 5+ side suit; passing right with the queen and four spades, pass
  her): +2.1 ± 1.5 and +2.6 ± 1.6 over v3. Against Narcissus's program: −1.6 ± 1.8 at a mixed table, ahead at a table of
  networks; about 18 first places per 100 below Heartthrob v6 (the pass about 6, the look-ahead without the network's card
  as a default about 12). Rejected, measured: Harley's void and spade passing rules, never shooting from the pass, two
  lead and two play rules. Found on the way: a card the look-ahead drops after its first deals must count as rejected.
  `arena/build.py` and `pyproject.toml` carry `players/chimera/*.rules`; `arena/build.sh chimera-v4` builds a 14.1 MB
  program.
- **Exact search much faster, same choices** (`arena/hrules.c`, `expert/playout.py`). Two cut-offs in the last-tricks
  solver stop searching once no card can do better (the points already gone, or the trick already lost with points): 7
  tricks from 174 ms to about 1–3 ms (99th percentile 39 ms), 6 tricks 3.0 to 0.1 ms; C and Python still agree.
  Searching 5 or 6 tricks instead of Graybeard's 4 measured no gain.
- **`Search(keep_first=...)`**: narrowing keeps the first candidate and the best other (as before) or the best two.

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
- **HeartsNet 3's inputs: what can be deduced of the hidden hands** (`network_features.py`, 872 inputs; option C of
  the Ava study, Harley's go-ahead): cards each opponent cannot hold or surely holds, its fewest and most cards of
  each suit, who surely holds a suit's highest card, and who has taken every point so far. `encode(inputs=…)`
  computes them only for a network that reads them, so HeartsNet and HeartsNet 2 are unchanged.
  `inference.bounds` is cached. `selfplay/train.py` starts from any network file (only the columns it lacks are new)
  and is judged with `--judge`. Training run `h3` started (24 hours). Heartthrob v2 (the look-ahead) entered at the
  arena by Harley.
- **My cards against those still out, and the queen of spades** (`network_features.RELATIVE`, then `COVER`: 991 inputs; Harley,
  2026-12-05): for each card I hold, how many of its suit still out are higher and lower; my sure losers in each
  suit; whether I hold the queen, whether it is the top spade left, the spades out above and below it. Computed at
  the pass as in play; and against which opponent my queen surely loses (it holds a bare ace, a bare king, or the two
  alone). Held to the real hands by `test_network_deductions.py`. `train.py --new-lr` lets new columns
  learn at their own rate. Ava, studied: beats Heartthrob head to head through the queen, which Heartthrob keeps until
  it must lead it; Expert passing, more spade passing, a pass search and a queen look-ahead gained nothing at home.
- **The look-ahead's C play-outs read every input** (`hnet.c`: `encode_deduced`, a port of `inference.bounds`, and
  `encode_relative`; `search.LAYOUT` tells it where each group sits): a network of 991 inputs plays out in C card for
  card as in Python (`test_search.py`, with a network whose new columns are random, checked to fail when either block
  is left out). The deductions now read the running record of finished tricks (`inference.from_record`), as play-outs
  keep it. A play-out costs about 15–27% more time at home than with HeartsNet 2.
- **`network-4-search`**: the look-ahead on HeartsNet 4 (`data/HEARTSNET-4`, run `h4`: deductions, my cards against
  those out and the queen's inputs, trained against the Ava replicas), with 1,400 calls a move and 7,200 a hand so its
  heavier play-outs stay within the arena's fuel (at most 76% of a move's on its runner). +1.3 ± 0.8 first places per
  100 games over Heartthrob v2 at home against HeartsNet 2, +0.5 ± 0.9 against the Ava replicas.
- **Wider networks**: a network file's hidden size (256, 384 or 512) follows from its size (`network.shape_of`,
  `network_features.WIDTHS`); `hnet.c` takes it from the file (up to 512); `train.py --hidden` widens the starting
  network with new units that feed nothing yet, so it starts playing exactly as it did. `Search(every_deal=True)`
  looks ahead in every deal, not only one the game can end in.
- **Single-precision play-outs, built with vector instructions** (`hnet.c` `hidden32`/`output32`, every product and
  sum rounded to float in a fixed order; `build.py` `-O3 -msimd128 -ffp-contract=off`, `wasm-opt --enable-simd`;
  Python twin `Weights.scores32`, held card for card by `test_search.py`; `Weights.scores` unchanged for the plain
  player). A play-out costs 2.5× less fuel: Heartthrob v2's look-ahead now uses 29% of a move's fuel instead of 72%.
- **`network-2-search-3`, proposed as Heartthrob v3** (Harley, 2026-12-09: build and deploy the recommended one): the
  look-ahead on HeartsNet 2 in every deal, 4,200 calls a move and 21,600 a hand, and from trick 8 (`Search(late=7,
  late_deals=200)`) on leads too and over more deals. At home, 3,000 new games: +2.5 ± 0.7 first places per 100 over
  Heartthrob v2 against three HeartsNet 2, +2.9 ± 0.7 against the Ava replicas. On the arena's runner (24 games) at
  most 81% of a move's fuel and 80% of a hand's, no forfeit. Entered by Harley as Heartthrob v3 (sha256 54f5fbd2…). The same settings on HeartsNet 4 (`network-4-search-3`) gave +3.5 ± 1.0; not yet built or
  fuel-checked.
- **`network-2-belief`, the look-ahead with a better guess at the hidden hands** (`players/belief.py`, Harley,
  2026-12-10): a belief network (`data/BELIEF`, 1.8 M weights as signed bytes, 1.9 MB; `selfplay/belief.py` data, train,
  export) trained on 294,000 hands of the arena's games says how likely each opponent is to hold each unseen card, and
  the look-ahead deals its hidden hands from those chances, within what is certain; from trick 6, 100 such guesses are
  weighed by how well each explains the cards the opponents played, read by HeartsNet 2. All of it in C for the arena
  (`hnet.c`: `belief_load`, `belief`, `guesses`, `readings`), with its own exponential so the guesses are the same on
  every machine, held to the Python by `test_belief.py`. The readings count against the move's budget, and a deal that
  comes up again is not played out twice (`Search.evaluate`). `Search.dealer` is where a better guess plugs in. At home
  over Heartthrob v3, 3,000 new games
  each: +6.5 ± 1.6 first places per 100 against the Ava replicas, +8.0 ± 1.7 against three HeartsNet 2.
- **Expert v3, proposed as Graybeard v2** (Harley, 2026-12-10: rules only, nothing beyond 1986 technology, beliefs about
  cards without a network; `expert/expert-v3.rules` over the unchanged v2 rules, `expert/playout.py`): evidence rules in
  the rule language say how much likelier each play makes an opponent hold a card (led a spade below the queen: the
  queen 0.29 times as likely), on top of counting, with odds measured on arena games; each card the rules could play is
  then played out in 100 deals drawn by those odds, every seat playing plain rules weighted in the same file, the last
  four tricks searched exactly; the pass is the best of all 286, played out the same way. In C for the arena
  (`arena/hrules.c`, no network), held to the Python by `test_expert_v3.py`. At home over v2, 3,000 new games each:
  13.8% to 28.7% first places at a mixed table (+14.9 ± 1.9), 4.4% to 11.5% against three HeartsNet 2 (+7.1 ± 1.3).
  Fuel on the arena's runner, 16 games: at most 39% of a move's and 32% of a hand's.
- **Arena builds: only the networks a player reads, and a quick module trace** (`arena/build.py`): a program packed
  every network file (11.2 MB; the arena refused that upload for a reason not shown, though its limit is 16 MiB); `networks_for(kind)` records the files `make_bot`
  reads, and Heartthrob v3 is 9.0 MB. The trace that finds the modules to freeze plays its games with a look-ahead of
  40 calls a move: in plain Python the full budgets took hours, now a build takes about a minute.
- **Expert v4, entered by Harley as Graybeard v3: playing for first place** (`expert-v4.rules`, `ScoreSheet`; Harley,
  2026-12-12): a deal played out is judged by how often a player in the position it leaves finished first in arena
  games, read on a score sheet (`data/SCORESHEET.json`, counted by `arena/score_sheet.py`: total against the lowest of
  the others, and the highest total), not by its points. No network. At home over v3: +6.9 first places per 100 at a
  mixed table, +1.5 against two networks and the 2026 Expert, level against three networks.
- **Expert v7, entered by Harley as Graybeard v4** (2026-12-13): v4 imagining 200 deals a card instead of 100. +1.3 first
  places per 100 at the strong and the mixed tables at home; on the arena's runner at most 67% of a decision's fuel and
  52% of a hand's, no forfeit. It settled at 2482 ± 46, level with v3.
- **Tried for Graybeard and shelved, no gain at home** (kept as parameters or rule files, off): moon spotting in the
  spirit of Killer Hearts (`expert-v5.rules`, reformulated in our rule language, nothing copied); tie-break rules taught
  by HeartsNet 2's choices (`expert-v6.rules`); spending the deals on the most promising cards (`PlayEquivalentsOnce`,
  `PlayFirstDeals`, `PlayFirstKept`: −0.9 to +0.1 ± 1.2); playing each card out also as a moon attempt of its own
  (`MyMoonPlan`, in `playout.py` and `hrules.c`, equal on 80 positions: −3.7 ± 1.1, the better of two plans per card is
  too optimistic).
- **Arena games keep each bot's permanent id** (`arena_record.Game.bot_ids`, `seat_of` by id; `collect.py`,
  `report.py`, `study.py`): a renamed bot's earlier games were missed by name.
- **Training for first place** (`selfplay/train.py --first-scale`; Harley, 2026-12-13: "change both"): each deal pays the
  change in the chance of finishing first read on the score sheet, instead of the points margin and an end-of-game
  bonus. Run `f1` (18 hours, 3.3 M games, from HeartsNet 4) gave HeartsNet 5 (`data/HEARTSNET-5`): alone, +1.1 ± 1.1 first
  places per 100 over HeartsNet 4 against three HeartsNet 2, +1.5 ± 1.1 against the Ava replicas.
- **`network-5-belief`, not proposed**: Heartthrob v4 with HeartsNet 5 proposing and playing out cards, HeartsNet 2 still
  reading the cards played (`BeliefSearch(reader=…)`). At v4's budget it used 99% of a hand's fuel on the arena's runner,
  its network reading more inputs; at 3,400 calls a move and 17,400 a hand, level with Heartthrob v4 over 6,000 games a
  table (+0.2 ± 1.4 against three HeartsNet 2, −0.2 ± 1.4 against the Ava replicas). Heartthrob v4 against three
  Graybeard v4: 36.9% first places, about as against networks.
- **A network keeps its Python copy only when it is read** (`network.Weights.layers` and `columns`, built on first use;
  `scores32` uses the same columns): with `_hnet` built in, an arena program holding two networks and the belief network
  ran out of the arena's 64 MiB at start-up.
- **Heartthrob v5, `network-2-belief-3`: better guesses, and a look ahead on early leads** (Harley, 2026-12-15: "agreed,
  do all that"). Against Heartthrob v4 on the same deals and seats, 6,000 games a table: **+2.7 ± 1.3** first places per
  100 against the Ava replicas, **+5.4 ± 1.3** against three HeartsNet 2. Three changes:
  - The belief network is `data/BELIEF-3`: 4.8 M weights (width 256, 6 layers; v4's `BELIEF` has 1.8 M), trained on
    757,333 hands of 79,610 arena games (v4's: 312,479 hands of 33,070). On the same 12,000 held-out hands played since
    10 December, the average log of the chance given to the real holder is −0.781; v4's gives −0.816, and v4's size on
    the new games −0.797.
  - It searches its leads from trick 3, not only from trick 8 (`leads=True`): alone, +1.3 ± 1.1 and +2.5 ± 1.1 over v4.
    v4's size retrained, alone: +1.4 ± 1.1, +0.1 ± 1.1; with the leads: +2.0 ± 1.3, +3.4 ± 1.3.
  - `hnet.belief` keeps what it worked out for the cards already played, and works out only the new ones: the same
    numbers to the bit (`test_belief.py`), over four times faster at home. Without it the bigger network ran out of fuel in
    24 practice games of 24. On the arena's runner, 72 games: no forfeit, at most 68% of a move's fuel and 80% of a hand's.
  Tried and not kept: searching the first two tricks (+0.5 ± 0.9, −0.1 ± 0.9), and teaching the pass. A pass chosen by
  play-outs (400 deals for each of the last dozen) is worth +0.27 ± 0.07 first places per 100 a hand, but a network taught
  from 20,000 hands searched with 600 deals for each of 12 passes only matches HeartsNet 2's own (−0.01 ± 0.04).
- **Heartthrob v6, `network-2-belief-5`: the belief network taught further by games with the real Ava and Wren**
  (2026-12-17). v5 and then the improved v6 played 120,000 games at home with the shared Ava v5 and Wren v6; `BELIEF-3`
  was taught further on an even mix of those 1.13 M hands and the arena's 0.72 M (20,000 steps on the first 60,000 games,
  30,000 more on all). Average log chance on held-out hands: home −0.737 to −0.707, arena −0.782 to −0.781. Over v5, the
  same deals and seats: +1.1 ± 1.6 first places per 100 against Ava, Wren and Ava (4,000 games), +1.5 ± 1.3 against three
  HeartsNet 2 (6,000). The first 60,000 games alone gave +1.4 ± 1.7 and +1.1 ± 1.3: more games no longer help.
- **HeartsNet 2 taught the cards Heartthrob plays after looking ahead, tried and not kept** (2026-12-17; scripts in
  `out/distil/`, local). On 2.8 M decisions the search changes 5.2% of the network's cards. Nine trainings (cross-entropy,
  softened, with a pull to the old scores, a margin on the changed cards only) each lost more of the unchanged cards than
  they learned of the changed ones; five played alone against HeartsNet 2, 12,000 games each, gained nothing (−1.1 ± 0.8 to
  −0.0 ± 0.4).
- **The shared Wren v6 at our own table** (Harley, 2026-12-15; its module and the adapter stay local: a shared bot may be
  played, trained against and imitated, not passed on). It chooses the card it chose under the arena's runner in 95 of 104
  decisions. Against three of them, 2,000 games each, Heartthrob v5 finishes first 32.8% of the time and v4 30.0%
  (+2.8 ± 2.4 for v5), where an equal player would 25%.
  Against three of the shared Ava v5: v5 31.4%, v4 29.3% (+2.1 ± 2.4). At one table, 3,000 games: v5 30.1%, v4 28.0%,
  Ava 21.4%, Wren 20.4%. On 10,000 no-pass deals from 0-0 v5 takes the fewest points: 7.13, Wren +0.26 ± 0.15, Ava
  +0.27 ± 0.15.
  With the pass Wren would choose in place of its own, v5 is no better (−1.7 ± 2.0 over 3,200 games each).
- **Graybeard v5, tried and not kept** (Harley, 2026-12-15; trial code and fits in `out/belief/rules-fit/`, local).
  Against Graybeard v4 (`expert-v7`), 6,000 games a table, first places per 100:
  - With Heartthrob v5's belief network in place of the evidence rules, the most better guesses could give: +3.2 ± 1.1
    (Ava replicas), +2.0 ± 1.2 (HeartsNet 2, an Ava replica, `expert-v3`).
  - The evidence refitted on the 79,610 arena games, by kind of play, relation of the card to the one played, suit, trick
    and whether the queen is out (4,032 weights): held-out log chance −0.838 (the v3 rules −0.860, the network −0.781).
    Played: +0.9 ± 1.1 and +0.7 ± 1.1, then on new deals +0.1 ± 1.1 and +0.3 ± 1.1; about +0.5 ± 0.6 in all.
  - 400 imagined deals a card for 200, ignoring the fuel: −0.2 ± 1.0 (Ava replicas only).
- **A deeper search for Heartthrob, tried and not kept** (Harley, 2026-12-14: "go to the deeper search"; code in
  `out/selfplay/deeper-search.patch`, local): measured at home with no fuel limit against the same guessing look-ahead
  without it, 6,000 games a table. In each play-out, my next card chosen by playing out my network's top three in that
  deal: +0.7 ± 1.1 (three HeartsNet 2), −0.3 ± 1.0 (Ava replicas); every later card so: +0.7 ± 1.2, +0.4 ± 1.1, for
  several times the work. The other seats drawing their cards from the network's chances: +0.1 ± 1.0, −0.2 ± 1.0; at
  half the temper −0.9 ± 1.0. With the earlier findings (more deals add nothing; the true hands would add +19.5), the
  search is not where Heartthrob loses: what it guesses of the hidden hands is.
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
