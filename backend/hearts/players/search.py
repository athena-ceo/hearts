# Copyright (c) 2026 Athena Decision Systems SAS.
"""The network, looking ahead when the game can end this deal (2026-12-04, docs/design/arena-ava-study.md).

At the Hearts Bot Arena only first places count, and the arena's games show that Heartthrob loses them at the end of
the game: a moon it did not stop on the last deal, a heart it gave away that ended a game it was losing.  The network
plays card by card and reads the score only as an input; here, when someone's total plus the 26 points of a deal could
reach the end, each legal card is tried in deals of the hidden cards consistent with what is certain (inference.py),
the rest of the deal is played out by the network for every seat, and each card is judged by the chance of finishing
first after the deal: certain when the deal ends the game, otherwise from a small model fitted on the arena's games
(data/WINCHANCE.json).  The network's own card stays unless another is clearly better on the same deals.
"""
import json
import math
import pkgutil
import random

from hearts.cards import DECK, INDEX, PASS_OFFSET, RANK_OF, points
from hearts.rules import JACK, STANDARD, deal_scores, legal_cards, trick_winner

from .base import Thought
from .inference import from_view
from .network import Network, _hnet
from . import network_features as features
from .network_features import DIRECTION_INDEX, Public, encode

END = 100


class WinChance:
    """The chance of finishing first from the four totals between deals: a network of one hidden layer, read from
    data/WINCHANCE.json, fitted on 380,000 positions of the arena's games (2026-12-04; held-out loss 0.425 against
    0.562 for a flat 1 in 4)."""

    def __init__(self, name="WINCHANCE.json"):
        model = json.loads(pkgutil.get_data(__package__, "data/" + name))
        self.w1 = model["W1"]  # inputs × hidden
        self.b1 = model["b1"]
        self.w2 = model["W2"]
        self.b2 = model["b2"]

    def __call__(self, totals, seat):
        mine = totals[seat - 1] / 100
        low, mid, high = sorted(t / 100 for i, t in enumerate(totals) if i != seat - 1)
        top = max(mine, high)
        x = (mine, low, mid, high, mine - low, top, (mine - low) * top)
        z = self.b2
        for j, b in enumerate(self.b1):
            h = b + sum(x[i] * self.w1[i][j] for i in range(7))
            if h > 0:
                z += h * self.w2[j]
        return 1 / (1 + math.exp(-z))


def first_place_value(totals, seat, chance):
    """After a deal: 1 or 0 if the game is over (someone at the end, a unique lowest total), else the chance."""
    low = min(totals)
    if max(totals) >= END and totals.count(low) == 1:
        return 1.0 if totals[seat - 1] == low else 0.0
    return chance(totals, seat)


def after_deal(view, taken, holder):
    """The totals after this deal, from the points each seat took and the seat that took the jack of diamonds."""
    variant = view.get("variant") or STANDARD
    return [a + b for a, b in zip(view.get("scores") or [0, 0, 0, 0],
                                  deal_scores(taken, variant["moon"], variant["jack"], holder))]


def distinct(cards, view):
    """The cards, without those that can't play differently from one before them: of the same suit and worth the same
    points, with every card ranked between them in this hand or already played.  The card winning this trick is still in
    play: one of ours under it ducks, one over it takes the trick.  Where the jack of diamonds scores, it is like no
    other card."""
    jack = (view.get("variant") or STANDARD)["jack"]
    trick = view["trick"]["cards"]
    gone = set(view["hand"]) | set(trick) | {c for t in view.get("history") or [] for c in t["cards"]}
    if trick:
        gone.discard(max((c for c in trick if c[0] == trick[0][0]), key=RANK_OF.get))
    kept = []
    for card in cards:
        if not any(k[0] == card[0] and points(k) == points(card) and all(c in gone for c in between(k, card))
                   and not (jack and JACK in (k, card))
                   for k in kept):
            kept.append(card)
    return kept


def between(a, b):
    low, high = sorted((RANK_OF[a], RANK_OF[b]))
    return [c for c in DECK if c[0] == a[0] and low < RANK_OF[c] < high]


