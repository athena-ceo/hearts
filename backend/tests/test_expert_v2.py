# Copyright (c) 2026 Athena Decision Systems SAS.
"""Expert v2 (expert-v2.rules): every difference from the 1986 rules is marked, the phrases about the game score read
the right numbers, and it plays whole games under the arena's rules without a rule failing."""
from hearts.game import Game
from hearts.players import BOT_KINDS, EXPERIMENTS, make_bot
from hearts.players.base import play_game
from hearts.players.cardlib import Trick
from hearts.players.expert import RULES_1986, RULES_V2, Expert
from hearts.players.expert.vocabulary import VOCABULARY
from rulebook import Session, load_text


def test_every_rule_v2_adds_or_changes_says_so_and_the_1986_rules_are_all_there():
    def key(rule):
        return rule.name, rule.rule_class

    old = {key(r): r for r in RULES_1986.rules}
    new = {key(r): r for r in RULES_V2.rules}
    assert set(old) <= set(new)
    for k, rule in new.items():
        before = old.get(k)
        same = before is not None and (before.weight, before.text.when, before.text.then) == \
            (rule.weight, rule.text.when, rule.text.then)
        if not same:
            assert (rule.text.note or "").startswith("v2"), k


def test_expert_v2_is_for_benchmarks_and_the_arena_not_our_tables():
    assert "expert-v2" in EXPERIMENTS and "expert-v2" not in BOT_KINDS
    assert make_bot("expert-v2").rules is RULES_V2


def holds(expert, condition):
    """Whether a condition holds for this Expert, through a one-rule rule base that asks it."""
    rules = load_text(f"""
class probe: a probe
rule probe in probe weight 1
  when {condition}
  then adopt minimizing
""", VOCABULARY)
    return Session(rules, expert).first("probe", "Strategy")[1] == "Minimizing"


def position():
    """Seat 1 at a game where the scores are 40, 90, 20, 70, mid-deal: the left opponent (seat 2) has taken 5 points
    and the right (seat 4) 1; a trick on the table led by the across opponent (seat 3), the right (seat 4, next) playing the king."""
    me = Expert("probe", rules=RULES_V2)
    hand = ["C3", "C9", "D4", "D8", "DQ", "S2", "S5", "SQ", "H2", "H7", "H9", "HJ", "HK"]
    me.give_hand(hand, 1)
    me.pass_out({"direction": None, "scores": [40, 90, 20, 70]})
    me.history.points.update({"Left": 5, "Right": 1})
    me.current_trick = Trick(3, ["D2", "DK"])
    return me


def test_the_game_score_phrases():
    me = position()
    for condition in ("my score is 40", "my total is 40", "the score of the left opponent is 90",
                      "the total of the left opponent is 95", "the highest total of the others is 95",
                      "the lowest total of the others is 20", "the lowest score of the others is 20",
                      "the highest score of the others is 90", "the points still out is 20",
                      "the leader is the opponent across", "the opponent nearest the end is the left opponent",
                      "the opponent taking the trick is the right opponent", "the only opponent with points does not exist",
                      "the total of the left opponent plus 13 is 108", "my score minus 15 is 25"):
        assert holds(me, condition), condition
    assert not holds(me, "I am taking the trick")
    me.history.points["Right"] = 0
    assert holds(me, "the only opponent with points is the left opponent")


def test_expert_v2_plays_whole_arena_games_without_a_rule_failing():
    for seed in range(8):
        players = [Expert("v2", rules=RULES_V2), make_bot("network"), make_bot("expert"),
                   make_bot("conservative", seed=seed)]
        play_game(players, Game(seed=seed, rules="std-1"))
        assert not players[0].rule_errors


def test_what_the_expert_knows_holds_against_the_real_hands_and_its_deals_could_be_true():
    """At every play of an Expert v2 in 12 whole games: every opponent's real hand fits the bounds and the possible
    holders, and every sampled deal gives each opponent the right number of cards, none in a suit it can't hold,
    the passed cards to their receiver, and all the unseen cards between them."""
    import random
    from hearts.players.expert.knowledge import SUITS

    checked = []

    class Checked(Expert):
        def _choose(self, leader, trick_cards, hearts_broken, first_trick):
            self.legals = self.hand.legal(trick_cards, hearts_broken, first_trick)
            self.hearts_broken, self.first_trick = hearts_broken, first_trick
            self._knowledge = self._estimate = None
            self.current_trick = Trick(leader, list(trick_cards))
            k = self.knowledge()
            truth = [self.game.deal.hands[op.seat - 1] for op in k.opponents]
            for o, real in enumerate(truth):
                assert len(real) == k.count[o]
                for card in real:
                    assert k.may_hold(k.opponents[o], card)
                for s, suit in enumerate(SUITS):
                    free = sum(c[0] == suit and c in k.free for c in real)
                    assert k.low[s][o] <= free <= k.high[s][o]
            rng = random.Random(len(checked))
            for _ in range(3):
                hands = k.deal(rng)
                assert sorted(c for h in hands for c in h) == sorted(k.unseen)
                for o, hand in enumerate(hands):
                    assert len(hand) == k.count[o]
                    assert set(k.pinned[o]) <= set(hand)
                    assert all(k.allowed[SUITS.index(c[0])][o] or c in k.pinned[o] for c in hand)
            checked.append(1)
            self.current_trick = None
            return super()._choose(leader, trick_cards, hearts_broken, first_trick)

    for seed in range(12):
        game = Game(seed=seed, rules="std-1")
        me = Checked("v2", rules=RULES_V2)
        me.game = game
        play_game([me, make_bot("expert"), make_bot("conservative", seed=seed), make_bot("network")], game)
    assert len(checked) > 1000


def test_the_estimate_is_a_fair_count():
    """For each legal card, the chances of taking the trick add up to at most one, the points expected to go
    anywhere add up to the points that can be on the trick, and the same position gives the same estimate."""
    me = position()
    me.legals = ["D4", "D8", "DQ"]
    me.hearts_broken, me.first_trick = True, False
    me.current_trick = Trick(3, ["D2", "DK"])
    me._knowledge = me._estimate = None
    first = me.estimate()
    me._knowledge = me._estimate = None
    again = me.estimate()
    for card in me.legals:
        assert sum(first.takes[card]) <= 1 + 1e-9
        assert first.points[card] == again.points[card] and first.risk[card] == again.risk[card]
        assert 0 <= sum(first.points[card]) + first.mine[card] <= 26
    assert holds(me, "the card among my legal cards that sends the most points to the right opponent is in my legal cards")
