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

from .base import Player, Thought
from .network_features import SCALED, encode

SHAPES = [(256, 512), (256, 256), (52, 256)]


def weights_file():
    """The network file's bytes: big-endian float32, each layer's weights by rows, then its biases."""
    return pkgutil.get_data(__package__, "data/HEARTSNET")


class Weights:
    def __init__(self, path=None):
        raw = open(path, "rb").read() if path else weights_file()
        values = array("f")
        values.frombytes(raw)
        if sys.byteorder == "little":
            values.byteswap()
        values = values.tolist()
        self.layers, at = [], 0
        for rows, columns in SHAPES:
            weights = [values[at + r * columns:at + (r + 1) * columns] for r in range(rows)]
            at += rows * columns
            bias = values[at:at + rows]
            at += rows
            self.layers.append((weights, bias))
        assert at == len(values), "unexpected size for the network file"
        # The first two layers by columns too, to add only the columns of the inputs that aren't zero.
        self.columns = [[list(c) for c in zip(*w)] for w, _ in self.layers[:2]]

    def scores(self, x, legal):
        """The output for each legal card index, from the encoded inputs {index: raw value}: two layers of ReLU, then a
        linear one, computed only for the legal cards."""
        inputs = {index: value * SCALED.get(index, 1) for index, value in x.items()}
        for (_, bias), columns in zip(self.layers[:2], self.columns):
            total = list(bias)
            for index, value in inputs.items():
                if value:
                    total = list(map(operator.add, total, [value * w for w in columns[index]]))
            inputs = {j: v for j, v in enumerate(total) if v > 0}
        hidden = [inputs.get(j, 0.0) for j in range(len(self.layers[2][0][0]))]
        weights, bias = self.layers[2]
        return [sum(map(operator.mul, weights[k], hidden)) + bias[k] for k in legal]

    def shares(self, request, selected=()):
        x, legal = encode(request, selected)
        scores = self.scores(x, legal)
        top = max(scores)
        weights = [math.exp(s - top) for s in scores]
        total = sum(weights)
        return {DECK[i]: w / total for i, w in zip(legal, weights)}


_shared = None


def shared_weights():
    global _shared
    if _shared is None:
        _shared = Weights()
    return _shared


class Network(Player):
    kind = "network"
    label = "Neural network"

    def __init__(self, name=None, weights=None):
        super().__init__(name)
        self.weights = weights or shared_weights()

    def pass_out(self, view):
        if not view["direction"]:
            return []
        selected = []
        for _ in range(3):
            shares = self.weights.shares(view, selected)
            selected.append(max(shares, key=shares.get))
        self.thought = Thought(text="Its preference among the cards. It gives no reasons.")
        return selected

    def play(self, view):
        shares = self.weights.shares(view)
        card = max(shares, key=shares.get)
        self.thought = Thought(text="Its preference among the cards. It gives no reasons.",
                               shares={c: round(s, 3) for c, s in shares.items()})
        return card
