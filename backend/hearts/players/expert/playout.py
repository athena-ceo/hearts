# Copyright (c) 2026 Athena Decision Systems SAS.
"""Expert v3's look-ahead: each card it could play, played out to the end of the deal in many deals of the unseen cards.
No network takes part.

The deals are drawn in proportion to the odds that the evidence rules give (the opponent.trick.evidence and
opponent.passin.evidence classes of expert-v3.rules): a deal's likelihood is the product, over the unseen cards, of the
odds of each card for the opponent holding it, among the deals that fit what is certain (inference.py).  They come from
a chain: from one deal, swaps of two cards between opponents, each accepted in proportion to what it does to that
product, lead to the next.

In a deal, every seat plays by the plain rules of `lead` and `plain` until `exact` tricks are left; those are searched
exactly, with all the hands known and every player keeping their own cost as low as it can.  A cost is the points taken
in the deal, or with a moon 0 for the shooter and 26 for the others.

The pass is chosen the same way: all 286 of them are tried in a few deals, and the best few in more.

Expert v4 (expert-v4.rules, ScoreSheet) passes the four scores before the deal: a deal's cost is then what it takes
from my chance of finishing first, in thousandths, read from the score sheet (data/SCORESHEET.json, counted by
arena/score_sheet.py from arena games), and no longer my points.

Expert v9 (expert-v9.rules, CardTable) plays out the cards by a table instead of the plain rules: whole numbers estimated
in advance from the cards the arena's bots played (data/CARDTABLE.json, arena/card_table.py), added up for each card a seat
could play.  The pass keeps the plain rules.  It also compares the deals it plays out at prices that depend on the score
(score-prices.rules, `priced`) instead of the score sheet, except for the pass and in the variants.

This is the plain Python twin of arena/hrules.c, which our arena programs use and which is much faster: same random
numbers, same results.  A card here is its index in hearts.cards.DECK, a set of cards a 52-bit mask, and players are
counted from the seat deciding: 0 is it, 1 its left, 2 across, 3 its right.
"""
import json
import pkgutil
from itertools import combinations

from hearts.cards import DECK, INDEX, PASS_OFFSET

try:
    import _hrules
except ImportError:
    _hrules = None

# The score sheet: thousandths of a first place, by my total minus the lowest other (rows) and the highest (columns).
SHEET = json.loads(pkgutil.get_data("hearts.players", "data/SCORESHEET.json"))["rows"]
if _hrules:
    _hrules.set_sheet(SHEET)

# The card table's parts, in the order of its cells: what each is read by, where it starts and its size.
PARTS = (("lead: suit, cards out above, cards out below", 0, 90),
         ("lead: suit, length, lower cards of mine, any higher", 90, 144),
         ("lead: suit, stage of the deal, cards out below", 234, 72),
         ("lead: who has the points, suit, cards out above", 306, 63),
         ("lead: the queen, suit, length", 369, 54),
         ("lead of a spade: the queen, rank", 423, 39),
         ("lead of a suit nobody else has: suit, who has the points", 462, 21),
         ("lead: the queen, stage, suit, cards out above", 483, 108),
         ("follow: over or under, place in the trick, its points, suit", 600, 72),
         ("follow: who has the points, over or under, any point in the trick, is that player winning it", 672, 56),
         ("follow: over or under, suit, cards out above, cards out below", 728, 180),
         ("follow: over or under, how many of mine are lower and higher there, last to play, suit", 908, 192),
         ("follow: over or under, how many of mine duck, points in the trick, stage", 1100, 96),
         ("follow in spades: the queen, rank, over or under, last to play", 1196, 156),
         ("follow: over or under, stage, suit, length", 1352, 144),
         ("follow: over or under, last to play, the queen, any point in the trick", 1496, 24),
         ("throw: kind of card, the queen, who has the points", 1600, 105),
         ("throw: suit, cards out above, cards out below", 1705, 90),
         ("throw: suit, length, lower cards of mine, any higher", 1795, 144),
         ("throw: suit, stage, rank", 1939, 156),
         ("throw: is the player with the points winning, who has them, queen, heart or neither", 2095, 42),
         ("throw: points in the trick, kind of card, place in the trick", 2137, 60),
         ("throw: the queen, suit, cards out below", 2197, 54))
CELLS = 2600


def _card_table():
    parts = json.loads(pkgutil.get_data("hearts.players", "data/CARDTABLE.json"))["parts"]
    table = [0] * CELLS
    for name, start, size in PARTS:
        if len(parts[name]) != size:
            raise ValueError(f"the card table's part {name!r} should have {size} numbers")
        table[start:start + size] = parts[name]
    return table


