# Copyright (c) 2026 Athena Decision Systems SAS.
"""The Expert: the 1986 EP.* handlers (medley/EXPERT) around the rules in expert.rules.  It keeps all it knows in its own
slots, so an Expert carries nothing from one deal to the next that a rule reads, and `decide` can rebuild any position.
"""
from rulebook import Session

from ...cards import INDEX
from ...rules import JACK
from ..base import Player, Thought
from ..cardlib import Hand, QUEEN, RuleError, Trick
from .knowledge import Estimate, Knowledge
from .memory import History, OpponentModel, float32
from .playout import cards_by_cost, pass_by_cost
from .rulebase import POOR_SPADES, RULES_1986, STRATEGIES, WEAKEST_SUIT
from .vocabulary import WHERE as _WHERE

_LOCATIONS = ("Left", "Right", "Across")  # EP.GiveHand and EP.Trick go through the opponents in this order.
_OFFSET = {"Left": 1, "Across": 2, "Right": 3}


class Expert(Player):
    kind = "expert"
    label = "Expert, 1986"
    plays_forced_cards = True  # The rules answer "One choice." and count the trick.

    def __init__(self, name=None, rules=None, trace=None, omnibus=None):
        """`omnibus`: the rules played by instead where the jack of diamonds scores."""
        super().__init__(name)
        self.rules = self.standard_rules = rules or RULES_1986
        self.omnibus_rules = omnibus or self.standard_rules
        self.kept_back = []  # the cards the rules would rather not choose from (class keep.back)
        self.trace = trace  # A list to append the name of every rule that fires, or None.
        self.session = Session(self.rules, self, self._fired if trace is not None else None)
        self.opponent = None  # The opponent the rules are thinking about.
        self.hand = None
        self.seat = None
        self.history = History(self)
        self.left, self.right, self.across = OpponentModel(), OpponentModel(), OpponentModel()
        self.strategy = None
        self.shooter = None
        self.maggie_status = "NotPlayed"
        self.maggie_location = "Elsewhere"
        self.trick_number = 0
        self.legals = []
        self.current_trick = None
        self.pass_dir = None
        self.pass_cards = []
        self.number_of_pass_cards = 0
        self.pass_in_cards = None
        self.pass_in_from = None
        self._has_passed = False
        self.scores = dict.fromkeys(_WHERE.values(), 0)  # The game score before this deal, by location; v2 reads it.
        self.variant = None  # what the arena's variant changes in the scoring (rules.STANDARD's keys), or None
        self.jack_taker = None  # the seat that took the jack of diamonds this deal
        self.hearts_broken = self.first_trick = False
        self._knowledge = self._estimate = None

    def _fired(self, rule, frame):
        self.trace.append(rule.name)

    @property
    def rule_errors(self):
        return self.session.errors

    def _opinion(self, occasion, op):
        """Every rule of the class that holds updates its certainty about this opponent, and in Expert v3 the odds of the
        cards it may hold."""
        self.opponent = op
        self.session.all(f"opponent.{occasion}.evaluation", "Certainty")
        self.session.all(f"opponent.{occasion}.evidence", "Evidence")

    # ---- what the rules ask

    def suspects(self, op):
        """Is the certainty that this opponent is shooting as high as this personality's trigger?"""
        return op.certainty("Shooting") >= float32(self.rules.parameters["TriggerHappiness"])

    def do_pass(self, cards):
        """EP.DoPass: the count of cards to pass so far, or None if this would make more than three.  Newest first."""
        count = len(cards) + self.number_of_pass_cards
        if not cards or count > 3:
            return None
        for card in cards:
            self.pass_cards.insert(0, card)
        for card in list(cards):
            self.hand.remove(card)
        self.number_of_pass_cards = count
        return count

    def _opponents(self):
        return self.left, self.right, self.across

    def get_opponent(self, seat):
        """EP.GetOpponent, by seat."""
        return {1: self.left, 2: self.across, 3: self.right}[(seat - self.seat) % 4]

    def hearty_non_shooter_void_suits(self):
        """Suits some opponent is void in, if not the shooter, and if it is still holding hearts."""
        return {suit for op in self._opponents() if op is not self.shooter and "H" not in op.voids for suit in op.voids}

    def hearty_opponent_void_suits(self):
        return {suit for op in self._opponents() if "H" not in op.voids for suit in op.voids}

    # ---- the six messages

    def give_hand(self, hand, seat):
        """EP.GiveHand.  MaggieLocation isn't reset here, only set, as in 1986.  It is always Elsewhere by now, since
        the queen is played in every deal."""
        self.seat = seat
        self.hand = Hand(hand)
        self.maggie_status = "NotPlayed"
        self.trick_number = 0
        self.history.init()
        if self.hand.has(QUEEN):
            self.maggie_location = "InHand"
        for location, op in zip(_LOCATIONS, (self.left, self.right, self.across)):
            op.init((seat - 1 + _OFFSET[location]) % 4 + 1)
        self._has_passed = False
        self.jack_taker = None

    def _learn_variant(self, view):
        """The scoring this deal is played by.  Only the rules' parameters say who a moon's points go to."""
        self.variant = view.get("variant")
        self.rules = self.omnibus_rules if self.variant and self.variant["jack"] else self.standard_rules
        self.session.rules = self.rules
        changed = {}
        if self.variant and self.variant["moon"] == "1986" and "MoonAddsToOthers" in self.rules.parameters:
            changed = {"MoonAddsToOthers": 0}
        self.session.parameters = {**self.rules.parameters, **changed} if changed else self.rules.parameters
        self.prices = self.score_prices()

    def score_prices(self):
        """What a moon of mine is worth at this score, what an opponent's costs me, and what the opponents' points are
        worth from the lowest score to the highest, in points of mine; None if no rules set them (score-prices.rules)."""
        if not self.rules.of("score.moon") or not self.rules.of("score.points"):
            return None
        _, moon = self.session.first("score.moon", "MoonWorth")
        _, points = self.session.first("score.points", "PointsWorth")
        return None if moon is None or points is None else (moon[0], self.session.parameters["TheirMoonCosts"], points)

    def pass_out(self, view, replaying=False):
        """EP.PassOut.  Medley sends this on a deal with no pass too, and that is when the strategy is chosen.
        Replaying, the cards were passed already, and the rules run only for the strategy."""
        self._has_passed = True
        self.thought = None
        self.strategy = None
        if view.get("scores"):
            self.scores = {_WHERE[(seat - self.seat) % 4]: score for seat, score in enumerate(view["scores"], 1)}
        self._learn_variant(view)
        self.pass_dir = view["direction"]
        _, self.strategy = self.session.first("initial.evaluation", "Strategy")
        self.number_of_pass_cards = 0
        self.pass_cards = []
        if not self.pass_dir:
            return []
        rule_classes = STRATEGIES[self.strategy]["pass"]
        if "minimizing.passout" in rule_classes:
            self.session.forget(POOR_SPADES)
        fired, kept = [], []
        if not replaying and self.strategy != "Shooting":  # Shooting's rules pass from the whole hand, or may find nothing.
            kept = self._keep_back("keep.back.passing", self.hand.cards())
        for card in kept:
            self.hand.remove(card)
        while self.number_of_pass_cards != 3:  # EP.MinPass and EP.ShootPass.
            rule, _ = self._first(rule_classes, "More Cards Selected")
            fired.append(rule.name)
        for card in kept:
            self.hand.add(card)
        cards = list(self.pass_cards)
        if self._looks_ahead and not replaying and self.strategy == "Minimizing":
            better = pass_by_cost(view["hand"], self.pass_dir, self.rules.parameters, self.scores,
                                  self.variant)
            if set(better) != set(cards):
                for card in cards:
                    self.hand.add(card)
                for card in better:
                    self.hand.remove(card)
                cards = self.pass_cards = better
                fired = ["played out"]
        self._passed_to_opponent(cards)
        self.thought = Thought(rule=", ".join(fired))  # The passing rules give no reasons, only their names.
        return cards

    def _keep_back(self, rule_class, cards):
        """Those of these cards that the rules of this class keep back from the choice, unless that leaves too few."""
        self.kept_back = []
        self.session.all(rule_class, "KeepBack")
        kept = [c for c in cards if c in self.kept_back]
        return kept if len(cards) - len(kept) >= (3 if rule_class == "keep.back.passing" else 1) else []

    def _passed_to_opponent(self, cards):
        self.get_opponent((self.seat - 1 + _OFFSET[self.pass_dir]) % 4 + 1).hand_cards.extend(cards)

    def pass_in(self, cards):
        """EP.PassIn."""
        self.pass_in_cards = cards
        self.pass_in_from = self.get_opponent((self.seat - 1 - _OFFSET[self.pass_dir]) % 4 + 1)
        for card in cards:
            self.hand.add(card)
        self.maggie_location = "InHand" if self.hand.has(QUEEN) else "Elsewhere"
        self._opinion("passin", self.pass_in_from)
        _, self.strategy = self.session.first("passin.evaluation", "Strategy")

    def play(self, view):
        """EP.Play."""
        if not self._has_passed:  # A table that doesn't send PassOut on a deal with no pass.
            self.pass_out({"direction": None, "variant": view.get("variant")})
        trick = view["trick"]
        rule, card = self._choose(trick["leader"], trick["cards"], view["hearts_broken"], view["first_trick"])
        better = self._look_ahead(card, trick["cards"])
        if better != card:
            self.thought = Thought(text=f"Played out, it costs less than {card}.", rule="played out")
        else:
            self.thought = Thought(text=self.session.reason, rule=rule.name if rule else None)
        self.hand.remove(better)
        return better

    @property
    def _looks_ahead(self):
        return bool(self.rules.parameters.get("ImaginedHands"))

    def _look_ahead(self, proposed, trick_cards):
        """Expert v3: the rules' card, or the one that costs least when each is played out, if it saves enough."""
        if not self._looks_ahead or len(self.legals) < 2 or not self.history.played:
            return proposed
        cost = cards_by_cost(self, trick_cards)
        if not cost or cost[proposed] <= min(cost.values()) + self.rules.parameters["WorthChanging"]:
            return proposed
        # Among cards that cost the same, the lowest in the deck, so that the choice doesn't hang on the order of the hand.
        return min(cost, key=lambda card: (cost[card], INDEX[card]))

    def _choose(self, leader, trick_cards, hearts_broken, first_trick):
        self.legals = self.hand.legal(trick_cards, hearts_broken, first_trick)
        self.hearts_broken, self.first_trick = hearts_broken, first_trick
        self._knowledge = self._estimate = None
        if trick_cards:
            mode = "FollowSuit" if trick_cards[0][0] == self.legals[0][0] else "Dump"
        else:
            mode = "Lead"
        self.current_trick = Trick(leader, list(trick_cards))
        self.trick_number += 1
        if self.strategy == "Shooting":
            self.session.forget(WEAKEST_SUIT)
        legals, kept = self.legals, self._keep_back("keep.back", self.legals)
        if not kept:
            return self._first(STRATEGIES[self.strategy][mode], "PlayCard")
        self.legals = [c for c in legals if c not in kept]
        chosen = self._first(STRATEGIES[self.strategy][mode], "PlayCard")
        self.legals, self._estimate = legals, None
        return chosen

    def knowledge(self):
        """What is certain about the opponents' hands, worked out once per decision (Expert v2)."""
        if self._knowledge is None:
            self._knowledge = Knowledge(self)
        return self._knowledge

    def estimate(self):
        """Where each legal card's points probably go, worked out once per decision (Expert v2)."""
        if self._estimate is None:
            parameters = self.rules.parameters
            self._estimate = Estimate(self, self.legals, int(parameters.get("SampledDeals", 40)),
                                      parameters.get("GameEnd", 100))
        return self._estimate

    def _first(self, rule_classes, goal):
        """The first rule to fire in the first of these classes that has one: a v2 strategy's own, then Minimizing's."""
        for rule_class in rule_classes:
            rule, value = self.session.first(rule_class, goal)
            if rule:
                return rule, value
        return None, None

    def trick(self, trick):
        """EP.Trick, with EP.UpdateModel for each opponent."""
        finished = Trick(trick["leader"], list(trick["cards"]), trick["winner"])
        self.current_trick = finished
        if QUEEN in finished.cards:
            self.maggie_status = "Played"
            self.maggie_location = "Elsewhere"
        winner = finished.winner
        if JACK in finished.cards:
            self.jack_taker = winner
        points = self.history.compute_stats(finished, _WHERE[(winner - self.seat) % 4])
        if winner != self.seat:
            self.get_opponent(winner).points = points
        for op in (self.left, self.right, self.across):
            if op.seat == winner:
                op.tricks_won.insert(0, finished)
            card = finished.play_of(op.seat)
            op.played_cards.insert(0, card)
            if card[0] != finished.lead_suit and finished.lead_suit not in op.voids:
                op.voids.insert(0, finished.lead_suit)
            self._opinion("trick", op)
        _, self.strategy = self.session.first("trick.evaluation", "Strategy")

    def results(self, scores):
        """EP.Results: "Presently no storing of results"."""

    def decide(self, view):
        """The card or cards, and the Thought, for any position in a complete seat view, leaving this player as it was.

        It replays the deal in a new Expert: the dealt hand is the hand now plus what this seat has played and passed,
        minus what it received.  It runs its own pass, for the strategy and bookkeeping, then takes back those cards for
        the ones actually passed.  Everything a rule reads rebuilds, so this gives what the Expert that played the game
        gave.  Its slots either reset each deal or come from the hand, the pass and the tricks, and that includes the
        opponent models and certainties, which depend only on the finished tricks.  Nothing read from earlier deals
        survives but the game score, which the view gives (v2's rules read it), and Shooter is only read while Eclipsing, after being set this deal.
        """
        replay = Expert(self.name, self.standard_rules, omnibus=self.omnibus_rules)
        seat = view["seat"]
        if view["decision"] == "pass":
            replay.give_hand(view["hand"], seat)
            cards = replay.pass_out(view)
            return cards, replay.thought
        if not view["legal"]:
            return None, None  # It isn't this seat's turn.
        history = view["history"]
        mine = [t["cards"][(seat - t["leader"]) % 4] for t in history]
        passed, received = view["passed"], view["received"]
        dealt = [c for c in view["hand"] + mine + passed if c not in received]
        replay.give_hand(dealt, seat)
        replay.pass_out({"direction": view["direction"], "scores": view.get("scores"), "variant": view.get("variant")},
                        replaying=True)
        if view["direction"]:
            replay.hand = Hand([c for c in dealt if c not in passed])
            replay.pass_cards = list(passed)
            replay.get_opponent((seat - 1 + _OFFSET[view["direction"]]) % 4 + 1).hand_cards = list(passed)
            replay.pass_in(received)
        for trick, card in zip(history, mine):
            replay.trick_number += 1
            replay.hand.remove(card)
            replay.trick(trick)
        card = replay.play(view)
        return card, replay.thought
