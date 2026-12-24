# Copyright (c) 2026 Athena Decision Systems SAS.
"""The arena's rule variants from January 4, 2027: Moon -26, Omnibus (the jack of diamonds scores -10) and games to 50.
How they are scored and told to the players, and that the look-aheads, in Python and in C, play out each of them."""
import random

import pytest
from arena_referee import deals, play_both, strip
from hearts.arena import Seat, read_rules
from hearts.cards import DECK, INDEX
from hearts.game import Game
from hearts.players import make_bot, search
from hearts.players.base import play_game
from hearts.players.expert import RULES_V2, Expert, playout, with_omnibus
from hearts.players.network import Network, Weights
from hearts.players.network_features import TAKEN, Public, encode
from hearts.rules import deal_scores, jack_holder
from test_expert_v3 import WEIGHTS, positions

MOON = {"moon": "1986", "jack": 0}
OMNIBUS = {"moon": "adds", "jack": -10}
AS_COSTS = [(1, 0, -1), (0, -10, -1), (0, -10, 2), (1, -10, 0)]  # playout.costs' variant


@pytest.fixture(scope="module")
def hrules(compile_arena):
    module = compile_arena("hrules")
    module.set_sheet(playout.SHEET)
    return module


# ---- the scoring

@pytest.mark.parametrize("taken, moon, holder, scores", [
    ([3, 13, 10, 0], "adds", 4, [3, 13, 10, -10]),
    ([3, 13, 10, 0], "1986", 2, [3, 3, 10, 0]),
    ([0, 26, 0, 0], "adds", 1, [16, 0, 26, 26]),
    ([0, 26, 0, 0], "adds", 2, [26, -10, 26, 26]),
    ([0, 26, 0, 0], "1986", 3, [0, -26, -10, 0]),
])
def test_the_jack_scores_beside_the_points_and_the_moon(taken, moon, holder, scores):
    assert deal_scores(taken, moon, -10, holder) == scores


@pytest.mark.parametrize("rules, total", [("std-1", {26, 78}), ("moon-26", {26, -26}), ("omnibus", {16, 68})])
def test_a_game_scores_every_deal_by_its_rules(rules, total):
    for seed in range(3):
        game = Game(seed=seed, rules=rules)
        play_game([make_bot("conservative", seed=i) for i in range(4)], game)
        ends = [e for e in game.events if e["type"] == "deal_end"]
        assert ends and {sum(e["scores"]) for e in ends} <= total
        assert min(game.totals) < 100 <= max(game.totals)


def test_a_view_names_a_variant_and_only_a_variant():
    for rules, variant in (("1986", None), ("std-1", None), ("moon-26", MOON), ("omnibus", OMNIBUS)):
        assert Game(seed=1, rules=rules).next_deal().view(1).get("variant") == variant


# ---- a game to 50

def test_a_game_to_50_is_told_as_one_to_100_with_50_already_on_every_total():
    game = Game(seed=1, rules="std-1", over_score=50)
    game.totals = [12, 0, 30, 10]
    assert game.next_deal().view(2)["scores"] == [62, 50, 80, 60]
    old = Game(seed=1, over_score=50)  # not at our own tables, whose players were never told the end
    old.totals = [12, 0, 30, 10]
    assert old.next_deal().view(2)["scores"] == [12, 0, 30, 10]


def test_a_game_to_50_ends_at_50():
    game = Game(seed=4, rules="std-1", over_score=50)
    play_game([make_bot("conservative", seed=i) for i in range(4)], game)
    before = [t - s for t, s in zip(game.totals, game.deal.scores)]
    assert max(game.totals) >= 50 and game.totals.count(min(game.totals)) == 1
    assert max(before) < 50 or before.count(min(before)) > 1


@pytest.mark.parametrize("words, variant, ahead", [
    ("std-1", None, 0),
    ("std-1 end=50", None, 50),
    ("std-1 moon=self end=50", MOON, 50),
    ("std-1 jack_of_diamonds=-10", OMNIBUS, 0),
    ("pass=left_right_across_hold jack_of_diamonds=0 moon=others end=100", None, 0),
    ("pass=left_right_across_hold jack_of_diamonds=-10 moon=others end=50", OMNIBUS, 50),
    ("pass=none jack_of_diamonds=-10 moon=self end=50", {"moon": "1986", "jack": -10}, 50),
])
def test_our_seat_tells_its_player_the_rules_init_names(words, variant, ahead):
    seat = Seat(None, read_rules(words.split()))
    seat.totals = [1, 2, 3, 4]
    seat.start_hand(1, "Left")
    view = seat.view()
    assert view.get("variant") == variant and view["scores"] == [t + ahead for t in (1, 2, 3, 4)]


