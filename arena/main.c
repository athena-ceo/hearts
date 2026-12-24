/* Copyright (c) 2026 Athena Decision Systems SAS.
 *
 * The entry point of a Hearts Bot Arena program: CPython, started with no files to read, runs the frozen module
 * _arena_main, which build.py writes for one of our players.  Every Python module the bot needs is frozen into the
 * program (arena_frozen, also written by build.py), the stdlib's as well as ours, because the arena gives a bot no
 * filesystem.
 */
#include <Python.h>

extern const struct _frozen arena_frozen[];
extern PyObject *PyInit__hnet(void); /* hnet.c: the network's arithmetic, for players/network.py */
extern PyObject *PyInit__hrules(void); /* hrules.c: Expert v3's play-outs, for players/expert/playout.py */
extern PyObject *PyInit__hcost(void); /* hcost.c: Chimera's forecasts, for players/chimera/costs.py */

static int fail(PyStatus status) {
    if (PyStatus_IsExit(status)) return status.exitcode;
    Py_ExitStatusException(status);
    return 1;
}

int main(int argc, char **argv) {
    PyImport_FrozenModules = arena_frozen;
    if (PyImport_AppendInittab("_hnet", PyInit__hnet) < 0) return 1;
    if (PyImport_AppendInittab("_hrules", PyInit__hrules) < 0) return 1;
    if (PyImport_AppendInittab("_hcost", PyInit__hcost) < 0) return 1;

    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);
    config.site_import = 0;
    config.use_frozen_modules = 1;
    config.write_bytecode = 0;
    config.install_signal_handlers = 0;
    config.use_hash_seed = 1;          /* As the arena replays games exactly, so does the interpreter. */
    config.hash_seed = 0;
    config.module_search_paths_set = 1; /* None: everything is frozen. */
    config.pathconfig_warnings = 0;

    PyStatus status = PyConfig_SetString(&config, &config.program_name, L"hearts");
    if (!PyStatus_Exception(status)) status = PyConfig_SetString(&config, &config.home, L"/");
    if (!PyStatus_Exception(status)) status = PyConfig_SetString(&config, &config.stdio_encoding, L"utf-8");
    if (!PyStatus_Exception(status)) status = PyConfig_SetString(&config, &config.stdio_errors, L"strict");
    if (!PyStatus_Exception(status)) status = Py_InitializeFromConfig(&config);
    PyConfig_Clear(&config);
    if (PyStatus_Exception(status)) return fail(status);

    PyObject *module = PyImport_ImportModule("_arena_main");
    if (module == NULL) {
        PyErr_Print();
        return 1;
    }
    Py_DECREF(module);
    return 0;
}
