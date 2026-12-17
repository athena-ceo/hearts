# Copyright (c) 2026 Athena Decision Systems SAS.
"""The guess at the hidden hands (hearts/players/belief.py), and its C twin in arena/hnet.c."""
import random

import pytest

import hearts.players.belief as belief
import hearts.players.network as network
import hearts.players.search as search
from hearts.cards import INDEX
from hearts.game import Game
from hearts.players import make_bot
from hearts.players.base import play_game
from hearts.players.inference import from_view


@pytest.fixture(scope="module")
def moments():
    """(play request, the four real hands then) of a few games between network players."""
    seen = []
    for seed in range(21, 24):
        game = Game(seed=seed, rules="std-1")
        players = [make_bot("network-2") for _ in range(4)]
        for player in players:
            def watch(view, ask=player.play, game=game):
                seen.append((view, [list(h) for h in game.deal.hands]))
                return ask(view)
            player.play = watch
        play_game(players, game)
    return seen


@pytest.fixture(scope="module")
def plain():
    """The belief network and HeartsNet 2 in Python."""
    return belief.BeliefNet(), network.Weights(name="HEARTSNET-2")


@pytest.fixture
def native(hnet, monkeypatch):
    """The same two in C, with the player's code calling the C."""
    for module in (belief, network, search):
        monkeypatch.setattr(module, "_hnet", hnet)
    hnet.layout(tuple(getattr(search.features, name) for name in search.LAYOUT))
    return belief.BeliefNet(), network.Weights(name="HEARTSNET-2")


def test_it_reads_the_deal_as_the_seat_saw_it(moments):
    view, _ = next(m for m in moments if len(m[0]["history"]) == 4 and m[0]["direction"])
    direction, scores, state, cards, seats = belief.seen_from(view)
    assert len(cards) == len(seats) == 16 + len(view["trick"]["cards"])
    assert scores[0] == view["scores"][view["seat"] - 1]
    mine = {INDEX[c] for c in view["hand"]} | {c for c, s in zip(cards, seats) if s == 0}
    assert len(mine) == 13 and {c for c in range(52) if state[c] in (1, 2)} == mine
    assert {c for c in range(52) if state[c] == 3} == {INDEX[c] for c in view["passed"]}


def test_the_network_guesses_better_than_the_certain_facts_alone(moments, native):
    """The chance it gives the real holder of a card, against the number of opponents that may hold it."""
    gained = []
    for view, hands in random.Random(1).sample([m for m in moments if 3 <= len(m[0]["history"]) <= 9], 60):
        chances, inference = native[0].chances(*belief.seen_from(view)), from_view(view)
        for card in inference.free:
            o = next(o for o in range(3) if card in hands[(view["seat"] + o) % 4])
            gained.append(chances[3 * INDEX[card] + o] - 1 / sum(inference.can_hold(p, card) for p in range(3)))
    assert sum(gained) / len(gained) > 0.02


def test_every_guess_is_consistent_with_what_is_certain(moments):
    rng = random.Random(2)
    for view, _ in moments[::9]:
        inference = from_view(view)
        for guess in belief.guesses(inference, [rng.random() for _ in range(156)], 3, 7):
            hands = belief.cards_of(guess)
            assert sorted(c for h in hands for c in h) == sorted(inference.unseen)
            for o, hand in enumerate(hands):
                assert len(hand) == inference.count[o] and all(inference.can_hold(o, c) for c in hand)


def test_guesses_follow_the_chances(moments):
    view, _ = next(m for m in moments if not m[0]["history"])
    inference = from_view(view)
    card = INDEX[inference.free[0]]
    chances = [1 / 3] * 156
    chances[3 * card:3 * card + 3] = [0.9, 0.05, 0.05]
    held = sum(guess[0] >> card & 1 for guess in belief.guesses(inference, chances, 400, 1))
    assert 320 < held < 390


def test_the_past_plays_carry_the_cards_held_then(moments):
    view, hands = next(m for m in moments if len(m[0]["history"]) == 6 and m[0]["direction"])
    plays = belief.past_plays(view)
    assert len(plays) == 18 + len(view["trick"]["cards"])
    for o, request, public, card, since in plays:
        held = search.mask(hands[(view["seat"] + o) % 4]) | since
        assert bin(held).count("1") == 13 - public.tricks and held >> INDEX[card] & 1
        assert request["seat"] == (view["seat"] + o) % 4 + 1


def test_the_real_hand_fits_the_cards_played_better_than_a_guess(moments, native):
    """Among network players, the cards played fit the hand really held better than one dealt at random."""
    better = compared = 0
    rng = random.Random(3)
    for view, hands in rng.sample([m for m in moments if len(m[0]["history"]) == 8], 40):
        guess = [search.mask(h) for h in from_view(view).deal(rng)]
        real = [search.mask(hands[(view["seat"] + o) % 4]) for o in range(3)]
        if guess == real:
            continue
        totals = [1.0, 1.0]
        for o, request, public, card, since in belief.past_plays(view):
            fits = belief.readings(native[1], request, public, card, [real[o] | since, guess[o] | since])
            totals = [t * f for t, f in zip(totals, fits)]
        better += totals[0] > totals[1]
        compared += 1
    assert better > 0.6 * compared


