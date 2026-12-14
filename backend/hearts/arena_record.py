# Copyright (c) 2026 Athena Decision Systems SAS.
"""A finished game at the Hearts Bot Arena, read from its public record, in our own terms: seats 1-4, our cards
("H10"), each hand's deal, passes and tricks.  For studying how our players do there (arena/report.py) and, later, for
turning other bots' games into positions to train on.

A record is what GET /api/games/{id} returns with its replay (GET /api/games/{id}/replay) under "replay", which is
also the shape of each item of GET /api/games/export.  The arena's table seats 0-3 (North, East, South, West) play in
that order, so table seat t is our seat t + 1, and the order of play is ours.
"""
from dataclasses import dataclass, field

from .arena import DIRECTIONS, ours
from .cards import points
from .rules import deal_scores, trick_winner


@dataclass
class Hand:
    number: int
    direction: str | None            # "Left", "Right", "Across" or None
    dealt: list                      # by seat, before the pass
    passed: list                     # by seat; [] on a hand with no pass
    received: list
    tricks: list = field(default_factory=list)   # {"leader", "cards", "winner"}, seats 1-4
    points: list = None              # the arena's score of the hand, by seat
    moon: int | None = None          # the seat that shot the moon

    def taken(self, seat):
        """The cards this seat won."""
        return [c for t in self.tricks if t["winner"] == seat for c in t["cards"]]

    def taker_of(self, card):
        return next((t["winner"] for t in self.tricks if card in t["cards"]), None)


@dataclass
class Game:
    id: int
    bots: list                       # by seat: the bot's name, as the arena gave it when the game was collected
    bot_ids: list                    # by seat: the bot's permanent id, kept through versions and renames
    versions: list
    final: list                      # final scores, by seat
    winner: int | None               # the winning seat, or None after a forfeit
    forfeit: dict | None
    hands: list
    ratings: list                    # by seat: {"before", "after", "change"}, None for a bot not yet rated

    def seat_of(self, bot_id):
        """The seat of the bot with this permanent id, or None.  A name would miss a renamed bot's earlier games."""
        return self.bot_ids.index(bot_id) + 1 if bot_id in self.bot_ids else None

    def place(self, seat):
        """1 for the winner; then by final score, ties sharing the better place."""
        if seat == self.winner:
            return 1
        mine = self.final[seat - 1]
        return 1 + sum(1 for s in range(1, 5) if s != seat and (s == self.winner or self.final[s - 1] < mine))


class RecordError(ValueError):
    pass


def read(record):
    """The Game in a record, its tricks rebuilt from the replay's cards and checked against the arena's: each trick's
    winner, each hand's score."""
    replay = record["replay"]
    seats = record["seats"]
    cards = replay["cards"]
    plays = [e for e in replay["log"]["entries"] if e["ev"] in ("hand", "play", "trick_end")]
    hands = []
    trick = []
    for entry in plays:
        if entry["ev"] == "hand":
            number = len(hands)
            per_seat = [cards[s][number] for s in range(4)]
            hands.append(Hand(
                number=number + 1,
                direction=DIRECTIONS[entry["pass"] or "hold"],
                dealt=[[ours(c) for c in h["dealt"]] for h in per_seat],
                passed=[[ours(c) for c in h["passed"] or []] for h in per_seat],
                received=[[ours(c) for c in h["received"] or []] for h in per_seat]))
            trick = []
        elif entry["ev"] == "play":
            trick.append((entry["seat"] + 1, ours(entry["card"])))
        else:
            leader = trick[0][0]
            played = [c for _, c in trick]
            if [s for s, _ in trick] != [(leader - 1 + i) % 4 + 1 for i in range(len(trick))]:
                raise RecordError(f"game {record['gameId']}: a trick out of turn")
            winner = entry["winner"] + 1
            if len(played) == 4 and trick_winner(leader, played) != winner:
                raise RecordError(f"game {record['gameId']}: the arena's trick winner isn't the rules'")
            hands[-1].tricks.append({"leader": leader, "cards": played, "winner": winner})
            trick = []
    for hand, summary in zip(hands, record.get("hands") or []):
        hand.points = list(summary["points"])
        hand.moon = None if summary["moonShooter"] is None else summary["moonShooter"] + 1
        if len(hand.tricks) == 13:
            taken = [sum(points(c) for c in hand.taken(s)) for s in range(1, 5)]
            if deal_scores(taken, moon="adds") != hand.points:
                raise RecordError(f"game {record['gameId']}: hand {hand.number} doesn't score as std-1 does")
    winner = record.get("winner")
    return Game(id=record["gameId"], bots=[s["bot"] for s in seats],
                bot_ids=[s.get("botId") for s in seats], versions=[s.get("version") for s in seats],
                final=[s.get("finalScore") for s in seats], winner=None if winner is None else winner + 1,
                forfeit=record.get("forfeit"), hands=hands, ratings=[s.get("rating") for s in seats])
