# Copyright (c) 2026 Athena Decision Systems SAS.
"""What the Expert's rules can say.  Every phrase is one function of the 1986 system, with its exact results and quirks
(see cardlib.py and memory.py), and the subject of every phrase is the Expert.

To see it all as a rule author does:  python -m rulebook phrases --vocabulary hearts.players.expert.vocabulary:VOCABULARY
"""
from hearts.cards import PASS_OFFSET, RANK_OF
from rulebook import Vocabulary

from ..cardlib import (QUEEN, SUIT_CARDS, bridge_points, cards_between, cards_of_suit, cards_of_suits, create_card,
                       eliminate_suit, eliminate_suits, high_spades, higher, intersection, ldifference, lower, max_card,
                       min_card, point_cards, remove_card, shortest_suit, RuleError)

POOR_SPADES, WEAKEST_SUIT = "Poor Spades Protection", "WeakestSuit"
WHERE = {0: "My", 1: "Left", 2: "Across", 3: "Right"}  # PlayerLoc, by how many seats on from me.

v = VOCABULARY = Vocabulary()
v.type("rank", phrases=False)
v.parents["number"] = ("rank",)
v.type("card")
v.type("cards", element="card")
v.type("suit")
v.type("suits", element="suit")
v.type("strategy")
v.type("opponent")

# ---- constants

for word, suit in (("clubs", "C"), ("diamonds", "D"), ("hearts", "H"), ("spades", "S")):
    v.constant(word, suit, "suit")
for word, strategy in (("minimizing", "Minimizing"), ("shooting", "Shooting"), ("eclipsing", "Eclipsing"),
                       ("shortening", "Shortening")):
    v.constant(word, strategy, "strategy")
for word, rank in (("jack", "J"), ("king", "K"), ("ace", "A")):
    v.constant(word, rank, "rank")
v.constant("the queen", QUEEN, "card")

# ---- any cards

v.term("the {rank} of {suit}", "card", lambda me, rank, suit: create_card(rank, suit))
v.term("{rank} of {suit}", "card", lambda me, rank, suit: create_card(rank, suit))
v.term("the suit of {card}", "suit", lambda me, card: card[0] if card else None)
v.term("the highest of {cards}", "card", lambda me, cards: max_card(cards))
v.term("the lowest of {cards}", "card", lambda me, cards: min_card(cards))
v.term("the first of {cards}", "card", lambda me, cards: cards[0] if cards else None)
v.term("the high spade of {cards}", "card", lambda me, cards: high_spades(cards))
v.term("{cards} in {suit}", "cards", lambda me, cards, suit: cards_of_suit(cards, suit))
v.term("{cards} in {suits}", "cards", lambda me, cards, suits: cards_of_suits(cards, suits))
v.term("{cards} except {suit}", "cards", lambda me, cards, suit: eliminate_suit(cards, suit))
v.term("{cards} except {suits}", "cards", lambda me, cards, suits: eliminate_suits(cards, suits))
v.term("{cards} except {card}", "cards", lambda me, cards, card: remove_card(cards, card))
v.term("{cards} except {cards}", "cards", lambda me, cards, others: ldifference(cards, others))
v.term("{cards} that are also in {cards}", "cards", lambda me, cards, others: intersection(cards, others))
v.term("{cards} plus {cards}", "cards", lambda me, cards, others: cards + others)
v.term("{cards} lower than {card}", "cards", lambda me, cards, card: [c for c in cards if lower(c, card)])
v.term("{cards} higher than {card}", "cards", lambda me, cards, card: [c for c in cards if higher(c, card)])
v.term("the point cards in {cards}", "cards", lambda me, cards: point_cards(cards))
v.term("the shortest suit of {cards}", "suit", lambda me, cards: shortest_suit(cards))
v.term("the bridge points of {cards}", "number", lambda me, cards: bridge_points(cards))
v.term("the cards between {card} and {card}", "cards", lambda me, a, b: cards_between(a, b))
v.test("{card} is higher than {card}", lambda me, a, b: higher(a, b))
v.test("{card} is lower than {card}", lambda me, a, b: lower(a, b))

