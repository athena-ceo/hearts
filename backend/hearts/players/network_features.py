# Copyright (c) 2026 Athena Decision Systems SAS.
"""What the network sees: a request from our tables, the arena or the trainer, as 988 numbers from the point of view
of the seat deciding.  Pure Python, so the same code runs in training (selfplay/train.py), in our games and at the
arena.  HeartsNet reads the first 512; HeartsNet 2 also the game's score before this deal (Harley, 2026-11-30);
HeartsNet 3 also what can be deduced of the hidden hands, and who could still be shooting the moon (Harley,
2026-12-04: option C of docs/design/arena-ava-study.md); and my own cards measured against those still out, the queen
of spades above all (Harley, 2026-12-05: Heartthrob is left holding its queen until it must lead it).  A network reads
the first `inputs` of them, and encode computes the later blocks only for a network that reads them."""
from hearts import DECK, INDEX, SUITS, points
from hearts.rules import JACK

from .inference import from_record

SIZE = 991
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
# What can be deduced of the hidden hands (hearts/players/inference.py), when playing.  Opponents are left, across,
# right of the seat deciding (as in the relative inputs above, minus me).
DEDUCED = 520
EXCLUDED = 520         # 3 x 52: this unseen card cannot be in this opponent's hand
SURE = 676             # 3 x 52: this unseen card is surely in this opponent's hand
FEWEST = 832           # 3 x 4: the fewest cards of the suit this opponent can hold (scaled by 1/13)
MOST = 844             # 3 x 4: the most (scaled by 1/13)
LEADER = 856           # 3 x 4: this opponent surely holds the highest unseen card of the suit
ALONE = 868            # 4: this seat, relative to me, has taken every point taken so far this deal (and some)
# My cards against the cards still out (neither in my hand nor seen), at the pass as in play.
RELATIVE = 872
ABOVE = 872            # 52: for each card I hold, how many cards of its suit still out are higher (scaled by 1/12)
BELOW = 924            # 52: how many are lower (scaled by 1/12)
EXITS = 976            # 4: in each suit, my cards lower than every card of it still out: sure to lose a trick (1/13)
QUEEN = 980            # 8: the queen of spades, below
Q_MINE, Q_TOP, Q_OUT_ABOVE, Q_OUT_BELOW, Q_MY_BELOW, Q_MY_ABOVE, Q_OUT, Q_VOID = range(QUEEN, QUEEN + 8)
# I hold it; I hold it and no spade above it is out; spades out above it (1/2) and below it (1/11); my spades below it
# (1/11) and above it (1/2); it is out; it is out and I hold no spade.
COVER = 988            # 3: my queen surely loses to this opponent's spades: it surely holds the king or the ace, and
                       #    every other spade is known to be elsewhere (played, mine, passed): a bare ace, a bare king,
                       #    or the two alone (Harley, 2026-12-05)

SUIT_INDEX = {"C": 0, "D": 1, "H": 2, "S": 3}
DIRECTION_INDEX = {"Left": 0, "Across": 1, "Right": 2}
# How many inputs a network can read: HeartsNet, HeartsNet 2, HeartsNet 3 (deductions), and all of them.
WIDTHS = (SCORE, DEDUCED, RELATIVE, SIZE)

SCALED = ({TAKEN + i: 1 / 26 for i in range(4)} | {TRICK_NUMBER: 1 / 13} | {SCORE + i: 1 / 100 for i in range(4)}
          | {FEWEST + i: 1 / 13 for i in range(12)} | {MOST + i: 1 / 13 for i in range(12)}
          | {ABOVE + i: 1 / 12 for i in range(52)} | {BELOW + i: 1 / 12 for i in range(52)}
          | {EXITS + i: 1 / 13 for i in range(4)}
          | {Q_OUT_ABOVE: 1 / 2, Q_OUT_BELOW: 1 / 11, Q_MY_BELOW: 1 / 11, Q_MY_ABOVE: 1 / 2})


class Public:
    """What every seat has seen of a deal's finished tricks: the cards, who showed a void in which suit (in the order
    shown), the points each seat took.  encode builds one from the request's history; the look-ahead (search.py)
    keeps one per play-out and adds each trick as it is played, instead of reading the whole history at every card."""

    def __init__(self, history=()):
        self.seen, self.voids, self.taken, self.tricks = set(), {}, [0, 0, 0, 0], 0
        self.jack = None  # the seat that took the jack of diamonds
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
        if JACK in cards:
            self.jack = done["winner"]
        self.tricks += 1

    def copy(self):
        other = Public()
        other.seen, other.voids = set(self.seen), dict(self.voids)
        other.taken, other.tricks, other.jack = list(self.taken), self.tricks, self.jack
        return other


