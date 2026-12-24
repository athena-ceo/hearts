/* Copyright (c) 2026 Athena Decision Systems SAS.
 * _hcost: the small networks behind Chimera's forecasts (hearts/players/chimera/costs.py), for our arena programs.  Two
 * layers of ReLU and a linear one, in double precision and in the order of costs.py's plain Python, so that both give the
 * same doubles (tests/test_costs.py).  Kept apart from hnet.c, whose networks choose cards. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>

typedef struct {
    int size[4];  /* inputs, first layer, second layer, outputs */
    float *w[3], *b[3];  /* each layer's weights by columns (a row of its units for each input), its biases */
} Costs;

static void costs_free(PyObject *capsule) {
    Costs *n = PyCapsule_GetPointer(capsule, "hcost");
    if (n) free(n->w[0]), free(n);
}

/* load(floats, (inputs, first, second, outputs)): the file's floats, each layer's weights by rows, then its biases. */
static PyObject *load(PyObject *self, PyObject *args) {
    Py_buffer view;
    int s[4];
    if (!PyArg_ParseTuple(args, "y*(iiii)", &view, s, s + 1, s + 2, s + 3)) return NULL;
    Py_ssize_t want = 0;
    for (int k = 0; k < 3; k++) want += (Py_ssize_t)s[k + 1] * (s[k] + 1);
    if (s[0] < 1 || s[1] < 1 || s[2] < 1 || s[3] < 1 || view.len != want * (Py_ssize_t)sizeof(float)) {
        PyBuffer_Release(&view);
        PyErr_SetString(PyExc_ValueError, "unexpected size for the network");
        return NULL;
    }
    Costs *n = calloc(1, sizeof(Costs));
    float *to = malloc(view.len);
    if (!n || !to) {
        free(n), free(to);
        PyBuffer_Release(&view);
        return PyErr_NoMemory();
    }
    const float *from = view.buf;
    for (int k = 0; k < 3; k++) {
        int in = s[k], out = s[k + 1];
        n->w[k] = to, n->b[k] = to + (Py_ssize_t)in * out;
        for (int i = 0; i < in; i++)
            for (int j = 0; j < out; j++) n->w[k][(Py_ssize_t)i * out + j] = from[(Py_ssize_t)j * in + i];
        memcpy(n->b[k], from + (Py_ssize_t)in * out, sizeof(float) * out);
        to += (Py_ssize_t)out * (in + 1), from += (Py_ssize_t)out * (in + 1);
    }
    memcpy(n->size, s, sizeof(s));
    PyBuffer_Release(&view);
    return PyCapsule_New(n, "hcost", costs_free);
}

/* outputs(network, places, values): every output, for these inputs (the others are zero). */
static PyObject *outputs(PyObject *self, PyObject *args) {
    PyObject *capsule, *places, *values;
    if (!PyArg_ParseTuple(args, "OO!O!", &capsule, &PyList_Type, &places, &PyList_Type, &values)) return NULL;
    Costs *n = PyCapsule_GetPointer(capsule, "hcost");
    if (!n) return NULL;
    Py_ssize_t count = PyList_GET_SIZE(places);
    if (count != PyList_GET_SIZE(values)) {
        PyErr_SetString(PyExc_ValueError, "one value per place");
        return NULL;
    }
    double *all = malloc(sizeof(double) * (n->size[1] + n->size[2] + n->size[3])), *layer = all, *before = NULL;
    if (!all) return PyErr_NoMemory();
    for (int k = 0; k < 3; k++) {
        int out = n->size[k + 1];
        for (int j = 0; j < out; j++) layer[j] = n->b[k][j];
        Py_ssize_t inputs = k ? n->size[k] : count;
        for (Py_ssize_t i = 0; i < inputs; i++) {
            long place = k ? (long)i : PyLong_AsLong(PyList_GET_ITEM(places, i));
            double v = k ? before[i] : PyFloat_AsDouble(PyList_GET_ITEM(values, i));
            if (!k && (PyErr_Occurred() || place < 0 || place >= n->size[0])) {
                if (!PyErr_Occurred()) PyErr_SetString(PyExc_IndexError, "input out of range");
                free(all);
                return NULL;
            }
            if (k && !(v > 0)) continue;
            const float *w = n->w[k] + (Py_ssize_t)place * out;
            for (int j = 0; j < out; j++) layer[j] += v * w[j];
        }
        before = layer, layer += out;
    }
    PyObject *found = PyList_New(n->size[3]);
    for (int j = 0; found && j < n->size[3]; j++) PyList_SET_ITEM(found, j, PyFloat_FromDouble(before[j]));
    free(all);
    return found;
}

static PyMethodDef methods[] = {
    {"load", load, METH_VARARGS, "load(floats, sizes) -> a network"},
    {"outputs", outputs, METH_VARARGS, "outputs(network, places, values) -> its outputs"},
    {NULL, NULL, 0, NULL},
};
static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "_hcost", NULL, -1, methods};
PyMODINIT_FUNC PyInit__hcost(void) { return PyModule_Create(&module); }