# ---- my cards

v.term("my legal cards", "cards", lambda me: me.legals)
v.term("my hand", "cards", lambda me: me.hand.cards())
v.term("my {suit}", "cards", lambda me, suit: me.hand.in_suit(suit))
v.term("my face cards", "cards", lambda me: me.hand.face_cards())
v.term("the cards i was passed", "cards", lambda me: me.pass_in_cards)
v.term("the cards i am passing", "cards", lambda me: list(me.pass_cards))


def _dangerous(me):
    """My highest card of each suit I hold, when a lower card of that suit is still in another hand: the card that takes
    the trick if someone leads that suit low."""
    left = set(me.history.cards_left())
    mine = me.hand.cards()
    out = []
    for suit in "CDHS":
        held = [c for c in mine if c[0] == suit]
        if held:
            top = max_card(held)
            if any(c[0] == suit and lower(c, top) and c not in mine for c in left):
                out.append(top)
    return out


v.term("my dangerous cards", "cards", _dangerous)
def _may_lose(me):
    """My cards that could lose a trick when I lead my suits from the top, were all the cards left of each suit in one
    hand: in a suit where I hold as many of the highest cards as there are cards left, none can."""
    mine = me.hand.cards()
    out = [c for c in me.history.cards_left() if c not in mine]
    losing = []
    for suit in "CDHS":
        held, left = cards_of_suit(mine, suit), cards_of_suit(out, suit)
        winners = [c for c in held if all(higher(c, o) for o in left)]
        if len(winners) < len(left):
            losing += [c for c in held if c not in winners]
    return losing


v.term("my cards that may lose a trick", "cards", _may_lose)
v.term("{cards} in suits where i hold at most {number}", "cards",
       lambda me, cards, n: [c for c in cards if len(me.hand.in_suit(c[0])) <= n])
v.term("the suits i hold", "suits", lambda me: me.history.suits_with_cards())
v.term("the queen if i can otherwise {card}", "card", lambda me, card: QUEEN if QUEEN in me.legals else card)
v.test("i hold the queen", lambda me: me.maggie_location == "InHand")

# ---- the trick

v.term("the trick's cards", "cards", lambda me: me.current_trick.cards)
v.term("the lead suit", "suit", lambda me: me.current_trick.lead_suit)
v.term("the trick's points", "number", lambda me: me.current_trick.points())
v.term("the trick's highest card", "card", lambda me: max_card(me.current_trick.cards, me.current_trick.lead_suit))
v.term("the trick's card from {opponent}", "card", lambda me, op: me.current_trick.play_of(op.seat))
v.term("the trick number", "number", lambda me: me.trick_number)
v.test("the trick has {number} cards", lambda me, n: len(me.current_trick.cards) == n)
v.test("i did not win the trick", lambda me: me.current_trick.winner != me.seat)
v.test("{opponent} won the trick", lambda me, op: me.current_trick.winner == op.seat)
# Trick.WinnerSoFar has a 1986 bug, kept: it usually names the wrong seat.  See Trick.who_played.
v.test("{opponent} is winning so far", lambda me, op: op.seat == me.current_trick.winner_so_far())
v.test("{opponent} is not winning so far", lambda me, op: op.seat != me.current_trick.winner_so_far())

# ---- the deal so far

