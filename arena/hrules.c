/* Copyright (c) 2026 Athena Decision Systems SAS.
 *
 * _hrules: Expert v3's play-outs in C, built into our arena programs beside CPython (arena/build.py, main.c).  The
 * same calculation as backend/hearts/players/expert/playout.py, which uses it when it can import it and is the place
 * where it is explained; the tests compare the two.  There is no network here: every seat plays a few plain rules,
 * whose weights come from expert-v3.rules, and the last tricks are searched exactly.
 *
 *   costs = _hrules.costs(mine, odds, need, pinned, table, leader, taken, cards, deals, exact, seed, weights)
 *                         and, if need be: scores, suspect, chance, aiming, moon_self, jack, holder,
 *                         by_table, prices, most
 *   cards = _hrules.best_pass(mine, places, stages, seed, weights)
 *
 * A card is its index in hearts.cards.DECK: suit * 13 + rank, suits C D H S, ranks 2 to A; a set of cards is a 64-bit
 * mask.  Players are counted from the seat deciding: 0 is it, 1 its left, 2 across, 3 its right.
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>

typedef uint64_t Cards;
#define BIT(c) (1ULL << (c))
#define SUIT(s) (0x1FFFULL << (13 * (s)))
#define HEARTS SUIT(2)
#define QUEEN 49
#define JACK 22 /* the jack of diamonds: it scores only in Omnibus */
#define ABOVE(c) (~((2ULL << (c)) - 1))
#define BELOW(c) (BIT(c) - 1)
#define COUNT(m) __builtin_popcountll(m)
#define LOW(m) __builtin_ctzll(m)
#define HIGH(m) (63 - __builtin_clzll(m))
#define HIGH_SPADES (7ULL << QUEEN) /* Q, K, A */
#define OVER_QUEEN (3ULL << (QUEEN + 1))

enum { LOWER_OUT, HIGHER_OUT, LENGTH, SURE_WINNER, NOBODY_ELSE, HUNT, GUARD, THE_QUEEN, MOON_POINTS, MOON_HEARTS, WEIGHTS };
enum { SPLIT = 5, NOBODY = 4 }; /* who has all the points so far, beside 0 to 3 */

static long weight[WEIGHTS];

/* The score sheet (expert-v4.rules' ScoreSheet): the chance, in thousandths, of finishing first between deals, by my
   total minus the lowest of the others' (rows of 5 points from -100) and the highest total (columns of 5 points).
   With the four scores before the deal, a deal's cost is what it takes from that chance, not my points. */
static int sheet[41][26], scores[4], use_sheet;
/* The arena's variants: whether a moon scores -26 for the shooter and nothing for the others, what taking the jack of
   diamonds scores (0: Standard), and who has taken it, 0 to 3 or -1. */
static int moon_self, jack, holder;

/* Expert v9's prices (playout.py's priced), in hundredths of a point of mine: my moon, an opponent's moon, the end of the
 * game, and a point of each opponent. */
static int prices[6], use_prices;

/* What a deal ending with these costs (a moon: 0 for the shooter, 26 for the others) takes from my first place, or is
 * worth less of at the prices. */
static long outcome(const int *got) {
    int t[4], low = 1 << 30, others = 1 << 30, top = 0, lows = 0;
    int less = moon_self && got[0] + got[1] + got[2] + got[3] > 40 ? 26 : 0;
    for (int i = 0; i < 4; i++) {
        t[i] = scores[i] + got[i] - less;
        if (t[i] > top) top = t[i];
        if (t[i] < low) low = t[i], lows = 1;
        else if (t[i] == low) lows++;
        if (i && t[i] < others) others = t[i];
    }
    int over = top >= 100 && lows == 1;
    if (use_prices) {
        long cost = !over ? 0 : t[0] == low ? -prices[2] : prices[2];
        if (got[0] + got[1] + got[2] + got[3] > 40) return got[0] ? cost + prices[1] : cost - prices[0];
        return cost + 100L * got[0] - (long)prices[3] * got[1] - (long)prices[4] * got[2] - (long)prices[5] * got[3];
    }
    if (over) return t[0] == low ? 0 : 1000;
    int d = t[0] - others, i = d < -100 ? 0 : (d + 102) / 5, j = top / 5;
    return 1000 - sheet[i > 40 ? 40 : i][j > 25 ? 25 : j];
}

