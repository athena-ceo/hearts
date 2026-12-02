# HeartsNet 2: playing whole games to 100 under the arena's rules

Harley, 2026-11-30: "let's retrain HeartsNet ... with more input data". Starting from today's HeartsNet, rewarded for
few points and for first place (his answers, 2026-11-30). Plan agreed before any code is written.

## Why

HeartsNet sees only the hand in play: its 512 inputs say nothing of the game score, and it was trained on single deals
(83 million, 1986 moon rule) to take fewer points than the others. At the arena only first place in a game to 100
counts, a moon adds 26 to each of the others, and how to play a hand depends on the score: who can be pushed over
100, whether a moon would end the game against it, whether it can afford to take the queen.

## What changes

1. **What it sees.** The 512 inputs stay, in the same places, and 8 are added: the four game totals before this deal,
   relative to its seat, scaled by 1/100; and its place in the game (first to fourth), one of four. The points taken
   this deal are already inputs, so the totals with the deal in play follow. Its first layer gains 8 columns, set to
   zero at the start, so on day one it plays exactly as HeartsNet does.
2. **One copy of the rules and of the inputs.** `selfplay/hearts_sim.py` keeps its fast deal loop but takes the
   legal cards, the trick winner and the scoring from `backend/hearts/rules.py` (`deal_scores(moon="adds")`), and
   `selfplay/features.py`, a copy of `backend/hearts/players/network_features.py`, is removed: training and play
   encode with the same function. `selfplay/test_sim.py`'s replays of Medley games stay as the check.
3. **Whole games.** Each training episode is a game to 100 under std-1 (end at 100 with a unique lowest total),
   sometimes started from a random mid-game score so that close endings come up often.
4. **The reward.** Hand by hand, as now: fewer points than the others' average, a moon counted as std-1 scores it;
   at the end of the game, a bonus for first place (its size tuned on a short run).
5. **Opponents.** Itself; its past versions; today's HeartsNet, frozen; the Ava-trained net from
   `selfplay/imitate.py`, as a stand-in for the arena's strongest style; the simple duck and random bots. The
   Expert is too slow to train against and stays a test opponent.
6. **The player.** `Network` reads either file: HeartsNet (512 inputs) or HeartsNet 2 (520), by the file's size, and
   gives the score inputs from the view it already gets (our tables and the arena's translator both pass the
   totals). `make_bot("network-2")` as an experiment, like `expert-v2`.

## How it is judged

`arena/compare.py`, first places under std-1, paired on the same deals and seats, against HeartsNet at three tables:
three HeartsNets; HeartsNet, Expert v2, 1986 Expert; three Ava-trained nets. Kept only if it wins more first places
than HeartsNet at all three. Then its arena program is built and checked as Expert v2's was; entering it (as
HeartsNet's next version, its rating restarting, since the three slots are full) is Harley's decision.

## Size and cost

Large. The consolidation (point 2) and the inputs (points 1, 6) are a medium change with tests; training is a long run
on this Mac, resumable, with checkpoints compared along the way. No money is spent.

## Built and first results (2026-11-30, Harley: "Build it")

Built as above (CHANGELOG, 2026-11-30). Two findings while tuning, on 1.5-hour runs judged against three HeartsNets:

- The first-place bonus (0, 1 or 3) made no difference; all runs stayed at 23-25% (HeartsNet: exactly 25% there).
- The network hardly used the score: its new columns stayed a fifteenth the size of the rest, while the trained
  weights drifted about 10%. With the score's columns learning at 1e-3 and the trained weights at 3e-5
  (`--score-lr`, `--lr`), it began to use them and to gain.

The run `out/selfplay/h2` (bonus 1, Ava-trained net as an extra opponent, 12 hours, 12.2 million games) rose steadily,
from 25% to about 27% in its own evaluation by the last hour, still climbing. Its final weights, on fresh deals, std-1,
paired with HeartsNet on the same deals and seats:

| Table | games | HeartsNet | HeartsNet 2 candidate |
|---|---|---|---|
| three HeartsNets | 8,000 | 25.0% | 26.6% (+1.6 ± 1.0) |
| HeartsNet, Expert v2, 1986 Expert | 2,400 | 43.7% | 43.4% (−0.3 ± 2.2) |
| three Ava-trained nets | 8,000 | 27.9% | 29.0% (+1.1 ± 1.1) |

Better against networks, unproven at the Expert table, so not yet kept by the rule above.

## Twelve more hours (2026-12-01)

The same run continued to 24 hours (24.4 million games). Its own evaluation levelled off at about 27% from hour 11
on, so the extra time bought little. The final weights (`out/selfplay/HEARTSNET-2-24h`; the 12-hour ones are kept
as `h2-final-12h`), on fresh deals:

| Table | games | HeartsNet | HeartsNet 2 (24 h) |
|---|---|---|---|
| three HeartsNets | 8,000 | 25.0% | 27.1% (+2.1 ± 1.1) |
| HeartsNet, Expert v2, 1986 Expert | 6,000 | 42.6% | 43.2% (+0.7 ± 1.3) |
| three Ava-trained nets | 8,000 | 28.0% | 29.2% (+1.3 ± 1.1) |

Ahead at all three tables, and clearly so at the two network tables. At the Expert table the gain is too small to be
told from chance. It also gives away fewer points at every table.

Kept (Harley, 2026-12-01): `backend/hearts/players/data/HEARTSNET-2` is these 24-hour weights, played by
`make_bot("network-2")` ("HeartsNet 2", benchmarks and the arena only, not offered at our tables) and built for the
arena by `arena/build.sh network-2`. Entered on 2026-12-02 as **Heartthrob** (Harley's choice of name).