v.test("the queen has been played", lambda me: me.maggie_status == "Played")
v.test("the queen has not been played", lambda me: me.maggie_status == "NotPlayed")
v.term("the points i have taken", "number", lambda me: me.history.points["My"])
v.term("the number of players with points", "number", lambda me: me.history.number_with_points())
v.term("the cards left", "cards", lambda me: me.history.cards_left())
v.term("the winner of {suit}", "card", lambda me, suit: me.history.get_winner(suit))
v.term("my non-winners in {suit}", "cards", lambda me, suit: me.history.non_winners(suit))
v.term("my losers in {suit}", "cards", lambda me, suit: me.history.losers(suit))
v.term("the non-winners among {cards}", "cards", lambda me, cards: me.history.non_winners(None, cards))
v.term("the non-winners in {suit} among {cards}", "cards", lambda me, suit, cards: me.history.non_winners(suit, cards))
v.term("the winners among {cards}", "cards", lambda me, cards: me.history.winners(None, cards))
v.term("the losers among {cards}", "cards", lambda me, cards: me.history.losers(None, cards))
v.test("{card} is equivalent to {card}", lambda me, a, b: me.history.equivalent(a, b))
v.test("{card} is not equivalent to {card}", lambda me, a, b: me.history.equivalent(a, b, True))
v.term("the highest card equivalent to {card}", "card", lambda me, card: me.history.highest_equivalent(card))
v.term("the highest card equivalent to {card} among {cards}", "card",
       lambda me, card, cards: me.history.highest_equivalent(card, cards))
v.term("the lowest card equivalent to {card} among {cards}", "card",
       lambda me, card, cards: me.history.lowest_equivalent(card, cards))
v.term("my winner suits", "suits", lambda me: me.history.winner_suits())
v.test("{suit} is a winner suit", lambda me, suit: me.history.winner_suit(suit))
v.term("the suits where every card left is mine", "suits", lambda me: me.history.all_card_suits())
v.term("the suit with the fewest winners other than {suit}", "suit", lambda me, suit: me.history.fewest_winners(suit))

# ---- strategy and the other players

v.term("my strategy", "strategy", lambda me: me.strategy)
v.term("the left opponent", "opponent", lambda me: me.left)
v.term("the right opponent", "opponent", lambda me: me.right)
v.term("the opponent across", "opponent", lambda me: me.across)
v.term("the shooter", "opponent", lambda me: me.shooter)
v.term("the opponent", "opponent", lambda me: me.opponent)
v.term("the void suits of {opponent}", "suits", lambda me, op: op.voids)
v.term("the void suits of hearty non-shooters", "suits", lambda me: me.hearty_non_shooter_void_suits())
v.term("the void suits of hearty opponents", "suits", lambda me: me.hearty_opponent_void_suits())
v.term("the last card played by {opponent}", "card", lambda me, op: op.last_card_played())
v.test("{opponent} is suspected of shooting", lambda me, op: me.suspects(op))

# ---- the game score (Expert v2; the 1986 rules never read it)
#
# A score is the game's before this deal; a total is the score plus the points taken this deal, the score if the deal
# ended now (before counting a moon).  "The others" are the three opponents.

def _where(me, op):
    return WHERE[(op.seat - me.seat) % 4]


def _total(me, where):
    return me.scores[where] + me.history.points[where]


def _opponents(me):
    return (me.left, me.across, me.right)


def _taking(me):
    """The seat that wins the trick on the table as it stands, or the finished trick's winner."""
    trick = me.current_trick
    if trick is None or not trick.cards:
        return None
    if trick.winner is not None:
        return trick.winner
    suit = trick.lead_suit
    best = max((i for i, c in enumerate(trick.cards) if c[0] == suit), key=lambda i: RANK_OF[trick.cards[i]])
    return (trick.leader - 1 + best) % 4 + 1


def _opponent_taking(me):
    seat = _taking(me)
    return None if seat in (None, me.seat) else me.get_opponent(seat)


def _points_still_out(me):
    trick = me.current_trick
    on_table = trick.points() if trick is not None and trick.winner is None else 0
    return 26 - sum(me.history.points.values()) - on_table


def _only_opponent_with_points(me):
    holders = [op for op in _opponents(me) if me.history.points[_where(me, op)] > 0]
    return holders[0] if len(holders) == 1 else None


def _receiver(me):
    return me.get_opponent((me.seat - 1 + PASS_OFFSET[me.pass_dir]) % 4 + 1) if me.pass_dir else None


