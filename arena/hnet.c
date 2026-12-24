/* Copyright (c) 2026 Athena Decision Systems SAS.
 *
 * _hnet: the network's arithmetic in C, built into our arena programs beside CPython (arena/build.py, main.c).  The
 * same calculation as Weights.scores in backend/hearts/players/network.py, which uses it when it can import it: in
 * plain Python a network call costs about 60 million of the arena's instructions, which leaves no room for the look-ahead
 * of players/search.py; here it costs a small fraction of that.
 *
 *   handle = _hnet.load(weights, inputs, scale)  weights: the network file's values as a float32 array.array, native
 *                                                order; scale: each input's factor (network_features.SCALED)
 *   scores = _hnet.scores(handle, x, legal)      x: {input index: raw value}, as encode gives it; legal: card indices
 *                                                -> list of floats
 *   _hnet.layout(offsets)                        where each input group starts (network_features), set once
 *   taken, calls = _hnet.playout(handle, ...)    the rest of a deal played out by the network for every seat, as
 *                                                Search.play_out does it in Python (see playout below)
 *   belief_load, belief, guesses, readings       the guess at the hidden hands (players/belief.py), see each below
 *
 * scores and playout add the first layer's inputs in increasing index order, as Weights.scores does in Python, so that the sums are
 * the same doubles wherever they are computed.  A card is its index in hearts.cards.DECK: suit * 13 + rank, suits
 * C D H S, ranks 2 to A; a set of cards is a 64-bit mask.
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <math.h>
#include <stdlib.h>

#define MAX_HIDDEN 512 /* the widest hidden layer a network may have (HeartsNet: 256) */
#define OUTPUTS 52

typedef struct {
    int inputs, hidden;
    float *w1, *b1, *w2, *b2, *w3, *b3; /* By rows, as in the file: w1 is hidden x inputs. */
    double *c1;                         /* w1 by columns: inputs x hidden, to add only the non-zero inputs. */
    double *d2;                         /* w2 as doubles, as Python holds every weight. */
    double *scale;                      /* each input's factor */
    /* The play-outs' network, in single precision (cheaper, and four to a SIMD lane): w1 by columns, w2 by columns
     * (one row per first-layer unit), each input's factor rounded to float.  Weights.scores32 is its Python twin. */
    float *f1, *f2, *fscale;
    int light;                          /* a rival's: the single-precision part only (load_light) */
} Net;

static void net_free(PyObject *capsule) {
    Net *n = PyCapsule_GetPointer(capsule, "hnet");
    if (n) {
        if (n->light) free(n->b1); /* the head of its one block of biases and outputs */
        free(n->w1);
        free(n->c1);
        free(n->d2);
        free(n->scale);
        free(n->f1), free(n->f2), free(n->fscale);
        free(n);
    }
}

/* A rival's network (players/rivals.py): only what play-outs and readings need, in single precision, from a file of signed
 * bytes: inputs, hidden (big-endian uint16), then for each layer its rows (a float32 step and the values), then its biases.
 * Its w1, c1, d2 and scale stay NULL: scores() refuses it. */
static float big_float(const unsigned char *p) {
    unsigned int v = (unsigned int)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3];
    float f;
    memcpy(&f, &v, 4);
    return f;
}

static PyObject *load_light(PyObject *self, PyObject *args) {
    Py_buffer view;
    PyObject *factors;
    if (!PyArg_ParseTuple(args, "y*O", &view, &factors)) return NULL;
    const unsigned char *p = view.buf;
    int I = view.len < 4 ? 0 : p[0] << 8 | p[1], H = view.len < 4 ? 0 : p[2] << 8 | p[3];
    Py_ssize_t want = 4 + (Py_ssize_t)H * (I + 8) + (Py_ssize_t)H * (H + 8) + (Py_ssize_t)OUTPUTS * (H + 8);
    PyObject *fs = PySequence_Fast(factors, "scale must be a sequence");
    if (!fs || H < 1 || H > MAX_HIDDEN || view.len != want || PySequence_Fast_GET_SIZE(fs) != I) {
        Py_XDECREF(fs);
        PyBuffer_Release(&view);
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "unexpected size for a rival's network");
        return NULL;
    }
    Net *n = calloc(1, sizeof(Net));
    if (n) {
        n->f1 = malloc(sizeof(float) * H * I), n->f2 = malloc(sizeof(float) * H * H), n->fscale = malloc(sizeof(float) * I);
        n->b1 = malloc(sizeof(float) * (H + H + (size_t)OUTPUTS * H + OUTPUTS));
    }
    if (!n || !n->f1 || !n->f2 || !n->fscale || !n->b1) {
        if (n) free(n->f1), free(n->f2), free(n->fscale), free(n->b1);
        free(n);
        Py_DECREF(fs);
        PyBuffer_Release(&view);
        return PyErr_NoMemory();
    }
    n->light = 1, n->inputs = I, n->hidden = H;
    n->b2 = n->b1 + H, n->w3 = n->b2 + H, n->b3 = n->w3 + OUTPUTS * H;
    p += 4;
    for (int layer = 0; layer < 3; layer++) {
        int rows = layer < 2 ? H : OUTPUTS, columns = layer ? H : I;
        float *bias = layer == 0 ? n->b1 : layer == 1 ? n->b2 : n->b3;
        for (int r = 0; r < rows; r++) {
            float step = big_float(p);
            p += 4;
            for (int c = 0; c < columns; c++) {
                float v = step * (float)(signed char)p[c];
                if (layer == 0) n->f1[c * H + r] = v;
                else if (layer == 1) n->f2[c * H + r] = v;
                else n->w3[r * H + c] = v;
            }
            p += columns;
        }
        for (int r = 0; r < rows; r++, p += 4) bias[r] = big_float(p);
    }
    for (int i = 0; i < I; i++) n->fscale[i] = (float)PyFloat_AsDouble(PySequence_Fast_GET_ITEM(fs, i));
    Py_DECREF(fs);
    PyBuffer_Release(&view);
    PyObject *capsule = PyErr_Occurred() ? NULL : PyCapsule_New(n, "hnet", net_free);
    return capsule;
}