@pytest.mark.parametrize("rules, end", [("std-1", 50), ("moon-26", 100), ("moon-26", 50), ("omnibus", 100), ("omnibus", 50)])
@pytest.mark.parametrize("kind", ["expert-v2", "network-2"])
def test_a_variant_is_played_at_the_arena_as_at_our_table(kind, rules, end):
    home, away, result = play_both([kind, "network", "expert", "conservative"], 3, rules=rules, end=end)
    assert strip(home) == strip(away)
    assert result == home[-1]["totals"]


# ---- the play-outs of Expert v3 and later

def test_the_c_costs_every_card_of_a_variant_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    changed = 0
    for k, request in enumerate(positions(60, seed=31)):
        scores = [None, [10, 20, 30, 40], [88, 64, 91, 97], [-20, 5, 60, 12]][k % 4]
        suspect, aiming = k % 3, int(k % 5 == 0)
        plain = playout.costs(*request, scores, suspect, 1000, aiming)
        for variant in AS_COSTS:
            cost = playout.costs(*request, scores, suspect, 1000, aiming, variant)
            assert cost == hrules.costs(*request, scores, suspect, 1000, aiming, *variant)
            changed += cost != plain
    assert changed > 60


def test_the_c_chooses_the_pass_of_a_variant_as_the_python_does(hrules, monkeypatch):
    monkeypatch.setattr(playout, "_hrules", None)
    for seed in range(4):
        mine = playout.mask(random.Random(seed).sample(DECK, 13))
        for moon_self, jack, _ in ((1, 0, -1), (0, -10, -1)):
            request = (mine, seed % 3 + 1, [2, 3], [9, 1], seed, WEIGHTS, [30, 80, 70, 60] if seed % 2 else None)
            assert playout.best_pass(*request, (moon_self, jack, -1)) == hrules.best_pass(*request, moon_self, jack)


def test_a_moon_leaves_the_shooter_as_far_ahead_and_the_others_no_nearer_the_end():
    shot, none = [0, 26, 26, 26], [0, 9, 8, 9]
    assert playout.outcome([90, 40, 80, 80], shot) == 1000 and playout.outcome([90, 40, 80, 80], shot, 1) < 1000
    assert playout.outcome([90, 95, 99, 98], none, 1) == playout.outcome([90, 95, 99, 98], none)
    # In mid-game the gap is what counts, and it is the same.
    assert abs(playout.outcome([30, 30, 30, 30], shot, 1) - playout.outcome([30, 30, 30, 30], shot)) < 250


def test_the_last_tricks_are_played_for_the_jack():
    """The left leads the 5 of diamonds, and I can win the jack with the king or let it go."""
    four = [playout.mask(h) for h in (["DK", "C3"], ["D5", "C4"], ["DJ", "C5"], ["D2", "S3"])]
    everything = sum(four)
    assert playout.LastTricks(four).tricks(everything, 1, playout.SPLIT) == [0, 0, 0, 0]
    assert playout.LastTricks(four, -10).tricks(everything, 1, playout.SPLIT) == [-10, 0, 0, 0]


