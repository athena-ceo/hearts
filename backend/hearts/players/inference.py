# Copyright (c) 2026 Athena Decision Systems SAS.
"""What a seat can know for certain of the other three hands, shared by the Expert (expert/knowledge.py) and the
network's search (search.py).

From the voids shown (in finished tricks and in the trick on the table), the cards this seat passed (with their
receiver until played) and how many cards each opponent has left: which opponent can hold each unseen card.  Cards of
a suit are interchangeable apart from the passed ones, so the bounds on how many cards of each suit an opponent holds
form a transportation problem; Hall's condition decides it, in the closed form of the 1986 report's section 3.4
(medley: bench/rules/pr.lisp, checked against a linear program by bench/propagate.py).  Moved here from the Expert's
knowledge.py on 2026-12-04, unchanged, so that the network's search deals hidden hands the same way.

Opponents are indexed 0, 1, 2: left, across, right of the seat deciding.
"""
from hearts.cards import DECK, PASS_OFFSET

SUITS = "CDHS"


LOW = [0] + [(m & -m).bit_length() - 1 for m in range(1, 16)]  # the lowest bit of each mask, as an index
_reach = {}


def reach(allowed):
    """For each mask of suits, the mask of opponents that may hold some suit of it."""
    key = tuple(map(tuple, allowed))
    if key not in _reach:
        _reach[key] = [0] + [sum(1 << o for o in range(3) if any(m >> s & 1 and allowed[s][o] for s in range(4)))
                             for m in range(1, 16)]
    return _reach[key]


def feasible(supply, need, allowed):
    """Can supply[s] cards of each suit fill need[o] places of each opponent, a suit going only where allowed[s][o]?
    Hall's condition, since the total supply is the total need: for every set of suits, its cards fit in the places of
    the opponents who may hold one of them."""
    who = reach(allowed)
    room = [0] * 8
    for m in range(1, 8):
        room[m] = room[m & (m - 1)] + need[LOW[m]]
    total = [0] * 16
    for m in range(1, 16):
        total[m] = total[m & (m - 1)] + supply[LOW[m]]
        if total[m] > room[who[m]]:
            return False
    return True


_bounds = {}


def bounds(supply, need, allowed):
    """(low, high): the fewest and most cards of suit s opponent o can hold, low[s][o] and high[s][o].  Read only:
    the same situation comes up again and again, and is worked out once per process."""
    key = (tuple(supply), tuple(need), tuple(map(tuple, allowed)))
    if key not in _bounds:
        if len(_bounds) > 200_000:
            _bounds.clear()
        _bounds[key] = work_out_bounds(supply, need, allowed)
    return _bounds[key]


def work_out_bounds(supply, need, allowed):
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


class Inference:
    """The certain part, for one decision: unseen cards, the passed cards still pinned to each opponent, the suits
    each is shown void in, and how many cards each holds."""

    def __init__(self, unseen, pinned, voids, count):
        self.unseen = list(unseen)
        self.count = list(count)
        self.pinned = [[c for c in p if c in self.unseen] for p in pinned]
        pinned_all = {c for p in self.pinned for c in p}
        self.free = [c for c in self.unseen if c not in pinned_all]
        self.allowed = [[SUITS[s] not in voids[o] for o in range(3)] for s in range(4)]
        self.supply = [sum(c[0] == SUITS[s] for c in self.free) for s in range(4)]
        self.need = [self.count[o] - len(self.pinned[o]) for o in range(3)]
        self.low, self.high = bounds(self.supply, self.need, self.allowed)

    def is_void(self, o, suit):
        """Proved or shown: opponent o can hold no card of the suit."""
        return self.high[SUITS.index(suit)][o] == 0 and not any(c[0] == suit for c in self.pinned[o])

    def can_hold(self, o, card):
        return card in self.pinned[o] or (card in self.free and self.high[SUITS.index(card[0])][o] > 0)

    def must_hold(self, o, card):
        """It must: the card is pinned to it, or it is the only opponent that can hold the card's suit at all."""
        if card in self.pinned[o]:
            return True
        return card in self.free and all(not self.can_hold(p, card) for p in range(3) if p != o)

    def deal(self, rng):
        """One deal of the unseen cards consistent with what is certain: three hands, by opponent index.  Each card goes
        to an allowed opponent chosen in proportion to its places left, keeping the rest feasible."""
        hands = [list(p) for p in self.pinned]
        supply, need = list(self.supply), list(self.need)
        cards = list(self.free)
        rng.shuffle(cards)
        # With no suit barred to anyone, every placement keeps the rest feasible: no need to ask.
        free = all(all(row) for row in self.allowed)
        for card in cards:
            s = SUITS.index(card[0])
            options = [o for o in range(3) if self.allowed[s][o] and need[o] > 0]
            options.sort(key=lambda o: rng.random() ** (1 / need[o]), reverse=True)
            for o in options:
                supply[s] -= 1
                need[o] -= 1
                if free or feasible(supply, need, self.allowed):
                    hands[o].append(card)
                    break
                supply[s] += 1
                need[o] += 1
            else:
                raise ValueError("no consistent deal")
        return hands


def from_view(view):
    """The Inference of a play request, as the players read it (Deal.view, hearts.arena): opponent o is the seat
    o + 1 places to the left of view["seat"]."""
    seen, shown, tricks = set(), [], 0
    for done in view.get("history") or []:
        cards = done["cards"]
        for i, card in enumerate(cards):
            seen.add(card)
            if card[0] != cards[0][0]:
                shown.append(((done["leader"] - 1 + i) % 4 + 1, cards[0][0]))
        tricks += 1
    return from_record(view, seen, shown, tricks)


def from_record(view, seen, shown, tricks):
    """The Inference of a play request whose finished tricks are given as a record: `seen`, their cards; `shown`, the
    (seat, suit) voids they showed; `tricks`, how many.  The request's own history is not read (a look-ahead's
    play-outs keep this record instead, network_features.Public)."""
    seat = view["seat"]
    trick = view["trick"]
    seen = set(seen)
    voids = [set(), set(), set()]
    for void_seat, suit in shown:
        o = (void_seat - seat) % 4 - 1
        if o >= 0:
            voids[o].add(suit)
    count = [13 - tricks] * 3
    cards = trick["cards"]
    for i, card in enumerate(cards):
        seen.add(card)
        o = (trick["leader"] + i - seat) % 4 - 1
        if o < 0:
            continue
        count[o] -= 1
        if card[0] != cards[0][0]:
            voids[o].add(cards[0][0])
    hand = set(view["hand"])
    unseen = [c for c in DECK if c not in seen and c not in hand]
    pinned = [[], [], []]
    direction = view.get("direction")
    if direction:
        pinned[PASS_OFFSET[direction] - 1] = [c for c in view.get("passed") or [] if c in unseen]
    return Inference(unseen, pinned, voids, count)