class Search(Network):
    kind = "network-search"
    label = "Neural network, looking ahead"

    def __init__(self, name=None, weights=None, omnibus=None, deals=48, margin=0.05, chance=None, top=4, tricks=(2, 10),
                 leads=False, per_move=1750, per_deal=9000, narrow=8, every_deal=False,
                 late=None, late_deals=None, keep_first=True):
        super().__init__(name, weights, omnibus)
        self.keep_first = keep_first  # narrowing keeps the first candidate (the network's card) and the best other
        self.deals = deals        # at most this many deals of the hidden cards
        self.margin = margin      # how much better another card must be to replace the network's
        self.top = top            # try only the network's `top` favourite cards (None: every legal card)
        self.tricks = tricks      # search only when this many tricks are done: first <= done < last
        self.leads = leads        # search when leading too
        self.narrow = narrow      # after this many deals, go on with only the network's card and the best other
        self.every_deal = every_deal  # search in every deal, not only one the game can end in
        self.late = late          # from this many tricks done: search leads too, and deal up to `late_deals` hands
        self.late_deals = late_deals or deals
        # The arena counts a program's work, 2 billion instructions a move and 10 billion a deal, and a program over
        # either loses the game; one network call in a play-out costs about 1.2 million (measured on the arena's
        # runner, 2026-12-04, with what goes with it).  So the look-ahead deals hidden cards only while the most the
        # next one could cost keeps it within `per_move` network calls for this move and `per_deal` for the deal.
        self.per_move = per_move
        self.per_deal = per_deal
        self.spent = (None, 0)    # (which deal, network calls spent in it)
        self.chance = chance or WinChance()

    def play(self, view):
        self.choose_weights(view)
        shares = self.weights.shares(view)
        mine = max(shares, key=shares.get)
        plain = Thought(text="Its preference among the cards. It gives no reasons.",
                        shares={c: round(s, 3) for c, s in shares.items()})
        legal = view["legal"]
        totals = view.get("scores") or [0, 0, 0, 0]
        done = len(view.get("history") or [])
        if (len(legal) < 2 or (not self.every_deal and max(totals) + 26 < END) or not self.tricks[0] <= done < self.tricks[1]
                or (not self.leads and not view["trick"]["cards"] and not self.is_late(view))):
            self.thought = plain
            return mine
        candidates = distinct(sorted(legal, key=shares.get, reverse=True), view)[:self.top]
        found = self.evaluate(view, candidates) if len(candidates) > 1 else None
        if not found:
            self.thought = plain
            return mine
        values, deals = found
        best = max(values, key=values.get)
        card = best if values[best] > values[mine] + self.margin else mine
        self.thought = Thought(text="The game can end this deal: each card played out in "
                                    f"{deals} deals of the hidden cards, judged by the chance of finishing first.",
                               shares={c: round(v, 3) for c, v in values.items()})
        return card

    def is_late(self, view):
        return self.late is not None and len(view.get("history") or []) >= self.late

    def most_deals(self, view):
        return self.late_deals if self.is_late(view) else self.deals

    def most_calls(self, view):
        """The network calls this move may take."""
        return self.per_move

    def dealer(self, view, inference, rng, allowance):
        """A function that deals the hidden hands once more, and what preparing it cost, in network calls (out of
        `allowance`): here, at random among the deals consistent with what is certain (belief.py guesses better)."""
        return lambda: inference.deal(rng), 0

    def evaluate(self, view, candidates):
        """({card: the average chance of finishing first after this deal}, how many deals), over the same deals for
        every card still compared at the end; None if the allowance left can't pay for one deal."""
        self.choose_weights(view)
        seat = view["seat"]
        which = (view.get("deal"), tuple(view.get("scores") or ()))
        if self.spent[0] != which:
            self.spent = (which, 0)
        allowance = min(self.most_calls(view), self.per_deal - self.spent[1])
        inference = from_view(view)
        public = Public(view.get("history") or [])
        key = repr((seat, sorted(view["hand"]), [t["cards"] for t in view.get("history") or []],
                    view["trick"]["cards"])).encode()
        rng = random.Random(int.from_bytes(key, "big"))  # No hash seed or zlib needed: the same in every program.
        values = dict.fromkeys(candidates, 0.0)
        live = list(candidates)  # candidates[0] is the network's own card
        deals = 0
        deal, used = self.dealer(view, inference, rng, allowance)
        tried = {}  # the same deal, when it comes up again, needs no second play-out
        while deals < self.most_deals(view):
            if deals == self.narrow and len(live) > 2:
                # From here on, only the network's card and the best of the others: the comparison that decides.
                live = ([live[0], max(live[1:], key=values.get)] if self.keep_first
                        else sorted(live, key=values.get, reverse=True)[:2])
            # The most one deal can cost: a network call for every card still to be played after ours, in each play-out.
            if used + len(live) * (len(inference.unseen) + len(view["hand"]) - 1) > allowance:
                break
            others = deal()
            hands = {seat: list(view["hand"])}
            for o in range(3):
                hands[(seat + o) % 4 + 1] = others[o]
            same = tried.setdefault(tuple(map(mask, others)), {})
            for card in live:
                if card not in same:
                    same[card], calls = self.play_out(view, hands, card, public)
                    used += calls
                values[card] += same[card]
            deals += 1
        self.spent = (which, self.spent[1] + used)
        if not deals:
            return None
        return {c: values[c] / deals for c in live}, deals

    def play_out(self, view, hands, card, public):
        """(The chance of finishing first after the rest of this deal, with `card` played now and the network playing
        every seat after it; how many network calls that took)."""
        if self.weights.native is not None:
            return self.play_out_in_c(view, hands, card, public)
        seat = view["seat"]
        hands = {s: sorted(h, key=INDEX.get) for s, h in hands.items()}  # legal cards in DECK order, as in hnet.c
        public = public.copy()
        leader, cards = view["trick"]["leader"], list(view["trick"]["cards"])
        broken = view.get("hearts_broken", False)
        totals = view.get("scores") or [0, 0, 0, 0]
        direction = view.get("direction")
        received = {seat: list(view.get("received") or [])}
        if direction and view.get("passed"):
            received[(seat - 1 + PASS_OFFSET[direction]) % 4 + 1] = list(view["passed"])
        to_play, chosen, calls = seat, card, 0
        while True:
            if chosen is None:
                legal = legal_cards(hands[to_play], cards, broken, not public.tricks)
                if len(legal) == 1:
                    chosen = legal[0]
                else:
                    other = {"seat": to_play, "decision": "play", "direction": direction, "hand": hands[to_play],
                             "scores": totals, "legal": legal, "trick": {"leader": leader, "cards": cards},
                             "hearts_broken": broken, "first_trick": not public.tricks,
                             "passed": view.get("passed") if to_play == seat else [],
                             "received": received.get(to_play, [])}
                    x, indices = encode(other, public=public, inputs=self.weights.inputs,
                                        jack=self.weights.jack_in(view))
                    scores = self.playing(to_play, seat).scores32(x, indices)  # in single precision, as hnet.c's play-outs
                    chosen = DECK[indices[scores.index(max(scores))]]
                    calls += 1
            hands[to_play].remove(chosen)
            cards.append(chosen)
            broken = broken or chosen[0] == "H"
            chosen = None
            if len(cards) < 4:
                to_play = to_play % 4 + 1
                continue
            winner = trick_winner(leader, cards)
            public.add({"leader": leader, "cards": cards, "winner": winner})
            if public.tricks == 13:
                break
            leader, cards, to_play = winner, [], winner
        return self.worth(view, public.taken, public.jack), calls

    def play_out_in_c(self, view, hands, card, public):
        """play_out, computed by hnet.c in our arena programs: the same play-out, card for card
        (tests/test_search.py holds the two to the same results)."""
        seat = view["seat"]
        direction = view.get("direction")
        received = [0, 0, 0, 0]
        received[seat - 1] = mask(view.get("received") or [])
        if direction and view.get("passed"):
            received[(seat - 1 + PASS_OFFSET[direction]) % 4] = mask(view["passed"])
        voids = sum(1 << (4 * (s - 1) + "CDHS".index(suit)) for s, suit in public.voids)
        taken, calls, jack = _hnet.playout(self.natives(seat), [mask(hands[s]) for s in range(1, 5)],
                                     view["trick"]["leader"], [INDEX[c] for c in view["trick"]["cards"]],
                                     mask(public.seen), voids, public.taken, public.tricks,
                                     bool(view.get("hearts_broken")), view.get("scores") or [0, 0, 0, 0],
                                     DIRECTION_INDEX.get(direction, 3), seat, mask(view.get("passed") or []),
                                     received, INDEX[card], public.jack or 0, self.weights.jack_in(view))
        return self.worth(view, taken, jack), calls

    def playing(self, seat, me):
        """The network that plays this seat in play-outs, `me` deciding: ours for everyone (rivals.py knows better)."""
        return self.weights

    def natives(self, me):
        """playing(), for hnet.c: one network, or a list of four by seat."""
        return self.weights.native

    def worth(self, view, taken, holder):
        """What a deal played out is worth to this seat, from the points each seat took and the seat that took the jack of
        diamonds: the chance of finishing first."""
        return first_place_value(after_deal(view, taken, holder), view["seat"], self.chance)


# The input groups whose places hnet.c is told (its enum L_*, in this order).
LAYOUT = ("HAND", "PLAYED", "MY_PASSED", "RECEIVED", "TRICK", "TRICK_COUNT", "WINNING", "VOIDS", "TAKEN", "BROKEN",
          "FIRST", "QUEEN_GONE", "TRICK_NUMBER", "DIRECTION", "PHASE", "HAS_POINTS", "LEGAL", "SCORE", "PLACE",
          "DEDUCED", "EXCLUDED", "SURE", "FEWEST", "MOST", "LEADER", "ALONE", "RELATIVE", "ABOVE", "BELOW", "EXITS",
          "QUEEN", "COVER")


def mask(cards):
    return sum(1 << INDEX[c] for c in cards)


if _hnet:
    _hnet.layout(tuple(getattr(features, name) for name in LAYOUT))