static PyObject *load(PyObject *self, PyObject *args) {
    Py_buffer view;
    int inputs, hidden = 256;
    PyObject *factors;
    if (!PyArg_ParseTuple(args, "y*iO|i", &view, &inputs, &factors, &hidden)) return NULL;
    if (hidden < 1 || hidden > MAX_HIDDEN) {
        PyBuffer_Release(&view);
        PyErr_SetString(PyExc_ValueError, "unexpected hidden size");
        return NULL;
    }
    PyObject *fs = PySequence_Fast(factors, "scale must be a sequence");
    if (!fs) {
        PyBuffer_Release(&view);
        return NULL;
    }
    if (PySequence_Fast_GET_SIZE(fs) != inputs) {
        Py_DECREF(fs);
        PyBuffer_Release(&view);
        PyErr_SetString(PyExc_ValueError, "one factor per input");
        return NULL;
    }
    Py_ssize_t count = view.len / (Py_ssize_t)sizeof(float);
    Py_ssize_t want = (Py_ssize_t)hidden * inputs + hidden + hidden * hidden + hidden + OUTPUTS * hidden + OUTPUTS;
    if (count != want) {
        Py_DECREF(fs);
        PyBuffer_Release(&view);
        PyErr_SetString(PyExc_ValueError, "unexpected size for the network");
        return NULL;
    }
    Net *n = calloc(1, sizeof(Net));
    float *all = malloc(view.len);
    double *c1 = malloc(sizeof(double) * hidden * inputs);
    double *d2 = malloc(sizeof(double) * hidden * hidden);
    double *scale = malloc(sizeof(double) * inputs);
    if (!n || !all || !c1 || !d2 || !scale) {
        free(n), free(all), free(c1), free(d2), free(scale);
        Py_DECREF(fs);
        PyBuffer_Release(&view);
        return PyErr_NoMemory();
    }
    memcpy(all, view.buf, view.len);
    PyBuffer_Release(&view);
    n->inputs = inputs;
    n->hidden = hidden;
    n->w1 = all;
    n->b1 = n->w1 + hidden * inputs;
    n->w2 = n->b1 + hidden;
    n->b2 = n->w2 + hidden * hidden;
    n->w3 = n->b2 + hidden;
    n->b3 = n->w3 + OUTPUTS * hidden;
    for (int r = 0; r < hidden; r++)
        for (int c = 0; c < inputs; c++) c1[c * hidden + r] = n->w1[r * inputs + c];
    n->c1 = c1;
    for (int k = 0; k < hidden * hidden; k++) d2[k] = n->w2[k];
    n->d2 = d2;
    for (int i = 0; i < inputs; i++) scale[i] = PyFloat_AsDouble(PySequence_Fast_GET_ITEM(fs, i));
    Py_DECREF(fs);
    n->scale = scale;
    n->f1 = malloc(sizeof(float) * hidden * inputs);
    n->f2 = malloc(sizeof(float) * hidden * hidden);
    n->fscale = malloc(sizeof(float) * inputs);
    if (PyErr_Occurred() || !n->f1 || !n->f2 || !n->fscale) {
        free(n->f1), free(n->f2), free(n->fscale);
        free(all), free(c1), free(d2), free(scale), free(n);
        return PyErr_Occurred() ? NULL : PyErr_NoMemory();
    }
    for (int r = 0; r < hidden; r++)
        for (int c = 0; c < inputs; c++) n->f1[c * hidden + r] = n->w1[r * inputs + c];
    for (int r = 0; r < hidden; r++)
        for (int c = 0; c < hidden; c++) n->f2[c * hidden + r] = n->w2[r * hidden + c];
    for (int i = 0; i < inputs; i++) n->fscale[i] = (float)scale[i];
    return PyCapsule_New(n, "hnet", net_free);
}

/* The second hidden layer from the inputs (idx increasing, val raw), m of them. */
static void hidden(const Net *n, int m, const int *idx, const double *val, double *h2) {
    const int H = n->hidden;
    double h1[MAX_HIDDEN], live[MAX_HIDDEN];
    int at[MAX_HIDDEN], m1 = 0;
    for (int j = 0; j < H; j++) h1[j] = n->b1[j];
    for (int k = 0; k < m; k++) {
        int i = idx[k];
        if (i < 0 || i >= n->inputs || val[k] == 0) continue;
        double v = val[k] * n->scale[i]; /* As Python's value * SCALED.get(index, 1). */
        const double *col = n->c1 + i * H;
        for (int j = 0; j < H; j++) h1[j] += v * col[j];
    }
    for (int j = 0; j < H; j++) /* Only the units that fired, in order, as Python keeps them. */
        if (h1[j] > 0) at[m1] = j, live[m1++] = h1[j];
    for (int r = 0; r < H; r++) {
        double total = n->b2[r];
        const double *row = n->d2 + r * H;
        for (int k = 0; k < m1; k++) total += live[k] * row[at[k]];
        h2[r] = total > 0 ? total : 0;
    }
}

/* The output for one card. */
static double output(const Net *n, const double *h2, int card) {
    /* As Python's sum(...) + bias, so the same double: sum() of floats is compensated (Neumaier) since 3.12. */
    double total = 0, c = 0;
    const float *row = n->w3 + card * n->hidden;
    for (int j = 0; j < n->hidden; j++) {
        double x = h2[j] * row[j], t = total + x;
        c += fabs(total) >= fabs(x) ? (total - t) + x : (x - t) + total;
        total = t;
    }
    if (c && isfinite(c)) total += c;
    return total + n->b3[card];
}

/* The inputs of a dict {index: raw value}, by increasing index, in arrays to free; how many, or -1. */
static int inputs_from(PyObject *x, int **indices, double **values) {
    Py_ssize_t size = PyDict_Size(x);
    int *idx = malloc(sizeof(int) * (size + 1));
    double *val = malloc(sizeof(double) * (size + 1));
    if (!idx || !val) {
        free(idx), free(val);
        PyErr_NoMemory();
        return -1;
    }
    PyObject *key, *value;
    Py_ssize_t pos = 0;
    int m = 0;
    while (PyDict_Next(x, &pos, &key, &value)) {
        int i = (int)PyLong_AsLong(key);
        double v = PyFloat_AsDouble(value);
        if (PyErr_Occurred()) {
            free(idx), free(val);
            return -1;
        }
        int k = m++; /* insertion sort: a few dozen inputs */
        while (k > 0 && idx[k - 1] > i) idx[k] = idx[k - 1], val[k] = val[k - 1], k--;
        idx[k] = i, val[k] = v;
    }
    *indices = idx, *values = val;
    return m;
}

static PyObject *scores(PyObject *self, PyObject *args) {
    PyObject *capsule, *x, *legal;
    if (!PyArg_ParseTuple(args, "OO!O", &capsule, &PyDict_Type, &x, &legal)) return NULL;
    Net *n = PyCapsule_GetPointer(capsule, "hnet");
    if (!n) return NULL;
    if (n->light) {
        PyErr_SetString(PyExc_ValueError, "a rival's network has no double precision");
        return NULL;
    }
    int *idx;
    double *val;
    int m = inputs_from(x, &idx, &val);
    if (m < 0) return NULL;
    double h2[MAX_HIDDEN];
    hidden(n, m, idx, val, h2);
    free(idx), free(val);
    PyObject *seq = PySequence_Fast(legal, "legal must be a sequence");
    if (!seq) return NULL;
    Py_ssize_t count = PySequence_Fast_GET_SIZE(seq);
    PyObject *out = PyList_New(count);
    for (Py_ssize_t k = 0; out && k < count; k++) {
        long card = PyLong_AsLong(PySequence_Fast_GET_ITEM(seq, k));
        if (card < 0 || card >= OUTPUTS) {
            Py_DECREF(out);
            out = NULL;
            if (!PyErr_Occurred()) PyErr_SetString(PyExc_IndexError, "card index out of range");
            break;
        }
        PyList_SET_ITEM(out, k, PyFloat_FromDouble(output(n, h2, (int)card)));
    }
    Py_DECREF(seq);
    return out;
}

/* ---- play-outs -------------------------------------------------------------------------------------------------- */

typedef unsigned long long Cards;
#define BIT(c) (1ULL << (c))
#define SUIT_OF(c) ((c) / 13)
#define SUIT_MASK(s) (0x1FFFULL << (13 * (s)))
#define QUEEN 49 /* SQ */
#define JACK 22  /* DJ */
#define POINTS(c) ((c) == QUEEN ? 13 : SUIT_OF(c) == 2 ? 1 : 0)

