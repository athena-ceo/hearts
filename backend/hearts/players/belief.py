# Copyright (c) 2026 Athena Decision Systems SAS.
"""The look-ahead with a better guess at the hidden hands (Harley, 2026-12-10).

search.py deals the hidden cards at random among the hands consistent with what is certain (inference.py).  Here the
guess takes two more things into account, each worth first places and more together (docs/design/arena-ava-study.md):

* a belief network (data/BELIEF), trained on the hands of the arena's games (selfplay/belief.py): from all that a seat
  has seen (its hand, its pass, the score, every card played, in order and by whom), how likely each opponent is to
  hold each unseen card.  Hidden hands are dealt card by card from those chances, within what is certain;
* from the sixth trick, each guessed deal is weighed by the cards the opponents have played: how much the playing
  network would have wanted each of them, holding that guessed hand then.

Everything is computed here in Python and, in our arena programs, by arena/hnet.c, which the tests hold to this code
(tests/test_belief.py).  The C uses no library function whose last digit depends on the machine, so that a program
makes the same guesses at home and at the arena.
"""
import math
import operator
import pkgutil
import struct
from array import array

from hearts.cards import DECK, INDEX, PASS_OFFSET
from hearts.rules import legal_cards

from .inference import SUITS, feasible
from .network import _hnet
from .network_features import HAND, LEGAL, DEDUCED, Public, encode
from .search import Search, mask

LEAST = 1e-5        # no card the certain facts allow is ever ruled out by the network
TEMPERATURE = 2.0   # the playing network's preferences, softened: our opponents aren't our network
MISTAKE = 0.1       # and one card in ten is played for no reason it can see
READING = 0.3       # what reading one past card in one guessed hand costs, in a play-out's network calls (at the arena)
FEWEST_READ = 10    # fewer guesses than this are not read
IMPOSSIBLE = 4.5e-5  # the weight of a past card the rules would have forbidden with that hand


# ---- the belief network ----------------------------------------------------------------------------------------------

class BeliefNet:
    """A small transformer reading the deal as a sequence: one item for what the seat knew before the first card, then
    one for each card played.  The answer after the last item: for each card, the chances of the three opponents.

    The file: width, layers, heads (big-endian uint16), then each tensor in the order of selfplay/belief.py; a matrix
    by rows, each a float32 step and its values as signed bytes; a vector as float32."""

    def __init__(self, name="BELIEF", raw=None):
        raw = raw or pkgutil.get_data(__package__, "data/" + name)
        self.native = _hnet.belief_load(raw) if _hnet else None
        if self.native is None:
            self.read_file(raw)

    def read_file(self, raw):
        self.width, layers, self.heads = struct.unpack_from(">3H", raw)
        w, at = self.width, 6

        def matrix(rows, columns):
            nonlocal at
            out = []
            for _ in range(rows):
                step, = struct.unpack_from(">f", raw, at)
                out.append([step * v for v in array("b", raw[at + 4:at + 4 + columns])])
                at += 4 + columns
            return out

        def vector(count):
            nonlocal at
            values = list(struct.unpack_from(f">{count}f", raw, at))
            at += 4 * count
            return values

        self.card, self.state, self.seat = matrix(52, w), matrix(4, w), matrix(4, w)
        self.slot, self.turn, self.direction = matrix(52, w), matrix(4, w), matrix(4, w)
        self.score = matrix(w, 4), vector(w)
        self.layers = [{"mix": (matrix(3 * w, w), vector(3 * w)), "join": (matrix(w, w), vector(w)),
                        "up": (matrix(4 * w, w), vector(4 * w)), "down": (matrix(w, 4 * w), vector(w)),
                        "norm1": (vector(w), vector(w)), "norm2": (vector(w), vector(w))} for _ in range(layers)]
        self.norm = vector(w), vector(w)
        self.out = matrix(156, w), vector(156)
        assert at == len(raw), "unexpected size for the belief network's file"

    def chances(self, direction, scores, state, cards, seats):
        """52 x 3 chances, by rows: card i with opponent o (0-2: left, across, right).

        direction: 0-3, how many places to the left the cards were passed (0: no pass); scores: the totals before the
        deal, from the seat on; state: for each card, 0 unknown at the start, 1 mine, 2 received, 3 passed; cards: the
        card indices played so far; seats: who played each, relative to the seat."""
        if self.native is not None:
            return _hnet.belief(self.native, direction, list(scores), bytes(state), bytes(cards), bytes(seats))
        w = self.width
        known = [0.0] * w
        for c in range(52):
            if state[c]:
                known = add(known, add(self.card[c], self.state[state[c]]))
        first = add(self.direction[direction], linear(self.score, [s / 100 for s in scores]))
        items = [add(first, [v / 4 for v in known])]
        for i, (c, s) in enumerate(zip(cards, seats)):
            items.append(add(add(self.card[c], self.seat[s]), add(self.slot[i], self.turn[i % 4])))
        for layer in self.layers:
            items = self.through(layer, items)
        out = linear(self.out, normal(self.norm, items[-1]))
        chances = []
        for c in range(52):
            chances += softmax(out[3 * c:3 * c + 3])
        return chances

    def through(self, layer, items):
        w, size = self.width, self.width // self.heads
        mixed = [linear(layer["mix"], normal(layer["norm1"], x)) for x in items]
        out = []
        for t, x in enumerate(items):
            joined = []
            for h in range(self.heads):
                a, b = h * size, (h + 1) * size
                ask = mixed[t][a:b]
                shares = softmax([dot(ask, m[w + a:w + b]) / math.sqrt(size) for m in mixed[:t + 1]])
                told = [0.0] * size
                for share, m in zip(shares, mixed):
                    told = add(told, [share * v for v in m[2 * w + a:2 * w + b]])
                joined += told
            x = add(x, linear(layer["join"], joined))
            up = [gelu(v) for v in linear(layer["up"], normal(layer["norm2"], x))]
            out.append(add(x, linear(layer["down"], up)))
        return out


