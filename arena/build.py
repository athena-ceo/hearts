# Copyright (c) 2026 Athena Decision Systems SAS.
"""Build one of our players as a Hearts Bot Arena program: arena/out/<kind>.wasm.

    arena/build.sh expert            # from the repository, through the Docker image of arena/Dockerfile

It runs inside that image, under the image's native CPython, which is the version of the WASI one, so the bytecode it
freezes is the bytecode the program runs.  The program is CPython for wasm32-wasip1 with every module our player
imports frozen into it, the stdlib's and ours, and our package data (the network's weights, the Expert's rules) beside
them, because the arena gives a bot no files.  Our modules get a __file__ under /bundle/ and a loader that serves the
package data from the program, so pkgutil.get_data reads it there as it reads the files at home.
"""
import _imp
import argparse
import marshal
import modulefinder
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BACKEND = REPO / "backend"
CPYTHON = Path("/opt/cpython")
LIB = CPYTHON / "Lib"
WASI = CPYTHON / "cross-build" / "wasm32-wasip1"
SDK = Path(os.environ.get("WASI_SDK_PATH", "/opt/wasi-sdk"))
OUT = REPO / "arena" / "out"
OURS = ("hearts", "rulebook")
# The package data the players read, as pyproject.toml lists it.
DATA = ["hearts/players/data/*", "hearts/players/expert/*.rules"]
# What starting the interpreter imports before _arena_main runs, and isn't frozen into CPython already.
STARTUP = ["encodings", "encodings.aliases", "encodings.utf_8", "encodings.latin_1", "encodings.ascii"]
# Imported only where they are absent or unused here: numpy (the network computes in plain Python without it).
EXCLUDES = ["numpy", "fastapi", "uvicorn", "starlette", "pydantic", "tkinter", "_tkinter", "test", "unittest",
            "pydoc", "doctest", "pdb", "ssl", "_ssl", "sqlite3", "ctypes", "_ctypes", "zlib", "bz2", "lzma"]

BOOTSTRAP = '''\
import sys
import _imp
from _frozen_importlib import ModuleSpec

OURS = {ours!r}


class Bundle:
    """Our modules, each with a __file__ under /bundle/, so that pkgutil.get_data finds their data in the program."""

    @classmethod
    def find_spec(cls, name, path=None, target=None):
        entry = OURS.get(name)
        if entry is None:
            return None
        origin, package = entry
        spec = ModuleSpec(name, cls, origin=origin, is_package=package)
        if package:
            spec.submodule_search_locations = [origin.rpartition("/")[0]]
        spec.has_location = True
        return spec

    @staticmethod
    def create_module(spec):
        return None

    @staticmethod
    def exec_module(module):
        exec(_imp.get_frozen_object(module.__name__), module.__dict__)

    @staticmethod
    def get_data(path):
        import _arena_files
        try:
            return _arena_files.FILES[path]
        except KeyError:
            raise FileNotFoundError(path) from None


sys.meta_path.insert(0, Bundle)
from hearts.arena import main
main({kind!r})
'''


def modules_for(entry_source):
    """{name: (path, is_package)} of every module the entry imports, ours and the stdlib's, found statically."""
    entry = OUT / "_entry.py"
    entry.write_text(entry_source)
    finder = modulefinder.ModuleFinder(path=[str(BACKEND), str(LIB)], excludes=EXCLUDES)
    finder.run_script(str(entry))
    found = {}
    for name, module in finder.modules.items():
        path = module.__file__
        if name == "__main__" or not path or not path.endswith(".py"):
            continue  # Built into the interpreter, or the entry itself.
        found[name] = (Path(path), module.__path__ is not None)
    for name in STARTUP:
        path = LIB / (name.replace(".", "/") + ("/__init__.py" if name == "encodings" else ".py"))
        found.setdefault(name, (path, name == "encodings"))
    already = set(_imp._frozen_module_names())
    return {n: v for n, v in found.items() if n not in already or n.split(".")[0] in OURS}


def is_ours(name):
    return name.split(".")[0] in OURS


def code_of(path, name):
    filename = f"/bundle/{path.relative_to(BACKEND)}" if is_ours(name) else f"<frozen {name}>"
    return marshal.dumps(compile(path.read_bytes(), filename, "exec", dont_inherit=True))


