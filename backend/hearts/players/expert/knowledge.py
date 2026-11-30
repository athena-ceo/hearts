# Copyright (c) 2026 Athena Decision Systems SAS.
"""What the Expert knows of the opponents' hands, for certain and probably (Expert v2, 2026-11-29).

For certain: which opponent can hold each card not yet seen, from the voids shown (in finished tricks and in the trick
on the table), the cards the Expert passed (with their receiver until played), and how many cards each opponent has
left.  Cards of a suit are interchangeable apart from the passed ones, so the bounds on how many cards of each suit an
opponent holds form a transportation problem; Hall's condition decides it, in the closed form of the 1986 report's
section 3.4 (medley: bench/rules/pr.lisp, checked against a linear program by bench/propagate.py).

Probably: deals of the unseen cards, at random and consistent with the above, and the trick on the table played out
in each, every opponent playing a plain Minimizing card.  Averaged, they say for each card the Expert could play who
probably takes the trick and how many points each player can expect from it.
"""
import random

from hearts.cards import DECK, RANK_OF, points
from hearts.rules import legal_cards

SUITS = "CDHS"


def feasible(supply, need, allowed):
    """Can supply[s] cards of each suit fill need[o] places of each opponent, a suit going only where allowed[s][o]?
    Hall's condition, since the total supply is the total need."""
    for mask in range(1, 16):
        total = sum(supply[s] for s in range(4) if mask >> s & 1)
        room = sum(need[o] for o in range(3) if any(mask >> s & 1 and allowed[s][o] for s in range(4)))
        if total > room:
            return False
    return True


def bounds(supply, need, allowed):
    """(low, high): the fewest and most cards of suit s opponent o can hold, low[s][o] and high[s][o]."""
    low = [[0] * 3 for _ in range(4)]
    high = [[0] * 3 for _ in range(4)]
    for s in range(4):
        for o in range(3):
            if not allowed[s][o]:
                continue
            for k in range(min(supply[s], need[o]), 0, -1):
                a, b = list(supply), list(need)
                a[s] -= k
                b[o] -= k
                if feasible(a, b, allowed):
                    high[s][o] = k
                    break
            least = 0
            for mask in range(1, 16):
                if not mask >> s & 1 or any(mask >> t & 1 and t != s and allowed[t][o] for t in range(4)):
                    continue
                total = sum(supply[t] for t in range(4) if mask >> t & 1)
                others = sum(need[p] for p in range(3)
                             if p != o and any(mask >> t & 1 and allowed[t][p] for t in range(4)))
                least = max(least, total - others)
            low[s][o] = least
    return low, high


class Knowledge:
    """The certain part, for one decision.  Opponents are indexed 0, 1, 2: left, across, right."""

    def __init__(self, me):
        self.me = me
        self.opponents = (me.left, me.across, me.right)
        trick = me.current_trick
        on_table = list(trick.cards) if trick is not None and trick.winner is None else []
        seen = set(me.history.played) | set(on_table)
        mine = set(me.hand.cards())
        self.unseen = [c for c in DECK if c not in seen and c not in mine]
        finished = len(me.history.played) // 4
        played_now = {(trick.leader - 1 + i) % 4 + 1 for i in range(len(on_table))}
        voids = []
        for op in self.opponents:
            shown = set(op.voids)
            if on_table and op.seat in played_now:
                card = trick.play_of(op.seat)
                if card[0] != on_table[0][0]:
                    shown.add(on_table[0][0])
            voids.append(shown)
        self.count = [13 - finished - (op.seat in played_now) for op in self.opponents]
        self.pinned = [[c for c in op.hand_cards if c in self.unseen] for op in self.opponents]
        pinned = {c for p in self.pinned for c in p}
        self.free = [c for c in self.unseen if c not in pinned]
        self.allowed = [[SUITS[s] not in voids[o] for o in range(3)] for s in range(4)]
        self.supply = [sum(c[0] == SUITS[s] for c in self.free) for s in range(4)]
        self.need = [self.count[o] - len(self.pinned[o]) for o in range(3)]
        self.low, self.high = bounds(self.supply, self.need, self.allowed)

    def index(self, op):
        return self.opponents.index(op)

    def void(self, op, suit):
        """Proved or shown: it can hold no card of the suit."""
        o, s = self.index(op), SUITS.index(suit)
        return self.high[s][o] == 0 and not any(c[0] == suit for c in self.pinned[o])

    def may_hold(self, op, card):
        o = self.index(op)
        return card in self.pinned[o] or (card in self.free and self.high[SUITS.index(card[0])][o] > 0)

    def surely_holds(self, op, card):
        """It must: the card is pinned to it, or it is the only opponent that can hold the card's suit at all."""
        o = self.index(op)
        if card in self.pinned[o]:
            return True
        return card in self.free and all(not self.may_hold(other, card) for other in self.opponents if other is not op)

    def deal(self, rng):
        """One deal of the unseen cards consistent with what is certain: three hands, by opponent index.  Each card goes
        to an allowed opponent chosen in proportion to its places left, keeping the rest feasible."""
        hands = [list(p) for p in self.pinned]
        supply, need = list(self.supply), list(self.need)
        cards = list(self.free)
        rng.shuffle(cards)
        for card in cards:
            s = SUITS.index(card[0])
            options = [o for o in range(3) if self.allowed[s][o] and need[o] > 0]
            options.sort(key=lambda o: rng.random() ** (1 / need[o]), reverse=True)
            for o in options:
                supply[s] -= 1
                need[o] -= 1
                if feasible(supply, need, self.allowed):
                    hands[o].append(card)
                    break
                supply[s] += 1
                need[o] += 1
            else:
                raise ValueError("no consistent deal")
        return hands


