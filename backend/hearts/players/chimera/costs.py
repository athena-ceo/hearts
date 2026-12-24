# Copyright (c) 2026 Athena Decision Systems SAS.
"""Two small networks that say what will happen, never what to do: after each hand I could keep in the pass
(CHIMERA-HANDS), and after each card I could play (CHIMERA-CARDS).  Both answer with a Forecast: how often I take the
queen, how often a moon comes off, how many points I take.

They were taught by outcomes alone, in deals among HeartsNet 2 and copies of arena bots: each choice was played out once
in the real deal (every legal card of 16 million positions, eight passes a hand), and no bot's choice was a lesson.  The same calculation is in
arena/hcost.c for our arena programs."""
import operator
import pkgutil
import sys
from array import array
from itertools import combinations

from hearts.cards import DECK, INDEX

from ..network_features import SCALED, encode
from .foresight import Forecast

try:
    import _hcost
except ImportError:
    _hcost = None

CARDS = ("CHIMERA-CARDS", (520, 256, 96, 208))
HANDS = ("CHIMERA-HANDS", (107, 128, 64, 4))
WAYS = {"Left": 0, "Right": 1, "Across": 2}


class CostNet:
    """A network file: big-endian float32, each layer's weights by rows, then its biases."""

    def __init__(self, name, sizes):
        values = array("f")
        values.frombytes(pkgutil.get_data("hearts.players", "data/" + name))
        if sys.byteorder == "little":
            values.byteswap()
        self.native = _hcost.load(values, sizes) if _hcost else None
        self.layers = None if self.native else self._layers(values.tolist(), sizes)

    @staticmethod
    def _layers(values, sizes):
        """Each layer's (weights by columns, biases)."""
        layers, at = [], 0
        for columns, rows in zip(sizes, sizes[1:]):
            weights = [values[at + r * columns:at + (r + 1) * columns] for r in range(rows)]
            at += rows * columns
            layers.append(([list(c) for c in zip(*weights)], values[at:at + rows]))
            at += rows
        assert at == len(values), "unexpected size for the network file"
        return layers

    def outputs(self, places, values):
        """Every output, for these inputs (the others are zero)."""
        if self.native is not None:
            return _hcost.outputs(self.native, places, values)
        inputs = list(zip(places, values))
        for columns, bias in self.layers:
            total = list(bias)
            for place, value in inputs:
                total = list(map(operator.add, total, [value * w for w in columns[place]]))
            inputs = [(j, v) for j, v in enumerate(total) if v > 0]
        return total


_shared = {}


def shared(which):
    if which not in _shared:
        _shared[which] = CostNet(*which)
    return _shared[which]


def _forecast(points, queen, moon, their_moon):
    """The networks answer in points: 13 for the queen, 26 for a moon."""
    return Forecast(queen=min(1.0, max(0.0, queen / 13)), moon=min(1.0, max(0.0, moon / 26)),
                    their_moon=their_moon / 26, points=points)


def after_each_card(view, cards):
    """{card: its Forecast}, for these legal cards."""
    inputs, _ = encode(view, inputs=CARDS[1][0])
    places = sorted(p for p, value in inputs.items() if p < CARDS[1][0] and value)
    found = shared(CARDS).outputs(places, [float(inputs[p] * SCALED.get(p, 1)) for p in places])
    return {card: _forecast(*found[4 * INDEX[card]:4 * INDEX[card] + 4]) for card in cards}


def after_each_pass(hand, direction):
    """{the three cards passed, in DECK order: the Forecast of the hand kept}, for all 286 passes."""
    net, hand, ones = shared(HANDS), sorted(hand, key=INDEX.get), [1.0] * 14
    found = {}
    for given in combinations(hand, 3):
        places = [INDEX[c] for c in hand if c not in given] + [52 + INDEX[c] for c in given] + [104 + WAYS[direction]]
        found[given] = _forecast(*net.outputs(places, ones))
    return found
