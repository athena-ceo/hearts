# Copyright (c) 2026 Athena Decision Systems SAS.
"""The self-play network, reading the same weights as Medley's NNPLAYER (dist/HEARTSNET).

The weights are read as package data, and the network computes in plain Python, so that the same code runs inside
an arena program (hearts/arena.py), where there are no files and no numpy.  Against the numpy version it replaced:
the same card in all 125,752 positions of 200 self-play games, shares within 5e-6, 1.3 ms a decision against 0.03 ms,
which nothing in the house notices (a bot's move, the review's replay of one deal).
"""
import math
import operator
import pkgutil
import sys
from array import array

from hearts import DECK
from hearts.rules import STANDARD

from .base import Player, Thought
from .network_features import SCALED, WIDTHS, encode

# Built into our arena programs (arena/hnet.c): the same calculation, which search.py needs to afford its look-ahead.
try:
    import _hnet
except ImportError:
    _hnet = None

OMNIBUS = "-OMNIBUS"  # ends the name of a network file trained in the arena's Omnibus
OUTPUTS = 52
HIDDEN = 256          # HeartsNet's, and every network's until 2026-12-06
WIDER = (384, 512)    # the other hidden sizes a network file may have (arena/hnet.c holds up to 512)


def shapes(inputs, hidden=HIDDEN):
    """Each layer's (rows, columns): HeartsNet reads 512 inputs, HeartsNet 2 also the score, HeartsNet 3 the deductions (network_features)."""
    return [(hidden, inputs), (hidden, hidden), (52, hidden)]


def shape_of(count):
    """(inputs, hidden size) of a network file of `count` floats: the hidden size whose layers leave a number of inputs
    that a network reads (the width of network_features up to the end of one of its blocks)."""
    for hidden in (HIDDEN, *WIDER):
        rest = hidden + hidden * hidden + hidden + 52 * hidden + 52
        inputs, extra = divmod(count - rest, hidden)
        if not extra and inputs in WIDTHS:
            return inputs, hidden
    raise ValueError("unexpected size for the network file")


def inputs_of(count):
    """How many inputs a network file of `count` floats reads."""
    return shape_of(count)[0]


SHAPES = shapes(512)


def weights_file(name="HEARTSNET"):
    """A network file's bytes: big-endian float32, each layer's weights by rows, then its biases."""
    return pkgutil.get_data(__package__, "data/" + name)


