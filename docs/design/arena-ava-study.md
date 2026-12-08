<!-- Copyright (c) 2026 Athena Decision Systems SAS. -->

# Heartthrob and Ava at the arena: where first places leak, and four ways to win more of them

Study, 2026-12-04, asked by Harley ("Ava has overtaken Heartthrob… what are some ideas to get us back on top?").
Nothing is built or retrained; the options below wait for Harley's choice.

**Data:** every arena game since Heartthrob entered (game ids 71,800 to 83,100, 11,374 games without a forfeit),
collected with `arena/collect.py`'s store (the export API, seeked to Heartthrob's first game). Heartthrob 4,121 games,
Ava 2,040 in the same window, 1,020 games with both at the table.

## 1. Ava has not outplayed Heartthrob

| | Heartthrob | Ava |
|---|---|---|
| Rating (arena, 2026-12-04) | 2587 ± 46 | 2595 ± 35 |
| First places, same window | **33.6% ± 0.7** | 31.6% ± 1.0 |
| Points a hand, same window | **7.14** | 7.35 |
| Games together: who finished above the other | 496 | 514 (10 ties) |
| Games together: first places | 293 (28.7%) | 324 (31.8%) |
| Games together: points a hand | 7.34 | 7.28 |

Over the same games Heartthrob wins more first places than Ava and takes fewer points. Head to head, Ava finishes
above Heartthrob in 514 games and Heartthrob above Ava in 496: a coin flip (z = −0.6). The 8-point rating gap is well
inside both margins, and Ava's rating carries 10,000 games of history against an older field. The lead can change hands
again by chance alone. What follows is how to make Heartthrob clearly better, not how to undo a real defeat.

## 2. Where first places leak

**Hand play is not the problem.** Heartthrob takes the fewest points a hand of the leading bots (7.14; Ava 7.35,
Narcissus 7.16, Deep-CFR 7.79). Moons are level: it shoots 3.7 per 100 hands (Ava 3.2) and has 9.6 shot against it
(Ava 9.7), in every game situation (early, ahead, close, behind). Passing is level too.

**The end of the game is.** Every leading bot loses first places there, Heartthrob included:

- **Leading before the last hand, and losing:** 180 of Heartthrob's games (4.4 per 100). In **115** of them an
  opponent shot the moon on that last hand (2.8 per 100); 34 it took the queen, 31 hearts only. Ava: 84 games
  (4.1 per 100), 51 of them to a moon.
- **Ending the game on itself:** on the last hand, a point card Heartthrob discarded pushed someone over 100 and
  Heartthrob did not win, while within 15 points of the lead: **176 games (4.3 per 100)**. Ava 3.6, Narcissus 3.9.
  This is an upper bound: some discards were forced, and some games would have ended anyway.
- **Point direction does not depend on the score.** In hands where the game can end, a player who is lowest wants
  the points to go to whoever is nearest 100 (ending the game wins it); a player who is not lowest wants them on the
  leader, and the game to go on. Heartthrob sends 38% of its discarded points to the player nearest 100 when it is
  lowest and 40% when it is not; 30% and 28% to the leader. It plays the same either way. Ava is barely better when
  lowest (44%) and as blind when not (42%).
- **Comebacks:** behind by 10 or more when someone first reaches 75, Heartthrob wins 8.1%, Ava 9.4% (small samples).

So roughly 7 first places per 100 games are decided by end-of-game choices that a player reading the score could
make differently: the last-hand moons it fails to stop, and the discards that end a game it is losing. Winning back a
third of them would be about +2 points of first places, more than the whole gap between Heartthrob and Ava.

The cause is plausible and fits the training: Heartthrob's reward was its margin in each hand plus a bonus for
finishing first, so most of what it learned is per hand, and the first-place bonus arrives rarely and late. A small
network looking one card ahead can't easily learn "this heart ends the game and I am second".

## 3. Options

### A. Decision-time search, with the game's outcome as the value (recommended first)