CARD_TABLE = _card_table()
if _hrules:
    _hrules.set_card_table(CARD_TABLE)

# The plain rules' weights, in the order the C reads them: the parameters of expert-v3.rules.
WEIGHTS = ("PlainLowerOut", "PlainHigherOut", "PlainLength", "PlainSureWinner", "PlainNobodyElse", "PlainHunt",
           "PlainGuard", "PlainQueen", "PlainMoonPoints", "PlainMoonHearts")
NOBODY, SPLIT = 4, 5  # Who has all the points so far, beside the players 0 to 3.
QUEEN, HEARTS = 49, 0x1FFF << 26
JACK = 1 << 22  # The jack of diamonds, as a mask: it scores only in Omnibus.
ALL = (1 << 52) - 1
SUIT = [0x1FFF << 13 * s for s in range(4)]
HIGH_SPADES, OVER_QUEEN = 7 << QUEEN, 3 << QUEEN + 1
MASK64 = (1 << 64) - 1


def mask(cards):
    return sum(1 << INDEX[c] for c in cards)


def points(m):
    return (m & HEARTS).bit_count() + (13 if m >> QUEEN & 1 else 0)


def high(m):
    return m.bit_length() - 1


def low(m):
    return (m & -m).bit_length() - 1


def above(c):
    return ALL & ~((2 << c) - 1)


def below(c):
    return (1 << c) - 1


def cards_in(m):
    return [c for c in range(52) if m >> c & 1]


class Random:
    """splitmix64, the same here and in C."""

    def __init__(self, seed):
        self.state = seed & MASK64

    def next(self):
        self.state = self.state + 0x9E3779B97F4A7C15 & MASK64
        z = self.state
        z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9 & MASK64
        z = (z ^ z >> 27) * 0x94D049BB133111EB & MASK64
        return z ^ z >> 31

    def below(self, n):
        return self.next() % n

    def shuffle(self, cards):
        for i in range(len(cards) - 1, 0, -1):
            j = self.below(i + 1)
            cards[i], cards[j] = cards[j], cards[i]


def owner_of(taken):
    owner = NOBODY
    for i, p in enumerate(taken):
        if p:
            owner = i if owner == NOBODY else SPLIT
    return owner


# ---- the last tricks, exactly

