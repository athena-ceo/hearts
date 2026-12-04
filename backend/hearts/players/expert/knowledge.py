# Copyright (c) 2026 Athena Decision Systems SAS.
"""What the Expert knows of the opponents' hands, for certain and probably (Expert v2, 2026-11-29).

For certain: which opponent can hold each card not yet seen, from the voids shown, the cards the Expert passed and how
many cards each opponent has left; the deducing is shared with the network's search, in hearts/players/inference.py.

Probably: deals of the unseen cards, at random and consistent with the above, and the trick on the table played out
in each, every opponent playing a plain Minimizing card.  Averaged, they say for each card the Expert could play who
probably takes the trick and how many points each player can expect from it.
"""
import random

from hearts.cards import DECK, RANK_OF, points
from hearts.rules import legal_cards

from ..inference import Inference


class Knowledge(Inference):
    """The certain part, for one decision, built from the Expert's memory (hearts/players/inference.py does the
    deducing).  Opponents are indexed 0, 1, 2: left, across, right."""

    def __init__(self, me):
        self.me = me
        self.opponents = (me.left, me.across, me.right)
        trick = me.current_trick
        on_table = list(trick.cards) if trick is not None and trick.winner is None else []
        seen = set(me.history.played) | set(on_table)
        mine = set(me.hand.cards())
        unseen = [c for c in DECK if c not in seen and c not in mine]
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
        count = [13 - finished - (op.seat in played_now) for op in self.opponents]
        super().__init__(unseen, [op.hand_cards for op in self.opponents], voids, count)

    def index(self, op):
        return self.opponents.index(op)

    def void(self, op, suit):
        """Proved or shown: it can hold no card of the suit."""
        return self.is_void(self.index(op), suit)

    def may_hold(self, op, card):
        return self.can_hold(self.index(op), card)

    def surely_holds(self, op, card):
        """It must: the card is pinned to it, or it is the only opponent that can hold the card's suit at all."""
        return self.must_hold(self.index(op), card)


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