/* Where each input group starts, from network_features (layout): */
enum { L_HAND, L_PLAYED, L_MY_PASSED, L_RECEIVED, L_TRICK, L_TRICK_COUNT, L_WINNING, L_VOIDS, L_TAKEN, L_BROKEN,
       L_FIRST, L_QUEEN_GONE, L_TRICK_NUMBER, L_DIRECTION, L_PHASE, L_HAS_POINTS, L_LEGAL, L_SCORE, L_PLACE,
       L_DEDUCED, L_EXCLUDED, L_SURE, L_FEWEST, L_MOST, L_LEADER, L_ALONE, L_RELATIVE, L_ABOVE, L_BELOW, L_EXITS,
       L_QUEEN, L_COVER, L_COUNT };
static int at_[L_COUNT];
static int laid_out = 0;

static PyObject *layout(PyObject *self, PyObject *args) {
    PyObject *offsets;
    if (!PyArg_ParseTuple(args, "O!", &PyTuple_Type, &offsets)) return NULL;
    if (PyTuple_GET_SIZE(offsets) != L_COUNT) {
        PyErr_SetString(PyExc_ValueError, "unexpected layout");
        return NULL;
    }
    for (int k = 0; k < L_COUNT; k++) at_[k] = (int)PyLong_AsLong(PyTuple_GET_ITEM(offsets, k));
    if (PyErr_Occurred()) return NULL;
    laid_out = 1;
    Py_RETURN_NONE;
}

typedef struct {
    Cards hands[4], seen, mine_passed, received[4];
    int voids[4][4];     /* by seat 0-3 and suit: shown void */
    int taken[4], tricks, broken, leader, count, cards[4], direction, me;
    int jack, jack_scores; /* the seat 1-4 that took the jack of diamonds, or 0; its score, as the network reads it */
    long totals[4];
} Table;

/* hearts.rules.legal_cards, as a mask. */
static Cards legal_of(const Table *t, int seat) {
    Cards hand = t->hands[seat];
    int first = t->tricks == 0;
    if (t->count) {
        Cards follow = hand & SUIT_MASK(SUIT_OF(t->cards[0]));
        if (follow) return follow;
        if (first) {
            Cards clean = hand & ~SUIT_MASK(2) & ~BIT(QUEEN);
            return clean ? clean : hand;
        }
        return hand;
    }
    if (first) return BIT(0); /* C2 */
    if (t->broken) return hand;
    Cards clean = hand & ~SUIT_MASK(2);
    return clean ? clean : hand;
}

static void put(double *x, int i, double v) { x[i] = v; }

/* ---- what can be deduced of the hidden hands: hearts/players/inference.py, the same steps ------------------------ */

static int popcount(Cards m) { return __builtin_popcountll(m); }

/* inference.feasible: Hall's condition for supply[s] cards of each suit into need[o] places, suit s only where
 * allowed[s][o]. */
static int feasible(const int *supply, const int *need, int allowed[4][3]) {
    int who[16] = {0}, room[8] = {0}, total[16] = {0};
    for (int m = 1; m < 16; m++)
        for (int o = 0; o < 3; o++)
            for (int s = 0; s < 4; s++)
                if ((m >> s & 1) && allowed[s][o]) {
                    who[m] |= 1 << o;
                    break;
                }
    for (int m = 1; m < 8; m++) room[m] = room[m & (m - 1)] + need[__builtin_ctz(m)];
    for (int m = 1; m < 16; m++) {
        total[m] = total[m & (m - 1)] + supply[__builtin_ctz(m)];
        if (total[m] > room[who[m]]) return 0;
    }
    return 1;
}

/* inference.work_out_bounds: the fewest and most cards of suit s opponent o can hold. */
static void bounds(const int *supply, const int *need, int allowed[4][3], int low[4][3], int high[4][3]) {
    for (int s = 0; s < 4; s++)
        for (int o = 0; o < 3; o++) {
            low[s][o] = high[s][o] = 0;
            if (!allowed[s][o]) continue;
            for (int k = supply[s] < need[o] ? supply[s] : need[o]; k > 0; k--) {
                int a[4], b[3];
                memcpy(a, supply, sizeof a), memcpy(b, need, sizeof b);
                a[s] -= k, b[o] -= k;
                if (feasible(a, b, allowed)) {
                    high[s][o] = k;
                    break;
                }
            }
            int least = 0;
            for (int mask = 1; mask < 16; mask++) {
                if (!(mask >> s & 1)) continue;
                int other = 0;
                for (int t = 0; t < 4; t++)
                    if ((mask >> t & 1) && t != s && allowed[t][o]) other = 1;
                if (other) continue;
                int total = 0, others = 0;
                for (int t = 0; t < 4; t++)
                    if (mask >> t & 1) total += supply[t];
                for (int p = 0; p < 3; p++) {
                    if (p == o) continue;
                    for (int t = 0; t < 4; t++)
                        if ((mask >> t & 1) && allowed[t][p]) {
                            others += need[p];
                            break;
                        }
                }
                if (total - others > least) least = total - others;
            }
            low[s][o] = least;
        }
}

/* network_features.deduced and the ALONE inputs, for seat (0-3) deciding, into x.  seen: finished tricks and the trick
 * on the table. */
static void encode_deduced(const Table *t, int seat, Cards seen, double *x) {
    Cards hand = t->hands[seat], unseen = ~(seen | hand) & 0xFFFFFFFFFFFFFULL, pinned[3] = {0, 0, 0};
    int voids[3][4], count[3];
    for (int o = 0; o < 3; o++) {
        int v = (seat + o + 1) % 4;
        count[o] = popcount(t->hands[v]);
        for (int suit = 0; suit < 4; suit++) voids[o][suit] = t->voids[v][suit];
    }
    for (int i = 0; i < t->count; i++) /* voids shown on the table */
        if (SUIT_OF(t->cards[i]) != SUIT_OF(t->cards[0])) {
            int o = (t->leader - 1 + i - seat + 8) % 4 - 1;
            if (o >= 0) voids[o][SUIT_OF(t->cards[0])] = 1;
        }
    if (seat == t->me && t->direction < 3) pinned[t->direction] = t->mine_passed & unseen;
    Cards free = unseen & ~(pinned[0] | pinned[1] | pinned[2]);
    int allowed[4][3], supply[4], need[3], low[4][3], high[4][3];
    for (int s = 0; s < 4; s++) {
        supply[s] = popcount(free & SUIT_MASK(s));
        for (int o = 0; o < 3; o++) allowed[s][o] = !voids[o][s];
    }
    for (int o = 0; o < 3; o++) need[o] = count[o] - popcount(pinned[o]);
    bounds(supply, need, allowed, low, high);
    int sure[3][52] = {{0}};
    for (int c = 0; c < 52; c++) {
        if (!(unseen & BIT(c))) continue;
        int able[3], n = 0, only = -1;
        for (int o = 0; o < 3; o++) {
            able[o] = (free & BIT(c)) ? high[SUIT_OF(c)][o] > 0 : (pinned[o] & BIT(c)) != 0;
            if (able[o]) n++, only = o;
            else put(x, at_[L_EXCLUDED] + 52 * o + c, 1);
        }
        if (n == 1) put(x, at_[L_SURE] + 52 * only + c, 1), sure[only][c] = 1;
    }
    for (int o = 0; o < 3; o++)
        for (int s = 0; s < 4; s++) {
            int held = popcount(pinned[o] & SUIT_MASK(s));
            if (low[s][o] + held) put(x, at_[L_FEWEST] + 4 * o + s, low[s][o] + held);
            if (high[s][o] + held) put(x, at_[L_MOST] + 4 * o + s, high[s][o] + held);
        }
    for (int s = 0; s < 4; s++) {
        Cards left = unseen & SUIT_MASK(s);
        if (!left) continue;
        int top = 63 - __builtin_clzll(left);
        for (int o = 0; o < 3; o++)
            if (sure[o][top]) put(x, at_[L_LEADER] + 4 * o + s, 1);
    }
    for (int o = 0; o < 3; o++) {
        if (!((unseen & BIT(50) && sure[o][50]) || (unseen & BIT(51) && sure[o][51]))) continue;
        int below = 0;
        for (int c = 39; c < QUEEN; c++)
            if ((unseen & BIT(c)) && x[at_[L_EXCLUDED] + 52 * o + c] == 0) below = 1;
        if (!below) put(x, at_[L_COVER] + o, 1);
    }
    int takers = 0, taker = 0;
    for (int i = 0; i < 4; i++)
        if (t->taken[i]) takers++, taker = i;
    if (takers == 1) put(x, at_[L_ALONE] + (taker - seat + 4) % 4, 1);
}