class LastTricks:
    """With all four hands known: what each player takes from here on when every one of them plays to keep their own
    cost lowest, and among equals the highest card.  `jack`: what taking the jack of diamonds scores (Omnibus: -10)."""

    def __init__(self, hands, jack=0):
        self.hands = hands
        self.jack = jack
        self.known = {}
        self.searched = 0  # positions

    def tricks(self, left, leader, owner):
        if not points(left) and not (self.jack and left & JACK):
            return [(-26 if i == owner else 26) if owner < 4 else 0 for i in range(4)]
        key = left | leader * 8 + owner << 52
        slot = ((key * 0x9E3779B97F4A7C15 & MASK64 ^ key >> 21) * 0xBF58476D1CE4E5B9 & MASK64) >> 48
        if self.known.get(slot, (None,))[0] != key:  # one position a slot, as in C, so that both search as many
            cost = self.plays(left, leader, 0, 0, 0, 0, owner)
            self.known[slot] = key, cost
        return list(self.known[slot][1])

    def plays(self, left, leader, n, trick, top, winner, owner):
        self.searched += 1
        if n == 4:
            p = points(trick)
            if p:
                owner = winner if owner in (NOBODY, winner) else SPLIT
            cost = self.tricks(left, winner, owner)
            cost[winner] += p + (self.jack if trick & JACK else 0)
            return cost
        player = leader + n & 3
        hand = self.hands[player] & left
        legal, everything = hand, left | trick
        if n:
            legal = hand & SUIT[top // 13] or hand
        elif not HEARTS & ~left:
            legal = hand & ~HEARTS or hand
        best, before = None, -1
        # Nobody can do better than nothing: once a card costs this player nothing, and no moon of theirs is possible,
        # the later cards can't be strictly better, so they need no search (the same choice, the highest among equals).
        # With the jack of diamonds still to be taken, nothing is less than its score.
        least = self.jack if everything & JACK else 0
        floor = least if owner == SPLIT or owner not in (NOBODY, player) else None
        # Nor a moon of theirs, when this trick holds points that someone else is winning and none of their cards beats.
        if floor is None and n and winner != player and points(trick) and not legal & SUIT[top // 13] & above(top):
            floor = least
        while legal:
            c = high(legal)
            legal &= ~(1 << c)
            # Two cards with nothing between them left are the same card, the queen aside.
            same = (before >= 0 and before // 13 == c // 13 and QUEEN not in (before, c)
                    and not below(before) & above(c) & everything)
            before = c
            if same:
                continue
            takes = not n or (c // 13 == top // 13 and c > top)
            its = self.plays(left & ~(1 << c), leader, n + 1, trick | 1 << c, c if takes else top,
                             player if takes else winner, owner)
            if best is None or its[player] < best[player]:
                best = its
                if floor is not None and best[player] <= floor:
                    break
        return best


# ---- the plain rules, by which every seat plays until then

def highest(m):
    """By rank, the first suit among equals."""
    return max((high(m & s) for s in SUIT if m & s), key=lambda c: (c % 13, -c))


def lead(hand, left, moon, w, jack=0):
    """Of each suit's lowest and highest card, the one with the best score.  Where the jack of diamonds scores, it is led
    as soon as no card out beats it, and until then only for want of another diamond."""
    lower_out, higher_out, length, sure_winner, nobody_else, hunt, guard, the_queen, _, moon_hearts = w
    legal = (hand & ~HEARTS or hand) if not HEARTS & ~left else hand
    if jack and legal & JACK:
        if not left & ~hand & SUIT[1] & above(22):
            return 22
        legal = legal & ~JACK or legal
    best = most = None
    for s in range(4):
        of, others = legal & SUIT[s], left & ~hand & SUIT[s]
        if not of:
            continue
        for c in sorted({low(of), high(of)}):
            up, down = (others & above(c)).bit_count(), (others & below(c)).bit_count()
            score = -length * of.bit_count()
            if not others:
                score -= nobody_else
            else:
                if not up:
                    score -= sure_winner
                score += higher_out * min(up, 3) - lower_out * down
            if s == 3 and left >> QUEEN & 1:
                score += -guard if hand & HIGH_SPADES else hunt * (12 + c % 13)
            if c == QUEEN:
                score -= the_queen
            if moon and s == 2:
                score += moon_hearts
            if most is None or score > most:
                best, most = c, score
    return best


def lowest(m):
    """The lowest card by rank, the first suit among equals."""
    best = -1
    for s in SUIT:
        if m & s and (best < 0 or low(m & s) % 13 < best % 13):
            best = low(m & s)
    return best


def shoot(hand, left, n, top):
    """How a player going for the moon plays: it leads the high card of the suit where fewest cards out beat it, the
    longest among equals; it takes the trick if it can, as cheaply as it can when it plays last; else it plays low, and
    unable to follow it throws its lowest card that is not a point."""
    if not n:
        legal = hand if HEARTS & ~left or not hand & ~HEARTS else hand & ~HEARTS
        best, most = -1, 0
        for s in SUIT:
            of = legal & s
            if of:
                c = high(of)
                score = 100 * (13 - (left & ~hand & above(c) & s).bit_count()) + of.bit_count()
                if best < 0 or score > most:
                    best, most = c, score
        return best
    queen = 1 << QUEEN
    follow = hand & SUIT[top // 13]
    over, safe = follow & above(top), hand & ~HEARTS & ~queen
    if over:
        return low(over) if n == 3 else high(over)
    if follow:
        return low(follow & ~queen or follow)
    return lowest(safe or hand)


def cells(hand, player, left, trick, n, top, winner, taken):
    """{legal card: the cells of the card table it reads}."""
    s = lambda b, a: min(a, b)  # noqa: E731
    owner = owner_of(taken)
    has = taken[owner] if owner < 4 else 0
    moon = (0 if owner == NOBODY else 1 if owner == SPLIT else (2 if has < 10 else 3) if owner == player
            else 4 if has < 6 else 5 if has < 14 else 6)
    queen = 1 if hand >> QUEEN & 1 else 2 if (left | trick) >> QUEEN & 1 else 0
    stage = s(3, (hand.bit_count() - 1) // 3)
    p = points(trick)
    worth = 0 if not p else 1 if p < 4 else 2 if p < 13 else 3
    follow = n and hand & SUIT[top // 13]
    legal = (follow or hand) if n else (hand & ~HEARTS or hand) if not HEARTS & ~left else hand
    out = {}
    for c in cards_in(legal):
        k, r = (0, 0, 1, 2)[c // 13], c % 13
        of, others = hand & SUIT[c // 13], left & ~hand & SUIT[c // 13]
        up, down = s(4, (others & above(c)).bit_count()), s(5, (others & below(c)).bit_count())
        length = s(6, of.bit_count()) - 1
        shape = (k * 6 + length) * 8 + s(3, (of & below(c)).bit_count()) * 2 + (1 if of & above(c) else 0)
        few = 0 if not up else 1 if up < 3 else 2
        if not n:
            x = [k * 30 + up * 6 + down, 90 + shape, 234 + (k * 4 + stage) * 6 + down, 306 + (moon * 3 + k) * 3 + few,
                 369 + (queen * 3 + k) * 6 + length, 483 + ((queen * 4 + stage) * 3 + k) * 3 + few]
            if k == 2:
                x.append(423 + queen * 13 + r)
            if not others:
                x.append(462 + k * 7 + moon)
        elif follow:
            over, last, any_ = int(c > top), int(n == 3), int(p > 0)
            side = of & (above(top) if over else below(top))
            under = s(3, (of & below(top)).bit_count())
            x = [600 + ((over * 3 + n - 1) * 4 + worth) * 3 + k,
                 672 + ((moon * 2 + over) * 2 + any_) * 2 + (winner == owner),
                 728 + ((over * 3 + k) * 5 + up) * 6 + down,
                 908 + (((over * 4 + s(3, (side & below(c)).bit_count())) * 4 + s(3, (side & above(c)).bit_count())) * 2
                        + last) * 3 + k,
                 1100 + ((over * 4 + under) * 3 + (0 if not worth else 1 if worth < 3 else 2)) * 4 + stage,
                 1352 + ((over * 4 + stage) * 3 + k) * 6 + length,
                 1496 + ((over * 2 + last) * 3 + queen) * 2 + any_]
            if k == 2:
                x.append(1196 + ((queen * 13 + r) * 2 + over) * 2 + last)
        else:
            kind = 0 if c == QUEEN else 1 if k == 1 else 2 if c > QUEEN else 3 if k == 2 else 4
            x = [1600 + (kind * 3 + queen) * 7 + moon, 1705 + (k * 5 + up) * 6 + down, 1795 + shape,
                 1939 + (k * 4 + stage) * 13 + r, 2095 + ((winner == owner) * 7 + moon) * 3 + min(kind, 2),
                 2137 + (worth * 5 + kind) * 3 + n - 1, 2197 + (queen * 3 + k) * 6 + down]
        out[c] = x
    return out


def from_table(hand, player, left, trick, n, top, winner, taken):
    """The card a seat plays by the card table: the one whose cells add up to the most, the lowest in the deck among
    equals."""
    read = cells(hand, player, left, trick, n, top, winner, taken)
    return max(read, key=lambda c: (sum(CARD_TABLE[i] for i in read[c]), -c))


def plain(hand, player, left, trick, n, top, winner, taken, w, suspect=0, aiming=0, jack=0, by_table=0):
    """The card a seat plays by the plain rules; the opponent suspected of shooting, and I when `aiming`, go for the moon
    while they may.  Where the jack of diamonds scores (`jack`), a player takes it when the trick is worth it, the last
    to play wins its own trick with it, and nobody plays it otherwise unless they must.  `by_table`: by the card table
    instead, but where the jack of diamonds scores."""
    if by_table and not jack:
        return from_table(hand, player, left, trick, n, top, winner, taken)
    owner = owner_of(taken)
    if ((suspect and player == suspect) or (aiming and not player)) and owner in (NOBODY, player):
        return shoot(hand, left, n, top)
    moon = owner < 4 and owner != player and taken[owner] >= w[8]
    if not n:
        return lead(hand, left, moon, w, jack)
    queen = 1 << QUEEN
    follow = hand & SUIT[top // 13]
    if jack and points(trick) + jack < 0:
        over = follow & above(top) & ~queen
        if trick & JACK and over:
            return low(over) if n == 3 else high(over)
        if n == 3 and over & JACK:
            return 22
    if jack and hand & JACK:
        follow = follow & ~JACK or follow
        hand = hand & ~JACK or hand
    if follow:
        under, over, rest = follow & below(top), follow & above(top), follow & ~queen
        if top > QUEEN and under & queen:
            return QUEEN
        if moon and winner == owner and points(trick) and over and not over & queen:
            return low(over)
        if under:
            return high(under & ~queen or under)
        if not rest:
            return QUEEN
        return high(rest) if n == 3 else low(rest)
    if hand & queen:
        return QUEEN
    if (left | trick) & queen and hand & OVER_QUEEN:
        return high(hand & OVER_QUEEN)
    return high(hand & HEARTS) if hand & HEARTS else highest(hand)


def finish(hands, left, trick, n, top, winner, leader, taken, w, suspect=0, aiming=0, jack=0, by_table=0):
    """The trick played on from n cards by the plain rules: the cards left, the winner, and whether the jack of diamonds
    was in it.  `taken` gets its points."""
    for n in range(n, 4):
        player = leader + n & 3
        c = plain(hands[player] & left, player, left, trick, n, top, winner, taken, w, suspect, aiming, jack,
                  by_table)
        left &= ~(1 << c)
        trick |= 1 << c
        if not n or (c // 13 == top // 13 and c > top):
            top, winner = c, player
    taken[winner] += points(trick)
    return left, winner, trick & JACK


# ---- deals of the unseen cards

def first_deal(odds, need, unseen, rng):
    """Any deal that fits: three masks, or None."""
    order, room, hands = list(unseen), list(need), [0, 0, 0]
    rng.shuffle(order)

    def place(c):
        start = rng.below(3)
        for a in range(3):
            o = (a + start) % 3
            if room[o] > 0 and odds[52 * o + c] > 0:
                hands[o] |= 1 << c
                room[o] -= 1
                return True
        # No room where it can go: move a card x out of the way, and if need be a card y out of x's.
        for o in range(3):
            for p in range(3):
                if p == o or not odds[52 * o + c] > 0:
                    continue
                q = 3 - o - p
                for x in cards_in(hands[o]):
                    if not odds[52 * p + x] > 0:
                        continue
                    if room[p] > 0:
                        hands[o] ^= 1 << x | 1 << c
                        hands[p] |= 1 << x
                        room[p] -= 1
                        return True
                    if room[q] > 0:
                        for y in cards_in(hands[p]):
                            if odds[52 * q + y] > 0:
                                hands[p] ^= 1 << y | 1 << x
                                hands[q] |= 1 << y
                                room[q] -= 1
                                hands[o] ^= 1 << x | 1 << c
                                return True
        return False

    return hands if all(place(c) for c in order) else None


def swaps(odds, unseen, times, hands, rng):
    """That many tries at swapping two cards between opponents, in place."""
    n = len(unseen)
    if n < 2:
        return
    for _ in range(times):
        a, b = unseen[rng.below(n)], unseen[rng.below(n)]
        p, q = (next(o for o in range(3) if hands[o] >> c & 1) for c in (a, b))
        if p == q:
            continue
        after, now = odds[52 * q + a] * odds[52 * p + b], odds[52 * p + a] * odds[52 * q + b]
        if after > 0 and (after >= now or (rng.next() >> 11) * 2.0 ** -53 * now < after):
            hands[p] ^= 1 << a | 1 << b
            hands[q] ^= 1 << a | 1 << b


def outcome(scores, got, moon_self=0):
    """What a deal ending with these costs (a moon: 0 for the shooter, 26 for the others) takes from my chance of
    finishing first, in thousandths, from these scores before it.  With `moon_self` (Moon -26) a deal that ended with a
    moon leaves everyone 26 lower: -26 for the shooter, nothing for the others."""
    less = 26 if moon_self and sum(got) > 40 else 0  # no moon: the 26 points at most; a moon: 78, or 68 with the jack
    t = [s + g - less for s, g in zip(scores, got)]
    low = min(t)
    if max(t) >= 100 and t.count(low) == 1:
        return 0 if t[0] == low else 1000
    d = t[0] - min(t[1:])
    i = 0 if d < -100 else min(40, (d + 102) // 5)
    return 1000 - SHEET[i][min(25, max(0, *t) // 5)]


def priced(scores, got, prices):
    """What a deal ending with these costs is worth less of, in hundredths of a point of mine: my points, less what the
    opponents' are worth to me; for a moon, its own price instead; and what ending the game first or not is worth.
    `prices`, in hundredths: my moon, an opponent's moon, the end of the game, and a point of each opponent from my left."""
    moon, their_moon, ending, *theirs = prices
    t = [s + g for s, g in zip(scores, got)]
    low = min(t)
    cost = 0
    if max(t) >= 100 and t.count(low) == 1:
        cost = -ending if t[0] == low else ending
    if sum(got) > 40:
        return cost + their_moon if got[0] else cost - moon
    return cost + 100 * got[0] - sum(p * g for p, g in zip(theirs, got[1:]))


def costs(mine, odds, need, pinned, table, leader, taken, cards, deals, exact, seed, w, scores=None, suspect=0,
          chance=1000, aiming=0, variant=None, by_table=0, prices=None, most=0):
    """For each of `cards`, what it costs me to the end of the deal, summed over the deals; None if no deal fits.
    `odds` is 3 x 52 numbers, 0 where an opponent cannot hold a card; `pinned` the cards surely theirs, which have no
    odds, and `need` how many others each holds.  With the four `scores`, the cost is the outcome by the score sheet.
    `suspect`, 1 to 3, is the opponent the rules suspect of shooting, who goes for the moon in `chance` thousandths of
    the play-outs, spread evenly over them.  With `aiming`, I go for the moon in them myself.
    `variant`, in the arena's variants: (1 under Moon -26, what the jack of diamonds scores, the player who has taken it
    or -1).  `by_table`: every seat plays by the card table.  `prices`: the cost is `priced` by them, not by the score
    sheet; the four scores are needed too.  `most`: once the last tricks have taken that many positions to search,
    no more deals are played out, and the sums are brought up to what as many as asked would give (0: no limit)."""
    moon_self, jack, holder = variant or (0, 0, -1)
    if _hrules:
        return _hrules.costs(mine, odds, need, pinned, table, leader, taken, cards, deals, exact, seed, w, scores,
                             suspect, chance, aiming, moon_self, jack, holder, by_table, prices, most)
    unseen = [c for c in range(52) if any(odds[52 * o + c] > 0 for o in range(3))]
    rng = Random(seed)
    hands = next(filter(None, (first_deal(odds, need, unseen, rng) for _ in range(20))), None)
    if hands is None:
        return None
    laid = len(table)
    top = winner = trick = 0
    for i, c in enumerate(table):
        trick |= 1 << c
        if not i or (c // 13 == top // 13 and c > top):
            top, winner = c, leader + i & 3
    total, searched = [0] * len(cards), 0
    for d in range(deals):
        swaps(odds, unseen, (3 if d else 12) * len(unseen), hands, rng)
        shooting = suspect if suspect and (d + 1) * chance // 1000 > d * chance // 1000 else 0
        four = [mine] + [h | p for h, p in zip(hands, pinned)]
        last = LastTricks(four, jack)
        for i, c in enumerate(cards):
            takes = not laid or (c // 13 == top // 13 and c > top)
            so_far = list(taken)
            left = (four[0] | four[1] | four[2] | four[3]) & ~(1 << c)
            left, ahead, jacked = finish(four, left, trick | 1 << c, laid + 1, c if takes else top,
                                         0 if takes else winner, leader, so_far, w, shooting, aiming, jack,
                                         by_table)
            has_it = ahead if jacked else holder
            while (points(left) or (jack and left & JACK)) and left.bit_count() // 4 > exact:
                left, ahead, jacked = finish(four, left, 0, 0, 0, 0, ahead, so_far, w, shooting, aiming, jack,
                                             by_table)
                has_it = ahead if jacked else has_it
            got = [a + b for a, b in zip(so_far, last.tricks(left, ahead, owner_of(so_far)))]
            if jack and has_it >= 0:
                got[has_it] += jack
            if prices:
                total[i] += priced(scores, got, prices)
            elif scores:
                total[i] += outcome(scores, got, moon_self)
            else:
                total[i] += got[0] - taken[0]
        searched += last.searched
        if most and searched >= most:
            return [t * deals // (d + 1) for t in total]
    return total


# ---- the pass

def plain_pass(hand, jack=0):
    """What an opponent passes: spades from the queen up unless it has five, high hearts, short minors, high cards; never
    the jack of diamonds where it scores."""
    given = []
    if jack:
        hand &= ~JACK

    def give(c):
        nonlocal hand
        hand &= ~(1 << c)
        given.append(c)

    spades = (hand & SUIT[3]).bit_count()
    while len(given) < 3 and spades < 5 and hand & HIGH_SPADES:
        give(high(hand & HIGH_SPADES))
    while len(given) < 3 and hand & HEARTS and high(hand & HEARTS) % 13 >= 10:
        give(high(hand & HEARTS))
    for s in (1, 0):
        if (hand & SUIT[s]).bit_count() <= min(2, 3 - len(given)):
            while hand & SUIT[s]:
                give(high(hand & SUIT[s]))
    while len(given) < 3:
        give(highest(hand & ~SUIT[3] or hand))
    return sum(1 << c for c in given)


def play_hand(hands, w, scores=None, variant=None):
    """What a whole deal costs player 0 when every seat plays it by the plain rules."""
    left, taken, trick, top, winner = ALL, [0] * 4, 0, 0, 0
    moon_self, jack, holder = variant or (0, 0, -1)
    leader = next(i for i in range(4) if hands[i] & 1)
    for n in range(4):  # The first trick: the two of clubs, high clubs, no points.
        player = leader + n & 3
        hand = hands[player]
        clubs, safe = hand & SUIT[0], hand & ~HEARTS & ~(1 << QUEEN)
        if jack:
            safe = safe & ~JACK or safe
        c = 0 if not n else high(clubs) if clubs else high(safe & OVER_QUEEN) if safe & OVER_QUEEN \
            else highest(safe or hand)
        left &= ~(1 << c)
        trick |= 1 << c
        if not n or 13 > c > top:
            top, winner = c, player
    taken[winner] += points(trick)
    if trick & JACK:
        holder = winner
    while points(left) or (jack and left & JACK):
        left, winner, jacked = finish(hands, left, 0, 0, 0, 0, winner, taken, w, jack=jack)
        if jacked:
            holder = winner
    owner = owner_of(taken)
    got = taken if owner >= 4 else [0 if q == owner else 26 for q in range(4)]
    if jack:
        got[holder] += jack
    return outcome(scores, got, moon_self) if scores else got[0]


def best_pass(mine, places, tries, keep, seed, w, scores=None, variant=None):
    """The three cards to pass, as a mask, to the seat that many places to my left.  Every pass is tried in tries[0]
    deals, the best keep[0] of them in tries[1] more, and so on."""
    if _hrules:
        return _hrules.best_pass(mine, places, tries, keep, seed, w, scores, *(variant or (0, 0, -1))[:2])
    passes = [sum(1 << c for c in three) for three in combinations(cards_in(mine), 3)]
    total = dict.fromkeys(passes, 0)
    others, rng = cards_in(ALL & ~mine), Random(seed)
    for more, kept in zip(tries, keep):
        for _ in range(more):
            rng.shuffle(others)
            hands = [mine] + [sum(1 << c for c in others[13 * i:13 * i + 13]) for i in range(3)]
            out = [0] + [plain_pass(h, variant[1] if variant else 0) for h in hands[1:]]
            for given in passes:
                out[0] = given
                total[given] += play_hand([hands[i] & ~out[i] | out[i - places & 3] for i in range(4)], w, scores,
                                          variant)
        passes = sorted(passes, key=total.get)[:kept]
    return passes[0]


# ---- for the Expert

def _whole(parameters, *names):
    return [int(parameters[name]) for name in names]


def cards_by_cost(me, table):
    """{legal card: the points it costs me to the end of the deal, on average}, or None if no deal fits.  `me` is an
    Expert about to play, whose opponents carry the odds its evidence rules have given them."""
    knowledge, parameters = me.knowledge(), me.rules.parameters
    pinned = [mask(p) for p in knowledge.pinned]
    odds = [0.0] * 156
    for o, op in enumerate(knowledge.opponents):
        for card in knowledge.free:
            if knowledge.allowed["CDHS".index(card[0])][o]:
                odds[52 * o + INDEX[card]] = op.odds.get(card, 1.0)
    points_ = me.history.points
    mine = mask(me.hand.cards())
    deals, exact = _whole(parameters, "ImaginedHands", "ExactTricks")
    first, kept = (int(parameters.get(name, 0)) for name in ("PlayFirstDeals", "PlayFirstKept"))
    seed = mine ^ len(me.history.played) * 7919

    plan = int(parameters.get("MyMoonPlan", 0)) and owner_of(
        [points_[w] for w in ("My", "Left", "Across", "Right")]) in (NOBODY, 0)

    def run(cards, count, seed):
        args = (mine, odds, tuple(knowledge.need), tuple(pinned), [INDEX[c] for c in table],
                (me.current_trick.leader - me.seat) % 4, [points_[w] for w in ("My", "Left", "Across", "Right")],
                [INDEX[c] for c in cards], count, exact, seed, _whole(parameters, *WEIGHTS),
                _scores(me.scores, parameters), *_suspect(me, parameters))
        variant, by_table, prices = _variant(me), int(parameters.get("CardTable", 0)), _prices(me, parameters)
        most = int(parameters.get("MostPositions", 0))
        total = costs(*args, 0, variant, by_table, prices, most)
        if plan and total:  # each card at the better of my two plans: keep my points down, or go for the moon
            aimed = costs(*args, 1, variant, by_table, prices, most)
            total = [min(a, b) for a, b in zip(total, aimed)] if aimed else total
        return total

    same = _equivalents(me, table) if int(parameters.get("PlayEquivalentsOnce", 0)) else {c: c for c in me.legals}
    distinct = [c for c in me.legals if same[c] == c]
    if not first or len(distinct) <= kept:
        total = run(distinct, deals, seed)
        cost = total and {card: t / deals for card, t in zip(distinct, total)}
    else:  # every card on a few deals; the best few on more
        total = run(distinct, first, seed)
        cost = total and {card: t / first for card, t in zip(distinct, total)}
        if cost:
            best = sorted(distinct, key=lambda card: (cost[card], INDEX[card]))[:kept]
            more = run(best, deals, seed ^ 0x9E3779B9)
            if more:
                cost.update({card: (cost[card] * first + t) / (first + deals) for card, t in zip(best, more)})
    return cost and {card: cost[same[card]] for card in me.legals}


def _equivalents(me, table):
    """{legal card: the lowest legal card it plays the same as}: cards of one suit with nothing between them but my own
    cards and cards gone in earlier tricks, so that no card still out or on the table falls between them.  The queen of
    spades, which carries points, plays the same as no other card; nor does the jack of diamonds where it scores."""
    alone = {"SQ", "DJ"} if me.variant and me.variant["jack"] else {"SQ"}
    out = ({c for c in DECK if c not in me.hand.cards()} - me.history.played) | set(table)
    same, legals = {}, sorted(me.legals, key=lambda c: INDEX[c])
    for card in legals:
        lower = [c for c in legals if c[0] == card[0] and INDEX[c] < INDEX[card] and not alone & {c, card}]
        for c in lower:
            if not any(c[0] == x[0] and INDEX[c] < INDEX[x] < INDEX[card] for x in out):
                same[card] = same[c]
                break
        else:
            same[card] = card
    return same


def _suspect(me, parameters):
    """Who goes for the moon in the play-outs, counted from me (1 left, 2 across, 3 right), and in what thousandths of
    them.  ImaginedShooter 1: the opponent the rules suspect of shooting, in all of them; 2: the opponent the rules
    find likeliest to be shooting, in a share of them as large as that certainty; 0: nobody."""
    mode = int(parameters.get("ImaginedShooter", 0))
    ops = (me.left, me.across, me.right)
    if mode == 1:
        return next((((op.seat - me.seat) % 4, 1000) for op in ops if me.suspects(op)), (0, 1000))
    if mode == 2:
        op = max(ops, key=lambda op: op.certainty("Shooting"))
        chance = min(1000, int(round(1000 * max(0.0, float(op.certainty("Shooting"))))))
        return ((op.seat - me.seat) % 4, chance) if chance > 0 else (0, 1000)
    return 0, 1000


def _variant(me):
    """The arena's variant this game is played under, as costs takes it, or None for Standard."""
    if not me.variant:
        return None
    taken = me.jack_taker is not None
    return int(me.variant["moon"] == "1986"), me.variant["jack"], (me.jack_taker - me.seat) % 4 if taken else -1


def _prices(me, parameters):
    """The prices of this deal as `priced` takes them, or None: the rules set none, or the game is one of the arena's
    variants, where the score sheet judges as before."""
    if not me.prices or any((_variant(me) or (0, 0))[:2]):
        return None
    moon, their_moon, points_ = me.prices
    places = ("Left", "Across", "Right")
    worth = dict(zip(sorted(places, key=lambda w: me.scores[w]), points_))
    return [round(100 * p) for p in (moon, their_moon, parameters["GameEndWorth"], *(worth[w] for w in places))]


def _scores(by_place, parameters):
    """The four scores before the deal, me first, if the rules aim for first place by the score sheet; else None."""
    if not int(parameters.get("ScoreSheet", 0)):
        return None
    return [int(by_place[w]) for w in ("My", "Left", "Across", "Right")]


def pass_by_cost(hand, direction, parameters, scores=None, variant=None):
    """The three cards to pass from this hand.  `scores`: the game score before the deal, by location; `variant`: the
    view's."""
    mine = mask(hand)
    chosen = best_pass(mine, PASS_OFFSET[direction],
                       _whole(parameters, "PassFirstDeals", "PassSecondDeals", "PassLastDeals"),
                       _whole(parameters, "PassFirstKept", "PassSecondKept") + [1], mine * 31 + 7 & MASK64,
                       _whole(parameters, *WEIGHTS), scores and _scores(scores, parameters),
                       variant and (int(variant["moon"] == "1986"), variant["jack"], -1))
    return [DECK[c] for c in cards_in(chosen)]
