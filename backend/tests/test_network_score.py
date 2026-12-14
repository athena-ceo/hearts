# Copyright (c) 2026 Athena Decision Systems SAS.
"""HeartsNet 2's inputs: the game's score before the deal, and network files of either size (Harley, 2026-11-30)."""
import random
import sys
from array import array

import pytest

from hearts import Deal, DECK
from hearts.players.network import Network, Weights, inputs_of, shape_of, shapes, weights_file
from hearts.players.network_features import PLACE, SCORE, encode


def a_view(seat, totals, rng):
    deck = list(DECK)
    rng.shuffle(deck)
    deal = Deal([deck[i * 13:(i + 1) * 13] for i in range(4)], None, 5, totals, moon="adds")
    while deal.to_play != seat:
        s = deal.to_play
        deal.submit_play(s, rng.choice(deal.view(s)["legal"]))
    return deal.view(seat)


@pytest.mark.parametrize("seat", [1, 2, 3, 4])
@pytest.mark.parametrize("totals", [[0, 0, 0, 0], [10, 50, 3, 80], [40, 40, 12, 99], [7, 7, 7, 7], [26, 0, 26, 26]])
def test_the_score_is_seen_from_the_seat_deciding_with_its_place(seat, totals):
    view = a_view(seat, totals, random.Random(seat))
    for x in (encode(view)[0], encode({**view, "decision": "pass", "hand": view["hand"]})[0]):
        for i in range(4):
            assert x.get(SCORE + (i - (seat - 1)) % 4, 0) == totals[i]
        places = [i for i in range(4) if x.get(PLACE + i)]
        assert places == [sum(1 for t in totals if t < totals[seat - 1])]


def file_of(layers, path):
    out = array("f")
    for weights, bias in layers:
        for row in weights:
            out.extend(row)
        out.extend(bias)
    if sys.byteorder == "little":
        out.byteswap()
    path.write_bytes(out.tobytes())
    return path


def widened(score_weight):
    """HeartsNet with the 8 score columns added to its first layer, each set to score_weight."""
    layers = Weights().layers
    first = [row + [score_weight] * 8 for row in layers[0][0]]
    return [(first, layers[0][1])] + layers[1:]


def test_file_sizes_say_how_many_inputs():
    assert inputs_of(len(weights_file()) // 4) == 512
    assert inputs_of(len(weights_file()) // 4 + 8 * 256) == 520
    with pytest.raises(ValueError):
        inputs_of(len(weights_file()) // 4 + 3)


@pytest.mark.parametrize("hidden", [256, 384, 512])
@pytest.mark.parametrize("inputs", [512, 520, 872, 991])
def test_file_sizes_say_how_many_inputs_and_hidden_units(inputs, hidden):
    count = sum(rows * columns + rows for rows, columns in shapes(inputs, hidden))
    assert shape_of(count) == (inputs, hidden)


def test_heartsnet_widened_with_zero_score_columns_plays_as_heartsnet(tmp_path):
    two = Network(weights=Weights(file_of(widened(0.0), tmp_path / "two")))
    assert two.weights.inputs == 520
    one = Network()
    rng = random.Random(3)
    for n in range(40):
        view = a_view(n % 4 + 1, [rng.randrange(100) for _ in range(4)], rng)
        assert two.weights.shares(view) == pytest.approx(one.weights.shares(view), abs=1e-6)


def test_a_network_that_reads_the_score_changes_with_it(tmp_path):
    two = Weights(file_of(widened(0.05), tmp_path / "two"))
    view = a_view(1, [0, 0, 0, 0], random.Random(5))
    later = {**view, "scores": [90, 10, 20, 30]}
    assert two.scores(*encode(view)) != pytest.approx(two.scores(*encode(later)), abs=1e-3)


def test_heartsnet_2_is_a_player_that_reads_the_score():
    from hearts.players import make_bot
    two = make_bot("network-2")
    assert two.name == "HeartsNet 2" and two.weights.inputs == 520
    assert make_bot("network-2").weights is two.weights
    view = a_view(1, [0, 0, 0, 0], random.Random(5))
    assert two.weights.scores(*encode(view)) != pytest.approx(
        two.weights.scores(*encode({**view, "scores": [90, 10, 20, 30]})), abs=1e-3)