static int ints(PyObject *from, int *to, int most);

/* The scores before the deal, or None to count my points. */
static int scores_from(PyObject *from) {
    use_sheet = from && from != Py_None;
    return !use_sheet || ints(from, scores, 4) == 4 || (!PyErr_Occurred() && (PyErr_SetString(PyExc_ValueError,
                                                                                               "four scores"), 0));
}
static Cards hand_of[4];

static int points(Cards m) { return COUNT(m & HEARTS) + (m & BIT(QUEEN) ? 13 : 0); }

/* Whether any of these cards scores. */
static int worth(Cards m) { return points(m) || (jack && (m & BIT(JACK))); }

static uint64_t state;
static uint64_t next_(void) { /* splitmix64 */
    state += 0x9E3779B97F4A7C15ULL;
    uint64_t z = state;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static int below(int n) { return (int)(next_() % (uint64_t)n); }

/* ---- the last tricks, exactly */

typedef struct {
    Cards key;
    int stamp;
    signed char cost[4];
} Known;
#define KNOWN (1 << 16)
static Known known[KNOWN];
static int stamp;
static long searched; /* positions, in this call of costs */

static void tricks(Cards left, int leader, int owner, int *cost);

static void plays(Cards left, int leader, int n, Cards trick, int top, int winner, int owner, int *cost) {
    searched++;
    if (n == 4) {
        int p = points(trick);
        if (p) owner = owner == NOBODY || owner == winner ? winner : SPLIT;
        tricks(left, winner, owner, cost);
        cost[winner] += p + (trick & BIT(JACK) ? jack : 0);
        return;
    }
    int player = (leader + n) & 3, best = 1000, before = -1;
    /* Nobody can do better than nothing: once a card costs this player nothing, and no moon of theirs is possible, the
       later cards can't be strictly better, so they need no search (the same choice, the highest card among equals). */
    Cards hand = hand_of[player] & left, legal = hand, all = left | trick;
    /* With the jack of diamonds still to be taken, nothing is less than its score. */
    int least = all & BIT(JACK) ? jack : 0;
    int floor = owner == SPLIT || (owner != NOBODY && owner != player) ? least : -1000;
    if (n) {
        if (hand & SUIT(top / 13)) legal = hand & SUIT(top / 13);
    } else if (!(HEARTS & ~left) && (hand & ~HEARTS)) {
        legal = hand & ~HEARTS;
    }
    /* Nor a moon of theirs, when this trick holds points that someone else is winning and none of their cards beats. */
    if (floor == -1000 && n && winner != player && points(trick) && !(legal & SUIT(top / 13) & ABOVE(top))) floor = least;
    while (legal) {
        int c = HIGH(legal), its[4];
        legal &= ~BIT(c);
        /* Two cards with nothing between them left are the same card, the queen aside. */
        int same = before >= 0 && before / 13 == c / 13 && before != QUEEN && c != QUEEN &&
                   !(BELOW(before) & ABOVE(c) & all);
        before = c;
        if (same) continue;
        int takes = !n || (c / 13 == top / 13 && c > top);
        plays(left & ~BIT(c), leader, n + 1, trick | BIT(c), takes ? c : top, takes ? player : winner, owner, its);
        if (its[player] < best) best = its[player], memcpy(cost, its, sizeof its);
        if (best <= floor) break;
    }
}

static void tricks(Cards left, int leader, int owner, int *cost) {
    if (!worth(left)) {
        for (int i = 0; i < 4; i++) cost[i] = owner < 4 ? (i == owner ? -26 : 26) : 0;
        return;
    }
    Cards key = left | (Cards)(leader * 8 + owner) << 52;
    Known *k = &known[(key * 0x9E3779B97F4A7C15ULL ^ key >> 21) * 0xBF58476D1CE4E5B9ULL >> 48];
    if (k->stamp == stamp && k->key == key) {
        for (int i = 0; i < 4; i++) cost[i] = k->cost[i];
        return;
    }
    plays(left, leader, 0, 0, 0, 0, owner, cost);
    k = &known[(key * 0x9E3779B97F4A7C15ULL ^ key >> 21) * 0xBF58476D1CE4E5B9ULL >> 48];
    k->key = key, k->stamp = stamp;
    for (int i = 0; i < 4; i++) k->cost[i] = (signed char)cost[i];
}

static int owner_of(const int *taken) {
    int owner = NOBODY;
    for (int i = 0; i < 4; i++)
        if (taken[i]) owner = owner == NOBODY ? i : SPLIT;
    return owner;
}

/* ---- the plain rules */

static int highest(Cards m) { /* by rank, the first suit among equals */
    int best = -1;
    for (int s = 0; s < 4; s++) {
        Cards of = m & SUIT(s);
        if (of && (best < 0 || HIGH(of) % 13 > best % 13)) best = HIGH(of);
    }
    return best;
}

static int lead(Cards hand, Cards left, int moon) {
    Cards legal = !(HEARTS & ~left) && (hand & ~HEARTS) ? hand & ~HEARTS : hand;
    /* Where the jack of diamonds scores, it is led as soon as no card out beats it, and until then only for want of
       another diamond. */
    if (jack && (legal & BIT(JACK))) {
        if (!(left & ~hand & SUIT(1) & ABOVE(JACK))) return JACK;
        if (legal & ~BIT(JACK)) legal &= ~BIT(JACK);
    }
    int queen = (left & BIT(QUEEN)) != 0, best = -1;
    long most = 0;
    for (int s = 0; s < 4; s++) {
        Cards of = legal & SUIT(s), others = left & ~hand & SUIT(s);
        if (!of) continue;
        for (int high = 0; high < 2; high++) {
            int c = high ? HIGH(of) : LOW(of);
            if (high && c == LOW(of)) break;
            int up = COUNT(others & ABOVE(c)), down = COUNT(others & BELOW(c));
            long score = -weight[LENGTH] * COUNT(of);
            if (!others) {
                score -= weight[NOBODY_ELSE];
            } else {
                if (!up) score -= weight[SURE_WINNER];
                score += weight[HIGHER_OUT] * (up > 3 ? 3 : up) - weight[LOWER_OUT] * down;
            }
            if (s == 3 && queen) score += hand & HIGH_SPADES ? -weight[GUARD] : weight[HUNT] * (12 + c % 13);
            if (c == QUEEN) score -= weight[THE_QUEEN];
            if (moon && s == 2) score += weight[MOON_HEARTS];
            if (best < 0 || score > most) most = score, best = c;
        }
    }
    return best;
}

/* The opponent the rules suspect of going for the moon (expert-v5.rules' ImaginedShooter), 1 to 3, or 0; the
   thousandths of the imagined deals in which it does; and, deal by deal, the one going for it, or 0. */
static int suspect, chance, shooter;
/* Whether I go for the moon in the play-outs myself (expert-v7.rules' MyMoonPlan): costs' last argument. */
static int aiming;

/* The lowest card by rank, the first suit among equals. */
static int lowest(Cards m) {
    int best = -1;
    for (int s = 0; s < 4; s++)
        if (m & SUIT(s) && (best < 0 || LOW(m & SUIT(s)) % 13 < best % 13)) best = LOW(m & SUIT(s));
    return best;
}

/* How a player going for the moon plays: it leads the high card of the suit where fewest cards out beat it, the
   longest among equals; it takes the trick if it can, as cheaply as it can when it plays last; else it plays low, and
   unable to follow it throws its lowest card that is not a point. */
static int shoot(Cards hand, Cards left, int n, int top) {
    if (!n) {
        Cards legal = (HEARTS & ~left) || !(hand & ~HEARTS) ? hand : hand & ~HEARTS;
        int best = -1, most = 0;
        for (int s = 0; s < 4; s++) {
            Cards of = legal & SUIT(s);
            if (!of) continue;
            int c = HIGH(of), score = 100 * (13 - COUNT(left & ~hand & ABOVE(c) & SUIT(s))) + COUNT(of);
            if (best < 0 || score > most) most = score, best = c;
        }
        return best;
    }
    Cards follow = hand & SUIT(top / 13), over = follow & ABOVE(top), safe = hand & ~HEARTS & ~BIT(QUEEN);
    if (over) return n == 3 ? LOW(over) : HIGH(over);
    if (follow) return LOW(follow & ~BIT(QUEEN) ? follow & ~BIT(QUEEN) : follow);
    return lowest(safe ? safe : hand);
}

#include "card_table.h"
/* Expert v9: every seat plays by the card table instead of the plain rules, but where the jack of diamonds scores. */
static short card_table[CELLS];
static int by_table;

static int from_table(int player, Cards left, Cards trick, int n, int top, int winner, const int *taken) {
    Seen v;
    see(&v, hand_of[player] & left, left, trick, n, top, winner, player, taken);
    int best = -1, most = 0, x[9];
    for (Cards of = v.legal; of; of &= of - 1) {
        int c = LOW(of), count = cells(&v, c, x), sum = 0;
        for (int i = 0; i < count; i++) sum += card_table[x[i]];
        if (best < 0 || sum > most) most = sum, best = c;
    }
    return best;
}

static int plain(int player, Cards left, Cards trick, int n, int top, int winner, const int *taken) {
    if (by_table && !jack) return from_table(player, left, trick, n, top, winner, taken);
    Cards hand = hand_of[player] & left;
    int owner = owner_of(taken), moon = owner < 4 && owner != player && taken[owner] >= weight[MOON_POINTS];
    if (((shooter && player == shooter) || (aiming && !player)) && (owner == NOBODY || owner == player))
        return shoot(hand, left, n, top);
    if (!n) return lead(hand, left, moon);
    Cards follow = hand & SUIT(top / 13), queen = BIT(QUEEN);
    /* Where the jack of diamonds scores: taken when the trick is worth it, won with by the last to play, and not played
       otherwise unless it must be. */
    if (jack && points(trick) + jack < 0) {
        Cards over = follow & ABOVE(top) & ~queen;
        if ((trick & BIT(JACK)) && over) return n == 3 ? LOW(over) : HIGH(over);
        if (n == 3 && (over & BIT(JACK))) return JACK;
    }
    if (jack && (hand & BIT(JACK))) {
        if (follow & ~BIT(JACK)) follow &= ~BIT(JACK);
        if (hand & ~BIT(JACK)) hand &= ~BIT(JACK);
    }
    if (follow) {
        Cards under = follow & BELOW(top), over = follow & ABOVE(top), rest = follow & ~queen;
        if (top > QUEEN && (under & queen)) return QUEEN;
        if (moon && winner == owner && points(trick) && over && !(over & queen)) return LOW(over);
        if (under) return HIGH(under & ~queen ? under & ~queen : under);
        if (!rest) return QUEEN;
        return n == 3 ? HIGH(rest) : LOW(rest);
    }
    if (hand & queen) return QUEEN;
    if (((left | trick) & queen) && (hand & OVER_QUEEN)) return HIGH(hand & OVER_QUEEN);
    return hand & HEARTS ? HIGH(hand & HEARTS) : highest(hand);
}

/* The trick played on from n cards; the cards and points move on, and the winner is returned. */
static int finish(Cards *left, Cards trick, int n, int top, int winner, int leader, int *taken) {
    for (; n < 4; n++) {
        int player = (leader + n) & 3, c = plain(player, *left, trick, n, top, winner, taken);
        *left &= ~BIT(c), trick |= BIT(c);
        if (!n || (c / 13 == top / 13 && c > top)) top = c, winner = player;
    }
    taken[winner] += points(trick);
    if (trick & BIT(JACK)) holder = winner;
    return winner;
}

/* ---- deals of the unseen cards */

static double odds[3][52];

static int first_deal(const int *cards, int n, const int *need, Cards *hands) {
    int order[52], room[3] = {need[0], need[1], need[2]};
    Cards free = 0;
    memcpy(order, cards, sizeof(int) * n);
    for (int i = 0; i < n; i++) free |= BIT(cards[i]);
    for (int i = n - 1; i > 0; i--) {
        int j = below(i + 1), t = order[i];
        order[i] = order[j], order[j] = t;
    }
    for (int i = 0; i < n; i++) {
        int c = order[i], done = 0, start = below(3);
        for (int a = 0; a < 3 && !done; a++) {
            int o = (a + start) % 3;
            if (room[o] > 0 && odds[o][c] > 0) hands[o] |= BIT(c), room[o]--, done = 1;
        }
        /* No room where it can go: move a card x out of the way, and if need be a card y out of x's. */
        for (int o = 0; o < 3 && !done; o++) {
            if (!(odds[o][c] > 0)) continue;
            for (int p = 0; p < 3 && !done; p++) {
                if (p == o) continue;
                int q = 3 - o - p;
                for (Cards m = hands[o] & free; m && !done; m &= m - 1) {
                    int x = LOW(m);
                    if (!(odds[p][x] > 0)) continue;
                    if (room[p] > 0) {
                        hands[o] ^= BIT(x) | BIT(c), hands[p] |= BIT(x), room[p]--, done = 1;
                    } else if (room[q] > 0) {
                        for (Cards l = hands[p] & free; l && !done; l &= l - 1) {
                            int y = LOW(l);
                            if (!(odds[q][y] > 0)) continue;
                            hands[p] ^= BIT(y) | BIT(x), hands[q] |= BIT(y), room[q]--;
                            hands[o] ^= BIT(x) | BIT(c), done = 1;
                        }
                    }
                }
            }
        }
        if (!done) return 0;
    }
    return 1;
}

static void swaps(const int *cards, int n, int times, Cards *hands) {
    if (n < 2) return;
    while (times-- > 0) {
        int a = cards[below(n)], b = cards[below(n)];
        int p = hands[0] >> a & 1 ? 0 : hands[1] >> a & 1 ? 1 : 2, q = hands[0] >> b & 1 ? 0 : hands[1] >> b & 1 ? 1 : 2;
        if (p == q) continue;
        double after = odds[q][a] * odds[p][b], now = odds[p][a] * odds[q][b];
        if (after > 0 && (after >= now || (double)(next_() >> 11) * 0x1p-53 * now < after))
            hands[p] ^= BIT(a) | BIT(b), hands[q] ^= BIT(a) | BIT(b);
    }
}

/* ---- from Python */

static int ints(PyObject *from, int *to, int most) {
    PyObject *seq = PySequence_Fast(from, "a sequence of numbers");
    if (!seq) return -1;
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    if (n > most) {
        PyErr_SetString(PyExc_ValueError, "too many numbers");
        n = -1;
    }
    for (Py_ssize_t i = 0; i < n; i++) to[i] = (int)PyLong_AsLong(PySequence_Fast_GET_ITEM(seq, i));
    Py_DECREF(seq);
    return PyErr_Occurred() ? -1 : (int)n;
}

static int weights_from(PyObject *from) {
    int w[WEIGHTS];
    int n = ints(from, w, WEIGHTS);
    if (n >= 0 && n != WEIGHTS) PyErr_SetString(PyExc_ValueError, "unexpected number of weights");
    if (n != WEIGHTS) return 0;
    for (int i = 0; i < WEIGHTS; i++) weight[i] = w[i];
    return 1;
}

static PyObject *costs(PyObject *self, PyObject *args) {
    unsigned long long mine, seed, pinned[3];
    PyObject *chances, *table_, *taken_, *cards_, *weights_, *scores_ = NULL, *prices_ = NULL;
    int need[3], table[4], taken[4], cards[13], leader, deals, exact;
    long most = 0;
    suspect = shooter = aiming = moon_self = jack = by_table = 0, chance = 1000, holder = -1;
    if (!PyArg_ParseTuple(args, "KO(iii)(KKK)OiOOiiKO|OiiiiiiiOl", &mine, &chances, &need[0], &need[1], &need[2], &pinned[0],
                          &pinned[1], &pinned[2], &table_, &leader, &taken_, &cards_, &deals, &exact, &seed, &weights_,
                          &scores_, &suspect, &chance, &aiming, &moon_self, &jack, &holder, &by_table, &prices_, &most))
        return NULL;
    if (suspect < 0 || suspect > 3) suspect = 0;
    int laid = ints(table_, table, 3), count = ints(cards_, cards, 13);
    if (laid < 0 || count < 0 || ints(taken_, taken, 4) < 0 || !weights_from(weights_) || !scores_from(scores_))
        return NULL;
    use_prices = prices_ && prices_ != Py_None;
    if (use_prices && (!use_sheet || ints(prices_, prices, 6) != 6)) {
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "six prices, with the four scores");
        return NULL;
    }
    PyObject *seq = PySequence_Fast(chances, "odds must be a sequence");
    if (!seq) return NULL;
    if (PySequence_Fast_GET_SIZE(seq) != 156) {
        Py_DECREF(seq);
        PyErr_SetString(PyExc_ValueError, "odds are 3 x 52");
        return NULL;
    }
    for (int i = 0; i < 156; i++) odds[i / 52][i % 52] = PyFloat_AsDouble(PySequence_Fast_GET_ITEM(seq, i));
    Py_DECREF(seq);
    if (PyErr_Occurred()) return NULL;

    int unseen[52], n = 0;
    for (int c = 0; c < 52; c++)
        if (odds[0][c] > 0 || odds[1][c] > 0 || odds[2][c] > 0) unseen[n++] = c;
    state = seed;
    Cards hands[3];
    int dealt = 0;
    for (int tries = 0; tries < 20 && !dealt; tries++) {
        hands[0] = hands[1] = hands[2] = 0;
        dealt = first_deal(unseen, n, need, hands);
    }
    if (!dealt) Py_RETURN_NONE;
    Cards laid_cards = 0;
    int top = 0, winner = 0;
    for (int i = 0; i < laid; i++) {
        laid_cards |= BIT(table[i]);
        if (!i || (table[i] / 13 == top / 13 && table[i] > top)) top = table[i], winner = (leader + i) & 3;
    }
    long total[13] = {0};
    const int has_it = holder;
    int played = 0;
    searched = 0;
    for (int d = 0; d < deals; d++) {
        swaps(unseen, n, (d ? 3 : 12) * n, hands);
        shooter = suspect && (d + 1) * chance / 1000 > d * chance / 1000 ? suspect : 0; /* spread over the deals */
        stamp++;
        hand_of[0] = mine;
        for (int o = 0; o < 3; o++) hand_of[o + 1] = hands[o] | pinned[o];
        Cards all = hand_of[0] | hand_of[1] | hand_of[2] | hand_of[3];
        for (int i = 0; i < count; i++) {
            int c = cards[i], takes = !laid || (c / 13 == top / 13 && c > top), so_far[4], rest[4];
            Cards left = all & ~BIT(c);
            memcpy(so_far, taken, sizeof taken);
            holder = has_it;
            int next = finish(&left, laid_cards | BIT(c), laid + 1, takes ? c : top, takes ? 0 : winner, leader, so_far);
            while (worth(left) && COUNT(left) / 4 > exact) next = finish(&left, 0, 0, 0, 0, next, so_far);
            tricks(left, next, owner_of(so_far), rest);
            for (int q = 0; q < 4; q++) rest[q] += so_far[q];
            if (jack && holder >= 0) rest[holder] += jack;
            total[i] += use_sheet ? outcome(rest) : rest[0] - taken[0];
        }
        played++;
        if (most && searched >= most) break; /* the positions are costly: these deals stand for all of them */
    }
    for (int i = 0; i < count && played && played < deals; i++) { /* rounded down, below zero too */
        long all = total[i] * deals;
        total[i] = all / played - (all % played < 0);
    }
    PyObject *out = PyList_New(count);
    for (int i = 0; out && i < count; i++) PyList_SET_ITEM(out, i, PyLong_FromLong(total[i]));
    return out;
}

