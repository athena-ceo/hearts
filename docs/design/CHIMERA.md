<!-- Copyright (c) 2026 Athena Decision Systems SAS. All rights reserved. -->
<!-- Proprietary and confidential — unauthorized copying or distribution is prohibited. -->

# Chimera: rules decide, networks advise

Harley, 2026-12-19. Built and measured: v0 to v7 (see the CHANGELOG).

**Where it stands (v7, 2026-12-23).** The rules choose first, in the pass as in the play. Networks and imagined deals then
forecast what each choice leads to (my points, the queen, a moon of mine or an opponent's, the end of the game), and a
second set of rules may change the choice for one of those reasons. No network is ever asked which card it would play.

## The idea

Chimera is a new bot. Readable rules make every decision, and networks only answer questions that the rules ask by
name. Each card it plays is explained by the rule that chose it and by the network figures that rule read, such as
"West holds the queen of spades: 71%" or "chance of first place with this card: 34%, best other: 31%".

Today the two bots stand at either extreme. Heartthrob is all network: strong, and silent about why. Graybeard is all
rules: readable, but the measurements so far show where it falls short. Its guesses of the hidden hands and its
imagined opponents are weak, and readable rules can't make up for that by themselves.

## The test of success

Harley, 2026-12-19: "If there ends up being only one rule however this is a failed approach at an explainable strong
player." Chimera succeeds only if it ends with many rules, each with its measured gain, that explain most of its
decisions.

Harley, 2026-12-19: "It's not even about being stronger (although that would be great), it is about a new
architecture that nobody has tried yet that balances explainability with performance in a new way." Strength is
measured and wanted, not the bar: the point is the balance, read as the share of cards the rules choose against the
strength given up for it.

Harley, 2026-12-19: "The whole point is to have human understanding of how a top notch bot plays. Too much magic
and the explanation is not usable by a human to improve their play."  So the measure has two numbers: the share of
Chimera's cards chosen by rules a person can apply at the table, and its strength. The look-ahead is the referee:
the last resort for positions no readable rule covers yet (each such decision counted), and above all the judge that
finds where a human-style rule goes wrong and checks each new rule. Rules speak of what a player can know or roughly
estimate: cards still out, voids shown, points taken, the score, where the queen probably is and why.

## What the networks answer (the advisers)

Networks predict and assess; only rules prescribe (Harley, 2026-12-19). A network may say what the world is (who holds
what, whether someone is shooting), what other players will do, and what a position is worth. It never says what
Chimera should play: no "the network's favourite card", and no look-ahead limited to the network's top cards.

Search is symbolic too (Harley, 2026-12-19: "deterministic play or close to it is still symbolic"): imagining deals,
playing them out and solving the last tricks exactly are explicit procedures, so the look-ahead belongs to Chimera's
own reasoning; only the predictions it is fed come from networks.

Each adviser becomes a set of phrases in the rule vocabulary, like the phrases Graybeard's rules use today.

| Adviser | Questions it answers | Comes from |
|---|---|---|
| Hands | the chance that a given opponent holds a given card; that they are void in a suit; who holds the queen | Heartthrob's guessing network |
| Opponents | what each opponent is likely to play next | HeartsNet 2, as a model of the others |
| Outlook | for every legal card, the chance of first place after playing it out over imagined deals | Heartthrob v6's look-ahead, rating every legal card |
| Moon | the chance that someone shoots the moon this deal, and who | new, small network, or the guessing network's output |
| Game | the chance of first place for given totals | the score model both bots already use |

## What the rules do

- **Choose the card**, by reading the advisers: "play the card with the best outlook, unless another card's outlook
  is within 1 point and it keeps the queen safe".
- **Veto** where we know the networks go wrong: the endgame leaks found in the Ava study, moon defence, and the
  end-of-game decisions where the totals matter more than the deal.
- **Spend the thinking time**: think hard only when the outlook figures are close; play at once when a rule settles it.
- **Pass**, with the same advisers.

## How to start

1. **Chimera v0, the ceiling:** the referee alone, as one rule, "play the card with the best outlook", over every legal card. In the imagined deals
   the network plays the opponents (a prediction of their play) and, as a stand-in for speed, Chimera's own later
   cards; a test against play-outs where Chimera's own seat follows simple rules shows whether that stand-in matters.
   v0 differs from v6 and is measured against it. The real Chimera starts from the readable rules (Graybeard's) and
   pushes the referee's share of decisions down, rule by rule, towards v0's strength.
2. **Find where the readable rules disagree with the referee**, and what it costs, and group those positions into
   situations a rule can name.
3. **One rule per situation.** Add each with its own play test, so that every rule in Chimera has earned its place
   with a measured gain, and its firing rate is known.
4. **Then the pass, and whole-game rules** (whom to let take points, when to stop a moon).

The rules engine and vocabulary are Graybeard's. The networks run in C as Heartthrob's do, so the program fits the
arena's allowance as v6 does. The rules choose among cards already rated, so they add little to the fuel used.

## Questions for Harley

1. **Starting point.** RECOMMENDED: v0 as above, a single rule over the outlook, then rules where they measurably win.
   The alternative is to start from Graybeard's rules with the networks advising: more rules from day one, likely
   weaker at first.
2. **The arena.** Decided (Harley, 2026-12-19): Chimera replaces Narcissus (HeartsNet's program, the first network).
   Heartthrob stays.
