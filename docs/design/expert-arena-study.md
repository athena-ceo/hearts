# Where the Expert loses at the Hearts Bot Arena (2026-11-29)

Harley, 2026-11-29: "find the situations where it fails, the rules that are correlated with losses, and more
comparisons with the neural net".

## Method

Every hand Expert1986 played at the arena (635 games, 6,075 hands) was replayed through a fresh 1986 Expert with the
arena's real cards. It plays the arena's card at every play but in 10 hands, so each card is traced to the rule that
chose it. At each play HeartsNet was asked for its card in the same position; where they differ, the rest of the
hand was played out twice from the true hands, HeartsNet in every seat, once after each card, and the difference in
the Expert's points kept ("saved"). `arena/study.py Expert1986` reruns it on whatever games are collected.

## Findings

**1. Shooting the moon is the largest loss.** Points per hand, own minus the other three's average:

| Hands | Share | Own points | vs others | Own moons |
|---|---|---|---|---|
| Minimizing throughout | 60% | 6.72 | +0.26 | 6 |
| Eclipsing, nobody shot | 12% | 4.18 | −3.09 | 0 |
| Eclipsing, someone shot | 8% | 26.00 | +8.67 | 0 |
| Shooting from the start (shoot.test, pi.shoot.test) | 8% | 14.14 | +6.78 | 91 of 494 |
| Shooting switched in mid-hand (te.go.for.it) | 12% | 10.58 | +3.52 | 23 of 725 |

The 20% of hands in which it shoots cost about one point a hand over all hands; the arena's bots stop moons. The
shooting rules (slead.non.op.void.loser, sfol.little.over, slead.loser.except.QS, sdump.lowest) are among the plays
where HeartsNet's card saves the most.

**2. The queen of spades.** It takes the queen in 28% of hands (HeartsNet 20%).

- With four or more spades it never passes the queen; HeartsNet passes it in 58% of hands with four.
- Having passed it, it takes it back 20% of the time (HeartsNet 11%): it keeps the ace or king of spades, and wins
  tricks on which the receiver can drop it.
- 209 of 489 queens came on a forced play: the damage is done in the pass and the spade handling before.

**3. Eclipsing works** when nobody is shooting (−3.09 a hand).

**Passes compared with HeartsNet** (same 4,795 hands): only 12% identical. Per pass, the queen 0.09 against 0.15,
the ace or king of spades 0.16 against 0.20, high clubs and diamonds 1.18 against 0.99.

## Test of less shooting (our engine, std-1, 1,200 games each, paired)

| Variant | vs 3 HeartsNet | vs HeartsNet, Conservative, Expert |
|---|---|---|
| 1986 | 4.2% | 9.5% |
| no shooting at all | 4.2% (+0.1 ± 1.2) | 12.8% (+3.3 ± 1.8) |
| no mid-hand switch | 4.8% (+0.7 ± 0.9) | 12.1% (+2.6 ± 1.2) |
| no mid-hand switch, 19 face points to shoot (not 15) | 4.8% (+0.6 ± 1.2) | 12.8% (+3.2 ± 1.7) |

Against three HeartsNets nothing helps: the Expert wins 4% either way. At the mixed table less shooting wins a third
more games.

## HeartsNet

In the games collected it has the most first places (36%) and the fewest points a hand (6.97) of any bot; it loses to
others' moons as often as everyone (9% of hands). The arena data shows no weakness of its own to train against; the
step that can help is the planned retraining with the game score as input and whole games under std-1
(arena-plan.md).

## Outcome (2026-11-29, evening; Harley's go-ahead to the plan)

**Shooting less is in `expert-v2.rules`:** 19 face points to try before or after the pass, and no switching to the
moon in mid-hand (`MidHandMoon` 0); directing the points is removed. Against the 1986 Expert, 1,200 games a table:

| Table | 1986 | v2 |
|---|---|---|
| HeartsNet, Conservative, Expert | 9.5% | 12.7% (+3.2 ± 1.7) |
| Conservative, Expert, Conservative | 31.8% | 37.8% (+6.1 ± 2.6) |
| three 1986 Experts | 25.0% | 28.9% (+3.9 ± 2.4) |

**The two queen changes are not kept.** Tried on top of v2, on 1,600 fresh games a table (seeds 1001-1400):
passing the queen and high spades with four spades (`SpadeProtLen` 5), and, after passing the queen, playing the card
the sampled deals say takes the fewest points (rules `q.passed.lead`, `q.passed.follow`).