v.term("my score", "number", lambda me: me.scores["My"])
v.term("the score of {opponent}", "number", lambda me, op: me.scores[_where(me, op)])
v.term("the points {opponent} has taken", "number", lambda me, op: me.history.points[_where(me, op)])
v.term("my total", "number", lambda me: _total(me, "My"))
v.term("the total of {opponent}", "number", lambda me, op: _total(me, _where(me, op)))
v.term("the lowest score of the others", "number", lambda me: min(me.scores[_where(me, op)] for op in _opponents(me)))
v.term("the highest score of the others", "number", lambda me: max(me.scores[_where(me, op)] for op in _opponents(me)))
v.term("the highest score of all", "number", lambda me: max(me.scores.values()))
v.term("the lowest total of the others", "number", lambda me: min(_total(me, _where(me, op)) for op in _opponents(me)))
v.term("the highest total of the others", "number",
       lambda me: max(_total(me, _where(me, op)) for op in _opponents(me)))
v.term("the leader", "opponent", lambda me: min(_opponents(me), key=lambda op: _total(me, _where(me, op))))
v.term("the opponent nearest the end", "opponent",
       lambda me: max(_opponents(me), key=lambda op: _total(me, _where(me, op))))
v.term("the points still out", "number", _points_still_out)
v.term("the opponent taking the trick", "opponent", _opponent_taking)
v.test("i am taking the trick", lambda me: _taking(me) == me.seat)
v.term("the only opponent with points", "opponent", _only_opponent_with_points)
v.term("the receiver of my pass", "opponent", _receiver)

# ---- what the Expert knows of the opponents' hands, and where a card's points probably go (Expert v2, knowledge.py)

def _estimated(me, card):
    if card not in me.legals:
        raise RuleError(f"no estimate for {card}, which isn't a legal card")
    return me.estimate()


def _points_to(me, op, card):
    return _estimated(me, card).points[card][me.knowledge().index(op)]


def _risk(me, card):
    return _estimated(me, card).risk[card]


def _most_to(me, cards, op):
    """The card sending the most points to this opponent; ties to the fewest for me, then the lowest card."""
    if not cards:
        return None
    estimate = me.estimate()
    o = me.knowledge().index(op)
    return max(cards, key=lambda c: (estimate.points[c][o], -estimate.mine[c], -RANK_OF[c], c))


def _least_risk(me, cards):
    if not cards:
        return None
    estimate = me.estimate()
    return min(cards, key=lambda c: (estimate.risk[c], estimate.mine[c], RANK_OF[c], c))


v.term("the points {opponent} can expect if i play {card}", "number", _points_to)
v.term("the points i can expect if i play {card}", "number", lambda me, card: _estimated(me, card).mine[card])
v.term("the chance that {opponent} takes the trick if i play {card}", "number",
       lambda me, op, card: _estimated(me, card).takes[card][me.knowledge().index(op)])
v.term("the risk of putting an opponent over the end if i play {card}", "number", _risk)
v.term("{cards} whose risk of putting an opponent over the end is below {number}", "cards",
       lambda me, cards, limit: [c for c in cards if _risk(me, c) < limit])
v.term("the card among {cards} that sends the most points to {opponent}", "card", _most_to)
v.term("{cards} that give me the fewest points", "cards",
       lambda me, cards: (lambda e: [c for c in cards if e.mine[c] <= min(e.mine[x] for x in cards) + 0.25])(
           me.estimate()) if cards else [])
v.term("the card among {cards} with the least risk of putting an opponent over the end", "card", _least_risk)
v.test("{opponent} is void in {suit}", lambda me, op, suit: me.knowledge().void(op, suit))
v.test("{opponent} may hold {card}", lambda me, op, card: me.knowledge().may_hold(op, card))
v.test("{opponent} surely holds {card}", lambda me, op, card: me.knowledge().surely_holds(op, card))

# ---- what a play says of the cards not played (Expert v3, expert-v3.rules), about a finished trick