class Weights:
    def __init__(self, path=None, name="HEARTSNET"):
        """From a file at path, or else from the package's network file of this name."""
        self._file = path, name
        values = self._read()
        self.inputs, self.hidden = shape_of(len(values))
        self.reads_jack = str(path or name).endswith(OMNIBUS)  # what the jack of diamonds scores, where it scores
        scale = [SCALED.get(i, 1.0) for i in range(self.inputs)]
        self.native = _hnet.load(values, self.inputs, scale, self.hidden) if _hnet else None
        # The weights as Python lists only when they are read (where hnet.c is not built in, and the tests): in an arena
        # program, which has the C copy, they would cost tens of megabytes of its 64 MiB (2026-12-14: two networks and
        # the belief network ran it out of memory at start-up).  Nor does it keep the file's floats beside the C copy.
        self._values = None if self.native else values
        self._layers = None
        self._columns = None

    def _read(self):
        path, name = self._file
        values = array("f")
        values.frombytes(open(path, "rb").read() if path else weights_file(name))
        if sys.byteorder == "little":
            values.byteswap()
        return values

    @property
    def layers(self):
        """Each layer's (weights by rows, biases), as Python floats."""
        if self._layers is None:
            values = (self._values or self._read()).tolist()
            layers, at = [], 0
            for rows, columns in shapes(self.inputs, self.hidden):
                weights = [values[at + r * columns:at + (r + 1) * columns] for r in range(rows)]
                at += rows * columns
                bias = values[at:at + rows]
                at += rows
                layers.append((weights, bias))
            assert at == len(values), "unexpected size for the network file"
            self._layers = layers
        return self._layers

    @property
    def columns(self):
        """The first two layers by columns too, to add only the columns of the inputs that aren't zero (Python only)."""
        if self._columns is None:
            self._columns = [[list(c) for c in zip(*w)] for w, _ in self.layers[:2]]
        return self._columns

    def scores(self, x, legal):
        """The output for each legal card index, from the encoded inputs {index: raw value}: two layers of ReLU, then a
        linear one, computed only for the legal cards."""
        if self.native is not None:
            return _hnet.scores(self.native, x, legal)
        inputs = {index: value * SCALED.get(index, 1) for index, value in x.items() if index < self.inputs}
        for (_, bias), columns in zip(self.layers[:2], self.columns):
            total = list(bias)
            for index, value in sorted(inputs.items()):  # in increasing index order, as hnet.c adds them
                if value:
                    total = list(map(operator.add, total, [value * w for w in columns[index]]))
            inputs = {j: v for j, v in enumerate(total) if v > 0}
        hidden = [inputs.get(j, 0.0) for j in range(len(self.layers[2][0][0]))]
        weights, bias = self.layers[2]
        return [sum(map(operator.mul, weights[k], hidden)) + bias[k] for k in legal]

    def scores32(self, x, legal):
        """scores() as the look-ahead's play-outs compute it in C (arena/hnet.c, hidden32 and output32): in single
        precision, every product and every sum rounded to float, in the same order.  Slow; the reference the C is
        held to (tests/test_search.py), and the play-outs where hnet.c is not built in."""
        (_, b1), (_, b2), (w3, b3) = self.layers
        first, second = self.columns
        h1 = array("f", b1)
        for index, value in sorted(x.items()):
            if index < self.inputs and value:
                v = _f32(_f32(value) * _f32(SCALED.get(index, 1.0)))
                h1 = array("f", map(operator.add, h1, array("f", [v * w for w in first[index]])))
        h2 = array("f", b2)
        for k, v in enumerate(h1):
            if v > 0:
                h2 = array("f", map(operator.add, h2, array("f", [v * w for w in second[k]])))
        h2 = [v if v > 0 else 0.0 for v in h2]
        out = []
        for card in legal:
            total = 0.0
            for h, w in zip(h2, w3[card]):
                total = _f32(total + _f32(h * w))
            out.append(_f32(total + b3[card]))
        return out

    def jack_in(self, request):
        """What the jack of diamonds scores in this game, as this network reads it: 0 unless it was trained to."""
        return (request.get("variant") or STANDARD)["jack"] if self.reads_jack else 0

    def shares(self, request, selected=()):
        x, legal = encode(request, selected, inputs=self.inputs, jack=self.jack_in(request))
        scores = self.scores(x, legal)
        top = max(scores)
        weights = [math.exp(s - top) for s in scores]
        total = sum(weights)
        return {DECK[i]: w / total for i, w in zip(legal, weights)}


def _f32(value):
    """value rounded to single precision (a product or a sum of two floats rounded once, as C computes it in float)."""
    return array("f", (value,))[0]


_shared = {}


def shared_weights(name="HEARTSNET"):
    """The package's network of this name, read once per process."""
    if name not in _shared:
        _shared[name] = Weights(name=name)
    return _shared[name]


class Network(Player):
    kind = "network"
    label = "Neural network"

    def __init__(self, name=None, weights=None, omnibus=None):
        """`omnibus`: the network that plays instead where the jack of diamonds scores."""
        super().__init__(name)
        self.standard = self.weights = weights or shared_weights()
        self.omnibus = omnibus or self.standard

    def choose_weights(self, view):
        """The network for this game's rules."""
        self.weights = self.omnibus if (view.get("variant") or STANDARD)["jack"] else self.standard

    def pass_out(self, view):
        self.choose_weights(view)
        if not view["direction"]:
            return []
        selected = []
        for _ in range(3):
            shares = self.weights.shares(view, selected)
            selected.append(max(shares, key=shares.get))
        self.thought = Thought(text="Its preference among the cards. It gives no reasons.")
        return selected

    def play(self, view):
        self.choose_weights(view)
        shares = self.weights.shares(view)
        card = max(shares, key=shares.get)
        self.thought = Thought(text="Its preference among the cards. It gives no reasons.",
                               shares={c: round(s, 3) for c, s in shares.items()})
        return card
