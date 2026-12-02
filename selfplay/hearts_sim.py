"""A fast loop of deals and games for training, on the game's own rules (backend/hearts/rules.py): the legal cards, the
trick's winner and the scores come from there, so training and play cannot drift apart.  selfplay/test_sim.py replays
real Medley games through it.

A player sees the same request our players get (hearts.game.seat_view, with the fields the network reads), so anything
trained here plays at our tables and at the arena unchanged.  Cards are strings such as "S10"; seats are 1-4.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from hearts.cards import DECK, DIRECTIONS, INDEX, RANK_OF, RANKS, points  # noqa: E402,F401
from hearts.rules import deal_scores, legal_cards, pass_target, trick_winner  # noqa: E402,F401

OVER = 100


def play_deal(players, deck, direction, on_trick=None, totals=(0, 0, 0, 0), number=1, moon="1986"):
    """Play one deal.  players[i].choose_pass(request) -> 3 cards, .choose_play(request) -> card.
    deck is 52 cards: seat 1 gets the first 13, as in H.Deal.  totals are the game's before this deal.
    Returns (scores, taken)."""
    totals = list(totals)
    hands = [list(deck[i * 13:(i + 1) * 13]) for i in range(4)]
    passed = [[], [], [], []]
    received = [[], [], [], []]
    if direction:
        for i, player in enumerate(players):
            passed[i] = player.choose_pass({"decision": "pass", "seat": i + 1, "deal": number, "direction": direction,
                                            "hand": list(hands[i]), "scores": totals})
        for i in range(4):
            received[pass_target(i + 1, direction) - 1] = passed[i]
        for i in range(4):
            hands[i] = [c for c in hands[i] if c not in passed[i]] + list(received[i])
    leader = next(i + 1 for i in range(4) if "C2" in hands[i])
    history = []
    hearts_broken = False
    taken = [0, 0, 0, 0]
    for trick_number in range(13):
        cards = []
        first = trick_number == 0
        for offset in range(4):
            seat = (leader - 1 + offset) % 4 + 1
            hand = hands[seat - 1]
            legal = legal_cards(hand, cards, hearts_broken, first)
            if len(legal) == 1:
                card = legal[0]
                players[seat - 1].forced()
            else:
                card = players[seat - 1].choose_play({
                    "decision": "play", "seat": seat, "deal": number, "direction": direction, "hand": hand,
                    "legal": legal, "trick": {"leader": leader, "cards": cards},
                    "hearts_broken": hearts_broken, "first_trick": first,
                    "passed": passed[seat - 1], "received": received[seat - 1],
                    "history": history, "scores": totals})
            hand.remove(card)
            cards.append(card)
            if card[0] == "H":
                hearts_broken = True
        winner = trick_winner(leader, cards)
        taken[winner - 1] += sum(points(c) for c in cards)
        history.append({"leader": leader, "cards": cards, "winner": winner})
        if on_trick:
            on_trick(taken)
        leader = winner
    return deal_scores(taken, moon), taken


def game_over(totals):
    """std-1, the Hearts Bot Arena's rules: over once someone reaches 100, if the lowest total is unique."""
    low = min(totals)
    return max(totals) >= OVER and totals.count(low) == 1


def play_game(players, rng, totals=(0, 0, 0, 0), number=1, on_trick=None, on_deal=None):
    """A game to 100 under std-1, from these totals and this deal number (a game joined in mid-course).  rng shuffles.
    on_trick(taken, totals) after each trick, on_deal(scores, totals) after each deal, totals then including it.
    Returns the final totals."""
    totals = list(totals)
    while True:
        deck = list(DECK)
        rng.shuffle(deck)
        before = list(totals)
        scores, _ = play_deal(players, deck, DIRECTIONS[(number - 1) % 4],
                              on_trick and (lambda taken: on_trick(taken, before)), before, number, "adds")
        totals = [a + b for a, b in zip(totals, scores)]
        if on_deal:
            on_deal(scores, totals)
        if game_over(totals):
            return totals
        number += 1