/* network_features.against_out: my cards against the cards still out, into x. */
static void encode_relative(Cards mine, Cards seen, double *x) {
    Cards out = ~(mine | seen) & 0xFFFFFFFFFFFFFULL;
    for (int s = 0; s < 4; s++) {
        Cards ranks = out & SUIT_MASK(s);
        int exits = 0;
        for (int c = 13 * s; c < 13 * s + 13; c++) {
            if (!(mine & BIT(c))) continue;
            int higher = popcount(ranks & ~((BIT(c) << 1) - 1)), all = popcount(ranks);
            if (higher) put(x, at_[L_ABOVE] + c, higher);
            if (all - higher) put(x, at_[L_BELOW] + c, all - higher);
            if (ranks && c < __builtin_ctzll(ranks)) exits++;
        }
        if (exits) put(x, at_[L_EXITS] + s, exits);
    }
    Cards spades_out = out & SUIT_MASK(3), my_spades = mine & SUIT_MASK(3), above = BIT(50) | BIT(51);
    Cards below = SUIT_MASK(3) & (BIT(QUEEN) - 1);
    int q = at_[L_QUEEN], out_above = popcount(spades_out & above);
    if (out_above) put(x, q + 2, out_above);
    if (popcount(spades_out & below)) put(x, q + 3, popcount(spades_out & below));
    if (popcount(my_spades & below)) put(x, q + 4, popcount(my_spades & below));
    if (popcount(my_spades & above)) put(x, q + 5, popcount(my_spades & above));
    if (mine & BIT(QUEEN)) {
        put(x, q, 1);
        if (!out_above) put(x, q + 1, 1);
    } else if (out & BIT(QUEEN)) {
        put(x, q + 6, 1);
        if (!my_spades) put(x, q + 7, 1);
    }
}

/* network_features.encode for this seat's play request, into x (dense, zero elsewhere). */
static void encode_play(const Net *n, const Table *t, int seat, Cards legal, double *x) {
    int s = seat + 1, me = t->me + 1;
    for (int c = 0; c < 52; c++)
        if (t->hands[seat] & BIT(c)) put(x, at_[L_HAND] + c, 1);
    put(x, at_[L_DIRECTION] + t->direction, 1);
    for (int i = 0; i < 4; i++)
        if (t->totals[i]) put(x, at_[L_SCORE] + (i - (s - 1) + 4) % 4, (double)t->totals[i]);
    int place = 0;
    for (int i = 0; i < 4; i++) place += t->totals[i] < t->totals[s - 1];
    put(x, at_[L_PLACE] + place, 1);
    put(x, at_[L_PHASE] + 3, 1);
    for (int v = 0; v < 4; v++)
        for (int suit = 0; suit < 4; suit++)
            if (t->voids[v][suit]) put(x, at_[L_VOIDS] + 4 * ((v + 1 - s + 4) % 4) + suit, 1);
    put(x, at_[L_TRICK_COUNT] + t->count, 1);
    Cards seen = t->seen;
    if (t->count) {
        int suit = SUIT_OF(t->cards[0]), best = 0;
        for (int i = 0; i < t->count; i++) {
            int c = t->cards[i];
            seen |= BIT(c);
            put(x, at_[L_TRICK] + 52 * i + c, 1);
            if (SUIT_OF(c) != suit) put(x, at_[L_VOIDS] + 4 * ((t->leader - 1 + i - (s - 1) + 8) % 4) + suit, 1);
            else if (c > t->cards[best]) best = i;
        }
        put(x, at_[L_WINNING] + (t->leader - 1 + best - (s - 1) + 8) % 4, 1);
    }
    for (int c = 0; c < 52; c++)
        if (seen & BIT(c)) put(x, at_[L_PLAYED] + c, 1);
    if (s == me)
        for (int c = 0; c < 52; c++)
            if ((t->mine_passed & BIT(c)) && !(seen & BIT(c))) put(x, at_[L_MY_PASSED] + c, 1);
    for (int c = 0; c < 52; c++)
        if (t->received[seat] & BIT(c)) put(x, at_[L_RECEIVED] + c, 1);
    for (int i = 0; i < 4; i++)
        if (t->taken[i]) {
            int rel = (i - (s - 1) + 4) % 4;
            put(x, at_[L_TAKEN] + rel, (double)t->taken[i]);
            put(x, at_[L_HAS_POINTS] + rel, 1);
        }
    if (t->jack && t->jack_scores) put(x, at_[L_TAKEN] + (t->jack - s + 4) % 4, t->taken[t->jack - 1] + t->jack_scores);
    if (t->broken) put(x, at_[L_BROKEN], 1);
    if (t->tricks == 0) put(x, at_[L_FIRST], 1);
    if (seen & BIT(QUEEN)) put(x, at_[L_QUEEN_GONE], 1);
    put(x, at_[L_TRICK_NUMBER], (double)(t->tricks + 1));
    if (n->inputs > at_[L_DEDUCED]) encode_deduced(t, seat, seen, x);
    if (n->inputs > at_[L_RELATIVE]) encode_relative(t->hands[seat], seen, x);
    for (int c = 0; c < 52; c++)
        if (legal & BIT(c)) put(x, at_[L_LEGAL] + c, 1);
}

/* The play-outs' network in single precision, each product and each sum rounded to float in this order (no fused
 * multiply-adds), as Weights.scores32 computes it: the inputs (idx increasing, val raw) through both hidden layers. */
static void first32(const Net *n, int m, const int *idx, const double *val, float *h1) {
    const int H = n->hidden;
    for (int j = 0; j < H; j++) h1[j] = n->b1[j];
    for (int k = 0; k < m; k++) {
        int i = idx[k];
        if (i < 0 || i >= n->inputs || val[k] == 0) continue;
        float v = (float)val[k] * n->fscale[i];
        const float *col = n->f1 + i * H;
        for (int j = 0; j < H; j++) h1[j] += v * col[j];
    }
}

static void second32(const Net *n, const float *h1, float *h2) {
    const int H = n->hidden;
    for (int j = 0; j < H; j++) h2[j] = n->b2[j];
    for (int k = 0; k < H; k++) /* only the first-layer units that fired, in order */
        if (h1[k] > 0) {
            float v = h1[k];
            const float *col = n->f2 + k * H;
            for (int j = 0; j < H; j++) h2[j] += v * col[j];
        }
    for (int j = 0; j < H; j++)
        if (!(h2[j] > 0)) h2[j] = 0;
}