def plain_card(hand, trick_cards, hearts_broken, first_trick):
    """A plain Minimizing card: following suit, the highest card under the trick's best, else the highest if last to
    play, else the lowest; unable to follow, the queen, else the highest heart, else the highest card."""
    legal = legal_cards(hand, trick_cards, hearts_broken, first_trick)
    if not trick_cards:
        return min(legal, key=lambda c: RANK_OF[c])
    suit = trick_cards[0][0]
    if legal[0][0] == suit:
        best = max((c for c in trick_cards if c[0] == suit), key=lambda c: RANK_OF[c])
        under = [c for c in legal if RANK_OF[c] < RANK_OF[best]]
        if under:
            return max(under, key=lambda c: RANK_OF[c])
        return max(legal, key=lambda c: RANK_OF[c]) if len(trick_cards) == 3 else min(legal, key=lambda c: RANK_OF[c])
    if "SQ" in legal:
        return "SQ"
    hearts = [c for c in legal if c[0] == "H"]
    return max(hearts or legal, key=lambda c: RANK_OF[c])


class Estimate:
    """For each of the Expert's legal cards: the points each opponent can expect (by index), the chance each takes the
    trick, the points the Expert can expect, and the risk that an opponent's total reaches the end with this trick."""

    def __init__(self, me, legal, deals=40, end=100):
        knowledge = me.knowledge()
        trick = me.current_trick
        leader = trick.leader
        on_table = list(trick.cards)
        after = [(me.seat - 1 + k) % 4 + 1 for k in range(1, 4 - len(on_table))]
        totals = {op.seat: me.scores[w] + me.history.points[w] for op, w in
                  ((me.left, "Left"), (me.across, "Across"), (me.right, "Right"))}
        index = {op.seat: i for i, op in enumerate(knowledge.opponents)}
        key = repr((me.seat, sorted(me.hand.cards()), sorted(me.history.played), on_table)).encode()
        rng = random.Random(int.from_bytes(key, "big"))  # No zlib in the arena's Python.
        self.points = {c: [0.0, 0.0, 0.0] for c in legal}
        self.takes = {c: [0.0, 0.0, 0.0] for c in legal}
        self.mine = dict.fromkeys(legal, 0.0)
        self.risk = dict.fromkeys(legal, 0.0)
        for _ in range(deals):
            hands = knowledge.deal(rng)
            for card in legal:
                cards = on_table + [card]
                for seat in after:
                    cards.append(plain_card(hands[index[seat]], cards, me.hearts_broken or any(
                        c[0] == "H" for c in cards), me.first_trick))
                suit = cards[0][0]
                best = max((i for i, c in enumerate(cards) if c[0] == suit), key=lambda i: RANK_OF[cards[i]])
                winner = (leader - 1 + best) % 4 + 1
                worth = sum(points(c) for c in cards)
                if winner == me.seat:
                    self.mine[card] += worth
                else:
                    o = index[winner]
                    self.points[card][o] += worth
                    self.takes[card][o] += 1
                    if worth and totals[winner] + worth >= end:
                        self.risk[card] += 1
        for card in legal:
            self.points[card] = [p / deals for p in self.points[card]]
            self.takes[card] = [t / deals for t in self.takes[card]]
            self.mine[card] /= deals
            self.risk[card] /= deals
