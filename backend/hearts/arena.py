# Copyright (c) 2026 Athena Decision Systems SAS.
"""Our players at the Hearts Bot Arena (hearts-arena.snowfrog.dev): its line protocol, turned into the six
messages of the 1986 protocol, in the order play_game sends them, so that a player chooses there as it does here.

The arena numbers seats from where we sit: 0 is us, 1 our left (next to play), 2 across, 3 our right.  Ours are 1-4
clockwise, the same way round, so arena seat r is our seat r + 1 and we are always seat 1.  Its cards are rank then
suit with T for ten ("TH"), ours suit then rank ("H10").  This module only translates: it never chooses a card.

`run` is the whole bot: arena/build.py makes a WebAssembly program whose entry point calls it.
"""
import sys

from .cards import points
from .game import seat_view
from .rules import STANDARD, legal_cards

# The rules INIT can name as key=value words, each with the values we know, Standard's first (the arena's guide, "Rules
# on INIT", 2026-12-21).  A key left out has its Standard value.
RULES = {"pass": ("left_right_across_hold", "none", "left_right_across"), "jack_of_diamonds": ("0", "-10"),
         "moon": ("others", "self"), "end": ("100", "50")}
DIRECTIONS = {"left": "Left", "right": "Right", "across": "Across", "hold": None}


def ours(card):
    """The arena's "TH" as our "H10"."""
    rank = card[:-1]
    return card[-1] + ("10" if rank == "T" else rank)


def theirs(card):
    """Our "H10" as the arena's "TH"."""
    rank = card[1:]
    return ("T" if rank == "10" else rank) + card[0]


class ProtocolError(ValueError):
    pass


def read_rules(words, log=None):
    """The rules of a game from INIT's words after the seed.  A word without "=" (std-1) is ignored; a key or a value we
    don't know is logged and the game played on, as the arena asks."""
    log = log or (lambda text: print(text, file=sys.stderr, flush=True))
    rules = {key: values[0] for key, values in RULES.items()}
    for word in words:
        key, equals, value = word.partition("=")
        if not equals:
            continue
        if value in RULES.get(key, ()):
            rules[key] = value
        else:
            log(f"INIT: unknown rule {word}, played as Standard")
    return rules


class Seat:
    """What our seat knows of the game, kept from the arena's lines, and the player it speaks for."""

    def __init__(self, player, rules=None):
        """`rules`: as read_rules gives them; without, Standard."""
        self.player = player
        self.totals = [0, 0, 0, 0]
        self.number = 0
        rules = rules or read_rules([])
        variant = {"moon": "1986" if rules["moon"] == "self" else "adds", "jack": int(rules["jack_of_diamonds"])}
        self.variant = variant if variant != STANDARD else None
        # Our players know one game, to 100: a game to 50 is the same game with 50 already on every total (as
        # hearts.game.Game tells it).
        self.ahead = 100 - int(rules["end"])

    # ---- a hand

    def start_hand(self, number, direction):
        self.number, self.direction = number, direction
        self.hand, self.passed, self.received, self.history = [], [], [], []
        self.leader, self.cards, self.broken, self.taken = None, [], False, [0, 0, 0, 0]
        self.phase = "pass" if direction else "play"

    def deal(self, hand):
        """GiveHand, and PassOut on a hand with no pass, as play_game sends them: the Expert picks its strategy there."""
        self.hand = list(hand)
        self.player.give_hand(list(hand), 1)
        if not self.direction:
            self.player.pass_out(self.view())

    def view(self, to_play=None):
        """The position, as Deal.view gives it.  to_play is 1 when it is our turn, else None: we don't follow whose
        turn it is between our cards, and no player reads it there."""
        legal = legal_cards(self.hand, self.cards, self.broken, not self.history) if to_play else []
        totals = [t + self.ahead for t in self.totals]
        return seat_view(1, self.number, self.direction, totals, self.phase, self.hand, self.passed, self.received,
                         self.history, self.leader, self.cards, self.broken, self.taken, to_play, legal, self.variant)

    def pass_cards(self):
        cards = self.player.pass_out(self.view())
        if len(cards) != 3 or len(set(cards)) != 3 or any(c not in self.hand for c in cards):
            raise ProtocolError(f"the player passed {cards} from {self.hand}")
        self.passed = list(cards)
        return cards

    def receive(self, cards):
        self.hand = [c for c in self.hand if c not in self.passed] + list(cards)
        self.received = list(cards)
        self.phase = "play"
        self.player.pass_in(list(cards))

    def start_trick(self):
        self.leader, self.cards = None, []

    def played(self, seat, card):
        if self.leader is None:
            self.leader = seat
        self.cards.append(card)
        self.broken = self.broken or card[0] == "H"

    def our_card(self):
        if self.leader is None:
            self.leader = 1
        view = self.view(to_play=1)
        card = self.player.card_for(view)
        if card not in view["legal"]:
            raise ProtocolError(f"the player chose {card}; legal were {view['legal']}")
        self.hand.remove(card)
        self.played(1, card)
        return card

    def end_trick(self, winner, cards):
        """The arena gives the trick in play order from its leader, which is what we hold too."""
        if cards != self.cards:
            raise ProtocolError(f"the arena's trick {cards} isn't the one we saw, {self.cards}")
        trick = {"leader": self.leader, "cards": list(cards), "winner": winner}
        self.history.append(trick)
        self.taken[winner - 1] += sum(points(c) for c in cards)
        self.leader, self.cards = winner, []
        self.player.trick(trick)

    def end_hand(self, scores):
        """Results, with the running totals: the arena's own, whatever the rules."""
        self.totals = [a + b for a, b in zip(self.totals, scores)]
        self.phase = "done"
        self.player.results(list(self.totals))


def _seat(token):
    return int(token) + 1


def run(make_player, lines=None, write=None):
    """Play one arena game: read its lines, answer its prompts.  make_player(seed) builds the player from INIT's seed.
    Returns the final scores, ours first."""
    lines = lines if lines is not None else iter(sys.stdin.readline, "")
    if write is None:
        def write(text):
            sys.stdout.write(text + "\n")
            sys.stdout.flush()
    seat = None
    for line in lines:
        words = line.split()
        if not words:
            continue
        tag, args = words[0], words[1:]
        if tag == "INIT":
            seat = Seat(make_player(int(args[1])), read_rules(args[2:]))
        elif tag == "HAND":
            seat.start_hand(int(args[0]), DIRECTIONS[args[1]])
        elif tag == "CARDS":
            hand = [ours(c) for c in args]
        elif tag == "SCORES":
            seat.totals = [int(a) for a in args]
            seat.deal(hand)
        elif tag == "PASS_REQUEST":
            write("PASS " + " ".join(theirs(c) for c in seat.pass_cards()))
        elif tag == "RECEIVED":
            seat.receive([ours(c) for c in args])
        elif tag == "TRICK":
            seat.start_trick()
        elif tag == "PLAYED":
            seat.played(_seat(args[0]), ours(args[1]))
        elif tag == "YOUR_TURN":
            write("PLAY " + theirs(seat.our_card()))
        elif tag == "TRICK_END":
            seat.end_trick(_seat(args[0]), [ours(c) for c in args[1:]])
        elif tag == "HAND_END":
            seat.end_hand([int(a) for a in args])
        elif tag == "GAME_END":
            return [int(a) for a in args]
        else:
            raise ProtocolError(f"unknown line: {line.strip()}")
    raise ProtocolError("the arena's input ended before GAME_END")


def main(kind):
    """The entry point of a built bot: our player of this kind, at the arena."""
    from .players import make_bot
    run(lambda seed: make_bot(kind, seed=seed))