def add(a, b):
    return list(map(operator.add, a, b))


def dot(a, b):
    return sum(map(operator.mul, a, b))


def linear(layer, x):
    weights, bias = layer
    return [dot(row, x) + b for row, b in zip(weights, bias)]


def normal(layer, x):
    mean = sum(x) / len(x)
    spread = math.sqrt(sum((v - mean) ** 2 for v in x) / len(x) + 1e-5)
    return [(v - mean) / spread * a + b for v, a, b in zip(x, *layer)]


def softmax(x):
    top = max(x)
    shares = [math.exp(v - top) for v in x]
    total = sum(shares)
    return [v / total for v in shares]


def gelu(v):
    return v * 0.5 * (1 + math.erf(v / math.sqrt(2)))


# ---- dealing from the chances ----------------------------------------------------------------------------------------

class Draw:
    """The random numbers of the deals: splitmix64, the same in Python and in hnet.c."""

    def __init__(self, seed):
        self.state = seed % 2 ** 64

    def __call__(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) % 2 ** 64
        z = self.state
        z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9 % 2 ** 64
        z = (z ^ z >> 27) * 0x94D049BB133111EB % 2 ** 64
        return (z ^ z >> 31) >> 11

    def random(self):
        return self() / 2 ** 53


def guesses(inference, chances, count, seed):
    """`count` deals of the unseen cards, each the three opponents' hands as masks.  Each card goes to an opponent that
    may hold it, in proportion to its chance and to the places left there for the cards still to come; never to one
    that would leave the rest without a consistent deal."""
    free = [INDEX[c] for c in inference.free]
    pinned = [mask(p) for p in inference.pinned]
    chance = [max(chances[3 * c + o], LEAST) for c in free for o in range(3)]
    if _hnet:
        return _hnet.guesses(free, chance, pinned, inference.supply, inference.need,
                             [int(a) for row in inference.allowed for a in row], count, seed % 2 ** 64)
    allowed, draw, out = inference.allowed, Draw(seed), []
    suits = [c // 13 for c in free]
    expected = [0.0] * 3
    for i, s in enumerate(suits):
        for o in range(3):
            if allowed[s][o]:
                expected[o] += chance[3 * i + o]
    order = list(range(len(free)))
    for _ in range(count):
        hands, supply, need, left = list(pinned), list(inference.supply), list(inference.need), list(expected)
        for k in range(len(order) - 1, 0, -1):
            j = draw() % (k + 1)
            order[k], order[j] = order[j], order[k]
        for i in order:
            s = suits[i]
            wish = [chance[3 * i + o] * need[o] / max(left[o], 1e-6) if allowed[s][o] and need[o] else 0.0
                    for o in range(3)]
            for o in range(3):
                if allowed[s][o]:
                    left[o] -= chance[3 * i + o]
            supply[s] -= 1
            while True:
                total = wish[0] + wish[1] + wish[2]
                if not total > 0:
                    raise ValueError("no consistent deal")
                at = draw.random() * total
                o = 0 if at < wish[0] else 1 if at < wish[0] + wish[1] else 2
                if not wish[o]:
                    o = wish.index(max(wish))
                need[o] -= 1
                if feasible(supply, need, allowed):
                    break
                need[o] += 1
                wish[o] = 0.0
            hands[o] |= 1 << free[i]
        out.append(tuple(hands))
    return out


# ---- reading the cards played ----------------------------------------------------------------------------------------

def past_plays(view):
    """Each card an opponent has played this deal: (opponent 0-2, the request it answered but for the hand and the
    legal cards, the finished tricks then, the card, the mask of that card and those it has played since)."""
    me, public, broken, out = view["seat"], Public(), False, []
    direction = view.get("direction")
    receiver = PASS_OFFSET[direction] - 1 if direction and view.get("passed") else None
    tricks = [(t["leader"], t["cards"], t) for t in view.get("history") or []]
    tricks.append((view["trick"]["leader"], view["trick"]["cards"], None))
    for leader, cards, done in tricks:
        before = public.copy()
        for i, card in enumerate(cards):
            o = (leader - 1 + i - (me - 1)) % 4 - 1
            if o >= 0:
                request = {"seat": (leader - 1 + i) % 4 + 1, "decision": "play", "direction": direction, "hand": [],
                           "scores": view.get("scores"), "legal": [], "trick": {"leader": leader, "cards": cards[:i]},
                           "hearts_broken": broken, "first_trick": not before.tricks, "passed": [],
                           "received": view["passed"] if o == receiver else [], "variant": view.get("variant")}
                out.append([o, request, before, card])
            broken = broken or card[0] == "H"
        if done:
            public.add(done)
    since = [0, 0, 0]
    for play in reversed(out):
        since[play[0]] |= 1 << INDEX[play[3]]
        play.append(since[play[0]])
    return out


def readings(weights, request, public, card, hands):
    """For each hand (a mask) the opponent may have held at this past request, how well the card it played fits: the
    square root of the share the playing network gives it, softened (TEMPERATURE, MISTAKE).  The square root because
    the belief network has already read the same cards."""
    x, _ = encode(request, public=public, inputs=weights.inputs, jack=weights.jack_in(request))
    trick = request["trick"]["cards"]
    if weights.native is not None:
        suit = SUITS.index(trick[0][0]) if trick else -1
        return _hnet.readings(weights.native, x, hands, suit, request["first_trick"], request["hearts_broken"],
                              INDEX[card], TEMPERATURE, MISTAKE, IMPOSSIBLE)
    out = []
    for hand in hands:
        cards = [c for i, c in enumerate(DECK) if hand >> i & 1]
        legal = legal_cards(cards, trick, request["hearts_broken"], request["first_trick"])
        if card not in legal:
            out.append(IMPOSSIBLE)
        elif len(legal) == 1:
            out.append(1.0)
        else:
            full = dict(x)
            full.update({HAND + INDEX[c]: 1 for c in cards})
            full.update({LEGAL + INDEX[c]: 1 for c in legal})
            scores = weights.scores32(full, [INDEX[c] for c in legal])
            share = softmax([s / TEMPERATURE for s in scores])[legal.index(card)]
            out.append(math.sqrt((1 - MISTAKE) * share + MISTAKE / len(legal)))
    return out


class BeliefSearch(Search):
    """Search, over hidden hands guessed as above."""
    kind = "network-belief"
    label = "Neural network, guessing the hands"

    def __init__(self, name=None, weights=None, belief=None, guesses=100, read_from=5, reader=None, **options):
        super().__init__(name, weights, **options)
        self.reader = reader  # the network that reads the cards played, if not the one that plays
        if (reader or self.weights).inputs > DEDUCED:
            raise ValueError("reading the cards played needs a network without the deductions' inputs")
        self.belief = belief or shared_belief()
        self.guesses = guesses      # how many deals are guessed and weighed, when the cards played are read
        self.read_from = read_from  # they are read once this many tricks are done

    def dealer(self, view, inference, rng, allowance):
        chances = self.belief.chances(*seen_from(view))
        seed = rng.getrandbits(64)
        count = 0
        if len(view.get("history") or []) >= self.read_from:
            plays = past_plays(view)
            # Reading may take at most half of the allowance; with too few guesses to choose from, it isn't worth it.
            count = min(self.guesses, int(allowance / 2 / READING / len(plays)))
        if count < FEWEST_READ:
            return map(cards_of, guesses(inference, chances, self.most_deals(view), seed)).__next__, 0
        dealt = guesses(inference, chances, count, seed)
        weight, read = [1.0] * count, 0
        for o, request, public, card, since in plays:
            places = {}
            for hands in dealt:
                places.setdefault(hands[o] | since, len(places))
            fits = readings(self.reading(request["seat"]), request, public, card, list(places))
            read += len(places)
            weight = [w * fits[places[hands[o] | since]] for w, hands in zip(weight, dealt)]
        dealt = rng.choices(dealt, weight, k=self.most_deals(view))
        return map(cards_of, dealt).__next__, math.ceil(read * READING)

    def reading(self, seat):
        """The network that reads the cards this opponent has played."""
        return self.reader or self.weights


def cards_of(hands):
    return [[c for i, c in enumerate(DECK) if hand >> i & 1] for hand in hands]


def seen_from(view):
    """A play request as the belief network reads it: the arguments of BeliefNet.chances."""
    me, cards, seats = view["seat"] - 1, [], []
    for trick in [*(view.get("history") or []), view["trick"]]:
        for i, card in enumerate(trick["cards"]):
            cards.append(INDEX[card])
            seats.append((trick["leader"] - 1 + i - me) % 4)
    state = [0] * 52
    for card in view["hand"]:
        state[INDEX[card]] = 1
    for card, seat in zip(cards, seats):
        if not seat:
            state[card] = 1
    for card in view.get("received") or []:
        state[INDEX[card]] = 2
    for card in view.get("passed") or []:
        state[INDEX[card]] = 3
    scores = view.get("scores") or [0, 0, 0, 0]
    return PASS_OFFSET.get(view.get("direction"), 0), [scores[(i + me) % 4] for i in range(4)], state, cards, seats


_shared = {}


def shared_belief(name="BELIEF"):
    """The package's belief network, read once per process."""
    if name not in _shared:
        _shared[name] = BeliefNet(name)
    return _shared[name]
