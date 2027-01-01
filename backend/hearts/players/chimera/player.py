# Copyright (c) 2026 Athena Decision Systems SAS.
"""Chimera: the Expert's rules, with advisers.  Before the strategy's own rules, the rules of class outlook.play are
tried; they read what the advisers say through phrases of the Expert's vocabulary ("the outlook is known", "the card
with the best outlook", ...).  The outlook is worked out only when a rule asks for it."""
import pkgutil
import random
from pathlib import Path

from rulebook import load_text

from ...cards import DECK, INDEX, PASS_OFFSET
from ...game import Deal
from ...rules import deal_scores
from ..base import Thought
from ..belief import BeliefSearch, seen_from, shared_belief
from ..cardlib import RuleError
from ..expert import RULES_V2, Expert
from ..expert.rulebase import with_score_prices
from ..expert.vocabulary import VOCABULARY
from .costs import after_each_pass
from .foresight import FIXED, ForesightSearch, Prices, SteadySearch
from ..network import Network, shared_weights
from ..rivals import RivalSearch
from ..search import distinct

HERE = Path(__file__).resolve().parent
RULES_CHIMERA_V0 = load_text(pkgutil.get_data(__package__, "chimera-v0.rules").decode(), VOCABULARY, RULES_V2,
                             failure=RuleError, path=HERE / "chimera-v0.rules")
RULES_CHIMERA_V1 = load_text(pkgutil.get_data(__package__, "chimera-v1.rules").decode(), VOCABULARY, RULES_CHIMERA_V0,
                             failure=RuleError, path=HERE / "chimera-v1.rules")
RULES_CHIMERA_V2 = load_text(pkgutil.get_data(__package__, "chimera-v2.rules").decode(), VOCABULARY, RULES_CHIMERA_V1,
                             failure=RuleError, path=HERE / "chimera-v2.rules")
RULES_CHIMERA_V3 = load_text(pkgutil.get_data(__package__, "chimera-v3.rules").decode(), VOCABULARY, RULES_CHIMERA_V2,
                             failure=RuleError, path=HERE / "chimera-v3.rules")
RULES_CHIMERA_V4 = load_text(pkgutil.get_data(__package__, "chimera-v4.rules").decode(), VOCABULARY, RULES_CHIMERA_V3,
                             failure=RuleError, path=HERE / "chimera-v4.rules")
RULES_CHIMERA_V5 = load_text(pkgutil.get_data(__package__, "chimera-v5.rules").decode(), VOCABULARY, RULES_CHIMERA_V4,
                             failure=RuleError, path=HERE / "chimera-v5.rules")
RULES_CHIMERA_V6 = load_text(pkgutil.get_data(__package__, "chimera-v6.rules").decode(), VOCABULARY, RULES_CHIMERA_V5,
                             failure=RuleError, path=HERE / "chimera-v6.rules")
RULES_CHIMERA_V7 = load_text(pkgutil.get_data(__package__, "chimera-v7.rules").decode(), VOCABULARY, RULES_CHIMERA_V6,
                             failure=RuleError, path=HERE / "chimera-v7.rules")
RULES_CHIMERA_V8 = with_score_prices(RULES_CHIMERA_V7)
RULES_CHIMERA_V9 = load_text(pkgutil.get_data(__package__, "chimera-v9.rules").decode(), VOCABULARY, RULES_CHIMERA_V8,
                             failure=RuleError, path=HERE / "chimera-v9.rules")


def outlook_search(kind=BeliefSearch, first_trick=2):
    """Heartthrob v6's look-ahead, as an adviser: every legal card rated, none preferred.  It has no network of its own for
    Omnibus: with HEARTSNET-2-OMNIBUS playing the imagined deals, Chimera won 7.8 ± 5.5 fewer games in 100 (400 games,
    2026-12-22)."""
    # The belief network first: its file needs the most room while it is read, of the arena's 64 MiB.
    return kind("outlook", belief=shared_belief("BELIEF-5"), weights=shared_weights("HEARTSNET-2"), per_move=4200,
                per_deal=20400, every_deal=True, tricks=(first_trick, 12), leads=True, late=7, late_deals=200, top=None,
                keep_first=True)


def first_place_search():
    """Heartthrob v9's look-ahead, as Chimera v9's second adviser: the chance of finishing first after each card, each
    opponent imagined as the arena's bot it plays most like."""
    return outlook_search(RivalSearch)


