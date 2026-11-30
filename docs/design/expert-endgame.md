# Expert v2: playing the end of the game, with two new strategies, Extending and Shortening (Extending tried and removed)

Draft, 2026-11-29. Built as drafted the same day (Harley's go-ahead); measured below, and not yet better than 1986.

**Outcome (2026-11-29, evening; Harley's go-ahead to the plan in `expert-arena-study.md`):** Extending, in both its
forms (the rules below and directing the points), lost first places in every test and is removed from
`expert-v2.rules`; the knowledge it used stays in `knowledge.py` and the vocabulary. Shortening and the moon
safeguards stay. What makes v2 better than 1986 is shooting less, found in the arena's games (`expert-arena-study.md`).
The rest of this document is the record of the attempt. Asked by Harley on 2026-11-29: at the Hearts Bot Arena only first place counts, so
a second place is as good as a loss; the Expert should keep the game going as long as it can while working its way
into the lead, unless ending the game guarantees a win. It extends the TODO item "The Expert plays the end of the
game" (2026-11-28).

## Why

The game ends after the hand in which someone reaches 100, if the lowest score is then unique, and the lowest score
wins. The 1986 Expert never looks at the game score: it plays every hand as if it stood alone, so it ends games it
is losing. In its first 31 arena games, it was the one whose score passed 100 in 12, and once it lost on the last
hand while lowest before it. Its moons don't look at the score either; at the arena a moon gives the others 26 each,
so a moon can end the game for someone else.

## Two new strategies

In 1986 the Expert chooses, before the pass, after it and after every trick, among three strategies: **Minimizing**
(take as few points as possible), **Shooting** (take them all) and **Eclipsing** (stop an opponent's moon). Each
strategy has its own rules for passing, leading, following and dumping. Two more, for when the game can end this
hand (someone's score, with the points still out, can reach 100):

- **Extending**: the game must not end this hand, because the Expert would not win it. Nobody passes 100; and the
  points of the hand go where they close the gap between the Expert and the leader. Not "dump hearts on whoever
  takes the trick", but: hearts and the queen to the leader when the leader can take them without reaching 100;
  nothing to a player they would push over; points taken by the Expert itself only when nobody else can take them
  safely and it can afford them.
- **Shortening**: ending the game this hand guarantees the Expert the win. Points go to whoever will reach 100 (the
  queen first), the Expert takes none, and a moon that ends the game with the Expert lowest is worth trying.

"Guarantees" is taken literally: even if the Expert took every point still out in this hand, it would stay below
everyone else. A moon by someone else can't happen once two players have points; until then Shortening watches for
one.

Choosing among the five, after the 1986 choices:

1. An opponent's moon would end the game with the Expert not lowest, and one opponent has all the points so far:
   **Eclipsing**, at once (the 1986 rules wait until it is "suspected").
2. Ending the game this hand guarantees the win: **Shortening**.
3. The game can end this hand: **Extending**.
4. Otherwise, as in 1986: Minimizing, Shooting or Eclipsing. A 1986 decision to shoot is overruled when the moon's
   26 would end the game with someone else ahead.

## What the rules need to be able to say (new vocabulary, code)

The 97 rules can't see the game score, and the rule language compares numbers but can't add them. New phrases, each
one small function, in `hearts/players/expert/vocabulary.py`:

| Phrase | Means |
|---|---|
| `my score`, `the score of {opponent}` | the game score before this hand |
| `the points {opponent} has taken` | this hand (as `the points I have taken` is for me) |
| `my total`, `the total of {opponent}` | score plus points taken this hand: the score if the hand ended now |
| `the leader` | the opponent with the lowest total |
| `the opponent nearest the end` | the opponent with the highest total |
| `the lowest score of the others`, `the highest score of the others`, `the lowest total of the others`, `the highest total of the others` | over the three opponents |
| `the points still out` | the points not yet won this hand, outside the trick on the table |
| `the opponent taking the trick` | who wins the trick as it stands (correctly; the 1986 `winning so far` names the wrong seat, and stays as it is for the 97 rules) |
| `I am taking the trick` | the same, for me |
| `the only opponent with points` | when exactly one opponent has taken points this hand |
| `extending`, `shortening` | the two new strategies |

**The rule language itself** (the `rulebook` kernel) gains arithmetic, `{number} plus {number}` and
`{number} minus {number}`, which any rule base needs and which it lacks today. Harley allowed extending the language,
or letting rules call any function (2026-11-29). The draft keeps to named phrases: each is one small function
already, and the rules stay readable as sentences, as the 97 are.

Two parameters: `GameEnd: the score that ends the game = 100`, and `MoonAddsToOthers: whether a moon adds 26 to the
others = 1` (the arena's rule; 0 for the 1986 one, under which a moon can't end the game for someone else).

In the Expert's code: it learns the scores from the position it is given each hand (all our players receive them
already), and the two strategies get their rule classes (`extend.pass`, `extend.lead`, `extend.follow`,
`extend.dump`, and the same for `shorten`). A new strategy's classes hold only what differs; when none of its rules
fires, the Expert falls back on the Minimizing rules for the same play, so the 97 rules still do the ordinary work.

## The draft rules: Expert v2, a rule file of its own

Expert v2 gets its own rule file, `expert-v2.rules`, not a variant of the 1986 one, because some 1986 rules may need
changing as well (Harley, 2026-11-29). It starts as a copy of the 97 rules; every rule it adds, changes or removes
carries a `note "v2: ..."` saying what and why, so the file reads as the 1986 Expert plus marked changes. The 1986
rules stay untouched in `expert.rules`, labelled as the 1986 Expert, the rules of `Expert1986` at the arena and of
the Expert at our own tables, and still checked against the Medley listing by the conformance tests. The two are
compared with the rulebook's own `diff`. In the rules below, "the end" is `the score that ends the game`.

### Choosing the strategy

```
rule end.stop.moon in trick.evaluation weight 108
  reason "End - its moon would end the game against me: stopping it now."
  when
    whether a moon adds 26 to the others is 1
    my strategy is not eclipsing
    the only opponent with points exists
    the points I have taken are 0
    let the threat be the only opponent with points
    my score plus 26 is at least the end or the highest score of the others plus 26 is at least the end
    my score plus 26 is at least the score of the threat
  then
    the shooter is the threat
    adopt eclipsing

rule end.shorten in initial.evaluation, passin.evaluation, trick.evaluation weight 106
  reason "End - ending the game this hand wins it."
  when
    my strategy is not eclipsing
    the highest total of the others plus the points still out is at least the end
    my total plus the points still out is below the lowest total of the others
  then adopt shortening

rule end.extend in initial.evaluation, passin.evaluation, trick.evaluation weight 105
  reason "End - the game could end this hand, and not with me ahead."
  when
    my strategy is not eclipsing
    the highest total of the others plus the points still out is at least the end
      or my total plus the points still out is at least the end
  then adopt extending

rule end.moon.loses in initial.evaluation, passin.evaluation, trick.evaluation weight 104
  reason "End - a moon would end the game with someone else ahead: no shooting."
  when
    whether a moon adds 26 to the others is 1
    the highest score of the others plus 26 is at least the end
    my score is at least the lowest score of the others plus 26
  then adopt minimizing
```

`end.moon.loses` only matters when neither new strategy applies (rare: the moon's 26 reaches 100 though the hand's
points can't), and it is checked before the 1986 shoot tests. In `trick.evaluation` it would also stop a switch to
Eclipsing; it gets `my strategy is not eclipsing` and the 1986 eclipsing rules keep their place.

### Extending

```
rule ext.feed.leader.queen in extend.dump weight 100
  reason "Extending - the queen to the leader, who can take it without ending the game."
  when
    the queen is in my legal cards
    the opponent taking the trick is the leader
    the total of the leader plus the trick's points plus 13 is below the end
  then play the queen

rule ext.feed.leader.hearts in extend.dump weight 95
  reason "Extending - hearts to the leader."
  when
    the opponent taking the trick is the leader
    the total of the leader plus the trick's points plus the number of my legal cards in hearts is below the end
  then play the highest of my legal cards in hearts

rule ext.spare.the.end in extend.dump weight 90
  reason "Extending - no points for a player they would put over."
  when
    let the taker be the opponent taking the trick
    the total of the taker plus the trick's points plus 1 is at least the end
    let the safe cards be my legal cards except the point cards in my legal cards
    the safe cards are not empty
  then play the highest of the safe cards

rule ext.take.it.last in extend.follow weight 100
  reason "Extending - taking these points myself, so the game goes on."
  when
    the trick has 3 cards
    the trick's points are above 0
    let the taker be the opponent taking the trick
    the total of the taker plus the trick's points is at least the end
    my total plus the trick's points is below the end
    let the cards above be my legal cards in the lead suit higher than the trick's highest card
    the cards above are not empty
  then play the lowest of the cards above

rule ext.let.leader.have.it in extend.follow weight 95
  reason "Extending - the leader is taking points; staying under."
  when
    the opponent taking the trick is the leader
    the trick's points are above 0
    let the cards below be my legal cards in the lead suit lower than the trick's highest card
    the cards below are not empty
  then play the highest of the cards below
```

Dumping on the leader closes the gap the Expert has to make up; withholding points from the player nearest the end
keeps the game alive; taking points itself is the last resort, and only when it is surely the last to play. Anything
else falls back on Minimizing.

### Shortening

```
rule short.feed.queen in shorten.dump weight 100
  reason "Shortening - the queen to whoever will end the game."
  when
    the queen is in my legal cards
    the opponent taking the trick exists
  then play the queen

rule short.feed.hearts in shorten.dump weight 95
  reason "Shortening - hearts to whoever is taking the trick."
  when the opponent taking the trick exists
  then play the highest of my legal cards in hearts

rule short.moon.wins in trick.evaluation weight 107
  reason "Shortening - a moon ends the game with me ahead: going for it."
  when
    whether a moon adds 26 to the others is 1
    my strategy is shortening
    the highest score of the others plus 26 is at least the end
    my score is below the lowest score of the others plus 26
    (the number of players with points is 1 and the points I have taken are above 0)
      or the number of players with points is 0
    the number of the suits I hold is at most the number of my winner suits plus 1
  then adopt shooting
```

Feeding anyone is fine when Shortening: the win is certain whoever ends the game. The winning moon asks for one
suit fewer than the 1986 `te.go.for.it`, being worth a riskier try; the benchmark decides.

### Passing (both strategies)

```
rule ext.pass.away.from.the.end in extend.pass weight 100
  reason "Extending - not passing points to a player they could put over."
  when
    the receiver of my pass is the opponent nearest the end
    the total of the receiver of my pass plus 13 is at least the end
  then pass the highest of my hand except the point cards in my hand

rule short.pass.to.the.end in shorten.pass weight 100
  reason "Shortening - the queen to the player who will end the game."
  when
    I hold the queen
    the total of the receiver of my pass plus 13 is at least the end
  then pass the queen
```

(One more phrase: `the receiver of my pass`, the opponent the pass goes to.) The rest of the pass falls back on the
Minimizing passing rules.

### Left for later

- **Leading**, for both strategies: lead so that the trick is likely to go where the strategy wants the points
  (into the leader's long suits when Extending, into the suits the player nearest the end is void in when
  Shortening). It needs a phrase for an opponent's likely length in a suit, which the Expert's opponent model
  doesn't keep today.
- **Two players near the end** at once: Extending protects the one nearest; a finer rule would weigh both.

## How we would judge it

- **Tests:** each new phrase on built positions; each rule on a position where it must fire and one where it
  mustn't; the Expert without the variant plays exactly as before (the conformance tests against Medley stay green).
- **The measure is first places in games to 100 under the arena's rules**, never points per deal. Two ways:
  - Our own engine, which then needs the arena's end of game as a setting (it ends a game past 100, the arena at 100,
    and only when the lowest score is unique), beside the moon setting it already has: the Expert with and without
    the variant against the same opponents (HeartsNet, Conservative, a mix), thousands of games, fast.
  - The arena's runner: the two Expert programs against the house bots and our own, seats rotated, a few hundred
    games, as the arena plays them.
- **At the arena:** a new version of Expert1986 (its rating restarts) or a fourth bot after retiring one, which
  keeps the 1986 Expert's rating as a reference. RECOMMENDED: a new version of Expert1986, because the slots are full
  and the 1986 Expert's games so far already give the reference.

Size: the vocabulary, the two strategies in the Expert's code, the variant and their tests are a medium change; the
engine's end-of-game setting and the benchmark are small.

## Open questions

1. **How sure before Shortening?** The draft shortens only when the win is certain (even taking every point still
   out). A looser test ("ahead by more than 10") ends more games, a few of them wrongly. RECOMMENDED: certain, as
   Harley asked; the benchmark can show what a looser one would gain.
2. **Who gets the points when Extending:** the draft feeds the leader. Another reading: feed whoever is second,
   keeping the leader's lead from growing while the Expert catches up. RECOMMENDED: the leader, the player the
   Expert has to overtake; the benchmark can compare.
3. **The 1986 game itself.** Under the 1986 rule (−26 for the shooter) the moon rules switch themselves off with the
   parameter, and the rest applies to any game to 100. RECOMMENDED: the variant stays for the arena and benchmarks;
   the 1986 Expert at our own tables is left as it was.

## Built and measured, 2026-11-29

Built as drafted: `expert-v2.rules` (116 rules: the 97 of 1986, 6 of them changed, and 19 new, each marked "v2"), the
game-score phrases, arithmetic in the rule language, the two strategies falling back on Minimizing, and the engine's
`rules="std-1"` (the arena's moon and end of game). `arena/compare.py` plays the two Experts on the same deals, each
in every seat, against the same three opponents, under std-1, and counts first places.

| Table (the three opponents) | 1986 | v2 as drafted |
|---|---|---|
| HeartsNet, Conservative, 1986 Expert (1,200 games each) | 9.4% | 8.8% |
| Conservative, 1986 Expert, Conservative (1,200) | 31.8% | 29.6% |
| three 1986 Experts (1,200) | 25.0% | 22.7% |

V2 as drafted is worse. Switching groups of rules off, at the table of three 1986 Experts (1,200 games each, then
2,400 for the last three lines; the margin is about ±1.4 points at 1,200 paired games, ±1 at 2,400):

| Version | First places |
|---|---|
| 1986 | 25.0% |
| v2 | 22.7% |
| v2 without stopping a moon early (`end.stop.moon`) | 23.7% |
| v2 without Extending's play rules | 24.1% |
| only the changed 1986 rules (the moon safeguards), no new rule | 25.2% |
| only Shortening (and the safeguards) | 25.2% |
| v2 without passing away from the end (`ext.pass.away.from.the.end`) | 23.8% |
| Shortening and safeguards (2,400 games; 31.5% at the Conservatives' table against 31.3%) | 25.0% |
| ... plus Extending started only during play, when someone is within 13 of the end | 24.8% |
| ... plus stopping a moon only once its shooter has 10 points | 24.3% |

What it says so far:

- **Shortening and the moon safeguards do no harm and no measurable good** at these tables.
- **Stopping a moon early costs a point**: eclipsing means taking points on purpose, and one opponent holding the
  first points of a deal is usually not a moon.
- **Extending costs a point and a half as drafted**, most of it the pass that keeps the queen and high hearts away
  from the player near the end: they stay in the Expert's own hand. Feeding the leader and sparing the player near
  the end neither help nor hurt measurably.
- At a table with HeartsNet, the 1986 Expert wins under one game in ten, and its end of game hardly matters: the
  network wins most games before the end decides anything.

Not tried yet: the house bots of the arena as opponents (it is their kind of table where the Expert leads often, and
Shortening should matter most), and Extending rules that act on leads rather than dumps.

## Extending, rethought: knowing where the points will go (draft, for review)

Harley, 2026-11-29: Extending should decide where a deal's points end up, and for that the Expert should work out
the opponents' possible hands by constraint propagation: who holds the winners and losers of each suit, who wins a
given lead, who is void and will dump points on it.

### What we already know

- **Exact propagation exists**, three times over: `bench/rules/pr.lisp` (Medley), `bench/propagate.py` (a linear
  program) and `bench/hall.py` (a closed form, Hall's condition), the method of section 3.4 of the 1986 report. They
  agree on all 780 positions compared (`docs/benchmarks/differential.md`).
- **Fed to the existing rules it gained nothing**, for two reasons recorded there: few rules read voids, and the
  deductions come late (a new void in 6% of positions at tricks 4-6, 25% at 7-9, 75% at 10-12). A rule *built on*
  voids did gain, and its gain was larger with true voids than shown ones. The note's conclusion: "the useful
  knowledge looks probabilistic".
- So exact deduction alone will be silent most of the deal. Extending needs a probable answer from the first tricks.

### Two layers

1. **What is certain: card knowledge.** For every card not seen, which opponents can hold it: not one shown or proved
   void in its suit; the cards the Expert passed are known to be with the receiver until played; and each
   opponent's count of cards left. Hall's condition (the closed form of `bench/hall.py`) turns these into bounds on
   how many cards of each suit each opponent holds, proved voids and proved holdings, exactly as the 1986 report
   proposed. Moved into the Expert (`hearts/players/expert/knowledge.py`) and used by `bench/` from there, so there
   is one implementation in Python; the Lisp one stays with the Medley benchmarks.
2. **What is likely: where a lead's points go.** Deal the unseen cards many times at random (40 to 100 deals), each
   deal consistent with layer 1, and play out the trick from each: every opponent follows suit with a plain
   "Minimizing" choice (duck under the winning card if it can, else play its highest; when void, dump the queen,
   then its highest heart, then its highest card). Averaged over the deals, for each legal card the Expert could play:
   the chance each opponent takes the trick, and the points each can expect from it. Sampling turns "who could hold
   it" into "who probably holds it", which is the probabilistic knowledge the earlier study missed, and it handles
   voids, winners and dumped points in one count.

### New phrases (code), for the rules to use

| Phrase | Means |
|---|---|
| `the points {opponent} can expect if I play {card}` | layer 2, averaged over the sampled deals |
| `the chance that {opponent} takes the trick if I play {card}` | layer 2 |
| `the risk that {opponent} passes the end if I play {card}` | the share of sampled deals where its total, with this trick, reaches the end |
| `the card that sends the most points to {opponent}` / `the fewest` | over my legal cards, with the expected points |
| `{opponent} is void in {suit}`, `{opponent} may hold {card}`, `{opponent} surely holds {card}` | layer 1 |

### Directing the points (Extending, redrafted)

Harley, 2026-11-29: knowing who is likely to win each trick, and which tricks are likely to carry points, the Expert
chooses its card, leads first of all, to direct the points: **toward the player closest to 100 when it is winning,
toward the current winner when it is not.** So the target depends on the standing, and so do the limits:

| Standing (totals this deal) | Target of the points | Limit |
|---|---|---|
| The Expert is the lowest | the opponent nearest the end | none: if the target passes the end and the Expert stays lowest, the Expert wins; it only avoids taking points itself |
| The Expert is not the lowest | the leader (lowest opponent) | nobody may pass the end: no card whose risk of putting an opponent over is above the accepted risk |
| Ending the game this deal guarantees the win | anyone who will end it | none (Shortening, as built) |

"Directing" applies once the game can end this deal (the condition of Extending above, which stays); before that the
Expert minimizes as in 1986. Leads matter most: the leader of a trick chooses the suit, and with it who is likely to
win and who, being void, may dump points on it. In the rule language:

```
rule dir.push.to.the.end in extend.lead, extend.follow, extend.dump weight 100
  reason "Directing - I'm ahead: points toward the player nearest the end."
  when
    my total is below the lowest total of the others
    let the card be the card among my legal cards that sends the most points to the opponent nearest the end
    the points the opponent nearest the end can expect if I play the card are above 0
  then play the card

rule dir.feed.the.leader in extend.lead, extend.follow, extend.dump weight 95
  reason "Directing - I'm behind: points toward the leader, nobody over the end."
  when
    my total is at least the lowest total of the others
    let the safe cards be my legal cards whose risk of putting an opponent over the end is below the accepted risk
    the safe cards are not empty
    let the card be the card among the safe cards that sends the most points to the leader
  then play the card

rule dir.least.harm in extend.lead, extend.follow, extend.dump weight 90
  reason "Directing - every card risks ending the game against me: the least risky."
  when my total is at least the lowest total of the others
  then play the card among my legal cards with the least risk of putting an opponent over the end
```

`the card among {cards} that sends the most points to {opponent}` breaks ties by the fewest points to the Expert
itself; with no points likely anywhere, the rules fall through to the 1986 Minimizing rules. One more phrase:
`the accepted risk` (a parameter, `AcceptedRisk`, set by the comparison). The two dump rules and the pass rule that
cost points earlier are dropped. Shortening and the moon safeguards stay as they are; Shortening becomes the case of
this table where the win is certain.

### What it costs

- **In the arena program**, each Extending decision deals and plays out up to 100 tricks per legal card. In plain
  Python that is a few thousand trick simulations a decision; measured before entering, against the fuel allowance
  (2 billion instructions a decision, 10 a deal). The number of sampled deals is a parameter, so it can be cut.
- **Size:** large: card knowledge and its tests (with a check that every bound holds against the real hands, as
  `bench/propagate.py` does), the sampling estimator and its tests, the phrases, the redrafted rules, then the same
  comparison as above, 1,200 to 2,400 games per version per table, under the arena's rules, and against the arena's
  house bots.

### Open questions

0. **Who counts as "winning"** when the Expert's total ties the lowest of the others: RECOMMENDED not winning (the
   game would not end on a tie for lowest), so it feeds the leader.
1. **How the opponents are assumed to play** in the sampled tricks. RECOMMENDED: the plain Minimizing choice above,
   the same for every opponent; modelling each arena opponent separately is a later refinement, from their games.
2. **The risk to accept** ("below 0.1" above). RECOMMENDED: a parameter, set by the comparison.
3. **Layer 1 alone first?** It is cheaper and exact, but the earlier study says it comes late. RECOMMENDED: build both
   layers together, since the rules need layer 2's answers from the first trick.

## Directing built and measured, 2026-11-29

Built as designed: `knowledge.py` (the exact bounds, moved from `bench/hall.py`; deals of the unseen cards consistent
with them; the trick played out in 40 sampled deals with a plain Minimizing opponent), its phrases, and the three
directing rules in place of the first Extending rules and `end.stop.moon`. Checked: at every decision of 12 whole
games, more than 1,000 positions, the real hands fit everything the Expert holds for certain, and every sampled deal
could be the real one.

First places, the 1986 Expert against v2 with directing, 2,400 games each, same deals and seats, std-1:

| Table | 1986 | v2 directing | difference (95%) |
|---|---|---|---|
| three 1986 Experts | 25.0% | 23.2% | -1.8 ± 1.2 |
| Conservative, Expert, Conservative | 31.4% | 28.5% | -3.0 ± 1.2 |
| HeartsNet, Conservative, Expert | 11.4% | 10.1% | -1.2 ± 0.9 |

Rule by rule, at the Conservatives' table (2,400 games each): without any directing rule 31.5%; without
`dir.feed.the.leader` 30.6%; without `dir.push.to.the.end` 29.0%; without `dir.least.harm` 28.6%; directing only among
the cards as safe as the best for the Expert itself 29.9%. Every directing rule costs first places, feeding the leader
most.

**How much the end of the game can be worth** (the 1986 Expert, 2,400 games at each of two tables): it goes into the
last deal as the lowest and loses in 2.9% to 3.4% of games, and goes into it 1 to 10 points behind the lowest in 10%
to 12%. Those are the games end-of-game play can change: a few points of first places at most, against the 1 to 3
the directing rules lose. Choosing a card for where *others'* points go gives up some of the 1986 rules' care for the
Expert's own points, and that care is worth more than the end of the game at these tables.

What stands: Shortening and the moon safeguards (even with 1986). What doesn't: the first Extending rules, early
eclipsing, and directing as built. The knowledge and the estimate are sound and tested, and remain available to
other rules.