def test_a_card_the_rules_forbade_with_that_hand_rules_the_hand_out(moments, plain):
    view, _ = next(m for m in moments if len(m[0]["history"]) > 2)
    o, request, public, card, since = next(p for p in belief.past_plays(view)
                                           if p[1]["trick"]["cards"] and p[3][0] != p[1]["trick"]["cards"][0][0])
    other = INDEX[request["trick"]["cards"][0][0] + "2"]  # a card of the suit led: it would have had to follow
    assert belief.readings(plain[1], request, public, card, [since | 1 << other]) == [belief.IMPOSSIBLE]


# ---- in C ------------------------------------------------------------------------------------------------------------

def test_the_belief_network_in_c_gives_the_same_chances(moments, plain, native):
    assert plain[0].native is None and native[0].native is not None
    for view, _ in random.Random(4).sample(moments, 3):
        seen = belief.seen_from(view)
        assert native[0].chances(*seen) == pytest.approx(plain[0].chances(*seen), abs=2e-6)


def test_the_guesses_in_c_are_the_same_deals(moments, hnet, monkeypatch):
    rng = random.Random(5)
    for view, _ in moments[::7]:
        inference, chances = from_view(view), [rng.random() for _ in range(156)]
        monkeypatch.setattr(belief, "_hnet", None)
        python = belief.guesses(inference, chances, 4, 11)
        monkeypatch.setattr(belief, "_hnet", hnet)
        assert belief.guesses(inference, chances, 4, 11) == python


def test_the_readings_in_c_are_the_python_ones(moments, plain, native):
    rng = random.Random(6)
    compared = 0
    for view, _ in rng.sample([m for m in moments if len(m[0]["history"]) > 4], 2):
        inference = from_view(view)
        guessed = [[search.mask(h) for h in inference.deal(rng)] for _ in range(2)]
        for o, request, public, card, since in belief.past_plays(view):
            hands = [g[o] | since for g in guessed]
            python = belief.readings(plain[1], request, public, card, hands)
            assert belief.readings(native[1], request, public, card, hands) == pytest.approx(python, rel=1e-4)
            compared += sum(f not in (1.0, belief.IMPOSSIBLE) for f in python)
    assert compared > 20


def test_it_keeps_within_its_work_budget(native):
    """The play-outs and the readings together stay within a move's and a deal's allowance."""
    player = belief.BeliefSearch(weights=native[1], belief=native[0], guesses=40, every_deal=True, per_move=900,
                                 per_deal=2500, tricks=(2, 12), late=7, late_deals=200)
    evaluate, spent = player.evaluate, []

    def watched(view, candidates):
        found = evaluate(view, candidates)
        spent.append(player.spent)
        return found

    player.evaluate = watched
    game = Game(seed=12, rules="std-1")
    play_game([player] + [make_bot("network-2") for _ in range(3)], game)
    assert spent and max(calls for _, calls in spent) <= 2500


def test_a_file_cut_short_is_refused(hnet):
    import pkgutil
    raw = pkgutil.get_data("hearts.players", "data/BELIEF")
    with pytest.raises(ValueError):
        hnet.belief_load(raw[:-5])


@pytest.mark.parametrize("name", ["BELIEF", "BELIEF-3", "BELIEF-5"])
def test_what_it_remembers_of_a_deal_changes_nothing(hnet, name):
    """The C network keeps what it worked out for the cards already played.  Asked in any order, with a card, a seat, a
    score, the direction or the hand changed on the way, it answers exactly as one that never saw the deal."""
    import pkgutil
    raw = pkgutil.get_data("hearts.players", "data/" + name)
    rng, keeps = random.Random(7), hnet.belief_load(raw)
    direction, scores = 1, [10, 20, 30, 40]
    state = [rng.choice((0, 0, 0, 1, 2, 3)) for _ in range(52)]
    cards, seats = rng.sample(range(52), 52), [rng.randrange(4) for _ in range(52)]
    for count in (0, 1, 5, 5, 30, 12, 13, 51, 50, 3, 40):
        for change in (None, "card", "seat", "score", "direction", "state"):
            at = rng.randrange(max(count, 1))
            if change == "card":
                cards[at], cards[51] = cards[51], cards[at]
            elif change == "seat":
                seats[at] = (seats[at] + 1) % 4
            elif change == "score":
                scores = [scores[0] + 1, *scores[1:]]
            elif change == "direction":
                direction = (direction + 1) % 4
            elif change == "state":
                state[at] = (state[at] + 1) % 4
            asked = (direction, list(scores), bytes(state), bytes(cards[:count]), bytes(seats[:count]))
            assert hnet.belief(keeps, *asked) == hnet.belief(hnet.belief_load(raw), *asked), (count, change)