class Chimera(Expert):
    kind = "chimera"
    label = "Chimera: rules deciding, networks advising"

    def __init__(self, name=None, rules=None, trace=None, search=None, omnibus=None, judge=None):
        super().__init__(name or "Chimera", rules or RULES_CHIMERA_V0, trace, omnibus)
        self.search = search or outlook_search()
        self.judge = judge          # what tells the chance of finishing first after each card, for the last word
        self.files = judge.files if judge else ()  # the networks it reads at its first deal (arena/build.py)
        self._opening = getattr(self.search, "opening", None)
        self._chances = None
        self.settled = None         # the card the rules settled on, forecasts read, before the last word
        self.view = None
        self._outlook = None
        self._hands = None
        self.chosen = None

    def _learn_variant(self, view):
        """Chimera v8 also learns what a moon and the opponents' points are worth at this score, from its rules."""
        super()._learn_variant(view)
        if isinstance(self.search, ForesightSearch):
            found = self.score_prices()
            self.search.prices = Prices(found[0], found[1], 1, found[2]) if found else FIXED
        if self.judge:
            # The arena's allowance pays for one set of imagined deals.  They go to the judge, and the forecasts are the
            # card network's alone.  Where the jack of diamonds scores, the judge's networks don't know it: v8's way.
            self.search.opening = 13 if self.judges() else self._opening

    def judges(self):
        return self.judge is not None and self.judge.by_standard({"variant": self.variant})

    # ---- the judge learns who sits where from each finished deal

    def give_hand(self, hand, seat):
        super().give_hand(hand, seat)
        if self.judge:
            self.judge.give_hand(list(hand), seat)

    def trick(self, trick):
        super().trick(trick)
        if self.judge:
            self.judge.trick(trick)

    def pass_out(self, view, replaying=False):
        cards = self._pass_out(view, replaying)
        if self.judge and "seat" in view:  # not on a deal whose table sent no PassOut
            self.judge.start = view, list(cards)
        return cards

    def _pass_out(self, view, replaying):
        """The passing rules choose first.  Then the rules of class outlook.pass may prefer another pass, from what each
        hand I could keep is expected to cost.  The networks know nothing of the jack of diamonds: a pass that gives a
        card the passing rules keep back for it (omnibus.rules) isn't considered."""
        self.kept_back = []
        cards = Expert.pass_out(self, view, replaying)
        if not cards or replaying or not isinstance(self.search, SteadySearch):
            return cards
        self.rules_pass = tuple(sorted(cards, key=INDEX.get))
        self.passes = {given: found for given, found in after_each_pass(view["hand"], self.pass_dir).items()
                       if given == self.rules_pass or not set(given) & set(self.kept_back)}
        rule, chosen = self.session.first("outlook.pass", "Pass")
        self.passes = None
        if rule is None or chosen == self.rules_pass:
            return cards
        receiver = self.get_opponent((self.seat - 1 + PASS_OFFSET[self.pass_dir]) % 4 + 1).hand_cards
        for card in cards:
            self.hand.add(card)
            receiver.remove(card)
        for card in chosen:
            self.hand.remove(card)
        receiver.extend(chosen)
        self.pass_cards = list(chosen)
        self.thought = Thought(text=rule.reason, rule=rule.name)
        return list(chosen)

    def outlook(self):
        """{legal card: chance of finishing first, or its Forecast for a ForesightSearch}, or None when there is none to have (one card, outside the tricks
        the look-ahead covers, or no allowance left)."""
        if self._outlook is None:
            self._outlook = {}
            view = self.view
            done = len(view.get("history") or [])
            if len(view["legal"]) > 1 and self.search.tricks[0] <= done < self.search.tricks[1]:
                # The rules' card first: the look-ahead keeps it to the end, against the best of the others, so the
                # referee never rejects the rules' card on its first few deals alone.
                mine = [self.chosen] if self.chosen in view["legal"] else []
                candidates = distinct(mine + [c for c in view["legal"] if c not in mine], view)
                found = self.search.evaluate(view, candidates) if len(candidates) > 1 else None
                if found:
                    rated = found[0]
                    # A card the look-ahead left out plays exactly like one it rated: it gets that card's rating.
                    twin = {card: next((k for k in candidates if distinct([k, card], view) == [k]), card)
                            for card in view["legal"]}
                    self._outlook = {card: rated[twin[card]] for card in view["legal"] if twin[card] in rated}
        return self._outlook

    def chances(self):
        """{card: the chance of finishing first after playing it}, for the settled card and those the judge compared with it;
        empty when there is nothing to judge."""
        if self._chances is None:
            self._chances = {}
            view = self.view
            first, last = self.judge.tricks
            if len(view["legal"]) > 1 and first <= len(view.get("history") or []) < last:
                candidates = distinct([self.settled] + [c for c in view["legal"] if c != self.settled], view)
                found = self.judge.evaluate(view, candidates) if len(candidates) > 1 else None
                self._chances = found[0] if found else {}
        return self._chances

    def standing(self):
        """My chance of finishing first as the scores stand, before this deal."""
        return self.judge.chance(self.view.get("scores") or [0, 0, 0, 0], self.view["seat"])

    def hands(self):
        """The Hands adviser: {card: (chance with left, across, right)} for every card I can't see, from the belief
        network; worked out once a decision, when a rule asks."""
        if self._hands is None:
            chances = self.search.belief.chances(*seen_from(self.view))
            mine = set(self.view["hand"])
            played = {c for t in [*(self.view.get("history") or []), self.view["trick"]] for c in t["cards"]}
            self._hands = {card: tuple(chances[3 * i:3 * i + 3]) for i, card in enumerate(DECK)
                           if card not in mine and card not in played}
        return self._hands

    def holds(self, opponent, card):
        """The chance, 0 to 1, that this opponent holds the card."""
        return self.hands().get(card, (0.0, 0.0, 0.0))[(opponent.seat - self.seat) % 4 - 1]

    def void_chance(self, opponent, suit):
        """The chance that this opponent holds no card of the suit, each card's place taken as independent."""
        chance = 1.0
        for card in self.hands():
            if card[0] == suit:
                chance *= 1 - self.holds(opponent, card)
        return chance

    def pass_neighbours(self, hand, direction, cards, deals):
        """The pass referee, as a gauge (too costly for the arena's allowance): the rules' pass against its neighbours,
        each pass that swaps one of its cards for one I keep (never the network's choice).  All are tried on a third of
        the deals, the best three again on all of them with the rules' pass, and the best of those once more against the
        rules' pass on fresh deals: picking the best of many on the same deals flatters it.  (points a deal the rules'
        pass leaves, the best neighbour, the points it leaves), from the fresh deals."""
        swaps = [sorted([c for c in cards if c != out] + [inn]) for out in cards for inn in hand if inn not in cards]
        first = self._pass_costs(hand, direction, [cards] + swaps, max(1, deals // 3))
        best = sorted(range(len(swaps)), key=lambda k: first[k + 1])[:3]
        final = self._pass_costs(hand, direction, [cards] + [swaps[k] for k in best], deals, salt=1)
        swap = swaps[best[min(range(1, len(final)), key=final.__getitem__) - 1]]
        mine, theirs = self._pass_costs(hand, direction, [cards, swap], deals, salt=2)
        return mine, swap, theirs

    def _pass_net(self):
        if getattr(self, "_net", None) is None:
            self._net = Network("pass referee", weights=shared_weights("HEARTSNET-2"))
        return self._net

    def _pass_costs(self, hand, direction, passes, deals, salt=0):
        """Each pass's average deal points for me over the same imagined deals: the other hands dealt at random, the
        opponents passing and everyone playing as HeartsNet 2.  Seeded by the hand, so the same hand gives the same
        answer; `salt` gives other deals."""
        rng = random.Random(sum(1 << i for i, c in enumerate(DECK) if c in hand) * 3 + salt)
        others, net, totals = [c for c in DECK if c not in hand], self._pass_net(), [0] * len(passes)
        for _ in range(deals):
            rng.shuffle(others)
            hands = [list(hand)] + [others[13 * i:13 * i + 13] for i in range(3)]
            given = []
            for s in range(2, 5):
                d = Deal(hands, direction, 1, (0, 0, 0, 0), moon="adds")
                net.give_hand(list(hands[s - 1]), s)
                given.append(net.pass_out(d.view(s)))
            for k, mine in enumerate(passes):
                d = Deal(hands, direction, 1, (0, 0, 0, 0), moon="adds")
                d.submit_pass(1, list(mine))
                for s in range(2, 5):
                    d.submit_pass(s, given[s - 2])
                while d.phase == "play":
                    s = d.to_play
                    d.submit_play(s, net.play(d.view(s)))
                totals[k] += deal_scores(d.taken, moon="adds")[0]
        return [t / deals for t in totals]

    def play(self, view):
        self.view, self._outlook, self._hands, self._chances = view, None, None, None
        card = super().play(view)
        if self._chances:
            self.thought = Thought(text=self.thought.text, rule=self.thought.rule,
                                   shares={c: round(v, 3) for c, v in self._chances.items()})
        if self._outlook and not isinstance(self.search, ForesightSearch):
            self.thought = Thought(text=self.thought.text, rule=self.thought.rule,
                                   shares={c: round(v, 3) for c, v in self._outlook.items()})
        return card

    def _choose(self, leader, trick_cards, hearts_broken, first_trick):
        rule, card = super()._choose(leader, trick_cards, hearts_broken, first_trick)
        self.chosen, self.chosen_rule = card, rule.name if rule else None
        advised, value = self.session.first("outlook.play", "PlayCard")
        if advised:
            rule, card = advised, value
        if not self.judges():
            return rule, card
        self.settled = card
        last, better = self.session.first("last.word", "PlayCard")
        return (last, better) if last else (rule, card)

    def decide(self, view):
        raise NotImplementedError("Chimera plays only in order, from the start of the deal")
