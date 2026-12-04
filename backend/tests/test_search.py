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