static void hidden32(const Net *n, int m, const int *idx, const double *val, float *h2) {
    float h1[MAX_HIDDEN];
    first32(n, m, idx, val, h1);
    second32(n, h1, h2);
}

static float output32(const Net *n, const float *h2, int card) {
    float total = 0;
    const float *row = n->w3 + card * n->hidden;
    for (int j = 0; j < n->hidden; j++) total += h2[j] * row[j];
    return total + n->b3[card];
}

/* scores32(network, x, legal) -> the output for each legal card in single precision, as Weights.scores32 computes it. */
static PyObject *scores32(PyObject *self, PyObject *args) {
    PyObject *capsule, *x, *legal;
    if (!PyArg_ParseTuple(args, "OO!O", &capsule, &PyDict_Type, &x, &legal)) return NULL;
    Net *n = PyCapsule_GetPointer(capsule, "hnet");
    if (!n) return NULL;
    int *idx;
    double *val;
    int m = inputs_from(x, &idx, &val);
    if (m < 0) return NULL;
    float h2[MAX_HIDDEN];
    hidden32(n, m, idx, val, h2);
    free(idx), free(val);
    PyObject *seq = PySequence_Fast(legal, "legal must be a sequence");
    if (!seq) return NULL;
    Py_ssize_t count = PySequence_Fast_GET_SIZE(seq);
    PyObject *out = PyList_New(count);
    for (Py_ssize_t k = 0; out && k < count; k++) {
        long c = PyLong_AsLong(PySequence_Fast_GET_ITEM(seq, k));
        if (c < 0 || c >= OUTPUTS) {
            if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "not a card");
            Py_CLEAR(out);
            break;
        }
        PyList_SET_ITEM(out, k, PyFloat_FromDouble(output32(n, h2, (int)c)));
    }
    Py_DECREF(seq);
    return out;
}

/* The network's card for this seat: the legal card of highest output, the first in DECK order among equals. */
static int choose(const Net *n, const Table *t, int seat, Cards legal) {
    double x[1024] = {0};
    int idx[1024];
    double val[1024];
    encode_play(n, t, seat, legal, x);
    int m = 0;
    for (int i = 0; i < 1024; i++)
        if (x[i] != 0) idx[m] = i, val[m++] = x[i];
    float h2[MAX_HIDDEN];
    hidden32(n, m, idx, val, h2);
    int best = -1;
    float top = 0;
    for (int c = 0; c < 52; c++)
        if (legal & BIT(c)) {
            float v = output32(n, h2, c);
            if (best < 0 || v > top) best = c, top = v;
        }
    return best;
}

/* The numbers of a sequence of at least `least` and at most `most` of them, into out; how many, or -1. */
static int numbers(PyObject *seq, int least, int most, long long *out) {
    PyObject *fast = PySequence_Fast(seq, "a sequence of numbers");
    if (!fast) return -1;
    Py_ssize_t count = PySequence_Fast_GET_SIZE(fast);
    if (count < least || count > most) {
        Py_DECREF(fast);
        PyErr_SetString(PyExc_ValueError, "unexpected length");
        return -1;
    }
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *item = PySequence_Fast_GET_ITEM(fast, i);
        out[i] = (long long)PyLong_AsUnsignedLongLongMask(item);
    }
    Py_DECREF(fast);
    return PyErr_Occurred() ? -1 : (int)count;
}

/* playout(network, hands, leader, trick, seen, voids, taken, tricks, broken, totals, direction, me, passed, received,
 * card, jack = 0, jack_scores = 0) -> (taken, calls, jack).  hands, received: four masks, by seat 1-4; trick: the cards on the table, in order; seen: the
 * cards of finished tricks; voids: a mask of bits 4 * (seat - 1) + suit; taken: points by seat this deal; direction: 0-3
 * as network_features.DIRECTION; me: the seat deciding (1-4), who plays `card` now; passed: the cards it passed;
 * jack: the seat that has taken the jack of diamonds, 0 if nobody has, and at the end the seat that took it;
 * jack_scores: what it scores, for a network that reads it (network_features.encode's jack). */
static PyObject *playout(PyObject *self, PyObject *args) {
    PyObject *capsule, *hands, *trick, *taken, *totals, *received;
    Table t;
    unsigned long long seen, passed;
    unsigned long voids;
    int tricks, broken, leader, direction, me, card, jack = 0, jack_scores = 0;
    if (!laid_out) {
        PyErr_SetString(PyExc_RuntimeError, "layout() first");
        return NULL;
    }
    if (!PyArg_ParseTuple(args, "OOiOKkOipOiiKOi|ii", &capsule, &hands, &leader, &trick, &seen, &voids, &taken, &tricks,
                          &broken, &totals, &direction, &me, &passed, &received, &card, &jack, &jack_scores))
        return NULL;
    /* One network for every seat, or a list of four, by seat 1-4. */
    Net *by[4];
    int several = PyList_Check(capsule);
    if (several && PyList_GET_SIZE(capsule) != 4) {
        PyErr_SetString(PyExc_ValueError, "one network, or one per seat");
        return NULL;
    }
    for (int i = 0; i < 4; i++)
        if (!(by[i] = PyCapsule_GetPointer(several ? PyList_GET_ITEM(capsule, i) : capsule, "hnet"))) return NULL;
    memset(&t, 0, sizeof t);
    long long h[4], r[4], k[4], tot[4], on[4];
    if (numbers(hands, 4, 4, h) < 0 || numbers(received, 4, 4, r) < 0 || numbers(taken, 4, 4, k) < 0 ||
        numbers(totals, 4, 4, tot) < 0 || (t.count = numbers(trick, 0, 3, on)) < 0)
        return NULL;
    for (int i = 0; i < 4; i++) {
        t.hands[i] = (Cards)h[i], t.received[i] = (Cards)r[i], t.taken[i] = (int)k[i], t.totals[i] = (long)tot[i];
        for (int suit = 0; suit < 4; suit++) t.voids[i][suit] = (voids >> (4 * i + suit)) & 1;
    }
    for (int i = 0; i < t.count; i++) t.cards[i] = (int)on[i];
    t.seen = seen, t.mine_passed = passed, t.tricks = tricks, t.broken = broken, t.leader = leader;
    t.direction = direction, t.me = me - 1, t.jack = jack, t.jack_scores = jack_scores;
    int seat = me - 1, chosen = card, calls = 0;
    for (;;) {
        if (chosen < 0) {
            Cards legal = legal_of(&t, seat);
            if (!(legal & (legal - 1))) {
                chosen = __builtin_ctzll(legal);
            } else {
                chosen = choose(by[seat], &t, seat, legal);
                calls++;
            }
        }
        if (!(t.hands[seat] & BIT(chosen))) {
            PyErr_SetString(PyExc_ValueError, "a card not in the hand");
            return NULL;
        }
        t.hands[seat] &= ~BIT(chosen);
        t.cards[t.count++] = chosen;
        if (SUIT_OF(chosen) == 2) t.broken = 1;
        chosen = -1;
        if (t.count < 4) {
            seat = (seat + 1) % 4;
            continue;
        }
        int suit = SUIT_OF(t.cards[0]), best = 0, worth = 0;
        for (int i = 0; i < 4; i++) {
            int c = t.cards[i];
            t.seen |= BIT(c);
            worth += POINTS(c);
            if (SUIT_OF(c) != suit) t.voids[(t.leader - 1 + i) % 4][suit] = 1;
            else if (c > t.cards[best]) best = i;
        }
        int winner = (t.leader - 1 + best) % 4; /* 0-3 */
        t.taken[winner] += worth;
        for (int i = 0; i < 4; i++)
            if (t.cards[i] == JACK) t.jack = winner + 1;
        t.tricks++;
        if (t.tricks == 13) break;
        t.leader = winner + 1, t.count = 0, seat = winner;
    }
    return Py_BuildValue("([iiii]ii)", t.taken[0], t.taken[1], t.taken[2], t.taken[3], calls, t.jack);
}

