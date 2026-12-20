# Copyright (c) 2026 Athena Decision Systems SAS.
"""Chimera: the Expert's rules, with advisers.  Before the strategy's own rules, the rules of class outlook.play are
tried; they read what the advisers say through phrases of the Expert's vocabulary ("the outlook is known", "the card
with the best outlook", ...).  The outlook is worked out only when a rule asks for it."""
import pkgutil
from pathlib import Path

from rulebook import load_text

from ...cards import DECK
from ..base import Thought
from ..belief import BeliefSearch, seen_from, shared_belief
from ..cardlib import RuleError
from ..expert import RULES_V2, Expert
from ..expert.vocabulary import VOCABULARY
from ..network import shared_weights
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


def outlook_search():
    """Heartthrob v6's look-ahead, as an adviser: every legal card rated, none preferred."""
    return BeliefSearch("outlook", weights=shared_weights("HEARTSNET-2"), belief=shared_belief("BELIEF-5"),
                        per_move=4200, per_deal=20400, every_deal=True, tricks=(2, 12), leads=True, late=7,
                        late_deals=200, top=None, keep_first=True)


class Chimera(Expert):
    kind = "chimera"
    label = "Chimera: rules deciding, networks advising"

    def __init__(self, name=None, rules=None, trace=None, search=None):
        super().__init__(name or "Chimera", rules or RULES_CHIMERA_V0, trace)
        self.search = search or outlook_search()
        self.view = None
        self._outlook = None
        self._hands = None
        self.chosen = None

    def outlook(self):
        """{legal card: chance of finishing first}, or None when there is none to have (one card, outside the tricks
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

    def play(self, view):
        self.view, self._outlook, self._hands = view, None, None
        card = super().play(view)
        if self._outlook:
            self.thought = Thought(text=self.thought.text, rule=self.thought.rule,
                                   shares={c: round(v, 3) for c, v in self._outlook.items()})
        return card

    def _choose(self, leader, trick_cards, hearts_broken, first_trick):
        rule, card = super()._choose(leader, trick_cards, hearts_broken, first_trick)
        self.chosen = card
        advised, value = self.session.first("outlook.play", "PlayCard")
        return (advised, value) if advised else (rule, card)

    def decide(self, view):
        raise NotImplementedError("Chimera plays only in order, from the start of the deal")
