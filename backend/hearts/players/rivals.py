# Copyright (c) 2026 Athena Decision Systems SAS.
"""The look-ahead that knows its rivals (Harley, 2026-12-22).

belief.py's look-ahead imagines every opponent playing as our own network does, and reads its past cards so.  The strong
bots of the arena don't: our network finds six in ten of their cards.  Here each has a copy (data/RIVAL-*), a network
taught that bot's choices, which finds nearly eight in ten.  The arena doesn't say who sits where, but a finished deal shows
all four hands: how likely each copy, and our own network, was to play the cards a seat played tells who sits there,
nine times in ten after three deals.  Each guessed deal is then played out with every opponent as one of its likely bots,
drawn from those chances, and its past cards are read as the likeliest one's.

Only by the rules the copies were taught: where the jack of diamonds scores, this is belief.py's look-ahead.
"""
import math
import pkgutil
import struct
from array import array

from hearts.cards import INDEX, PASS_OFFSET
from hearts.rules import STANDARD, legal_cards

from .belief import BeliefSearch
from .network import OUTPUTS, Weights, _hnet
from .network_features import SCALED, Public, encode

RIVALS = ("RIVAL-WREN", "RIVAL-AVA", "RIVAL-DEEP-CFR")
LATE_CALLS = 3000  # late in a deal many short play-outs cost more than their network calls (0.89 of a move's allowance, at 4200)
STRAY = 0.02  # a bot plays one card in fifty for no reason its copy can see


class Rival(Weights):
    """A rival's network, for play-outs and readings: only in single precision.  The file: inputs and hidden size
    (big-endian uint16), then for each layer its rows, each a float32 step and its values as signed bytes, and its biases."""

    def __init__(self, name):
        raw = pkgutil.get_data(__package__, "data/" + name)
        self.inputs, self.hidden = struct.unpack_from(">2H", raw)
        self.reads_jack = False
        self.native = _hnet.load_light(raw, [SCALED.get(i, 1.0) for i in range(self.inputs)]) if _hnet else None
        self._raw = None if self.native else raw
        self._layers = self._columns = None

    @property
    def layers(self):
        if self._layers is None:
            raw, at, layers = self._raw, 4, []
            for rows, columns in ((self.hidden, self.inputs), (self.hidden, self.hidden), (OUTPUTS, self.hidden)):
                weights = []
                for _ in range(rows):
                    step, = struct.unpack_from(">f", raw, at)
                    weights.append(array("f", [step * v for v in array("b", raw[at + 4:at + 4 + columns])]).tolist())
                    at += 4 + columns
                layers.append((weights, list(struct.unpack_from(f">{rows}f", raw, at))))
                at += 4 * rows
            self._layers = layers
        return self._layers


_shared = {}


def shared_rival(name):
    if name not in _shared:
        _shared[name] = Rival(name)
    return _shared[name]


class RivalSearch(BeliefSearch):
    kind = "network-rivals"
    label = "Neural network, knowing its rivals"

    def __init__(self, name=None, weights=None, rivals=RIVALS, **options):
        super().__init__(name, weights, **options)
        self.files = rivals      # read at the first deal of a game by their rules, not before (arena/build.py)
        self.known = None        # our own network, then the rivals'
        self.likely = {}         # for each opponent, the logarithm of how likely each of them was to play its cards
        self.seated = None       # who plays each seat of the guessed deal being played out
        self.tricks_done, self.start = [], None

    def by_standard(self, view):
        return not (view.get("variant") or STANDARD)["jack"]

    def networks(self):
        if self.known is None:
            self.known = [self.standard, *map(shared_rival, self.files)]
        return self.known

    # ---- who sits where

    def give_hand(self, hand, seat):
        super().give_hand(hand, seat)
        self.tricks_done, self.start = [], None

    def pass_out(self, view):
        cards = super().pass_out(view)
        self.start = view, cards
        return cards

    def trick(self, trick):
        self.tricks_done.append({"leader": trick["leader"], "cards": list(trick["cards"]), "winner": trick["winner"]})
        if len(self.tricks_done) == 13 and self.start and self.by_standard(self.start[0]):
            self.recognise()

    def chances(self, seat):
        """How likely this opponent is to be each of the networks."""
        logs = self.likely.get(seat) or [0.0] * len(self.networks())
        top = max(logs)
        shares = [math.exp(v - top) for v in logs]
        total = sum(shares)
        return [v / total for v in shares]

    def recognise(self):
        """After a deal: every hand is known, so ask each network about each choice each opponent made."""
        view, passed = self.start
        me, direction = view["seat"], view["direction"]
        receiver = (me - 1 + PASS_OFFSET[direction]) % 4 + 1 if direction else None
        hands = {seat: [] for seat in range(1, 5)}
        for t in self.tricks_done:
            for i, card in enumerate(t["cards"]):
                hands[(t["leader"] - 1 + i) % 4 + 1].append(card)
        public, broken = Public(), False
        for t in self.tricks_done:
            for i, card in enumerate(t["cards"]):
                seat = (t["leader"] - 1 + i) % 4 + 1
                if seat != me:
                    legal = legal_cards(hands[seat], t["cards"][:i], broken, not public.tricks)
                    if len(legal) > 1:
                        request = {"seat": seat, "decision": "play", "direction": direction, "hand": hands[seat],
                                   "scores": view["scores"], "legal": legal,
                                   "trick": {"leader": t["leader"], "cards": t["cards"][:i]}, "hearts_broken": broken,
                                   "first_trick": not public.tricks, "passed": [],
                                   "received": passed if seat == receiver else []}
                        self.weigh(seat, request, public, card)
                hands[seat].remove(card)
                broken = broken or card[0] == "H"
            public.add(t)

    def weigh(self, seat, request, public, card):
        networks = self.networks()
        x, indices = encode(request, public=public, inputs=networks[0].inputs)
        logs = self.likely.setdefault(seat, [0.0] * len(networks))
        for k, network in enumerate(networks):
            scores = _hnet.scores32(network.native, x, indices) if _hnet else network.scores32(x, indices)
            top = max(scores)
            shares = [math.exp(v - top) for v in scores]
            logs[k] += math.log((1 - STRAY) * shares[indices.index(INDEX[card])] / sum(shares) + STRAY / len(indices))

    # ---- the look-ahead, each opponent as itself

    def most_calls(self, view):
        late = self.by_standard(view) and self.is_late(view)
        return min(LATE_CALLS, self.per_move) if late else self.per_move

    def dealer(self, view, inference, rng, allowance):
        self.seated = None
        if not self.by_standard(view):
            return super().dealer(view, inference, rng, allowance)
        me, networks = view["seat"], self.networks()
        chances = {seat: self.chances(seat) for seat in range(1, 5) if seat != me}
        self.seated = {seat: networks[c.index(max(c))] for seat, c in chances.items()}
        deal, used = super().dealer(view, inference, rng, allowance)

        def next_deal():
            hands = deal()
            self.seated = {seat: rng.choices(networks, c)[0] for seat, c in chances.items()}
            return hands
        return next_deal, used

    def playing(self, seat, me):
        return self.weights if seat == me or not self.seated else self.seated[seat]

    def natives(self, me):
        return [self.playing(seat, me).native for seat in range(1, 5)]

    def reading(self, seat):
        return self.seated[seat] if self.seated else super().reading(seat)