def data_files():
    files = {}
    for pattern in DATA:
        for path in sorted(BACKEND.glob(pattern)):
            if path.is_file():
                files[f"/bundle/{path.relative_to(BACKEND)}"] = path.read_bytes()
    return files


def c_bytes(name, data):
    rows = (", ".join(str(b) for b in data[i:i + 32]) for i in range(0, len(data), 32))
    return f"static const unsigned char {name}[] = {{\n" + ",\n".join(rows) + "\n};\n"


def frozen_c(entries):
    """C for the frozen table: entries are (name, marshalled code, is_package)."""
    parts = ["#include <Python.h>\n"]
    for i, (_, code, _) in enumerate(entries):
        parts.append(c_bytes(f"M{i}", code))
    parts.append("const struct _frozen arena_frozen[] = {\n")
    for i, (name, _, package) in enumerate(entries):
        parts.append(f'    {{"{name}", M{i}, (int)sizeof(M{i}), {int(package)}}},\n')
    parts.append("    {0, 0, 0, 0}\n};\n")
    return "".join(parts)


def run(*command):
    subprocess.run([str(c) for c in command], check=True)


def link_flags():
    """The libraries CPython's own python.wasm links with, from its Makefile."""
    libs = ["-ldl", "-lwasi-emulated-signal", "-lwasi-emulated-getpid", "-lwasi-emulated-process-clocks", "-lm"]
    archives = sorted(str(p) for p in [*WASI.glob("Modules/_decimal/libmpdec/libmpdec.a"), *WASI.glob("Modules/_hacl/*.a"),
                                       *WASI.glob("Modules/expat/libexpat.a")])
    return libs + archives


def build(kind, name):
    OUT.mkdir(exist_ok=True)
    work = OUT / f"{name}.build"
    work.mkdir(exist_ok=True)
    found = modules_for(f"import hearts.arena\nimport hearts.players\nmain = {kind!r}\n")
    ours = {n: (f"/bundle/{p.relative_to(BACKEND)}", pkg) for n, (p, pkg) in found.items() if is_ours(n)}
    bootstrap = BOOTSTRAP.format(ours=ours, kind=kind)
    entries = [(n, code_of(p, n), pkg) for n, (p, pkg) in sorted(found.items())]
    entries.append(("_arena_main", marshal.dumps(compile(bootstrap, "<frozen _arena_main>", "exec")), False))
    files = data_files()
    entries.append(("_arena_files", marshal.dumps(compile(f"FILES = {files!r}\n", "<frozen _arena_files>", "exec")),
                    False))
    (work / "frozen.c").write_text(frozen_c(entries))

    clang = SDK / "bin" / "clang"
    includes = ["-I", CPYTHON / "Include", "-I", CPYTHON / "Include" / "internal", "-I", WASI]
    flags = ["--target=wasm32-wasip1", "-O2", *includes]
    run(clang, *flags, "-c", REPO / "arena" / "main.c", "-o", work / "main.o")
    run(clang, *flags, "-c", work / "frozen.c", "-o", work / "frozen.o")
    raw = work / f"{name}.raw.wasm"
    run(clang, "--target=wasm32-wasip1", "-z", "stack-size=16777216", "-Wl,--stack-first",
        "-Wl,--initial-memory=41943040", "-o", raw, work / "main.o", work / "frozen.o", WASI / "libpython3.14.a",
        *link_flags())
    out = OUT / f"{name}.wasm"
    run("wasm-opt", "-Oz", "--strip-debug", "--strip-producers", "--enable-bulk-memory", "--enable-sign-ext",
        "--enable-nontrapping-float-to-int", "--enable-mutable-globals", raw, "-o", out)
    code = sum(len(c) for _, c, _ in entries)
    print(f"{out.relative_to(REPO)}: {out.stat().st_size:,} bytes; {len(entries)} modules, {code:,} bytes of them; "
          f"{sum(len(b) for b in files.values()):,} bytes of data")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kind", help="the player: expert, network, conservative or clown")
    parser.add_argument("--name", help="the program's file name (default: the kind)")
    args = parser.parse_args()
    build(args.kind, args.name or args.kind)


if __name__ == "__main__":
    sys.exit(main())
