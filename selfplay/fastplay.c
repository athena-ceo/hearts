/* Copyright (c) 2026 Athena Decision Systems SAS.
 *
 * _fastplay: whole games between networks, in C, for selfplay/train_fast.py: the games of selfplay/hearts_sim.py and the
 * decisions of train.py's NetPlayer, some fifty times faster.  The network's inputs, the legal cards and the arithmetic
 * are the arena programs' own (arena/hnet.c, included whole).  selfplay/test_fastplay.py replays its games through
 * hearts.game and network_features and holds every recorded decision to them.
 *
 *   setup(offsets, selected)   where each input group starts (search.LAYOUT), and the SELECTED group
 *   play(nets, reads, seats, value, games, seed, rules, options) -> see play() below
 */
#define PyInit__hnet unused_PyInit__hnet
#include "../arena/hnet.c"
#undef PyInit__hnet

#define WIDEST 1024
static int selected_at = -1;

typedef struct { uint64_t s; } Rng;
static uint64_t rnd(Rng *r) { /* splitmix64 */
    uint64_t z = (r->s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static int under(Rng *r, int n) { return (int)(rnd(r) % (uint64_t)n); }
static double share(Rng *r) { return (double)(rnd(r) >> 11) * 0x1p-53; }

typedef struct {
    const Net *net;
    int reads; /* whether it reads the jack of diamonds' score */
} Player;

/* What one learning seat decided in one game, in order. */
typedef struct {
    short *obs;
    signed char *actions;
    float *logps, *values, *rewards;
    int count, room;
    float pending;
} Record;

typedef struct {
    int width, count, room;
    short *obs;
    signed char *actions;
    float *logps, *advantages, *returns;
} Out;

typedef struct { int moon_self, jack; double lambda, bonus, scale; int greedy, end; } Rules;

static void *more(void *p, size_t bytes) {
    void *q = realloc(p, bytes);
    if (!q) abort();
    return q;
}

static void pay(Record *r, float reward) {
    if (r->count) r->rewards[r->count - 1] += reward;
    else r->pending += reward;
}

/* One decision of this player on the inputs x: a legal card, sampled, or the best when greedy; recorded if `r`. */
static int decide(const Player *p, const Net *value, const double *x, Cards legal, Rng *rng, int greedy, Record *r) {
    int idx[WIDEST], m = 0, cards[52], n = 0, at = 0;
    double val[WIDEST], shares[52], total = 0;
    float h2[MAX_HIDDEN], out[52], top = 0;
    for (int i = 0; i < p->net->inputs; i++)
        if (x[i] != 0) idx[m] = i, val[m++] = x[i];
    hidden32(p->net, m, idx, val, h2);
    for (Cards l = legal; l; l &= l - 1) {
        int c = __builtin_ctzll(l);
        out[n] = output32(p->net, h2, c);
        if (!n || out[n] > top) top = out[n], at = n;
        cards[n++] = c;
    }
    if (greedy) return cards[at];
    for (int k = 0; k < n; k++) total += shares[k] = exp((double)out[k] - top);
    double draw = share(rng) * total;
    for (at = 0; at < n - 1 && draw >= shares[at]; at++) draw -= shares[at];
    if (r) {
        int w = value->inputs;
        if (r->count == r->room) {
            r->room = r->room ? 2 * r->room : 512;
            r->obs = more(r->obs, sizeof(short) * w * r->room), r->actions = more(r->actions, r->room);
            r->logps = more(r->logps, sizeof(float) * r->room), r->values = more(r->values, sizeof(float) * r->room);
            r->rewards = more(r->rewards, sizeof(float) * r->room);
        }
        for (int i = 0; i < w; i++) r->obs[(size_t)r->count * w + i] = (short)x[i];
        hidden32(value, m, idx, val, h2);
        r->actions[r->count] = (signed char)cards[at];
        r->logps[r->count] = (float)log(shares[at] / total + 1e-12);
        r->values[r->count] = output32(value, h2, 0);
        r->rewards[r->count++] = r->pending;
        r->pending = 0;
    }
    return cards[at];
}

/* network_features.encode for a pass request: `picked` are the cards chosen so far. */
static void encode_pass(const Table *t, int seat, Cards picked, double *x) {
    int place = 0;
    for (int c = 0; c < 52; c++) {
        if (t->hands[seat] & BIT(c)) x[at_[L_HAND] + c] = 1;
        if (picked & BIT(c)) x[selected_at + c] = 1;
        if (t->hands[seat] & ~picked & BIT(c)) x[at_[L_LEGAL] + c] = 1;
    }
    x[at_[L_DIRECTION] + t->direction] = 1;
    for (int i = 0; i < 4; i++) {
        if (t->totals[i]) x[at_[L_SCORE] + (i - seat + 4) % 4] = (double)t->totals[i];
        place += t->totals[i] < t->totals[seat];
    }
    x[at_[L_PLACE] + place] = 1;
    x[at_[L_PHASE] + popcount(picked)] = 1;
}

static double margin(const double *s, int seat) {
    return s[seat] - (s[0] + s[1] + s[2] + s[3] - s[seat]) / 3;
}

/* One deal, the scores into got; learners[s] is seat s's record, or NULL.  log: 52 cards in the order played after the
 * four passes (12 cards), or NULL. */
static void play_deal(const Player *seats, const Net *value, Table *t, Rng *rng, const Rules *rules, Record **learners,
                      double *got, signed char *log) {
    Cards passed[4] = {0}, received[4] = {0};
    double potential[4] = {0};
    int n = 0;
    if (t->direction < 3)
        for (int s = 0; s < 4; s++)
            for (int k = 0; k < 3; k++) {
                double x[WIDEST] = {0};
                encode_pass(t, s, passed[s], x);
                int c = decide(&seats[s], value, x, t->hands[s] & ~passed[s], rng, rules->greedy, learners[s]);
                passed[s] |= BIT(c);
                if (log) log[n++] = (signed char)c;
            }
    for (int s = 0; s < 4 && t->direction < 3; s++) received[(s + 1 + t->direction) % 4] = passed[s];
    for (int s = 0; s < 4; s++) t->hands[s] = (t->hands[s] & ~passed[s]) | received[s], t->received[s] = received[s];
    int seat = 0;
    for (int s = 0; s < 4; s++)
        if (t->hands[s] & 1) seat = s;
    t->leader = seat + 1;
    while (t->tricks < 13) {
        Cards legal = legal_of(t, seat);
        int c = __builtin_ctzll(legal);
        if (legal & (legal - 1)) {
            double x[WIDEST] = {0};
            t->me = seat, t->mine_passed = passed[seat], t->jack_scores = seats[seat].reads ? rules->jack : 0;
            encode_play(seats[seat].net, t, seat, legal, x);
            c = decide(&seats[seat], value, x, legal, rng, rules->greedy, learners[seat]);
        }
        if (log) log[n++] = (signed char)c;
        t->hands[seat] &= ~BIT(c);
        t->cards[t->count++] = c;
        if (SUIT_OF(c) == 2) t->broken = 1;
        if (t->count < 4) {
            seat = (seat + 1) % 4;
            continue;
        }
        int suit = SUIT_OF(t->cards[0]), best = 0, worth = 0;
        for (int i = 0; i < 4; i++) {
            int card = t->cards[i];
            t->seen |= BIT(card);
            worth += POINTS(card);
            if (SUIT_OF(card) != suit) t->voids[(t->leader - 1 + i) % 4][suit] = 1;
            else if (card > t->cards[best]) best = i;
        }
        int winner = (t->leader - 1 + best) % 4;
        for (int i = 0; i < 4; i++)
            if (t->cards[i] == JACK) t->jack = winner + 1;
        t->taken[winner] += worth, t->tricks++, t->leader = winner + 1, t->count = 0, seat = winner;
        double so_far[4];
        for (int s = 0; s < 4; s++) so_far[s] = t->taken[s] + (t->jack == s + 1 ? rules->jack : 0);
        for (int s = 0; s < 4; s++)
            if (learners[s]) { /* the margin, as it goes */
                double now = -margin(so_far, s) / 26;
                pay(learners[s], (float)(now - potential[s]));
                potential[s] = now;
            }
    }
    int shooter = -1;
    for (int s = 0; s < 4; s++)
        if (t->taken[s] == 26) shooter = s;
    for (int s = 0; s < 4; s++) {
        got[s] = shooter < 0 ? t->taken[s] : rules->moon_self ? (s == shooter ? -26 : 0) : (s == shooter ? 0 : 26);
        if (t->jack == s + 1) got[s] += rules->jack;
    }
    for (int s = 0; s < 4; s++)
        if (learners[s]) pay(learners[s], (float)(-margin(got, s) / 26 - potential[s]));
}

static int first_of(const long *totals) { /* the seat with a unique lowest total, or -1 */
    int low = 0, count = 0;
    for (int s = 1; s < 4; s++)
        if (totals[s] < totals[low]) low = s;
    for (int s = 0; s < 4; s++) count += totals[s] == totals[low];
    return count == 1 ? low : -1;
}

static void close_record(Record *r, Out *out, double lambda) {
    int w = out->width, n = r->count;
    if (out->count + n > out->room) {
        out->room = 2 * out->room + n;
        out->obs = more(out->obs, sizeof(short) * w * out->room), out->actions = more(out->actions, out->room);
        out->logps = more(out->logps, sizeof(float) * out->room);
        out->advantages = more(out->advantages, sizeof(float) * out->room);
        out->returns = more(out->returns, sizeof(float) * out->room);
    }
    memcpy(out->obs + (size_t)out->count * w, r->obs, sizeof(short) * w * n);
    memcpy(out->actions + out->count, r->actions, n);
    memcpy(out->logps + out->count, r->logps, sizeof(float) * n);
    double running = 0;
    for (int k = n - 1; k >= 0; k--) {
        running = r->rewards[k] + (k + 1 < n ? r->values[k + 1] : 0) - r->values[k] + lambda * running;
        out->advantages[out->count + k] = (float)running;
        out->returns[out->count + k] = (float)(running + r->values[k]);
    }
    out->count += n, r->count = 0, r->pending = 0;
}

/* play(nets, reads, seats, learn, value, seed, totals, numbers, moon_self, jack, bonus, greedy, keep_log)
 *   nets: networks (hnet load), reads: for each, whether it reads the jack; seats: 4 net indices for each game; learn: a
 *   mask of learning seats for each game; value: a network whose output 0 is a position's value, or None; totals: 4
 *   starting totals for each game; numbers: the deal number each game starts at.
 * -> (first places by game: the seat 0-3; final totals; (obs int16, actions int8, logps, advantages, returns float32) as
 *    bytes; log: for each deal, (hands, direction, totals, cards passed and played, scores) if keep_log) */
static PyObject *play(PyObject *self, PyObject *args) {
    PyObject *nets_, *value_, *log = NULL;
    Py_buffer reads, seats, learn, starts, numbers;
    unsigned long long seed;
    int keep_log;
    Rules rules = {.lambda = 0.95};
    if (!PyArg_ParseTuple(args, "Oy*y*y*OKy*y*iidii", &nets_, &reads, &seats, &learn, &value_, &seed, &starts, &numbers,
                          &rules.moon_self, &rules.jack, &rules.bonus, &rules.greedy, &keep_log))
        return NULL;
    int games = (int)learn.len, count = (int)PySequence_Size(nets_);
    Player *who = calloc(count, sizeof *who);
    const Net *value = NULL;
    PyObject *result = NULL;
    if (seats.len != 4 * games || starts.len != (Py_ssize_t)(4 * games * sizeof(int)) ||
        numbers.len != (Py_ssize_t)(games * sizeof(int)) || reads.len != count || selected_at < 0) {
        PyErr_SetString(PyExc_ValueError, "sizes that disagree, or setup() not called");
        goto done;
    }
    for (int i = 0; i < count; i++) {
        PyObject *item = PySequence_GetItem(nets_, i);
        who[i].net = PyCapsule_GetPointer(item, "hnet"), who[i].reads = ((char *)reads.buf)[i];
        Py_XDECREF(item); /* the caller's list keeps it */
        if (!who[i].net) goto done;
    }
    if (value_ != Py_None && !(value = PyCapsule_GetPointer(value_, "hnet"))) goto done;
    Out out = {.width = value ? value->inputs : 0};
    signed char *winners = malloc(games + 1);
    int *finals = malloc(sizeof(int) * 4 * (games + 1));
    if (keep_log) log = PyList_New(0);
    PyThreadState *saved = keep_log ? NULL : PyEval_SaveThread();
    Rng rng = {seed};
    Record records[4];
    memset(records, 0, sizeof records);
    for (int g = 0; g < games; g++) {
        Player at[4];
        Record *learners[4];
        long totals[4];
        int number = ((int *)numbers.buf)[g], first;
        for (int s = 0; s < 4; s++) {
            at[s] = who[((unsigned char *)seats.buf)[4 * g + s]];
            learners[s] = value && (((unsigned char *)learn.buf)[g] >> s & 1) ? &records[s] : NULL;
            totals[s] = ((int *)starts.buf)[4 * g + s];
        }
        for (;; number++) {
            Table t;
            int deck[52];
            double got[4];
            signed char moves[64] = {0};
            memset(&t, 0, sizeof t);
            for (int i = 0; i < 52; i++) deck[i] = i;
            for (int i = 51; i > 0; i--) {
                int j = under(&rng, i + 1), c = deck[i];
                deck[i] = deck[j], deck[j] = c;
            }
            for (int i = 0; i < 52; i++) t.hands[i / 13] |= BIT(deck[i]);
            Cards dealt[4] = {t.hands[0], t.hands[1], t.hands[2], t.hands[3]};
            /* Left, Right, Across, none by deal number; 0 Left, 1 Across, 2 Right, 3 none as the network reads it. */
            t.direction = (int[]){0, 2, 1, 3}[(number - 1) % 4];
            for (int s = 0; s < 4; s++) t.totals[s] = totals[s];
            play_deal(at, value, &t, &rng, &rules, learners, got, keep_log ? moves : NULL);
            if (keep_log) {
                PyObject *row = Py_BuildValue("((KKKK)i(llll)y#(dddd))", dealt[0], dealt[1], dealt[2], dealt[3],
                                              t.direction, totals[0], totals[1], totals[2], totals[3], (char *)moves,
                                              (Py_ssize_t)(t.direction < 3 ? 64 : 52), got[0], got[1], got[2], got[3]);
                if (row) PyList_Append(log, row), Py_DECREF(row);
            }
            long top = -1000;
            for (int s = 0; s < 4; s++) {
                totals[s] += (long)got[s];
                if (totals[s] > top) top = totals[s];
            }
            first = first_of(totals);
            if (top >= 100 && first >= 0) break;
        }
        winners[g] = (signed char)first;
        for (int s = 0; s < 4; s++) {
            finals[4 * g + s] = (int)totals[s];
            if (!learners[s]) continue;
            if (s == first) pay(learners[s], (float)rules.bonus);
            if (learners[s]->count) close_record(learners[s], &out, rules.lambda);
            else learners[s]->pending = 0;
        }
    }
    for (int s = 0; s < 4; s++)
        free(records[s].obs), free(records[s].actions), free(records[s].logps), free(records[s].values),
            free(records[s].rewards);
    if (saved) PyEval_RestoreThread(saved);
    Py_ssize_t n = out.count, f = sizeof(float);
    if (!log) log = Py_NewRef(Py_None);
    result = Py_BuildValue("(y#y#(y#y#y#y#y#)O)", (char *)winners, (Py_ssize_t)games, (char *)finals,
                           (Py_ssize_t)(16 * games), (char *)out.obs, (Py_ssize_t)(n * out.width * sizeof(short)),
                           (char *)out.actions, n, (char *)out.logps, n * f, (char *)out.advantages, n * f,
                           (char *)out.returns, n * f, log);
    Py_DECREF(log);
    free(winners), free(finals), free(out.obs), free(out.actions), free(out.logps), free(out.advantages), free(out.returns);
done:
    free(who);
    PyBuffer_Release(&reads), PyBuffer_Release(&seats), PyBuffer_Release(&learn), PyBuffer_Release(&starts);
    PyBuffer_Release(&numbers);
    return result;
}

static PyObject *setup(PyObject *self, PyObject *args) {
    PyObject *offsets;
    if (!PyArg_ParseTuple(args, "Oi", &offsets, &selected_at)) return NULL;
    PyObject *one = PyTuple_Pack(1, offsets), *done = one ? layout(self, one) : NULL;
    Py_XDECREF(one);
    return done;
}

static PyMethodDef fast_methods[] = {
    {"setup", setup, METH_VARARGS, "setup(offsets, selected): where the network's inputs are"},
    {"load", load, METH_VARARGS, "load(weights, inputs, scale, hidden) -> a network"},
    {"play", play, METH_VARARGS, "play(...): whole games between networks"},
    {NULL, NULL, 0, NULL},
};
static struct PyModuleDef fast_module = {PyModuleDef_HEAD_INIT, "_fastplay", NULL, -1, fast_methods};
PyMODINIT_FUNC PyInit__fastplay(void) { return PyModule_Create(&fast_module); }
