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
 *
 * Both add the first layer's inputs in increasing index order, as Weights.scores does in Python, so that the sums are
 * the same doubles wherever they are computed.  A card is its index in hearts.cards.DECK: suit * 13 + rank, suits
 * C D H S, ranks 2 to A; a set of cards is a 64-bit mask.
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <math.h>
#include <stdlib.h>

#define HIDDEN 256
#define OUTPUTS 52

typedef struct {
    int inputs;
    float *w1, *b1, *w2, *b2, *w3, *b3; /* By rows, as in the file: w1 is HIDDEN x inputs. */
    double *c1;                         /* w1 by columns: inputs x HIDDEN, to add only the non-zero inputs. */
    double *d2;                         /* w2 as doubles, as Python holds every weight. */
    double *scale;                      /* each input's factor */
} Net;

static void net_free(PyObject *capsule) {
    Net *n = PyCapsule_GetPointer(capsule, "hnet");
    if (n) {
        free(n->w1);
        free(n->c1);
        free(n->d2);
        free(n->scale);
        free(n);
    }
}

static PyObject *load(PyObject *self, PyObject *args) {
    Py_buffer view;
    int inputs;
    PyObject *factors;
    if (!PyArg_ParseTuple(args, "y*iO", &view, &inputs, &factors)) return NULL;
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
    Py_ssize_t want = (Py_ssize_t)HIDDEN * inputs + HIDDEN + HIDDEN * HIDDEN + HIDDEN + OUTPUTS * HIDDEN + OUTPUTS;
    if (count != want) {
        Py_DECREF(fs);
        PyBuffer_Release(&view);
        PyErr_SetString(PyExc_ValueError, "unexpected size for the network");
        return NULL;
    }
    Net *n = calloc(1, sizeof(Net));
    float *all = malloc(view.len);
    double *c1 = malloc(sizeof(double) * HIDDEN * inputs);
    double *d2 = malloc(sizeof(double) * HIDDEN * HIDDEN);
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
    n->w1 = all;
    n->b1 = n->w1 + HIDDEN * inputs;
    n->w2 = n->b1 + HIDDEN;
    n->b2 = n->w2 + HIDDEN * HIDDEN;
    n->w3 = n->b2 + HIDDEN;
    n->b3 = n->w3 + OUTPUTS * HIDDEN;
    for (int r = 0; r < HIDDEN; r++)
        for (int c = 0; c < inputs; c++) c1[c * HIDDEN + r] = n->w1[r * inputs + c];
    n->c1 = c1;
    for (int k = 0; k < HIDDEN * HIDDEN; k++) d2[k] = n->w2[k];
    n->d2 = d2;
    for (int i = 0; i < inputs; i++) scale[i] = PyFloat_AsDouble(PySequence_Fast_GET_ITEM(fs, i));
    Py_DECREF(fs);
    n->scale = scale;
    if (PyErr_Occurred()) {
        free(all), free(c1), free(d2), free(scale), free(n);
        return NULL;
    }
    return PyCapsule_New(n, "hnet", net_free);
}

/* The second hidden layer from the inputs (idx increasing, val raw), m of them. */
static void hidden(const Net *n, int m, const int *idx, const double *val, double *h2) {
    double h1[HIDDEN], live[HIDDEN];
    int at[HIDDEN], m1 = 0;
    for (int j = 0; j < HIDDEN; j++) h1[j] = n->b1[j];
    for (int k = 0; k < m; k++) {
        int i = idx[k];
        if (i < 0 || i >= n->inputs || val[k] == 0) continue;
        double v = val[k] * n->scale[i]; /* As Python's value * SCALED.get(index, 1). */
        const double *col = n->c1 + i * HIDDEN;
        for (int j = 0; j < HIDDEN; j++) h1[j] += v * col[j];
    }
    for (int j = 0; j < HIDDEN; j++) /* Only the units that fired, in order, as Python keeps them. */
        if (h1[j] > 0) at[m1] = j, live[m1++] = h1[j];
    for (int r = 0; r < HIDDEN; r++) {
        double total = n->b2[r];
        const double *row = n->d2 + r * HIDDEN;
        for (int k = 0; k < m1; k++) total += live[k] * row[at[k]];
        h2[r] = total > 0 ? total : 0;
    }
}

/* The output for one card. */
static double output(const Net *n, const double *h2, int card) {
    /* As Python's sum(...) + bias, so the same double: sum() of floats is compensated (Neumaier) since 3.12. */
    double total = 0, c = 0;
    const float *row = n->w3 + card * HIDDEN;
    for (int j = 0; j < HIDDEN; j++) {
        double x = h2[j] * row[j], t = total + x;
        c += fabs(total) >= fabs(x) ? (total - t) + x : (x - t) + total;
        total = t;
    }
    if (c && isfinite(c)) total += c;
    return total + n->b3[card];
}

