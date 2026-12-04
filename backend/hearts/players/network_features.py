# Copyright (c) 2026 Athena Decision Systems SAS.
"""What the network sees: a request from our tables, the arena or the trainer, as 520 numbers from the point of view
of the seat deciding.  Pure Python, so the same code runs in training (selfplay/train.py), in our games and at the
arena.  HeartsNet reads the first 512; HeartsNet 2 also the game's score before this deal (Harley, 2026-11-30)."""
from hearts import INDEX, points

SIZE = 520
HAND, PLAYED, MY_PASSED, RECEIVED = 0, 52, 104, 156
TRICK = 208            # 3 x 52: the cards played so far in this trick, in order
TRICK_COUNT = 364      # 4: how many cards are on the trick
WINNING = 368          # 4: which seat is winning it, relative to me
VOIDS = 372            # 4 x 4: seat relative to me, suit
TAKEN = 388            # 4: points taken this deal, relative to me (scaled by 1/26)
BROKEN, FIRST, QUEEN_GONE = 392, 393, 394
TRICK_NUMBER = 395     # scaled by 1/13
DIRECTION = 396        # 4: Left, Across, Right, no pass
PHASE = 400            # 4: choosing pass card 1, 2 or 3, or playing
SELECTED = 404         # 52: cards chosen so far for this pass
HAS_POINTS = 456       # 4: has this seat taken any points
LEGAL = 460            # 52
SCORE = 512            # 4: the game totals before this deal, relative to me (scaled by 1/100)
PLACE = 516            # 4: my place in the game before this deal, first to fourth (ties share the better place)

SUIT_INDEX = {"C": 0, "D": 1, "H": 2, "S": 3}
DIRECTION_INDEX = {"Left": 0, "Across": 1, "Right": 2}
SCALED = {TAKEN + i: 1 / 26 for i in range(4)} | {TRICK_NUMBER: 1 / 13} | {SCORE + i: 1 / 100 for i in range(4)}


class Public:
    """What every seat has seen of a deal's finished tricks: the cards, who showed a void in which suit (in the order
    shown), the points each seat took.  encode builds one from the request's history; the look-ahead (search.py)
    keeps one per play-out and adds each trick as it is played, instead of reading the whole history at every card."""

    def __init__(self, history=()):
        self.seen, self.voids, self.taken, self.tricks = set(), {}, [0, 0, 0, 0], 0
        for done in history:
            self.add(done)

    def add(self, done):
        cards = done["cards"]
        suit = cards[0][0]
        leader = done["leader"]
        for i, card in enumerate(cards):
            self.seen.add(card)
            if card[0] != suit:
                self.voids.setdefault(((leader - 1 + i) % 4 + 1, suit))
        self.taken[done["winner"] - 1] += sum(points(c) for c in cards)
        self.tricks += 1

    def copy(self):
        other = Public()
        other.seen, other.voids = set(self.seen), dict(self.voids)
        other.taken, other.tricks = list(self.taken), self.tricks
        return other


def encode(request, selected=(), public=None):
    """Return ({index: value}, [legal card indices]).  Values are raw: multiply by SCALED to use them.  `public`, if
    given, is the Public of the request's history."""
    x = {}
    seat = request["seat"]
    for card in request["hand"]:
        x[HAND + INDEX[card]] = 1
    x[DIRECTION + DIRECTION_INDEX.get(request.get("direction"), 3)] = 1
    totals = request.get("scores") or [0, 0, 0, 0]
    for i in range(4):
        if totals[i]:
            x[SCORE + (i - (seat - 1)) % 4] = totals[i]
    x[PLACE + sum(1 for t in totals if t < totals[seat - 1])] = 1
    if request["decision"] == "pass":
        x[PHASE + len(selected)] = 1
        for card in selected:
            x[SELECTED + INDEX[card]] = 1
        legal = [INDEX[c] for c in request["hand"] if c not in selected]
    else:
        x[PHASE + 3] = 1
        legal = [INDEX[c] for c in request["legal"]]
        if public is None:
            public = Public(request.get("history") or [])
        for void_seat, suit in public.voids:
            x[VOIDS + 4 * ((void_seat - seat) % 4) + SUIT_INDEX[suit]] = 1
        taken = public.taken
        seen = set(public.seen)
        trick = request["trick"]
        cards = trick["cards"]
        x[TRICK_COUNT + len(cards)] = 1
        if cards:
            suit = cards[0][0]
            best = 0
            for i, card in enumerate(cards):
                seen.add(card)
                x[TRICK + 52 * i + INDEX[card]] = 1
                if card[0] != suit:
                    x[VOIDS + 4 * ((trick["leader"] - 1 + i - (seat - 1)) % 4) + SUIT_INDEX[suit]] = 1
                elif INDEX[card] > INDEX[cards[best]]:
                    best = i
            x[WINNING + (trick["leader"] - 1 + best - (seat - 1)) % 4] = 1
        for card in seen:
            x[PLAYED + INDEX[card]] = 1
        for card in request.get("passed") or []:
            if card not in seen:
                x[MY_PASSED + INDEX[card]] = 1
        for card in request.get("received") or []:
            x[RECEIVED + INDEX[card]] = 1
        for i in range(4):
            relative = (i - (seat - 1)) % 4
            if taken[i]:
                x[TAKEN + relative] = taken[i]
                x[HAS_POINTS + relative] = 1
        if request.get("hearts_broken"):
            x[BROKEN] = 1
        if request.get("first_trick"):
            x[FIRST] = 1
        if "SQ" in seen:
            x[QUEEN_GONE] = 1
        x[TRICK_NUMBER] = public.tricks + 1
    for i in legal:
        x[LEGAL + i] = 1
    return x, legal