def _before(me, op):
    """The cards played to the trick before this opponent's."""
    return me.current_trick.cards[:(op.seat - me.current_trick.leader) % 4]


def _to_beat(me, op):
    return max_card(_before(me, op), me.current_trick.lead_suit)


def _followed(me, op):
    return bool(_before(me, op)) and me.current_trick.play_of(op.seat)[0] == me.current_trick.lead_suit


def _queen_out(me, op):
    """Not played in an earlier trick, nor in this one before the opponent's turn."""
    trick = me.current_trick
    return QUEEN not in _before(me, op) and (QUEEN in trick.cards or QUEEN not in me.history.played)


v.term("the cards of {suit}", "cards", lambda me, suit: SUIT_CARDS[suit])
v.term("the cards outside {suit}", "cards", lambda me, suit: [c for s, cs in SUIT_CARDS.items() if s != suit for c in cs])
v.term("the cards higher in their suit than each card i was passed", "cards",
       lambda me: [c for mine in me.pass_in_cards for c in SUIT_CARDS[mine[0]] if higher(c, mine)])
v.term("the cards lower in their suit than each card i was passed", "cards",
       lambda me: [c for mine in me.pass_in_cards for c in SUIT_CARDS[mine[0]] if lower(c, mine)])
v.term("the card to beat for {opponent}", "card", _to_beat)
v.test("{opponent} led the trick", lambda me, op: me.current_trick.leader == op.seat)
v.test("{opponent} played last", lambda me, op: len(_before(me, op)) == 3)
v.test("{opponent} did not play last", lambda me, op: len(_before(me, op)) < 3)
v.test("{opponent} ducked", lambda me, op: _followed(me, op) and lower(me.current_trick.play_of(op.seat), _to_beat(me, op)))
v.test("{opponent} went over",
       lambda me, op: _followed(me, op) and higher(me.current_trick.play_of(op.seat), _to_beat(me, op)))
v.test("{opponent} could not follow", lambda me, op: bool(_before(me, op)) and not _followed(me, op))
v.test("the queen was still out when {opponent} played", _queen_out)

# ---- conclusions

v.action("play {card}", lambda me, card: card, goal="PlayCard")

# Chimera (docs/design/CHIMERA.md): what its advisers say, for a player that has them (Chimera.outlook).  Networks
# predict and assess; the rules decide.  The outlook of a card is its chance, in per cent, of finishing first after
# playing it, averaged over imagined deals played out to the end.
v.test("the outlook is known", lambda me: bool(me.outlook()))
v.term("the card with the best outlook", "card",
       lambda me: max(me.outlook(), key=me.outlook().get) if me.outlook() else None)
v.term("the outlook of {card}", "number", lambda me, card: 100 * (me.outlook() or {}).get(card, 0.0))
v.term("the card my rules chose", "card", lambda me: me.chosen)
v.term("the chance that {opponent} holds {card}", "number", lambda me, op, card: 100 * me.holds(op, card))
v.term("the chance that {opponent} is void in {suit}", "number", lambda me, op, suit: 100 * me.void_chance(op, suit))


def _given_up(me):
    """How much less chance of finishing first the rules' card leaves than the best card, in points; 100 for a card
    the look-ahead dropped after its first deals as clearly worse than two others (it rates only those to the end)."""
    outlook = me.outlook()
    if not outlook:
        return 0.0
    if me.chosen not in outlook:
        return 100.0
    return 100 * (max(outlook.values()) - outlook[me.chosen])
v.term("the chance my rules' card gives up", "number", lambda me: _given_up(me))


# What the look-ahead forecasts after each card (chimera/foresight.py), for a player whose look-ahead gives forecasts.
v.test("the forecast is known", lambda me: me.chosen in (me.outlook() or {}))
v.term("my rules' card", "card", lambda me: me.chosen)
v.term("how often {card} costs me the queen", "number", lambda me, card: 100 * me.outlook()[card].queen)
v.term("how often {card} shoots me the moon", "number", lambda me, card: 100 * me.outlook()[card].moon)
v.term("how often {card} lets an opponent shoot the moon", "number", lambda me, card: 100 * me.outlook()[card].their_moon)
v.term("the points saved by {card}", "number", lambda me, card: me.outlook()[me.chosen].cost - me.outlook()[card].cost)
v.term("the card that shoots the moon most often", "card",
       lambda me: max(me.outlook(), key=lambda c: (me.outlook()[c].moon, -me.outlook()[c].points)))