At a decision: deal the unseen cards many times, consistent with what is known (`Knowledge.deal` already does this
for the Expert: voids, passed cards, card counts, Hall's condition); for each legal card, play the rest of the hand
out in each deal; score the end of the hand by **the chance of finishing first** given the four totals, not by points;
pick the best card on average.

- **Why it fits the leak:** the value sees what the network doesn't. On the last hand, "the shooter takes everything
  and I lose" and "my heart puts West over 100 while North is lower than me" are visible in the rollouts. The chance
  of finishing first from four totals is a small table fitted on the 11,000 arena games (exact when the hand ends the
  game).
- **Where:** only when it matters, which keeps it within the arena's allowance and leaves the rest of Heartthrob as it
  is: hands where the game can end (someone's total plus 26 reaches 100) and, perhaps, hands where one opponent holds
  all the points so far.
- **Allowance:** 2 billion instructions a decision, 10 billion a hand. The network, in plain Python, uses about 10% of
  a decision's, which leaves room for very few network rollouts (a rollout from mid-hand is 20 to 30 network calls).
  Two ways to fit: (1) rollouts with a cheap policy (the Expert's `plain_card`, already used by its estimates) and the
  network only for our own first card, or (2) a small matrix routine in C compiled into the program beside Python
  (`arena/build.py` already compiles C with the WASI clang), which should make a network call roughly a hundred times
  cheaper and allow network rollouts for every seat. To measure before building: instructions per network call on
  the arena's runner, and how many rollouts fit.
- **Determinism:** the arena replays games exactly; the deals are seeded from the position, as `Estimate` does.
- **Proof before entering:** Heartthrob with search against plain Heartthrob at our own tables and on the arena's
  runner (`arena/compare.py`, `arena/practice.py`), first places counted, no forfeit, the allowance's largest share
  reported.
- **Cost:** medium change; no retraining, no LLM spend. Risk: fuel, and a value table that is wrong (checked on the
  held-out half of the arena games).

### B. The Expert's moon strategy for the network (recommend: not the Expert's, but moon-state inputs)

The four ways the coordinator listed: moon-state inputs; an extra moon-prediction output trained alongside; training
the network to copy the Expert's moon choices; a gate where the Expert's moon logic overrides the network.

What the data says: Heartthrob's moon play is already as good as Ava's, and far better than the Expert's (Graybeard,
retuned to shoot less, shoots 0.6 per 100 hands; the 1986 Expert's moon attempts cost it about a point a hand). Copying
or obeying the Expert's moon logic would move Heartthrob toward the weaker player. The moon cost that remains is
**defence on the last hand** (115 games), which is a question of the score, which option A answers directly.

So: no distillation, no override. Moon-state inputs (for each opponent: holds every point so far; can still be
stopped, from option C's deductions) are cheap to add in the same retraining as option C, and an extra
moon-prediction output during training costs nothing at the arena (it is not computed there). Both are worth
including in a retraining, neither alone.

### C. Hand-inference inputs for the network (Harley's idea)

Give the network what can be deduced about the hidden hands, not only the raw voids:

- for each unseen card, which opponents may hold it and which surely holds it (from `Knowledge`: 3 × 52 each);
- for each suit, the fewest and most cards each opponent can hold (from its bounds);
- for each suit, whether one opponent surely holds the highest card still out, and which ("Harley's leaders");
- the moon state of option B.

About 350 more inputs, added as columns starting at zero, so on the first day it plays exactly like Heartthrob, as
HeartsNet 2 did with the score. Most of them are zero in a position, and the first layer only costs for the non-zero
ones, so the arena allowance barely moves. The network computes deductions it can't chain on its own (a small
feed-forward network is poor at "so West must hold the ace").

What the data says: misdirected points are a real loss (up to 4.3 first places per 100 games end on our own discard),
but the measure above shows it is mostly a matter of *wanting* the right thing (the network sends points the same way
whether it is lowest or not), and only then of knowing who can take them. The inputs help the second; the first
needs either search (A) or a reward that weighs first place more heavily in the last hands. The Expert's own attempt
to direct points with rules ("Extending", 2026-11-29) lost first places in every test, a reason to let training or
search find the direction rather than writing it by hand.

**Cost:** a retraining like HeartsNet 2's (about 24 hours, Harley's go-ahead needed), then the usual judging tables.
Best done once, with B's inputs and a reward that weighs first place more as the game nears its end.

### D. The shared inference for the Expert (Graybeard)

`Knowledge` already lives in the Expert (v2) and answers "may hold", "surely holds", "is void". Made a shared module
that both the Expert and the network's features read (one implementation, no copy), it can answer the questions
Harley raised:

- **Can opponent X still shoot?** X holds every point taken so far, and the cards that could take a trick from X in
  each suit are all with players void elsewhere or already played.
- **Can anyone stop my moon?** For each suit I still hold, whether some opponent may hold a card above my lowest
  card I would have to lead or follow with, and is not proved void.

Rules can then eclipse as soon as a moon is still possible and stoppable only by us, and shoot only when no one can
stop it. **Expected value:** small for the leaderboard. Graybeard is 15th (2192, 12.4% first places, 8.56 points a
hand); its losses are the queen and hearts it takes (16.6% of its hands take 16 or more points without a moon), not
moons, which it shoots rarely and concedes at the same rate as everyone (9.7 per 100). Better moon rules might win it a
point or two of first places; it would not get near the top. Cheap (small change, no retraining), and the shared
module is needed by A and C anyway.

## 4. Recommendation

1. **A first:** endgame-only search with a first-place value, using `Knowledge.deal` for the deals. Measure the
   network call's cost on the arena's runner first; if network rollouts don't fit, start with cheap-policy rollouts
   and add the C routine only if the gain justifies it. It aims straight at the largest leak and needs no training.
2. **Then C with B's inputs**, in one retraining (24 hours, needs Harley's go-ahead), with the reward weighing first
   place more in the last hands. Search and inputs share the same deductions, written once.
3. **D** as a by-product when the inference module is shared, if Harley wants Graybeard improved.
4. **Not** the Expert's moon logic inside the network (distilled or as an override): the data says it would weaken
   Heartthrob's moon play.

Figures are reproducible from the collected games; the scripts that produced them were scratch work, and the useful
ones (last-hand losses, point direction by position) belong in `arena/report.py` if Harley keeps this direction.

## 5. Option A built (2026-12-04, Harley's go-ahead)

`make_bot("network-2-search")`, `hearts/players/search.py`; not entered. All tests at home are 2,000 games against
three HeartsNet 2 (Heartthrob), paired on the same deals and seats, `arena/compare.py`'s method.

| Version | First places, against Heartthrob |
|---|---|
| Every move when the game can end, every legal card, 12 deals | −0.1 ± 1.7 (it overrode the network on noise) |
| The same, 48 deals, another card only if better by 0.05 | **+2.8 ± 1.3** |
| Play-outs by a cheap rule instead of the network (48 deals) | −0.5 ± 1.3; only to the end of the trick: +0.1 ± 1.3 |
| Following and discarding only, tricks 3 to 10, the network's 4 favourite cards (fresh deals) | +1.8 ± 0.9 |
| The same within the arena's allowance, guaranteed (about 20 deals a move) | +1.1 ± 1.0 |
| Play-outs in C, budget widened to match (8,000 games, fresh deals) | **+1.1 ± 0.5** |
| The same deals, no limit at all | +1.4 ± 0.4 |

The play-outs must be the network's: a cheap rule loses the gain. Where the gain came from (against the true hands):
following (most), then discarding; tricks 3 to 9; the network's second to fourth choices. The arena's allowance is
what limits it: a network call in a play-out costs about 1.5 million instructions with what goes with it, most of it
Python. Next: the play-outs in C.

**Play-outs in C (2026-12-04).** The play-outs run in `arena/hnet.c`, held card for card to the Python ones by a test,
and dealing the hidden cards is faster (a subset-sum check instead of `itertools`, proved equal on 200,000 cases). On
the arena's runner a network call now costs about 0.8 million instructions with what goes with it (was 1.5); the
budget is 1,750 calls a move and 9,000 a deal (was 1,100 and 5,500). Eight games on the runner with the real
allowance: no forfeit, at most 77% of a move's allowance and 77% of a deal's. Over 8,000 games at home it wins
+1.1 ± 0.5 points of first places against three HeartsNet 2, and the same search with no limit at all wins +1.4 ± 0.4
on the same deals: the allowance no longer holds it back much. The ceiling is the search itself (which moves it looks
at, its value); the larger +2.8 of the first, unlimited version (every card, leads included) was measured on 2,000
games only and would not fit the allowance. A gain of about one first place in 100 games is real but small: enough to
retake a tied lead, not to pull clear.

## 6. Ava's choices, hand by hand (2026-12-08)

**Question:** where do Ava's choices differ from Heartthrob's, and which side gains by it? The input study done on the
MacBook Pro (not committed: the Pro went offline) had found that the recently added inputs together are worth about
1.2 ± 0.7 first places per 100 games, so more inputs of that kind would not beat Ava.

**Method:** `arena/ava.py`. Every arena game since Ava's version 3 (game ids 30,500 to 99,900, 69,500 games, collected
with the export API). At each of Ava's 1,394,911 decisions with a choice (13,412 games), passes included, the same
position from Ava's own view is put to HeartsNet 2 (Heartthrob's program). Where the two choose differently, the hand
is played out from the true cards once after each choice, HeartsNet 2 in every seat, and each ending is scored by
Ava's chance of finishing first (`WinChance`, exact when the hand ends the game). The difference ("gain") is summed
and expressed per 100 games. Faithfulness check: on Heartthrob's own arena games the tool's HeartsNet 2 plays the
arena's card 99.7% of the time (the few differences are all in hands where the game can end). Control: Narcissus
(HeartsNet, which Heartthrob beats at home) through the same tool. The play-outs favour a choice HeartsNet 2 would
follow up itself, so a gain for the other bot is conservative.