/* ---- the pass */

static int take(Cards *hand, Cards *pass, int c) {
    *hand &= ~BIT(c), *pass |= BIT(c);
    return 1;
}

static Cards plain_pass(Cards hand) {
    if (jack) hand &= ~BIT(JACK);
    Cards pass = 0;
    int n = 0, spades = COUNT(hand & SUIT(3));
    while (n < 3 && spades < 5 && (hand & HIGH_SPADES)) n += take(&hand, &pass, HIGH(hand & HIGH_SPADES));
    while (n < 3 && (hand & HEARTS) && HIGH(hand & HEARTS) % 13 >= 10) n += take(&hand, &pass, HIGH(hand & HEARTS));
    for (int s = 1; s >= 0; s--) {
        int held = COUNT(hand & SUIT(s));
        if (held <= 2 && held <= 3 - n)
            while (hand & SUIT(s)) n += take(&hand, &pass, HIGH(hand & SUIT(s)));
    }
    while (n < 3) n += take(&hand, &pass, highest(hand & ~SUIT(3) ? hand & ~SUIT(3) : hand));
    return pass;
}

static int play_hand(const Cards *hands) {
    Cards left = BIT(52) - 1, trick = 0;
    int taken[4] = {0}, leader = 0, top = 0, winner = 0;
    for (int i = 0; i < 4; i++) {
        hand_of[i] = hands[i];
        if (hands[i] & 1) leader = i;
    }
    for (int n = 0; n < 4; n++) { /* the first trick: the two of clubs, high clubs, no points */
        int player = (leader + n) & 3, c = 0;
        if (n) {
            Cards hand = hand_of[player], clubs = hand & SUIT(0), safe = hand & ~HEARTS & ~BIT(QUEEN);
            if (jack && (safe & ~BIT(JACK))) safe &= ~BIT(JACK);
            c = clubs ? HIGH(clubs) : safe & OVER_QUEEN ? HIGH(safe & OVER_QUEEN) : highest(safe ? safe : hand);
        }
        left &= ~BIT(c), trick |= BIT(c);
        if (!n || (c < 13 && c > top)) top = c, winner = player;
    }
    taken[winner] += points(trick);
    holder = trick & BIT(JACK) ? winner : -1;
    while (worth(left)) winner = finish(&left, 0, 0, 0, 0, winner, taken);
    int owner = owner_of(taken);
    int got[4];
    for (int q = 0; q < 4; q++) got[q] = owner < 4 ? (q == owner ? 0 : 26) : taken[q];
    if (jack) got[holder] += jack;
    return use_sheet ? outcome(got) : got[0];
}

