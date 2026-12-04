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

static PyObject *scores(PyObject *self, PyObject *args) {
    PyObject *capsule, *x, *legal;
    if (!PyArg_ParseTuple(args, "OO!O", &capsule, &PyDict_Type, &x, &legal)) return NULL;
    Net *n = PyCapsule_GetPointer(capsule, "hnet");
    if (!n) return NULL;
    double h1[HIDDEN], h2[HIDDEN], live[HIDDEN];
    int at[HIDDEN], m1 = 0;
    for (int j = 0; j < HIDDEN; j++) h1[j] = n->b1[j];
    PyObject *key, *value;
    Py_ssize_t pos = 0;
    while (PyDict_Next(x, &pos, &key, &value)) {
        long i = PyLong_AsLong(key);
        double v = PyFloat_AsDouble(value);
        if (PyErr_Occurred()) return NULL;
        if (i < 0 || i >= n->inputs || v == 0) continue;
        v *= n->scale[i]; /* As Python's value * SCALED.get(index, 1). */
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
    PyObject *seq = PySequence_Fast(legal, "legal must be a sequence");
    if (!seq) return NULL;
    Py_ssize_t m = PySequence_Fast_GET_SIZE(seq);
    PyObject *out = PyList_New(m);
    for (Py_ssize_t k = 0; out && k < m; k++) {
        long card = PyLong_AsLong(PySequence_Fast_GET_ITEM(seq, k));
        if (card < 0 || card >= OUTPUTS) {
            Py_DECREF(out);
            out = NULL;
            if (!PyErr_Occurred()) PyErr_SetString(PyExc_IndexError, "card index out of range");
            break;
        }
        /* As Python's sum(...) + bias, so the same double: sum() of floats is compensated (Neumaier) since 3.12. */
        double total = 0, c = 0;
        const float *row = n->w3 + card * HIDDEN;
        for (int j = 0; j < HIDDEN; j++) {
            double x = h2[j] * row[j], t = total + x;
            c += fabs(total) >= fabs(x) ? (total - t) + x : (x - t) + total;
            total = t;
        }
        if (c && isfinite(c)) total += c;
        PyList_SET_ITEM(out, k, PyFloat_FromDouble(total + n->b3[card]));
    }
    Py_DECREF(seq);
    return out;
}

static PyMethodDef methods[] = {
    {"load", load, METH_VARARGS, "load(weights, inputs) -> a network"},
    {"scores", scores, METH_VARARGS, "scores(network, x, legal) -> the output for each legal card"},
    {NULL, NULL, 0, NULL},
};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_hnet", NULL, -1, methods};

PyMODINIT_FUNC PyInit__hnet(void) { return PyModule_Create(&module); }