/* ---- guessing the hidden hands: hearts/players/belief.py, the same steps ------------------------------------------ */

/* e^x and the normal curve's integral, written out: the C library's differ in their last digit from one machine to
 * the next, and a program must guess the same hands at home and at the arena. */
static double exp_(double x) {
    if (x < -700) return 0;
    double k = floor(x * 1.4426950408889634 + 0.5);
    double r = (x - k * 0.693147180369123816490) - k * 1.90821492927058770002e-10, term = 1, sum = 1;
    for (int i = 1; i < 14; i++) term *= r / i, sum += term;
    return ldexp(sum, (int)k);
}

static float gelu(float v) {
    if (v > 6) return v;
    if (v < -6) return 0;
    /* 1 - erfc, Abramowitz and Stegun 7.1.26 (to 1.5e-7) */
    double x = fabs((double)v) * 0.70710678118654752, t = 1 / (1 + 0.3275911 * x);
    double tail = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))));
    tail *= 0.5 * exp_(-x * x);
    return (float)(v * (v > 0 ? 1 - tail : tail));
}

static void softmax(const float *x, int n, double *out) {
    float top = x[0];
    double total = 0;
    for (int i = 1; i < n; i++)
        if (x[i] > top) top = x[i];
    for (int i = 0; i < n; i++) total += out[i] = exp_((double)x[i] - top);
    for (int i = 0; i < n; i++) out[i] /= total;
}

#define MAX_WIDTH 512
#define MAX_ITEMS 53

typedef struct {
    float *w, *b; /* by columns: a row of `out` values for each input */
    int in, out;
} Linear;

typedef struct {
    int width, layers, heads;
    float *card, *state, *seat, *slot, *turn, *direction, *norm_w, *norm_b;
    Linear score, answer;
    struct {
        Linear mix, join, up, down;
        float *n1w, *n1b, *n2w, *n2b;
    } layer[12];
    float *memory;
    /* What was worked out for the last deal asked about: an item sees only the items before it, so it stays as it was
       while the deal goes on, and a card played costs one item a layer, not the whole deal again. */
    float *mixed, *keys; /* for each layer: each item's question, key and value; the keys again, by columns */
    int items;           /* how many items of that deal they hold */
    int for_direction;
    long long for_score[4];
    unsigned char for_state[52], for_cards[MAX_ITEMS], for_seats[MAX_ITEMS];
} BeliefNet;

static void belief_free(PyObject *capsule) {
    BeliefNet *n = PyCapsule_GetPointer(capsule, "belief");
    if (n) free(n->memory), free(n->mixed), free(n);
}

typedef struct {
    const unsigned char *at, *end;
    float *next;
    int bad;
} Reader;

static float *read_vector(Reader *r, int count) {
    float *out = r->next;
    if (r->bad || r->end - r->at < 4L * count) {
        r->bad = 1;
        return out;
    }
    for (int i = 0; i < count; i++, r->at += 4) out[i] = big_float(r->at);
    r->next += count;
    return out;
}

/* Each row a float32 step, then signed bytes; kept by rows, or by columns. */
static float *read_matrix(Reader *r, int rows, int columns, int by_columns) {
    float *out = r->next;
    if (r->bad || r->end - r->at < (long)rows * (columns + 4)) {
        r->bad = 1;
        return out;
    }
    for (int i = 0; i < rows; i++) {
        float step = big_float(r->at);
        r->at += 4;
        for (int j = 0; j < columns; j++) out[by_columns ? j * rows + i : i * columns + j] = step * (signed char)*r->at++;
    }
    r->next += rows * columns;
    return out;
}

static Linear read_linear(Reader *r, int out, int in) {
    Linear l = {0};
    l.in = in, l.out = out;
    l.w = read_matrix(r, out, in, 1);
    l.b = read_vector(r, out);
    return l;
}

static PyObject *belief_load(PyObject *self, PyObject *args) {
    Py_buffer view;
    if (!PyArg_ParseTuple(args, "y*", &view)) return NULL;
    const unsigned char *raw = view.buf;
    BeliefNet *n = calloc(1, sizeof(BeliefNet));
    float *memory = malloc(sizeof(float) * (view.len + 1)); /* never more numbers than bytes */
    if (!n || !memory || view.len < 6) {
        free(n), free(memory);
        PyBuffer_Release(&view);
        return PyErr_NoMemory();
    }
    n->memory = memory;
    int w = n->width = raw[0] << 8 | raw[1];
    n->layers = raw[2] << 8 | raw[3], n->heads = raw[4] << 8 | raw[5];
    Reader r = {raw + 6, raw + view.len, memory, 0};
    if (w < 1 || w > MAX_WIDTH || n->layers < 1 || n->layers > 12 || n->heads < 1 || w % n->heads) r.bad = 1;
    if (!r.bad) {
        n->card = read_matrix(&r, 52, w, 0), n->state = read_matrix(&r, 4, w, 0), n->seat = read_matrix(&r, 4, w, 0);
        n->slot = read_matrix(&r, 52, w, 0), n->turn = read_matrix(&r, 4, w, 0);
        n->direction = read_matrix(&r, 4, w, 0);
        n->score = read_linear(&r, w, 4);
        for (int k = 0; k < n->layers; k++) {
            n->layer[k].mix = read_linear(&r, 3 * w, w), n->layer[k].join = read_linear(&r, w, w);
            n->layer[k].up = read_linear(&r, 4 * w, w), n->layer[k].down = read_linear(&r, w, 4 * w);
            n->layer[k].n1w = read_vector(&r, w), n->layer[k].n1b = read_vector(&r, w);
            n->layer[k].n2w = read_vector(&r, w), n->layer[k].n2b = read_vector(&r, w);
        }
        n->norm_w = read_vector(&r, w), n->norm_b = read_vector(&r, w);
        n->answer = read_linear(&r, 156, w);
    }
    int bad = r.bad || r.at != r.end;
    PyBuffer_Release(&view);
    if (bad) {
        free(memory), free(n);
        PyErr_SetString(PyExc_ValueError, "unexpected size for the belief network's file");
        return NULL;
    }
    n->mixed = malloc(sizeof(float) * n->layers * MAX_ITEMS * w * 4);
    if (!n->mixed) {
        free(memory), free(n);
        return PyErr_NoMemory();
    }
    n->keys = n->mixed + (size_t)n->layers * MAX_ITEMS * w * 3;
    return PyCapsule_New(n, "belief", belief_free);
}

static void linear(const Linear *l, const float *x, float *out) {
    const int rows = l->out;
    for (int j = 0; j < rows; j++) out[j] = l->b[j];
    for (int k = 0; k < l->in; k++) {
        float v = x[k];
        const float *col = l->w + (long)k * rows;
        if (v != 0)
            for (int j = 0; j < rows; j++) out[j] += v * col[j];
    }
}

