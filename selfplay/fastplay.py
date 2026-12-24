# Copyright (c) 2026 Athena Decision Systems SAS.
"""Whole games between networks, in C (selfplay/fastplay.c), for train_fast.py: compiled at the first use, into
out/selfplay/."""
import hashlib
import importlib.util
import subprocess
import sys
import sysconfig
from array import array
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from hearts.game import RULES  # noqa: E402
from hearts.players import network_features as features  # noqa: E402
from hearts.players.search import LAYOUT  # noqa: E402

SOURCES = (ROOT / "selfplay" / "fastplay.c", ROOT / "arena" / "hnet.c")


def compiled(folder=ROOT / "out" / "selfplay" / "fastplay"):
    """The module _fastplay, built once for these sources."""
    key = hashlib.sha256(b"".join(p.read_bytes() for p in SOURCES)).hexdigest()[:12]
    target = folder / key / ("_fastplay" + sysconfig.get_config_var("EXT_SUFFIX"))
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        flags = ["-O3", "-march=native", "-ffp-contract=off", "-shared", "-fPIC", "-I", sysconfig.get_paths()["include"]]
        if sys.platform == "darwin":
            flags += ["-undefined", "dynamic_lookup"]
        building = target.with_suffix(f".{hashlib.sha256(str(id(target)).encode()).hexdigest()[:6]}")
        subprocess.run(["cc", *flags, str(SOURCES[0]), "-o", str(building)], check=True)
        building.replace(target)
    spec = importlib.util.spec_from_file_location("_fastplay", target)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.setup(tuple(getattr(features, name) for name in LAYOUT), features.SELECTED)
    return module


_module = None


def module():
    global _module
    _module = _module or compiled()
    return _module


def load(layers):
    """A network from its three layers of (weights by rows, biases), as netfile.read_weights gives them; one with a
    single output (a value network) is given the 51 others, at zero."""
    layers = [(np.asarray(w, np.float32), np.asarray(b, np.float32)) for w, b in layers]
    w, b = layers[2]
    if len(b) == 1:
        layers[2] = (np.vstack([w, np.zeros((51, w.shape[1]), np.float32)]), np.concatenate([b, np.zeros(51, np.float32)]))
    inputs, hidden = layers[0][0].shape[1], layers[0][0].shape[0]
    raw = array("f", b"".join(part.tobytes() for layer in layers for part in layer))
    return module().load(raw, inputs, [features.SCALED.get(i, 1.0) for i in range(inputs)], hidden)


def play(nets, seats, *, learn=None, value=None, seed=0, totals=None, numbers=None, rules="std-1", bonus=0.0,
         greedy=False, log=False):
    """Games of `rules` between networks.  nets: (network, whether it reads the jack of diamonds' score); seats: an array
    games x 4 of indices in nets; learn: for each game a mask of the seats that learn; totals (games x 4) and numbers:
    where each game starts.  -> (the first seat, 0-3, by game; the final totals; (obs, actions, logps, advantages,
    returns) of the learning seats; the deals played, if asked)."""
    seats = np.asarray(seats, np.uint8)
    games = len(seats)
    variant = RULES[rules].get("variant") or {"moon": RULES[rules]["moon"], "jack": 0}
    first, final, parts, deals = module().play(
        [n for n, _ in nets], bytes(bool(r) for _, r in nets), seats.tobytes(),
        np.asarray(np.zeros(games) if learn is None else learn, np.uint8).tobytes(), value, seed,
        np.asarray(np.zeros((games, 4)) if totals is None else totals, np.int32).tobytes(),
        np.asarray(np.ones(games) if numbers is None else numbers, np.int32).tobytes(),
        int(variant["moon"] == "1986"), variant["jack"], bonus, int(greedy), int(log))
    obs, *rest = parts
    actions, logps, advantages, returns = (np.frombuffer(p or b"", t) for p, t in zip(rest, (np.int8,) + (np.float32,) * 3))
    obs = np.frombuffer(obs, np.int16).reshape(len(actions), -1) if len(actions) else np.zeros((0, 0), np.int16)
    return (np.frombuffer(first, np.int8), np.frombuffer(final, np.int32).reshape(games, 4),
            (obs, actions, logps, advantages, returns), deals)
