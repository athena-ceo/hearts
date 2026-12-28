# Copyright (c) 2026 Athena Decision Systems SAS.
"""What the look-ahead sees happen after each card, in terms a player uses: how often I take the queen, how often a moon
comes off, how many points I take.  Chimera v6's rules read these forecasts; the chance of finishing first is not among
them."""
from collections import namedtuple

from ...rules import STANDARD
from ..belief import BeliefSearch
from ..search import END, after_deal

RIVAL_SHARE = 0.3  # What a point for the opponent with the lowest score is worth to me, against one of my own.
MOON_KEPT = 13     # What a moon I may shoot with the hand I keep is worth: half of one in sight, being far from certain.
END_WORTH = 13     # What ending the game in first place is worth, in points, and what ending it otherwise costs.

# What a deal is worth beside my own points: my moon, an opponent's (what it costs me), a point of `rival`, and the points
# of the opponents from the lowest score to the highest, which make up `rival`; None: only the lowest opponent's do.
Prices = namedtuple("Prices", "moon their_moon rival opponents")
FIXED = Prices(0, 26, RIVAL_SHARE, None)  # v6 and v7, at any score


class Forecast:
    """One deal played out, or the sum or average of several, for one card, and the prices to compare it at."""
    NUMBERS = ("queen", "moon", "their_moon", "points", "rival", "ending")
    __slots__ = NUMBERS + ("prices",)

    def __init__(self, queen=0.0, moon=0.0, their_moon=0.0, points=0.0, rival=0.0, ending=0.0, prices=FIXED):
        self.prices = prices
        self.queen, self.moon, self.their_moon, self.points, self.rival = queen, moon, their_moon, points, rival
        self.ending = ending  # 1 for a deal that ends the game with me first, -1 for one that ends it otherwise

    @property
    def cost(self):
        """The points the deal costs me: mine, and an opponent's moon, less a share of the rivals' points, what ending the
        game here is worth and what my moon is."""
        prices = self.prices
        return (self.points + prices.their_moon * self.their_moon - prices.rival * self.rival - END_WORTH * self.ending
                - prices.moon * self.moon)

    @property
    def kept_cost(self):
        """What the hand kept after a pass costs me."""
        return self.cost - MOON_KEPT * self.moon

    @property
    def merit(self):
        """The order in which the look-ahead keeps cards to compare to the end."""
        return 26 * self.moon - self.cost

    def __add__(self, other):
        if not isinstance(other, Forecast):
            return self  # the 0.0 a sum starts from
        return Forecast(*(getattr(self, k) + getattr(other, k) for k in self.NUMBERS), prices=self.prices)

    __radd__ = __add__

    def __truediv__(self, n):
        return Forecast(*(getattr(self, k) / n for k in self.NUMBERS), prices=self.prices)

    def __lt__(self, other):
        return self.merit < other.merit

    def __gt__(self, other):
        return self.merit > other.merit


class ForesightSearch(BeliefSearch):
    """The same imagined deals as the referee's, each summed up as a Forecast."""
    prices = FIXED  # set by the player at the start of a deal, where its rules set them (score-prices.rules)

    def worth(self, view, taken, holder):
        """Moon -26 needs no case of its own: a shooter at -26 leaves the gaps that three others at +26 leave."""
        scores, me = view["scores"], view["seat"] - 1
        others = [i for i in range(4) if i != me]
        jack = (view.get("variant") or STANDARD)["jack"]  # what the jack of diamonds scores, for the seat that took it

        def points(i):
            return taken[i] % 26 + (jack if holder == i + 1 else 0)
        if self.prices.opponents is None:
            rival = points(min(others, key=lambda i: scores[i]))
        else:
            rival = sum(share * points(i) for share, i in zip(self.prices.opponents, sorted(others, key=lambda i: scores[i])))
        return Forecast(queen=float(13 <= taken[me] < 26), moon=float(taken[me] == 26),
                        their_moon=float(any(taken[i] == 26 for i in others)),
                        points=points(me), rival=rival, prices=self.prices)


class SteadySearch(ForesightSearch):
    """Chimera v7's: each card's forecast starts from what the card network expects (costs.py), which counts as much as
    `head_start` imagined deals, and the imagined deals refine it.  In the first two tricks, where imagined deals say
    little for what they cost, the network's forecast is all there is.  It also sees the end of the game coming."""
    head_start = 50
    opening = 2

    def __init__(self, *args, **options):
        from . import costs  # costs.py reads Forecast from this module
        super().__init__(*args, **options)
        self.costs = costs
        costs.shared(costs.CARDS), costs.shared(costs.HANDS)  # read at the start, not in the first deal

    def worth(self, view, taken, holder):
        found = super().worth(view, taken, holder)
        after = after_deal(view, taken, holder)
        if max(after) >= END:
            found.ending = 1.0 if after[view["seat"] - 1] == min(after) else -1.0
        return found

    def evaluate(self, view, candidates):
        expected = self.costs.after_each_card(view, candidates)
        for forecast in expected.values():
            forecast.prices = self.prices
        found = super().evaluate(view, candidates) if len(view.get("history") or []) >= self.opening else None
        if not found:
            return expected, 0
        seen, deals = found
        return {card: self.blend(seen[card], expected[card], deals / (deals + self.head_start)) for card in seen}, deals

    @staticmethod
    def blend(seen, expected, share):
        """`share` of what the imagined deals showed, the rest from the network, which knows nothing of the rival's
        points."""
        mixed = Forecast(*(share * getattr(seen, k) + (1 - share) * getattr(expected, k) for k in Forecast.NUMBERS),
                         prices=seen.prices)
        mixed.rival = seen.rival
        return mixed