static void normal(const float *scale, const float *bias, const float *x, int w, float *out) {
    float mean = 0, spread = 0;
    for (int j = 0; j < w; j++) mean += x[j];
    mean /= w;
    for (int j = 0; j < w; j++) spread += (x[j] - mean) * (x[j] - mean);
    float by = 1 / sqrtf(spread / w + 1e-5f);
    for (int j = 0; j < w; j++) out[j] = (x[j] - mean) * by * scale[j] + bias[j];
}

/* belief(network, direction, scores, state, cards, seats) -> 156 chances: BeliefNet.chances */
static PyObject *belief(PyObject *self, PyObject *args) {
    PyObject *capsule, *totals;
    int direction;
    const unsigned char *state, *cards, *seats;
    Py_ssize_t ns, nc, nw;
    if (!PyArg_ParseTuple(args, "OiOy#y#y#", &capsule, &direction, &totals, &state, &ns, &cards, &nc, &seats, &nw))
        return NULL;
    BeliefNet *n = PyCapsule_GetPointer(capsule, "belief");
    long long score[4];
    if (!n || numbers(totals, 4, 4, score) < 0) return NULL;
    int wrong = ns != 52 || nc != nw || nc >= MAX_ITEMS || direction < 0 || direction > 3;
    for (Py_ssize_t i = 0; !wrong && i < 52; i++) wrong = state[i] > 3;
    for (Py_ssize_t i = 0; !wrong && i < nc; i++) wrong = cards[i] > 51 || seats[i] > 3;
    if (wrong) {
        PyErr_SetString(PyExc_ValueError, "not a deal");
        return NULL;
    }
    const int w = n->width, items = (int)nc + 1, size = w / n->heads;
    float *x = calloc((size_t)items * w, sizeof(float));
    if (!x) return PyErr_NoMemory();
    /* the items already worked out, all but the one whose answer is asked for */
    int from = 0;
    if (n->items && n->for_direction == direction && !memcmp(n->for_score, score, sizeof score) &&
        !memcmp(n->for_state, state, 52))
        for (from = 1; from < n->items && from < items - 1 && n->for_cards[from - 1] == cards[from - 1] &&
                       n->for_seats[from - 1] == seats[from - 1];)
            from++;
    if (from > items - 1) from = items - 1;
    n->items = items, n->for_direction = direction;
    memcpy(n->for_score, score, sizeof score), memcpy(n->for_state, state, 52);
    memcpy(n->for_cards, cards, nc), memcpy(n->for_seats, seats, nc);
    float tmp[4 * MAX_WIDTH], up[4 * MAX_WIDTH], joined[MAX_WIDTH];
    for (int c = 0; c < 52; c++)
        if (state[c])
            for (int j = 0; j < w; j++) x[j] += n->card[c * w + j] + n->state[state[c] * w + j];
    float s[4];
    for (int i = 0; i < 4; i++) s[i] = (float)score[i] / 100;
    linear(&n->score, s, tmp);
    for (int j = 0; j < w; j++) x[j] = x[j] / 4 + tmp[j] + n->direction[direction * w + j];
    for (int t = 1; t < items; t++)
        for (int j = 0; j < w; j++)
            x[t * w + j] = n->card[cards[t - 1] * w + j] + n->seat[seats[t - 1] * w + j] + n->slot[(t - 1) * w + j] +
                           n->turn[(t - 1) % 4 * w + j];
    const float by = 1 / sqrtf((float)size);
    for (int k = 0; k < n->layers; k++) {
        float *mixed = n->mixed + (size_t)k * MAX_ITEMS * w * 3, *keys = n->keys + (size_t)k * MAX_ITEMS * w;
        for (int t = from; t < items; t++) {
            normal(n->layer[k].n1w, n->layer[k].n1b, x + t * w, w, tmp);
            linear(&n->layer[k].mix, tmp, mixed + t * 3 * w);
            for (int j = 0; j < w; j++) keys[j * MAX_ITEMS + t] = mixed[t * 3 * w + w + j];
        }
        /* Only the last item's answer is asked for: the last layer works out no other. */
        for (int t = k == n->layers - 1 ? items - 1 : from; t < items; t++) {
            for (int j = 0; j < w; j++) joined[j] = 0;
            for (int h = 0; h < n->heads; h++) {
                const int a = h * size;
                float match[MAX_ITEMS] = {0};
                double share[MAX_ITEMS];
                for (int d = 0; d < size; d++) {
                    float q = mixed[t * 3 * w + a + d];
                    const float *key = keys + (a + d) * MAX_ITEMS;
                    for (int u = 0; u <= t; u++) match[u] += q * key[u];
                }
                for (int u = 0; u <= t; u++) match[u] *= by;
                softmax(match, t + 1, share);
                for (int u = 0; u <= t; u++) {
                    float p = (float)share[u];
                    const float *value = mixed + u * 3 * w + 2 * w + a;
                    for (int d = 0; d < size; d++) joined[a + d] += p * value[d];
                }
            }
            float *me = x + t * w;
            linear(&n->layer[k].join, joined, tmp);
            for (int j = 0; j < w; j++) me[j] += tmp[j];
            normal(n->layer[k].n2w, n->layer[k].n2b, me, w, tmp);
            linear(&n->layer[k].up, tmp, up);
            for (int j = 0; j < 4 * w; j++) up[j] = gelu(up[j]);
            linear(&n->layer[k].down, up, tmp);
            for (int j = 0; j < w; j++) me[j] += tmp[j];
        }
    }
    float answer[156];
    normal(n->norm_w, n->norm_b, x + (items - 1) * w, w, tmp);
    linear(&n->answer, tmp, answer);
    free(x);
    PyObject *out = PyList_New(156);
    for (int c = 0; out && c < 52; c++) {
        double share[3];
        softmax(answer + 3 * c, 3, share);
        for (int o = 0; o < 3; o++) PyList_SET_ITEM(out, 3 * c + o, PyFloat_FromDouble(share[o]));
    }
    return out;
}

/* belief.Draw: splitmix64, 53 bits at a time. */
static unsigned long long draw(unsigned long long *state) {
    unsigned long long z = *state += 0x9E3779B97F4A7C15ULL;
    z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ z >> 27) * 0x94D049BB133111EBULL;
    return (z ^ z >> 31) >> 11;
}