def deduced(request, x, public):
    """The deductions' inputs of a play request, into x: can_hold and must_hold of inference.py, worked out a suit at a
    time (test_network_deductions.py holds them to the real hands)."""
    inference = from_record(request, public.seen, public.voids, public.tricks)
    low, high, pinned = inference.low, inference.high, inference.pinned
    free = set(inference.free)
    for card in inference.unseen:
        i = INDEX[card]
        if card in free:
            s = SUITS.index(card[0])
            able = [o for o in range(3) if high[s][o]]
        else:
            able = [o for o in range(3) if card in pinned[o]]
        for o in range(3):
            if o not in able:
                x[EXCLUDED + 52 * o + i] = 1
        if len(able) == 1:
            x[SURE + 52 * able[0] + i] = 1
    for o in range(3):
        for s in range(4):
            held = sum(1 for c in pinned[o] if c[0] == SUITS[s])
            if low[s][o] + held:
                x[FEWEST + 4 * o + s] = low[s][o] + held
            if high[s][o] + held:
                x[MOST + 4 * o + s] = high[s][o] + held
    spades = [c for c in inference.unseen if c[0] == "S"]
    for o in range(3):
        above = any(x.get(SURE + 52 * o + INDEX[c]) for c in spades if c in ("SK", "SA"))
        if not above:
            continue
        if not any(INDEX[c] < INDEX["SQ"] and not x.get(EXCLUDED + 52 * o + INDEX[c]) for c in spades):
            x[COVER + o] = 1
    top = {}
    for card in inference.unseen:
        if card[0] not in top or INDEX[card] > INDEX[top[card[0]]]:
            top[card[0]] = card
    for suit, card in top.items():
        for o in range(3):
            if x.get(SURE + 52 * o + INDEX[card]):
                x[LEADER + 4 * o + SUITS.index(suit)] = 1


def against_out(mine, seen, x):
    """My cards against the cards still out, into x."""
    out = [c for c in DECK if c not in mine and c not in seen]
    for suit_index, suit in enumerate(SUITS):
        ranks = sorted(INDEX[c] for c in out if c[0] == suit)
        held = sorted(INDEX[c] for c in mine if c[0] == suit)
        for i in held:
            higher = sum(1 for r in ranks if r > i)
            if higher:
                x[ABOVE + i] = higher
            if len(ranks) - higher:
                x[BELOW + i] = len(ranks) - higher
        exits = sum(1 for i in held if ranks and i < ranks[0])
        if exits:
            x[EXITS + suit_index] = exits
    queen = INDEX["SQ"]
    spades_out = [INDEX[c] for c in out if c[0] == "S"]
    my_spades = [INDEX[c] for c in mine if c[0] == "S"]
    values = {Q_OUT_ABOVE: sum(1 for i in spades_out if i > queen), Q_OUT_BELOW: sum(1 for i in spades_out if i < queen),
              Q_MY_BELOW: sum(1 for i in my_spades if i < queen), Q_MY_ABOVE: sum(1 for i in my_spades if i > queen)}
    if "SQ" in mine:
        values[Q_MINE] = 1
        values[Q_TOP] = int(not values[Q_OUT_ABOVE])
    elif "SQ" in out:
        values[Q_OUT] = 1
        values[Q_VOID] = int(not my_spades)
    for index, value in values.items():
        if value:
            x[index] = value


def encode(request, selected=(), public=None, inputs=SIZE, jack=0):
    """Return ({index: value}, [legal card indices]).  Values are raw: multiply by SCALED to use them.  `public`, if
    given, is the Public of the request's history.  `inputs`: how many the network reads (the deductions are computed
    only if it reads them).  `jack`, for a network trained in Omnibus: what the jack of diamonds scores, counted in the
    points of the seat that took it."""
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
        if inputs > RELATIVE:
            against_out({c for c in request["hand"] if c not in selected}, (), x)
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
            if jack and public.jack == i + 1:
                x[TAKEN + relative] = taken[i] + jack
        if request.get("hearts_broken"):
            x[BROKEN] = 1
        if request.get("first_trick"):
            x[FIRST] = 1
        if "SQ" in seen:
            x[QUEEN_GONE] = 1
        x[TRICK_NUMBER] = public.tricks + 1
        if inputs > DEDUCED:
            deduced(request, x, public)
            takers = [i for i in range(4) if taken[i]]
            if len(takers) == 1:
                x[ALONE + (takers[0] - (seat - 1)) % 4] = 1
        if inputs > RELATIVE:
            against_out(set(request["hand"]), seen, x)
    for i in legal:
        x[LEGAL + i] = 1
    return x, legal
