# Copyright (c) 2026 Athena Decision Systems SAS.
"""The look-ahead that knows its rivals (hearts/players/rivals.py), and its C twins in arena/hnet.c."""
import random

import pytest

import hearts.players.belief as belief
import hearts.players.network as network
import hearts.players.rivals as rivals
import hearts.players.search as search
from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.network_features import Public


@pytest.fixture
def native(hnet, monkeypatch):
    """The players calling the C, their networks loaded in it."""
    for module in (belief, network, search, rivals):
        monkeypatch.setattr(module, "_hnet", hnet)
    monkeypatch.setattr(network, "_shared", {})
    monkeypatch.setattr(belief, "_shared", {})
    monkeypatch.setattr(rivals, "_shared", {})
    hnet.layout(tuple(getattr(search.features, name) for name in search.LAYOUT))


def plain(name, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(rivals, "_hnet", None)
        return rivals.Rival(name)


class Imitator(network.Network):
    """A player that plays a rival's copy's cards."""

    def __init__(self, copy):
        super().__init__(copy)
        self.copy = rivals.shared_rival(copy)

    def play(self, view):
        if len(view["legal"]) == 1:
            return view["legal"][0]
        public = Public(view.get("history") or [])
        x, indices = network.encode(view, public=public, inputs=self.copy.inputs)
        scores = rivals._hnet.scores32(self.copy.native, x, indices)
        return network.DECK[indices[scores.index(max(scores))]]


@pytest.mark.parametrize("name", rivals.RIVALS)
def test_a_copy_computes_the_same_in_c_and_in_python(name, native, monkeypatch, hnet):
    fast, slow, rng = rivals.Rival(name), plain(name, monkeypatch), random.Random(1)
    for _ in range(15):
        x = {i: rng.choice([1, 1, 2, 3]) for i in rng.sample(range(fast.inputs), 50)}
        legal = sorted(rng.sample(range(52), 6))
        assert hnet.scores32(fast.native, x, legal) == slow.scores32(x, legal)


def test_the_c_refuses_a_file_of_the_wrong_size_and_double_precision_of_a_copy(native, hnet):
    with pytest.raises(ValueError):
        hnet.load_light(b"\x00\x08\x00\x08" + bytes(40), [1.0] * 8)
    with pytest.raises(ValueError):
        hnet.scores(rivals.Rival(rivals.RIVALS[0]).native, {}, [0])


def test_a_play_out_with_a_network_per_seat_is_the_python_one(native, monkeypatch):
    """Each seat's cards chosen by its own network, whoever is deciding."""
    bot = make_bot("network-2-rivals")
    names = random.Random(3)
    python = {n: plain(n, monkeypatch) for n in rivals.RIVALS}
    slow = make_bot("network-2-rivals")
    with monkeypatch.context() as m:
        m.setattr(network, "_hnet", None)
        slow.weights = network.Weights(name="HEARTSNET-2")
    game = Game(seed=31, rules="std-1")
    players = [make_bot("network-2") for _ in range(4)]
    seen = []
    for player in players:
        def watch(view, ask=player.play, game=game):
            seen.append((view, {s + 1: list(h) for s, h in enumerate(game.deal.hands)}))
            return ask(view)
        player.play = watch
    play_game(players, game)
    assert {v["seat"] for v, _ in seen} == {1, 2, 3, 4}
    for view, hands in random.Random(4).sample([s for s in seen if len(s[0]["legal"]) > 1 and s[0]["history"]], 12):
        who = {s: names.choice(rivals.RIVALS) for s in range(1, 5) if s != view["seat"]}
        bot.seated = {s: rivals.shared_rival(n) for s, n in who.items()}
        slow.seated = {s: python[n] for s, n in who.items()}
        card = view["legal"][-1]
        assert slow.weights.native is None
        public = Public(view["history"])
        assert bot.play_out(view, hands, card, public) == slow.play_out(view, hands, card, public)


def test_it_recognises_who_sits_where(native):
    """After a game, held hands included, each copy's player is known for what it is."""
    bot = make_bot("network-2-rivals")
    dealt = []
    told = bot.recognise
    bot.recognise = lambda: (dealt.append(bot.start[0]["direction"]), told())
    bot.evaluate = lambda *_: None  # the network's own cards: quicker
    game = Game(seed=41, rules="std-1")
    play_game([bot, *(Imitator(n) for n in rivals.RIVALS)], game)
    assert len(dealt) >= 4 and None in dealt
    for k, seat in enumerate((2, 3, 4), 1):
        chances = bot.chances(seat)
        assert sum(chances) == pytest.approx(1)
        assert chances.index(max(chances)) == k and chances[k] > 0.9


def test_before_any_deal_is_finished_every_identity_is_as_likely(native):
    bot = make_bot("network-2-rivals")
    assert bot.chances(2) == [0.25] * 4


def test_where_the_jack_scores_it_plays_as_the_program_without_rivals(native):
    def cards(kind):
        game = Game(seed=5, rules="omnibus")
        players = [make_bot(kind), *(make_bot("network-2") for _ in range(3))]
        play_game(players, game)
        return [e["card"] for e in game.events if e["type"] == "card"], players[0]
    (with_rivals, bot), (without, _) = cards("network-2-rivals"), cards("network-2-omnibus")
    assert with_rivals == without and bot.known is None and not bot.likely


# ---- bolder when behind (BolderSearch)

LOST, LEVEL = [90, 5, 60, 40], [0, 0, 0, 0]  # seat 1's chance of finishing first: next to none, and an even one


def test_the_network_for_first_place_computes_the_same_in_c_and_in_python(native, monkeypatch, hnet):
    fast = rivals.Contender(rivals.FIRST)
    rng = random.Random(2)
    asked = [({i: rng.choice([1, 1, 2, 3]) for i in rng.sample(range(fast.inputs), 50)}, sorted(rng.sample(range(52), 6)))
             for _ in range(10)]
    quick = [fast.scores(*a) for a in asked]
    monkeypatch.setattr(rivals, "_hnet", None)
    slow = rivals.Contender(rivals.FIRST)
    assert quick == [slow.scores(*a) for a in asked]


@pytest.mark.parametrize("scores,variant,bold", [
    (LOST, None, True), (LEVEL, None, False), ([5, 90, 60, 40], None, False),
    (LOST, {"moon": "adds", "jack": -10}, False)])
def test_it_is_bolder_only_when_behind_and_where_the_jack_does_not_score(native, scores, variant, bold):
    bot, view = make_bot("network-2-bolder"), {"seat": 1, "scores": scores}
    if variant:
        view["variant"] = variant
    usual = bot.standard, bot.margin, bot.per_move, bot.per_deal
    bot.choose_weights(view)
    assert (bot.weights is rivals.shared_contender(rivals.FIRST)) == bold
    assert ((bot.standard, bot.margin, bot.per_move, bot.per_deal) == usual) == (not bold)
    bot.choose_weights({"seat": 1, "scores": LEVEL})
    assert (bot.standard, bot.margin, bot.per_move, bot.per_deal) == usual
    assert bot.networks()[0] is usual[0]
