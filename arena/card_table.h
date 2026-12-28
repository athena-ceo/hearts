/* Copyright (c) 2026 Athena Decision Systems SAS.
 *
 * Which cells of the card table (Expert v9, data/CARDTABLE.json) a card reads.  The table holds whole numbers estimated in
 * advance from arena games (arena/card_table.py): a player in Graybeard's imagined deals plays the legal card whose cells
 * add up to the most, as a bridge player counts points.  The Python twin is `cells` in players/expert/playout.py.
 * Included by hrules.c, which plays by the table, and card_table.c, which estimates it; both define Cards, BIT, SUIT,
 * HEARTS, ABOVE, BELOW and COUNT.
 */
#define CELLS 2600
#define SM(a, b) ((a) < (b) ? (a) : (b))
/* what the moon looks like for this player: 0 no points yet, 1 split, 2-3 all mine (few, many), 4-6 all one opponent's */
static int moon_state(const int *taken, int player, int *owner) {
    int o = -1, split = 0;
    for (int i = 0; i < 4; i++)
        if (taken[i]) split = o >= 0 || split, o = i;
    *owner = split ? -1 : o;
    if (o < 0) return 0;
    if (split) return 1;
    if (o == player) return taken[o] < 10 ? 2 : 3;
    return taken[o] < 6 ? 4 : taken[o] < 14 ? 5 : 6;
}

/* What a player sees when it is to play.  M: the moon's state; Q: the queen, 0 gone, 1 mine, 2 out; phase: 0 to 3, the
   more the earlier in the deal; P: the trick's points, 0 none, 1 under 4, 2 more, 3 the queen; lead_mode: 0 leading,
   1 following, 2 unable to follow. */
typedef struct {
    Cards hand, left, trick, legal;
    int n, top, winner, player, M, owner, Q, phase, P, lead_mode;
} Seen;

static void see(Seen *v, Cards hand, Cards left, Cards trick, int n, int top, int winner, int player, const int *taken) {
    v->hand = hand, v->left = left, v->trick = trick, v->n = n, v->top = top, v->winner = winner, v->player = player;
    v->M = moon_state(taken, player, &v->owner);
    v->Q = hand & BIT(49) ? 1 : (left | trick) & BIT(49) ? 2 : 0;
    v->phase = SM(3, (COUNT(hand) - 1) / 3);
    int p = COUNT(trick & HEARTS) + (trick & BIT(49) ? 13 : 0);
    v->P = p == 0 ? 0 : p < 4 ? 1 : p < 13 ? 2 : 3;
    v->legal = hand;
    if (n) {
        if (hand & SUIT(top / 13)) v->legal = hand & SUIT(top / 13);
    } else if (!(HEARTS & ~left) && (hand & ~HEARTS)) v->legal = hand & ~HEARTS;
    v->lead_mode = !n ? 0 : hand & SUIT(top / 13) ? 1 : 2;
}
/* The cells card c reads: at most 9. */
static int cells(const Seen *v, int c, int *x) {
    int s = c / 13, r = c % 13, k = s == 2 ? 1 : s == 3 ? 2 : 0, m = 0;
    Cards of = v->hand & SUIT(s), out = v->left & ~v->hand & SUIT(s);
    int up = SM(4, COUNT(out & ABOVE(c))), down = SM(5, COUNT(out & BELOW(c)));
    int len = SM(6, COUNT(of)) - 1, lower = SM(3, COUNT(of & BELOW(c))), higher = SM(3, COUNT(of & ABOVE(c)));
    if (v->lead_mode == 0) {
        x[m++] = k * 30 + up * 6 + down;                                         /* 0..89 */
        x[m++] = 90 + (k * 6 + len) * 8 + lower * 2 + (higher > 0);              /* 90..233 */
        x[m++] = 234 + (k * 4 + v->phase) * 6 + down;                            /* 234..305 */
        x[m++] = 306 + (v->M * 3 + k) * 3 + (up == 0 ? 0 : up < 3 ? 1 : 2);      /* 306..368 */
        x[m++] = 369 + (v->Q * 3 + k) * 6 + len;                                 /* 369..422 */
        if (s == 3) x[m++] = 423 + v->Q * 13 + r;                                /* 423..461 */
        if (!out) x[m++] = 462 + k * 7 + v->M;                                   /* 462..482 */
        x[m++] = 483 + ((v->Q * 4 + v->phase) * 3 + k) * 3 + (up == 0 ? 0 : up < 3 ? 1 : 2); /* 483..590 */
        return m;
    }
    if (v->lead_mode == 1) {
        int takes = c > v->top, last = v->n == 3, base = 600;
        x[m++] = base + ((takes * 3 + v->n - 1) * 4 + v->P) * 3 + k;             /* 72 */
        x[m++] = base + 72 + ((v->M * 2 + takes) * 2 + (v->P > 0)) * 2 + (v->winner == v->owner); /* 56 */
        x[m++] = base + 128 + ((takes * 3 + k) * 5 + up) * 6 + down;             /* 180 */
        {
            Cards same = takes ? of & ABOVE(v->top) : of & BELOW(v->top);
            int lo = SM(3, COUNT(same & BELOW(c))), hi = SM(3, COUNT(same & ABOVE(c)));
            x[m++] = base + 308 + (((takes * 4 + lo) * 4 + hi) * 2 + last) * 3 + k; /* 192 */
            int under = SM(3, COUNT(of & BELOW(v->top)));
            x[m++] = base + 500 + ((takes * 4 + under) * 3 + (v->P == 0 ? 0 : v->P < 3 ? 1 : 2)) * 4 + v->phase; /* 96 */
        }
        if (s == 3) x[m++] = base + 596 + ((v->Q * 13 + r) * 2 + takes) * 2 + last; /* 156 */
        x[m++] = base + 752 + ((takes * 4 + v->phase) * 3 + k) * 6 + len;        /* 144 */
        x[m++] = base + 896 + ((takes * 2 + last) * 3 + v->Q) * 2 + (v->P > 0);  /* 24 */
        return m;                                                                /* 1520 */
    }
    /* kind: 0 the queen of spades, 1 a heart, 2 the king or ace of spades, 3 another spade, 4 a club or diamond */
    int base = 1600, kind = c == 49 ? 0 : k == 1 ? 1 : c > 49 ? 2 : k == 2 ? 3 : 4;
    x[m++] = base + (kind * 3 + v->Q) * 7 + v->M;                                /* 105 */
    x[m++] = base + 105 + (k * 5 + up) * 6 + down;                               /* 90 */
    x[m++] = base + 195 + (k * 6 + len) * 8 + lower * 2 + (higher > 0);          /* 144 */
    x[m++] = base + 339 + (k * 4 + v->phase) * 13 + r;                           /* 156 */
    x[m++] = base + 495 + ((v->winner == v->owner) * 7 + v->M) * 3 + (kind == 0 ? 0 : kind == 1 ? 1 : 2); /* 42 */
    x[m++] = base + 537 + (v->P * 5 + kind) * 3 + v->n - 1;                      /* 60 */
    x[m++] = base + 597 + (v->Q * 3 + k) * 6 + down;                             /* 54 */
    return m;                                                                    /* 2251 */
}
