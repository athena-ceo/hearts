# Copyright (c) 2026 Athena Decision Systems SAS.
"""The network's look-ahead (hearts/players/search.py) and the hand deduction it shares with the Expert
(hearts/players/inference.py)."""
import random

import pytest

from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.inference import from_view
from hearts.players.network_features import Public, encode
from hearts.players.search import Search, WinChance, distinct, first_place_value


def watched_views(seeds, kind="network-2"):
    """Every play request of a few games of this kind, with the game it came from."""
    seen = []
    for seed in seeds:
        game = Game(seed=seed, rules="std-1")
        players = [make_bot(kind) for _ in range(4)]
        for player in players:
            def watch(view, ask=player.play, game=game):
                seen.append((view, [list(h) for h in game.deal.hands]))
                return ask(view)
            player.play = watch
        play_game(players, game)
    return seen


@pytest.fixture(scope="module")
def views():
    return watched_views(range(1, 4))


def test_the_deduction_never_rules_out_a_card_an_opponent_holds(views):
    for view, hands in views:
        inference = from_view(view)
        for o in range(3):
            actual = hands[(view["seat"] + o) % 4]
            assert len(actual) == inference.count[o]
            assert all(inference.can_hold(o, card) for card in actual)


def test_every_deal_it_makes_is_consistent_with_what_is_known(views):
    rng = random.Random(5)
    for view, _ in views[::7]:
        inference = from_view(view)
        others = inference.deal(rng)
        assert sorted(c for h in others for c in h) == sorted(inference.unseen)
        for o, hand in enumerate(others):
            assert len(hand) == inference.count[o]
            assert all(inference.can_hold(o, card) for card in hand)


def test_encoding_from_a_running_record_is_encoding_from_the_history(views):
    for view, _ in views:
        assert encode(view, public=Public(view.get("history") or [])) == encode(view)


def test_cards_that_cannot_play_differently_are_tried_once():
    view = {"hand": ["H4", "H5", "H7", "SQ", "SK"], "trick": {"leader": 1, "cards": ["H2"]},
            "history": [{"leader": 1, "cards": ["C2", "C3", "C4", "H6"], "winner": 1}]}
    # H4, H5 and H7 are one card (H6 has been played); the queen and the king of spades are worth different points.
    assert distinct(["H4", "H5", "H7", "SQ", "SK"], view) == ["H4", "SQ", "SK"]
    assert distinct(["H7", "H4"], view) == ["H7"]


def test_a_deal_that_ends_the_game_is_won_or_lost_outright():
    chance = WinChance()
    assert first_place_value([101, 80, 90, 95], 2, chance) == 1.0
    assert first_place_value([101, 80, 90, 95], 3, chance) == 0.0
    tied = first_place_value([101, 80, 80, 95], 2, chance)  # a tie for lowest: the game goes on
    assert 0 < tied < 1


def test_the_chance_of_finishing_first_favours_the_lowest():
    chance = WinChance()
    assert chance([40, 60, 70, 80], 1) > chance([40, 60, 70, 80], 2) > chance([40, 60, 70, 80], 4)


def test_it_plays_as_the_network_until_the_game_can_end():
    search, network = make_bot("network-2-search"), make_bot("network-2")
    for view, _ in watched_views([7]):
        if max(view["scores"]) + 26 < 100:
            assert search.play(view) == network.play(view)


def test_it_keeps_within_its_work_budget():
    """The arena forfeits a program over its allowance: the look-ahead never spends more network calls than its
    budget allows for a move or for a deal."""
    search = Search(weights=make_bot("network-2").weights, per_move=300, per_deal=900)
    spent = []
    play_out = search.play_out

    def counted(*args):
        value, calls = play_out(*args)
        spent[-1][1] += calls
        return value, calls

    search.play_out = counted
    evaluate = search.evaluate

    def per_move(view, candidates):
        spent.append([(view["deal"], tuple(view["scores"])), 0])
        return evaluate(view, candidates)

    search.evaluate = per_move
    game = Game(seed=11, rules="std-1")
    play_game([search] + [make_bot("network-2") for _ in range(3)], game)
    assert spent, "the game never reached a deal where it looks ahead"
    assert max(calls for _, calls in spent) <= 300
    by_deal = {}
    for which, calls in spent:
        by_deal[which] = by_deal.get(which, 0) + calls
    assert max(by_deal.values()) <= 900


# ---- the network's arithmetic and the play-outs in C (arena/hnet.c), held to the Python ones --------------------------

@pytest.fixture(scope="module")
def hnet(tmp_path_factory):
    """arena/hnet.c compiled for this Python, as our arena programs build it in (no fused multiply-adds)."""
    import importlib.util
    import subprocess
    import sys
    import sysconfig
    from pathlib import Path

    source = Path(__file__).resolve().parents[2] / "arena" / "hnet.c"
    target = tmp_path_factory.mktemp("hnet") / ("_hnet" + sysconfig.get_config_var("EXT_SUFFIX"))
    compiler = (sysconfig.get_config_var("CC") or "cc").split()[0]
    flags = ["-O2", "-ffp-contract=off", "-shared", "-fPIC", "-I", sysconfig.get_paths()["include"]]
    if sys.platform == "darwin":
        flags += ["-undefined", "dynamic_lookup"]
    done = subprocess.run([compiler, *flags, str(source), "-o", str(target)], capture_output=True, text=True)
    if done.returncode:
        pytest.fail(f"arena/hnet.c does not compile with {compiler}: {done.stderr}")
    spec = importlib.util.spec_from_file_location("_hnet", target)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def both(hnet):
    """(plain Python weights, weights computed by hnet.c) of HeartsNet 2."""
    import hearts.players.network as network
    import hearts.players.search as search

    plain = network.Weights(name="HEARTSNET-2")
    network._hnet, search._hnet = hnet, hnet
    try:
        native = network.Weights(name="HEARTSNET-2")
        hnet.layout(tuple(getattr(search.features, name) for name in (
            "HAND", "PLAYED", "MY_PASSED", "RECEIVED", "TRICK", "TRICK_COUNT", "WINNING", "VOIDS", "TAKEN", "BROKEN",
            "FIRST", "QUEEN_GONE", "TRICK_NUMBER", "DIRECTION", "PHASE", "HAS_POINTS", "LEGAL", "SCORE", "PLACE")))
        yield plain, native
    finally:
        network._hnet, search._hnet = None, None


def test_the_network_in_c_computes_the_same_doubles(both, views):
    plain, native = both
    assert native.native is not None and plain.native is None
    for view, _ in views:
        x, legal = encode(view)
        assert native.scores(x, legal) == plain.scores(x, legal)


def test_a_play_out_in_c_is_the_python_one_card_for_card(both, views):
    plain, native = both
    python, c = Search(weights=plain), Search(weights=native)
    rng = random.Random(9)
    compared = 0
    for view, _ in views[::4]:
        if len(view["legal"]) < 2 or len(view.get("history") or []) > 11:
            continue
        inference = from_view(view)
        public = Public(view.get("history") or [])
        for _ in range(2):
            others = inference.deal(rng)
            hands = {view["seat"]: list(view["hand"])}
            for o in range(3):
                hands[(view["seat"] + o) % 4 + 1] = others[o]
            for card in view["legal"][:3]:
                assert c.play_out_in_c(view, hands, card, public) == python.play_out(view, hands, card, public)
                compared += 1
    assert compared > 100