v.term("the card that costs me the least", "card", lambda me: min(me.outlook(), key=lambda c: me.outlook()[c].cost))
v.term("how often {card} ends the game in first place", "number", lambda me, card: 100 * me.outlook()[card].ending)

# The last word (Chimera v9): the chance of finishing first after each card, from Chimera.chances.
v.test("the chances of first place are known", lambda me: me.settled in me.chances())
v.term("my chance of first place before this deal", "number", lambda me: 100 * me.standing())
v.term("the card with the best chance of first place", "card", lambda me: max(me.chances(), key=me.chances().get))
v.term("the chance of first place gained by {card}", "number",
       lambda me, card: 100 * (me.chances()[card] - me.chances()[me.settled]))
v.term("the share of my chance gained by {card}", "number",
       lambda me, card: 100 * (me.chances()[card] - me.chances()[me.settled]) / me.standing())

# What those forecasts are worth at this score (score-prices.rules), in points of mine.
v.action("value my moon at {number}", lambda me, worth: (float(worth),), goal="MoonWorth")  # (0,): a rule that answers 0 has fired
v.action("value their points at {number} and {number} and {number}",
         lambda me, lowest, middle, highest: (float(lowest), float(middle), float(highest)), goal="PointsWorth")

# The same for the pass: what each hand I could keep would cost (chimera/costs.py).
v.type("pass", phrases=False)
v.test("the passing forecast is known", lambda me: me.rules_pass in (me.passes or {}))
v.term("my rules' pass", "pass", lambda me: me.rules_pass)
v.term("the pass that keeps the cheapest hand", "pass",
       lambda me: min(me.passes, key=lambda p: me.passes[p].kept_cost))
v.term("the points saved after {pass}", "number",
       lambda me, given: me.passes[me.rules_pass].kept_cost - me.passes[given].kept_cost)
v.term("how often I take the queen after {pass}", "number", lambda me, given: 100 * me.passes[given].queen)
v.term("how often I shoot the moon after {pass}", "number", lambda me, given: 100 * me.passes[given].moon)
v.term("how often an opponent shoots the moon after {pass}", "number", lambda me, given: 100 * me.passes[given].their_moon)
v.action("make {pass}", lambda me, given: given, goal="Pass")
v.action("adopt {strategy}", lambda me, strategy: strategy, goal="Strategy")
v.action("keep back {cards}", lambda me, cards: cards and me.kept_back.extend(cards) is None, goal="KeepBack")
v.action("keep back {card}", lambda me, card: card and me.kept_back.append(card) is None, goal="KeepBack")
v.action("pass {card}", lambda me, card: me.do_pass([card]), goal="More Cards Selected")
v.action("pass {cards}", lambda me, cards: me.do_pass(cards), goal="More Cards Selected")


def _set_shooter(me, op):
    me.shooter = op
    return True


def _certainty(me, op, strategy, certainty):
    op.update_certainty(strategy, certainty)
    return True


def _evidence(me, cards, times, op):
    op.update_odds(cards, times)
    return True


v.action("the shooter is {opponent}", _set_shooter)
v.action("{cards} are {number} times as likely with {opponent}", _evidence, goal="Evidence")
v.action("{card} is {number} times as likely with {opponent}", lambda me, card, times, op: _evidence(me, [card], times, op),
         goal="Evidence")
v.action("{opponent} is {strategy} with certainty {number}", _certainty, goal="Certainty")
v.fact("my spade protection is poor", POOR_SPADES)
v.derived("the weakest suit", "suit", WEAKEST_SUIT)

