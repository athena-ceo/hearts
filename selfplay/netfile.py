# Copyright (c) 2026 Athena Decision Systems SAS.
"""Network files in HeartsNet's format (backend/hearts/players/network.py), for the trainers: big-endian float32, each
layer's weights by rows, then its biases.  The numbers of inputs and hidden units follow from the file's size."""
import sys
from array import array
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from hearts.players.network import shape_of, shapes  # noqa: E402


def read_weights(raw):
    """[(weights, bias)] for the three layers, from a file's bytes."""
    values = np.frombuffer(raw, dtype=">f4").astype(np.float32)
    layers, at = [], 0
    for rows, columns in shapes(*shape_of(len(values))):
        w = values[at:at + rows * columns].reshape(rows, columns)
        at += rows * columns
        b = values[at:at + rows]
        at += rows
        layers.append((w, b))
    return layers


def write_weights(layers, path):
    out = array("f")
    for w, b in layers:
        out.extend(np.asarray(w, dtype=np.float32).ravel().tolist())
        out.extend(np.asarray(b, dtype=np.float32).tolist())
    if sys.byteorder == "little":
        out.byteswap()
    temporary = Path(str(path) + ".tmp")
    temporary.write_bytes(out.tobytes())
    temporary.rename(path)