static PyObject *scores(PyObject *self, PyObject *args) {
    PyObject *capsule, *x, *legal;
    if (!PyArg_ParseTuple(args, "OO!O", &capsule, &PyDict_Type, &x, &legal)) return NULL;
    Net *n = PyCapsule_GetPointer(capsule, "hnet");
    if (!n) return NULL;
    Py_ssize_t size = PyDict_Size(x);
    int *idx = malloc(sizeof(int) * (size + 1));
    double *val = malloc(sizeof(double) * (size + 1));
    if (!idx || !val) {
        free(idx), free(val);
        return PyErr_NoMemory();
    }
    PyObject *key, *value;
    Py_ssize_t pos = 0;
    int m = 0;
    while (PyDict_Next(x, &pos, &key, &value)) {
        int i = (int)PyLong_AsLong(key);
        double v = PyFloat_AsDouble(value);
        if (PyErr_Occurred()) {
            free(idx), free(val);
            return NULL;
        }
        int k = m++; /* insertion sort: a few dozen inputs */
        while (k > 0 && idx[k - 1] > i) idx[k] = idx[k - 1], val[k] = val[k - 1], k--;
        idx[k] = i, val[k] = v;
    }
    double h2[HIDDEN];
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
#define POINTS(c) ((c) == QUEEN ? 13 : SUIT_OF(c) == 2 ? 1 : 0)

/* Where each input group starts, from network_features (layout): */
enum { L_HAND, L_PLAYED, L_MY_PASSED, L_RECEIVED, L_TRICK, L_TRICK_COUNT, L_WINNING, L_VOIDS, L_TAKEN, L_BROKEN,
       L_FIRST, L_QUEEN_GONE, L_TRICK_NUMBER, L_DIRECTION, L_PHASE, L_HAS_POINTS, L_LEGAL, L_SCORE, L_PLACE, L_COUNT };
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

/* network_features.encode for this seat's play request, into x (dense, zero elsewhere). */
static void encode_play(const Table *t, int seat, Cards legal, double *x) {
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
    if (t->broken) put(x, at_[L_BROKEN], 1);
    if (t->tricks == 0) put(x, at_[L_FIRST], 1);
    if (seen & BIT(QUEEN)) put(x, at_[L_QUEEN_GONE], 1);
    put(x, at_[L_TRICK_NUMBER], (double)(t->tricks + 1));
    for (int c = 0; c < 52; c++)
        if (legal & BIT(c)) put(x, at_[L_LEGAL] + c, 1);
}

/* The network's card for this seat: the legal card of highest output, the first in DECK order among equals. */
static int choose(const Net *n, const Table *t, int seat, Cards legal) {
    double x[1024] = {0};
    int idx[1024];
    double val[1024];
    encode_play(t, seat, legal, x);
    int m = 0;
    for (int i = 0; i < 1024; i++)
        if (x[i] != 0) idx[m] = i, val[m++] = x[i];
    double h2[HIDDEN];
    hidden(n, m, idx, val, h2);
    int best = -1;
    double top = 0;
    for (int c = 0; c < 52; c++)
        if (legal & BIT(c)) {
            double v = output(n, h2, c);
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
 * card) -> (taken, calls).  hands, received: four masks, by seat 1-4; trick: the cards on the table, in order; seen: the
 * cards of finished tricks; voids: a mask of bits 4 * (seat - 1) + suit; taken: points by seat this deal; direction: 0-3
 * as network_features.DIRECTION; me: the seat deciding (1-4), who plays `card` now; passed: the cards it passed. */
static PyObject *playout(PyObject *self, PyObject *args) {
    PyObject *capsule, *hands, *trick, *taken, *totals, *received;
    Table t;
    unsigned long long seen, passed;
    unsigned long voids;
    int tricks, broken, leader, direction, me, card;
    if (!laid_out) {
        PyErr_SetString(PyExc_RuntimeError, "layout() first");
        return NULL;
    }
    if (!PyArg_ParseTuple(args, "OOiOKkOipOiiKOi", &capsule, &hands, &leader, &trick, &seen, &voids, &taken, &tricks,
                          &broken, &totals, &direction, &me, &passed, &received, &card))
        return NULL;
    Net *n = PyCapsule_GetPointer(capsule, "hnet");
    if (!n) return NULL;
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
    t.direction = direction, t.me = me - 1;
    int seat = me - 1, chosen = card, calls = 0;
    for (;;) {
        if (chosen < 0) {
            Cards legal = legal_of(&t, seat);
            if (!(legal & (legal - 1))) {
                chosen = __builtin_ctzll(legal);
            } else {
                chosen = choose(n, &t, seat, legal);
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
        t.tricks++;
        if (t.tricks == 13) break;
        t.leader = winner + 1, t.count = 0, seat = winner;
    }
    return Py_BuildValue("([iiii]i)", t.taken[0], t.taken[1], t.taken[2], t.taken[3], calls);
}

static PyMethodDef methods[] = {
    {"load", load, METH_VARARGS, "load(weights, inputs) -> a network"},
    {"scores", scores, METH_VARARGS, "scores(network, x, legal) -> the output for each legal card"},
    {"layout", layout, METH_VARARGS, "layout(offsets): where each input group starts"},
    {"playout", playout, METH_VARARGS, "playout(network, ...) -> (taken, calls): the rest of a deal"},
    {NULL, NULL, 0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_hnet", NULL, -1, methods};

PyMODINIT_FUNC PyInit__hnet(void) { return PyModule_Create(&module); }