/* guesses(free, chance, pinned, supply, need, allowed, count, seed) -> [(mask, mask, mask)]: belief.guesses */
static PyObject *guesses(PyObject *self, PyObject *args) {
    PyObject *a, *b, *c, *d, *e, *f;
    int count;
    unsigned long long seed;
    if (!PyArg_ParseTuple(args, "OOOOOOiK", &a, &b, &c, &d, &e, &f, &count, &seed)) return NULL;
    long long card[52], pin[3], sup[4], nee[3], all[12];
    double chance[156], expected[3] = {0, 0, 0};
    int cards = numbers(a, 0, 52, card), allowed[4][3], order[52];
    if (cards < 0 || numbers(c, 3, 3, pin) < 0 || numbers(d, 4, 4, sup) < 0 || numbers(e, 3, 3, nee) < 0 ||
        numbers(f, 12, 12, all) < 0)
        return NULL;
    PyObject *seq = PySequence_Fast(b, "chances");
    if (!seq) return NULL;
    if (PySequence_Fast_GET_SIZE(seq) != 3 * cards) {
        Py_DECREF(seq);
        PyErr_SetString(PyExc_ValueError, "three chances a card");
        return NULL;
    }
    for (int i = 0; i < 3 * cards; i++) chance[i] = PyFloat_AsDouble(PySequence_Fast_GET_ITEM(seq, i));
    Py_DECREF(seq);
    if (PyErr_Occurred()) return NULL;
    int barred = 0;
    for (int i = 0; i < 12; i++) allowed[i / 3][i % 3] = all[i] != 0, barred |= !all[i];
    for (int i = 0; i < cards; i++) {
        order[i] = i;
        for (int o = 0; o < 3; o++)
            if (allowed[SUIT_OF(card[i])][o]) expected[o] += chance[3 * i + o];
    }
    PyObject *out = PyList_New(count);
    for (int g = 0; out && g < count; g++) {
        Cards hands[3];
        int supply[4], need[3];
        double left[3];
        for (int o = 0; o < 3; o++) hands[o] = (Cards)pin[o], need[o] = (int)nee[o], left[o] = expected[o];
        for (int s = 0; s < 4; s++) supply[s] = (int)sup[s];
        for (int k = cards - 1; k > 0; k--) {
            int j = (int)(draw(&seed) % (unsigned)(k + 1)), keep = order[k];
            order[k] = order[j], order[j] = keep;
        }
        for (int k = 0; k < cards; k++) {
            int i = order[k], s = SUIT_OF(card[i]), o;
            double wish[3];
            for (o = 0; o < 3; o++)
                wish[o] = allowed[s][o] && need[o] ? chance[3 * i + o] * need[o] / (left[o] > 1e-6 ? left[o] : 1e-6) : 0;
            for (o = 0; o < 3; o++)
                if (allowed[s][o]) left[o] -= chance[3 * i + o];
            supply[s]--;
            for (;;) {
                double total = wish[0] + wish[1] + wish[2];
                if (!(total > 0)) {
                    Py_DECREF(out);
                    PyErr_SetString(PyExc_ValueError, "no consistent deal");
                    return NULL;
                }
                double at = (double)draw(&seed) / 9007199254740992.0 * total;
                o = at < wish[0] ? 0 : at < wish[0] + wish[1] ? 1 : 2;
                if (!(wish[o] > 0)) {
                    o = 0;
                    if (wish[1] > wish[o]) o = 1;
                    if (wish[2] > wish[o]) o = 2;
                }
                need[o]--;
                if (!barred || feasible(supply, need, allowed)) break;
                need[o]++, wish[o] = 0;
            }
            hands[o] |= BIT(card[i]);
        }
        PyObject *three = Py_BuildValue("(KKK)", hands[0], hands[1], hands[2]);
        if (!three) {
            Py_DECREF(out);
            return NULL;
        }
        PyList_SET_ITEM(out, g, three);
    }
    return out;
}

/* readings(network, x, hands, suit led or -1, first trick, hearts broken, card, temperature, mistake, impossible)
 * -> how well the card fits each hand: belief.readings.  x: the inputs of the request but for the hand and the legal
 * cards. */
static PyObject *readings(PyObject *self, PyObject *args) {
    PyObject *capsule, *x, *hands;
    int suit, first, broken, card;
    double temperature, mistake, impossible;
    if (!PyArg_ParseTuple(args, "OO!Oippiddd", &capsule, &PyDict_Type, &x, &hands, &suit, &first, &broken, &card,
                          &temperature, &mistake, &impossible))
        return NULL;
    Net *n = PyCapsule_GetPointer(capsule, "hnet");
    if (!n) return NULL;
    if (!laid_out || n->inputs > at_[L_DEDUCED] || suit > 3 || card < 0 || card > 51) {
        PyErr_SetString(PyExc_ValueError, "not a past card this network can read");
        return NULL;
    }
    int *idx;
    double *val;
    int m = inputs_from(x, &idx, &val);
    if (m < 0) return NULL;
    float base[MAX_HIDDEN], h1[MAX_HIDDEN], h2[MAX_HIDDEN];
    first32(n, m, idx, val, base);
    free(idx), free(val);
    Table t;
    memset(&t, 0, sizeof t);
    t.tricks = !first, t.broken = broken;
    if (suit >= 0) t.count = 1, t.cards[0] = 13 * suit;
    PyObject *seq = PySequence_Fast(hands, "hands must be a sequence");
    if (!seq) return NULL;
    Py_ssize_t count = PySequence_Fast_GET_SIZE(seq);
    PyObject *out = PyList_New(count);
    const int H = n->hidden;
    for (Py_ssize_t g = 0; out && g < count; g++) {
        Cards hand = t.hands[0] = PyLong_AsUnsignedLongLongMask(PySequence_Fast_GET_ITEM(seq, g));
        Cards legal = legal_of(&t, 0);
        double fits = 1;
        if (!(hand & legal & BIT(card))) {
            fits = impossible;
        } else if (legal & (legal - 1)) {
            for (int j = 0; j < H; j++) h1[j] = base[j];
            for (int part = 0; part < 2; part++)
                for (Cards left = part ? legal : hand; left; left &= left - 1) {
                    const float *col = n->f1 + (at_[part ? L_LEGAL : L_HAND] + __builtin_ctzll(left)) * H;
                    for (int j = 0; j < H; j++) h1[j] += col[j];
                }
            second32(n, h1, h2);
            float score[52], top = 0, its = 0;
            int k = 0;
            for (Cards left = legal; left; left &= left - 1, k++) {
                int c = __builtin_ctzll(left);
                score[k] = output32(n, h2, c);
                if (!k || score[k] > top) top = score[k];
                if (c == card) its = score[k];
            }
            double total = 0;
            for (int i = 0; i < k; i++) total += exp_(((double)score[i] - top) / temperature);
            fits = sqrt((1 - mistake) * exp_(((double)its - top) / temperature) / total + mistake / k);
        }
        PyList_SET_ITEM(out, g, PyFloat_FromDouble(fits));
    }
    Py_DECREF(seq);
    if (PyErr_Occurred()) Py_CLEAR(out);
    return out;
}

static PyMethodDef methods[] = {
    {"belief_load", belief_load, METH_VARARGS, "belief_load(file) -> a belief network"},
    {"belief", belief, METH_VARARGS, "belief(network, ...) -> 52 x 3 chances"},
    {"guesses", guesses, METH_VARARGS, "guesses(...) -> deals of the unseen cards"},
    {"readings", readings, METH_VARARGS, "readings(network, ...) -> how well a card played fits each hand"},
    {"load", load, METH_VARARGS, "load(weights, inputs) -> a network"},
    {"load_light", load_light, METH_VARARGS, "load_light(file, scale) -> a rival's network, for play-outs and readings"},
    {"scores32", scores32, METH_VARARGS, "scores32(network, x, legal) -> scores in single precision"},
    {"scores", scores, METH_VARARGS, "scores(network, x, legal) -> the output for each legal card"},
    {"layout", layout, METH_VARARGS, "layout(offsets): where each input group starts"},
    {"playout", playout, METH_VARARGS, "playout(network, ...) -> (taken, calls): the rest of a deal"},
    {NULL, NULL, 0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_hnet", NULL, -1, methods};

PyMODINIT_FUNC PyInit__hnet(void) { return PyModule_Create(&module); }