| Table | v2 | + pass with four | + after passing | both |
|---|---|---|---|---|
| three HeartsNets | 4.2% | +0.6 ± 0.8 | +0.0 ± 0.6 | +0.4 ± 0.9 |
| HeartsNet, Conservative, Expert | 13.8% | −1.0 ± 1.2 | −0.4 ± 0.7 | −0.4 ± 1.3 |
| Conservative, Expert, Conservative | 35.4% | −0.1 ± 1.7 | −0.6 ± 0.9 | −1.1 ± 1.8 |
| three 1986 Experts | 28.1% | +2.6 ± 1.6 | +0.8 ± 1.0 | +3.9 ± 1.8 |

They help only against 1986 Experts, which hold the queen the same way, and nowhere else. Against three HeartsNets
no change tried so far moves the Expert off about 4%: the gap is in the play of ordinary hands, not in the moon or
the queen alone.

## Ava, the arena's top bot (2026-11-29; Harley: "reverse engineer the rules or method that Ava is using")

Its page says only "Probably the strongest Hearts bot in the world"; version 3 since 2026-11-19. Its 3,000 newest
games were collected (`arena/collect.py --bot Ava --max 3000`): 3,520 games of version 3 with ours, 32,769 hands.
Every decision was rebuilt from the record, with Ava's whole hand, and HeartsNet and Expert v2 asked at the same
position; where one differs, the rest of the hand was played out both ways (HeartsNet everywhere after) from the true
hands (scratchpad `ava.py`, `habits.py`).

**Ava plays like HeartsNet, a trained network, not a rule base:**

| | Ava | HeartsNet | 1986 Expert |
|---|---|---|---|
| first places (all their games collected) | 33% | 34% | 16% |
| points a hand | 7.16 | 7.11 | 8.72 |
| takes the queen | 16% of hands | 17% | 26% |
| shoots the moon | 3.4% | 3.7% | 2.1% |
| passes the queen, dealt it with 4 / 5 spades | 74% / 12% | 59% / 5% | 0% / 0% |
| lost on the last hand while lowest before it | 4.9% of games | 4.2% | 2.1% |

Their passes hold the same mix of cards, they lead each suit as often, and they end games alike. HeartsNet plays
Ava's card in 57% of the plays with a choice and passes the same three cards in 53% of passes; Expert v2 in 41% and
11%.

**Ava's edge is small and real.** In the 542 games they played together Ava came first 32% of the time, HeartsNet 26%.
Over its plays, Ava's card gains 0.10 points a hand on HeartsNet's (Expert v2's: 4.1, not additive across plays, but it
ranks the situations). Most of the gain is in the leads: a lower card of the same suit (+0.16 a lead where they
differ), a spade instead of a diamond (+0.43), a club instead of a diamond (+0.24). The Expert's largest losses to Ava
are also its leads (0.6 to 1.3 points a lead where they differ, mid-hand with the queen out worst).

**What this means:** Ava has no rules to copy. What can be replicated is its choices: HeartsNet trained to play
Ava's card at Ava's positions, starting from its own weights (the arena allows its game records to be used for
training), and the Expert's leading rules studied against Ava's leads.

**HeartsNet taught Ava's choices does worse (2026-11-29; Harley: "Yes, train it").** `selfplay/imitate.py` rebuilt
422,620 of Ava's decisions (every play with a choice, and the three steps of each pass) and fine-tuned HeartsNet's own
weights toward them, pulled back toward HeartsNet's preferences (KL 0.5), 8 epochs; one game in ten held out. On the
held-out games it plays Ava's card 66.4% of the time (HeartsNet 61.6%; a looser version, KL 0.1 and 20 epochs, 68.4%).
In games, std-1, 1,600 a table, paired with HeartsNet on the same deals and seats:

| Table | HeartsNet | taught Ava's choices |
|---|---|---|
| three HeartsNets | 25.0% | 22.4% (−2.6 ± 2.4) |
| HeartsNet, Expert, Conservative | 42.7% | 39.1% (−3.6 ± 2.8) |

Copying Ava's choices more closely costs first places: what Ava does better can't be had by imitating its moves
from about 3,500 games, and the close copy loses some of what HeartsNet learned by itself. Not kept; the weights stay
in `out/imitate/` (not in git). What could still work: learning only from the decisions where Ava's card is shown to
gain (the rollouts above), or training HeartsNet anew on whole games under std-1 with the game score as input.