| | Ava | Narcissus (control) |
|---|---|---|
| Decisions where it differs from Heartthrob | 42% | 21% |
| Gain of its choices over Heartthrob's, first places per 100 games | −0.9 ± 0.6 | −2.1 ± 0.6 |
| Points per 100 games (positive: fewer taken) | −97 | −158 |

**Ava has no general edge in card play over Heartthrob.** It chooses differently four times in ten, but its choices are
worth about the same, slightly less on this measure. Passing, following and discarding: level or Heartthrob slightly
better (early follows and discards −0.5 each).

**One exception: Ava leads better late in the hand.** On leads from the 8th trick on, Ava's card is worth
**+0.86 ± 0.16 first places per 100 games** and 46 points per 100 games more than Heartthrob's: five standard errors,
the only clear signal in the tables. Early leads are level (−0.35 ± 0.29). Late in a hand few cards remain and who
holds what can be worked out; Ava's description ("strong card play, weak situational awareness") fits. It also fits
Heartthrob's look-ahead, which until now searched only following and discarding, only when the game can end.

**Wren and Brooke (asked by Harley, 2026-12-08),** the two bots now above Ava (Wren v6, 4,072 games; Brooke v3,
3,148 games; collected to game id 100,004), through the same tool:

| | Ava v3 | Wren v6 | Brooke v3 |
|---|---|---|---|
| Gain over Heartthrob, first places per 100 games | −0.9 ± 0.6 | **+2.6 ± 1.1** | +1.0 ± 1.2 |
| Points per 100 games (positive: fewer taken) | −97 | −188 | −105 |
| Following | −0.5 ± 0.3 | +2.3 ± 0.5 | +1.2 ± 0.7 |
| Leading | +0.5 ± 0.3 | +2.1 ± 0.7 | +0.3 ± 0.7 |
| Passing | −0.3 ± 0.3 | −2.1 ± 0.6 | −0.2 ± 0.5 |
| Leads from the 8th trick on | +0.9 ± 0.2 | +1.1 ± 0.4 | +1.1 ± 0.4 |

Wren's choices are better than Heartthrob's in following and leading, while taking more points: it plays for first
places, not points. Its passes are worse. The late leads are the one signal all three share.

**A first test of the remedy:** `arena/lateleads.py`, Heartthrob's look-ahead (network-2-search) extended to its leads
from the 8th trick on in every hand, judged by the chance of finishing first: **+0.9 ± 0.8 first places per 100 games**
over 8,000 games against three HeartsNet 2, on the same deals as network-2-search. Promising, not yet proven; leads
from the 10th trick and a margin of 0.02 were not run. Not measured against the arena's allowance.

Note: the arena shows Heartthrob at version 2 since 2026-12-04 16:14; its arena play differs from HeartsNet 2 only in
hands where the game can end, which fits network-2-search having been entered from the MacBook Pro.