def test_plain_play_wins_the_jack_and_keeps_it():
    def plain(hand, trick, player=0):
        table = [INDEX[c] for c in trick]
        top = max(c for c in table if c // 13 == table[0] // 13) if table else 0
        mine = playout.mask(hand)
        rest = playout.ALL & ~playout.mask(trick)
        return DECK[playout.plain(mine, player, rest, playout.mask(trick), len(trick), top, 1 if table else 0,
                                  [0, 1, 1, 0], WEIGHTS, jack=-10)]

    assert plain(["DQ", "DA", "D3"], ["D5", "DJ", "D2"]) == "DQ"      # last: the cheapest card over it
    assert plain(["DQ", "DA", "D3"], ["D5", "DJ"]) == "DA"            # not last: the surest
    assert plain(["DQ", "DA", "D3"], ["D5", "DJ", "SQ"]) == "D3"      # not with the queen of spades on it
    assert plain(["DJ", "D3"], ["D5", "D9", "D2"]) == "DJ"            # last, and it wins
    assert plain(["DJ", "D3"], ["D5", "DK"]) == "D3"                  # never under a higher card
    assert plain(["DJ", "C9"], ["S5", "S6"]) == "C9"                  # nor thrown away
    assert plain(["DJ", "DQ", "DK", "DA"], []) == "DJ"                # led once nothing out beats it


# ---- the network's play-outs

@pytest.mark.parametrize("rules, reads", [("moon-26", False), ("omnibus", False), ("omnibus", True)])
def test_the_c_plays_out_a_variant_as_the_python_does(hnet, monkeypatch, rules, reads):
    seen = []
    for seed in (1, 2):
        game = Game(seed=seed, rules=rules)
        bots = [make_bot("network-2") for _ in range(4)]
        for bot in bots:
            def watch(view, ask=bot.play, game=game):
                seen.append((view, [list(h) for h in game.deal.hands]))
                return ask(view)
            bot.play = watch
        play_game(bots, game)
    monkeypatch.setattr(search, "_hnet", hnet)
    hnet.layout(tuple(getattr(search.features, name) for name in search.LAYOUT))
    weights = Weights(name="HEARTSNET-2")
    weights.reads_jack = reads
    looking = search.Search(weights=weights)
    looking.choose_weights(seen[0][0])
    native = hnet.load(weights._read(), weights.inputs, [search.features.SCALED.get(i, 1.0) for i in range(weights.inputs)],
                       weights.hidden)
    holders = set()
    for view, hands in seen[5::len(seen) // 24]:
        public = Public(view["history"])
        assert public.jack == jack_holder(view["history"])
        holders.add(public.jack)
        dealt = {s: hands[s - 1] for s in range(1, 5)}
        for card in view["legal"][:2]:
            weights.native = None
            slow = looking.play_out(view, dealt, card, public)
            weights.native = native
            try:
                assert looking.play_out(view, dealt, card, public) == slow
            finally:
                weights.native = None
    assert len(holders) > 2


def test_totals_after_a_deal_follow_the_variant():
    view = {"scores": [10, 20, 30, 40]}
    assert search.after_deal(view, [0, 26, 0, 0], 3) == [36, 20, 56, 66]
    assert search.after_deal({**view, "variant": MOON}, [0, 26, 0, 0], 3) == [10, -6, 30, 40]
    assert search.after_deal({**view, "variant": OMNIBUS}, [0, 26, 0, 0], 3) == [36, 20, 46, 66]


def test_the_jack_is_like_no_other_card_only_where_it_scores():
    view = {"hand": ["D10", "DJ", "DQ"], "trick": {"leader": 1, "cards": []}, "history": []}
    assert search.distinct(["D10", "DJ", "DQ"], view) == ["D10"]
    assert search.distinct(["D10", "DJ", "DQ"], {**view, "variant": OMNIBUS}) == ["D10", "DJ"]


def test_a_network_trained_in_omnibus_reads_who_took_the_jack_and_plays_only_there():
    history = [{"leader": 1, "cards": ["D2", "DJ", "DK", "D5"], "winner": 3}]
    view = {"decision": "play", "seat": 1, "hand": ["C3", "C4"], "legal": ["C3", "C4"], "direction": None, "passed": [],
            "received": [], "scores": [0, 0, 0, 0], "history": history, "trick": {"leader": 3, "cards": ["C9", "C10"]}}
    assert TAKEN + 2 not in encode(view)[0]
    assert encode(view, jack=-10)[0][TAKEN + 2] == -10
    standard, taught = Weights(name="HEARTSNET-2"), Weights(name="HEARTSNET-2")
    taught.reads_jack = True
    bot = Network(weights=standard, omnibus=taught)
    bot.choose_weights(view)
    assert bot.weights is standard and standard.jack_in({**view, "variant": OMNIBUS}) == 0
    bot.choose_weights({**view, "variant": MOON})
    assert bot.weights is standard
    bot.choose_weights({**view, "variant": OMNIBUS})
    assert bot.weights is taught and taught.jack_in({**view, "variant": OMNIBUS}) == -10 and taught.jack_in(view) == 0


# ---- the rules for the jack of diamonds (omnibus.rules)

def omnibus_player(hand, seat=1):
    player = Expert(rules=RULES_V2, omnibus=with_omnibus(RULES_V2))
    player.give_hand(list(hand), seat)
    return player


def omnibus_view(hand, trick=(), leader=1, seat=1, history=(), variant=OMNIBUS):
    suit = trick[0][0] if trick else None
    legal = [c for c in hand if c[0] == suit] or list(hand)
    return {"decision": "play", "seat": seat, "hand": list(hand), "legal": legal, "direction": None, "passed": [],
            "received": [], "scores": [0, 0, 0, 0], "history": list(history), "hearts_broken": True, "first_trick": False,
            "trick": {"leader": leader, "cards": list(trick)}, **({"variant": variant} if variant else {})}


DIAMONDS = ["D3", "DJ", "DQ", "DA", "C2", "C5", "C9", "S3", "S4", "S5", "S6", "H2", "H3"]


def test_the_jack_and_the_diamonds_above_it_are_not_passed():
    hand = ["DJ", "DQ", "DK", "DA", "C2", "C3", "C4", "S3", "S4", "S5", "S6", "H2", "H3"]
    for variant in (None, OMNIBUS):
        passed = omnibus_player(hand).pass_out({"direction": "Left", "scores": [0] * 4, "hand": hand, "variant": variant})
        assert len(passed) == 3 and bool({"DJ", "DQ", "DK", "DA"} & set(passed)) == (variant is None)


@pytest.mark.parametrize("trick, leader, card, rule", [
    (["D5", "DJ"], 3, "DA", "omni.take.jack"),              # two cards down, one to come: win with the highest
    (["D5", "DJ", "D4"], 2, "DQ", "omni.take.jack.last"),   # playing last: win as cheaply as I can
    (["D5", "D10", "D4"], 2, "DJ", "omni.win.with.jack"),   # playing last with the jack: it wins
])
def test_the_rules_win_the_jack(trick, leader, card, rule):
    hand = [c for c in DIAMONDS if c not in trick]
    player = omnibus_player(hand)
    assert player.play(omnibus_view(hand, trick, leader)) == card
    assert player.thought.rule == rule


def test_the_jack_is_not_thrown_away():
    hand = ["DJ", "D3", "S3"]
    done = [{"leader": 1, "cards": [f"{s}{r}" for r in "2345"], "winner": 4} for s in "C"]
    player = omnibus_player(hand)
    assert player.play(omnibus_view(hand, ["C9"], 4, history=done)) != "DJ"


@pytest.mark.parametrize("hand", [
    ["S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10", "DJ", "DQ", "DK", "DA"],
    ["D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10", "DJ", "DQ", "DK", "DA"],
    ["SA", "SK", "SQ", "SJ", "S10", "HA", "HK", "HQ", "HJ", "DJ", "DQ", "DK", "DA"],
    ["HA", "HK", "HQ", "HJ", "H10", "H9", "H8", "H7", "H6", "H5", "H4", "DJ", "DA"]])
def test_every_hand_finds_three_cards_to_pass(hand):
    passed = omnibus_player(hand).pass_out({"direction": "Left", "scores": [0] * 4, "hand": hand, "variant": OMNIBUS})
    assert len(set(passed)) == 3 and set(passed) <= set(hand)


# ---- whole games

def test_the_rules_for_the_jack_play_whole_games_and_only_in_omnibus():
    def game(omnibus, rules):
        bots = [Expert(rules=RULES_V2, omnibus=omnibus) for _ in range(4)]
        table = Game(seed=4, rules=rules)
        play_game(bots, table)
        assert not any(b.rule_errors for b in bots)
        return table.events
    added = with_omnibus(RULES_V2)
    assert game(added, "std-1") == game(None, "std-1")
    assert game(added, "omnibus") != game(None, "omnibus")


@pytest.mark.parametrize("rules, end", [("moon-26", 50), ("omnibus", 100)])
def test_graybeard_plays_whole_games_as_decide_rebuilds_them(hrules, monkeypatch, rules, end):
    monkeypatch.setattr(playout, "_hrules", hrules)
    me = make_bot("expert-v7")
    played, play = [], me.play
    me.play = lambda view: played.append((view, play(view))) or played[-1][1]
    play_game([me, make_bot("network"), make_bot("expert"), make_bot("conservative", seed=1)],
              Game(deals=deals(2), rules=rules, over_score=end))
    assert not me.rule_errors and played
    fresh = make_bot("expert-v7")
    for view, card in played[:40]:
        assert fresh.decide(view)[0] == card
