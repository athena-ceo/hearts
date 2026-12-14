# Copyright (c) 2026 Athena Decision Systems SAS.
"""HeartsNet 3's inputs of what can be deduced of the hidden hands, and of my cards against those still out
(hearts/players/network_features.py): every one is true of the real hands, in every play request of whole games."""
import pytest

from hearts import INDEX, SUITS, points
from hearts.players import network_features as f
from hearts.players.network_features import encode
from tests.test_search import watched_views


@pytest.fixture(scope="module")
def views():
    return watched_views(range(20, 26))


def test_what_it_deduces_is_true_of_the_real_hands(views):
    checked = 0
    for view, hands in views:
        x, _ = encode(view)
        seat = view["seat"]
        for o in range(3):
            actual = hands[(seat + o) % 4]
            for card, i in INDEX.items():
                if x.get(f.EXCLUDED + 52 * o + i):
                    assert card not in actual
                if x.get(f.SURE + 52 * o + i):
                    assert card in actual
                    checked += 1
            for s, suit in enumerate(SUITS):
                held = sum(1 for c in actual if c[0] == suit)
                assert x.get(f.FEWEST + 4 * o + s, 0) <= held <= x.get(f.MOST + 4 * o + s, 0)
                if x.get(f.LEADER + 4 * o + s):
                    out = [c for i2, h in enumerate(hands) if i2 != seat - 1 for c in h if c[0] == suit]
                    assert max(out, key=INDEX.get) in actual
    assert checked > 100, "the games never proved where a card is"


def test_it_knows_when_my_queen_surely_loses_to_an_opponents_spades(views):
    for view, hands in views:
        x, _ = encode(view)
        for o in range(3):
            actual = [c for c in hands[(view["seat"] + o) % 4] if c[0] == "S"]
            if x.get(f.COVER + o):
                assert any(c in ("SK", "SA") for c in actual)
                assert not any(INDEX[c] < INDEX["SQ"] for c in actual)
    passed = {"decision": "play", "seat": 1, "direction": "Left", "passed": ["SK", "H2", "H3"], "received": [],
              "hand": ["SQ", "S2", "C3"], "legal": ["SQ", "S2", "C3"], "scores": [0, 0, 0, 0],
              "trick": {"leader": 1, "cards": []},
              "history": [{"leader": 1, "cards": c, "winner": 1} for c in (
                  ["C2", "C4", "C5", "C6"], ["D2", "D3", "D4", "D5"], ["D6", "D7", "D8", "D9"],
                  ["D10", "DJ", "DQ", "DK"], ["DA", "C7", "C8", "C9"], ["C10", "CJ", "CQ", "CK"],
                  ["CA", "H4", "H5", "H6"], ["H7", "H8", "H9", "H10"], ["HJ", "HQ", "HK", "HA"],
                  ["S3", "S4", "S5", "S6"])]}
    x, _ = encode(passed)
    # Left has three cards left, and they are the three I passed it: the king of spades and two hearts.  A queen led
    # now surely loses to its king.
    assert x.get(f.SURE + INDEX["SK"]) == 1 and x.get(f.COVER) == 1
    assert not x.get(f.COVER + 1) and not x.get(f.COVER + 2)


def test_it_knows_who_has_taken_every_point(views):
    for view, _ in views:
        x, _ = encode(view)
        taken = [0, 0, 0, 0]
        for done in view.get("history") or []:
            taken[done["winner"] - 1] += sum(points(c) for c in done["cards"])
        alone = [i for i in range(4) if x.get(f.ALONE + (i - (view["seat"] - 1)) % 4)]
        takers = [i for i in range(4) if taken[i]]
        assert alone == (takers if len(takers) == 1 else [])


def test_a_network_that_does_not_read_them_is_not_given_them(views):
    for view, _ in views[::5]:
        x, _ = encode(view, inputs=f.DEDUCED)
        assert max(x) < f.DEDUCED
        full, _ = encode(view)
        assert {i: v for i, v in full.items() if i < f.DEDUCED} == x


def test_my_cards_are_measured_against_the_cards_the_others_hold(views):
    for view, hands in views:
        x, _ = encode(view)
        seat = view["seat"]
        out = [c for i, h in enumerate(hands) if i != seat - 1 for c in h]
        mine = view["hand"]
        for card in mine:
            same = [INDEX[c] for c in out if c[0] == card[0]]
            assert x.get(f.ABOVE + INDEX[card], 0) == sum(1 for i in same if i > INDEX[card])
            assert x.get(f.BELOW + INDEX[card], 0) == sum(1 for i in same if i < INDEX[card])
        for s, suit in enumerate(SUITS):
            lowest = min((INDEX[c] for c in out if c[0] == suit), default=None)
            exits = sum(1 for c in mine if c[0] == suit and lowest is not None and INDEX[c] < lowest)
            assert x.get(f.EXITS + s, 0) == exits
        spades_out = [c for c in out if c[0] == "S"]
        above = sum(1 for c in spades_out if c in ("SK", "SA"))
        assert x.get(f.Q_MINE, 0) == ("SQ" in mine)
        assert x.get(f.Q_TOP, 0) == ("SQ" in mine and not above)
        assert x.get(f.Q_OUT, 0) == ("SQ" in out)
        assert x.get(f.Q_OUT_ABOVE, 0) == above
        assert x.get(f.Q_OUT_BELOW, 0) == len(spades_out) - above - ("SQ" in out)
        assert x.get(f.Q_VOID, 0) == ("SQ" in out and not any(c[0] == "S" for c in mine))


def test_at_the_pass_every_card_i_do_not_keep_is_out():
    hand = ["SQ", "S2", "S5", "SA", "H3", "H9", "C2", "C7", "D4", "D8", "D10", "DK", "HA"]
    view = {"decision": "pass", "seat": 2, "direction": "Left", "hand": hand, "scores": [0, 0, 0, 0]}
    x, _ = encode(view, selected=["SA"])
    assert x[f.Q_MINE] == 1 and x[f.Q_OUT_ABOVE] == 2 and f.Q_MY_ABOVE not in x and f.Q_TOP not in x
    assert x[f.ABOVE + INDEX["S5"]] == 8 and x[f.BELOW + INDEX["S5"]] == 2   # S6..SJ, SK, SA above; S3, S4 below
    assert x[f.EXITS + SUITS.index("C")] == 1                                   # C2 can't win a trick


def test_the_new_inputs_fit_the_layout():
    assert f.ALONE + 4 == f.RELATIVE and f.Q_VOID + 1 == f.COVER and f.COVER + 3 == f.SIZE
    assert f.EXCLUDED == f.DEDUCED == f.PLACE + 4