static PyObject *best_pass(PyObject *self, PyObject *args) {
    unsigned long long mine, seed;
    int places, tries[8], keep[8], cards[13], others[39], order[286], count = 0, n = 0, m = 0;
    PyObject *tries_, *keep_, *weights_, *scores_ = NULL;
    static Cards passes[286];
    static long total[286];
    suspect = shooter = aiming = moon_self = jack = by_table = use_prices = 0;
    if (!PyArg_ParseTuple(args, "KiOOKO|Oii", &mine, &places, &tries_, &keep_, &seed, &weights_, &scores_,
                          &moon_self, &jack)) return NULL;
    int stages = ints(tries_, tries, 8);
    if (!scores_from(scores_)) return NULL;
    if (stages < 0 || ints(keep_, keep, 8) != stages || !weights_from(weights_) || COUNT(mine) != 13) {
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "not a pass to choose");
        return NULL;
    }
    for (int c = 0; c < 52; c++) {
        if (mine >> c & 1) cards[n++] = c;
        else others[m++] = c;
    }
    for (int a = 0; a < 13; a++)
        for (int b = a + 1; b < 13; b++)
            for (int c = b + 1; c < 13; c++, count++)
                passes[count] = BIT(cards[a]) | BIT(cards[b]) | BIT(cards[c]), total[count] = 0, order[count] = count;
    state = seed;
    for (int s = 0; s < stages; s++) {
        for (int d = 0; d < tries[s]; d++) {
            for (int i = 38; i > 0; i--) {
                int j = below(i + 1), t = others[i];
                others[i] = others[j], others[j] = t;
            }
            Cards hands[4] = {mine, 0, 0, 0}, out[4], after[4];
            for (int i = 0; i < 39; i++) hands[1 + i / 13] |= BIT(others[i]);
            for (int i = 1; i < 4; i++) out[i] = plain_pass(hands[i]);
            for (int k = 0; k < count; k++) {
                out[0] = passes[order[k]];
                for (int i = 0; i < 4; i++) after[i] = (hands[i] & ~out[i]) | out[(i - places + 4) & 3];
                total[order[k]] += play_hand(after);
            }
        }
        for (int i = 1; i < count; i++) { /* stable, so equals stay in the order they were */
            int x = order[i], j = i - 1;
            for (; j >= 0 && total[order[j]] > total[x]; j--) order[j + 1] = order[j];
            order[j + 1] = x;
        }
        if (keep[s] < count) count = keep[s];
    }
    return PyLong_FromUnsignedLongLong(passes[order[0]]);
}

static PyObject *set_sheet(PyObject *self, PyObject *rows) {
    PyObject *seq = PySequence_Fast(rows, "the score sheet is 41 rows");
    if (!seq) return NULL;
    int ok = PySequence_Fast_GET_SIZE(seq) == 41;
    for (int i = 0; ok && i < 41; i++) ok = ints(PySequence_Fast_GET_ITEM(seq, i), sheet[i], 26) == 26;
    Py_DECREF(seq);
    if (!ok && !PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "the score sheet is 41 rows of 26");
    if (!ok) return NULL;
    Py_RETURN_NONE;
}

static PyObject *set_card_table(PyObject *self, PyObject *numbers) {
    int all[CELLS];
    int n = ints(numbers, all, CELLS);
    if (n >= 0 && n != CELLS) PyErr_SetString(PyExc_ValueError, "unexpected size of the card table");
    if (n != CELLS) return NULL;
    for (int i = 0; i < CELLS; i++) card_table[i] = (short)all[i];
    Py_RETURN_NONE;
}

static PyMethodDef methods[] = {
    {"set_card_table", set_card_table, METH_O, "set_card_table(numbers): the card table, its cells in order"},
    {"set_sheet", set_sheet, METH_O, "set_sheet(rows): the score sheet, 41 rows of 26 thousandths"},
    {"costs", costs, METH_VARARGS, "costs(...) -> my points to the end of the deal, summed over the deals, by card"},
    {"best_pass", best_pass, METH_VARARGS, "best_pass(...) -> the three cards to pass, as a mask"},
    {NULL, NULL, 0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_hrules", NULL, -1, methods};

PyMODINIT_FUNC PyInit__hrules(void) { return PyModule_Create(&module); }
