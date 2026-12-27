# Copyright (c) 2026 Athena Decision Systems SAS.
"""Build one of our players as a Hearts Bot Arena program: arena/out/<kind>.wasm.

    arena/build.sh expert            # from the repository, through the Docker image of arena/Dockerfile

It runs inside that image, under the image's native CPython, which is the version of the WASI one, so the bytecode it
freezes is the bytecode the program runs.  The program is CPython for wasm32-wasip1 with every module our player
loads frozen into it, the stdlib's and ours, and our package data (the network's weights, the Expert's rules) beside
them, because the arena gives a bot no files.  Our modules get a __file__ under /bundle/ and a loader that serves the
package data from the program, so pkgutil.get_data reads it there as it reads the files at home.
"""
import _imp
import argparse
import marshal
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
DATA = ["hearts/players/data/*", "hearts/players/expert/*.rules", "hearts/players/chimera/*.rules"]
# What starting the interpreter imports before _arena_main runs, and isn't frozen into CPython already.
STARTUP = ["encodings", "encodings.aliases", "encodings.utf_8", "encodings.latin_1", "encodings.ascii"]


BOOTSTRAP = '''\
import sys
import _imp
from _frozen_importlib import ModuleSpec

OURS = {ours!r}
FILES = {files!r}  # each a frozen expression, its bytes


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
        """The file's bytes, read from the program each time and kept by nobody but the caller: together the network files
        would hold a tenth of the arena's 64 MiB for the whole game (2026-12-22)."""
        if path not in FILES:
            raise FileNotFoundError(path)
        return eval(_imp.get_frozen_object(FILES[path]))


sys.meta_path.insert(0, Bundle)
from hearts.arena import main
main({kind!r})
'''


TRACE = """\
import sys
sys.path[:0] = [{backend!r}, {tests!r}]
from arena_referee import play_both
from hearts.players import BOT_KINDS, EXPERIMENTS, belief, search
from hearts.players import expert
_init = search.Search.__init__
def small(self, *args, **kwargs):  # the same code paths with a few play-outs: in plain Python a full budget takes hours
    _init(self, *args, **kwargs)
    self.per_move, self.per_deal = min(self.per_move, 40), min(self.per_deal, 200)
search.Search.__init__ = small
_guesses, belief.guesses = belief.guesses, lambda inference, chances, count, seed: _guesses(inference, chances, 3, seed) * count
belief.BeliefNet.chances = lambda self, *seen: [1 / 3] * 156
for rules in (getattr(expert, name) for name in expert.__all__ if name.startswith("RULES_V")):
    if "ImaginedHands" in rules.parameters:  # the rule sets that look ahead
        rules.parameters.update(ImaginedHands=2, ExactTricks=2, PassFirstDeals=1, PassFirstKept=2, PassSecondDeals=1,
                                PassLastDeals=1)
kinds = sorted(BOT_KINDS)
for kind in kinds + sorted(EXPERIMENTS):
    for others in ([kind] * 3, [k for k in kinds if k != kind][:3]):
        play_both([kind] + others, 1)
import hearts.arena
for name, module in sorted(sys.modules.items()):
    path = getattr(module, "__file__", None)
    if path and path.endswith(".py"):
        print(name, path, int(hasattr(module, "__path__")))
"""


def modules_for():
    """{name: (path, is_package)} of every Python module our players load in whole games, each kind at a table of its
    own kind and at a mixed one, as arena/check.py plays them, plus what starting the interpreter needs.  Traced, not
    found statically: following every import statement packs in much of the stdlib (email, tarfile, urllib...) for
    nothing.  Everything loaded counts, what this interpreter loaded before the games too (the program starts with
    none of it, linecache for one), and the referee's own imports, which cost little."""
    script = TRACE.format(backend=str(BACKEND), tests=str(BACKEND / "tests"))
    lines = subprocess.run([sys.executable, "-I", "-S", "-c", script], check=True, stdout=subprocess.PIPE, text=True).stdout
    found = {}
    for line in lines.splitlines():
        name, path, package = line.split()
        path = Path(path)
        if is_ours(name) or path.is_relative_to(LIB):
            found[name] = (path, package == "1")
    for name in STARTUP:
        path = LIB / (name.replace(".", "/") + ("/__init__.py" if name == "encodings" else ".py"))
        found.setdefault(name, (path, name == "encodings"))
    already = set(_imp._frozen_module_names())
    return {n: v for n, v in found.items() if n not in already or is_ours(n)}


def is_ours(name):
    return name.split(".")[0] in OURS


def code_of(path, name):
    filename = f"/bundle/{path.relative_to(BACKEND)}" if is_ours(name) else f"<frozen {name}>"
    return marshal.dumps(compile(path.read_bytes(), filename, "exec", dont_inherit=True))


NETWORKS = """\
import pkgutil, sys
sys.path[:0] = [{backend!r}]
from hearts.players import make_bot
read = []
get_data = pkgutil.get_data
def recorded(package, name):
    read.append(name.rpartition("/")[2])
    return get_data(package, name)
pkgutil.get_data = recorded
bot = make_bot({kind!r})
read += [*getattr(bot, "files", ()), *filter(None, [getattr(bot, "first", None)])]  # what it reads only when a game needs it
print(*read)
"""


def networks_for(kind):
    """The network files a player of this kind reads: a program carries only those (each network is about a
    megabyte, and a smaller module uploads more reliably)."""
    script = NETWORKS.format(backend=str(BACKEND), kind=kind)
    return set(subprocess.run([sys.executable, "-I", "-S", "-c", script], check=True, capture_output=True,
                              text=True).stdout.split())


def data_files(kind):
    networks = networks_for(kind)
    files = {}
    for pattern in DATA:
        for path in sorted(BACKEND.glob(pattern)):
            if path.is_file() and (not path.name.startswith(("HEARTSNET", "BELIEF", "CHIMERA-", "RIVAL-")) or path.name in networks):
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
    found = modules_for()
    ours = {n: (f"/bundle/{p.relative_to(BACKEND)}", pkg) for n, (p, pkg) in found.items() if is_ours(n)}
    files = data_files(kind)
    frozen_files = {path: f"_arena_file_{i}" for i, path in enumerate(files)}
    bootstrap = BOOTSTRAP.format(ours=ours, files=frozen_files, kind=kind)
    entries = [(n, code_of(p, n), pkg) for n, (p, pkg) in sorted(found.items())]
    entries.append(("_arena_main", marshal.dumps(compile(bootstrap, "<frozen _arena_main>", "exec")), False))
    entries += [(frozen_files[path], marshal.dumps(compile(repr(data), f"<frozen {path}>", "eval")), False)
                for path, data in files.items()]
    (work / "frozen.c").write_text(frozen_c(entries))

    clang = SDK / "bin" / "clang"
    includes = ["-I", CPYTHON / "Include", "-I", CPYTHON / "Include" / "internal", "-I", WASI]
    flags = ["--target=wasm32-wasip1", "-O2", *includes]
    run(clang, *flags, "-c", REPO / "arena" / "main.c", "-o", work / "main.o")
    run(clang, *flags, "-c", work / "frozen.c", "-o", work / "frozen.o")
    # No fused multiply-adds, so the network's sums are Python's to the last bit (hnet.c); vector instructions (four
    # floats at once) for the play-outs' network, which change no result: each sum keeps its order.
    run(clang, *flags, "-O3", "-msimd128", "-ffp-contract=off", "-c", REPO / "arena" / "hnet.c", "-o", work / "hnet.o")
    run(clang, *flags, "-O3", "-ffp-contract=off", "-c", REPO / "arena" / "hrules.c", "-o", work / "hrules.o")
    run(clang, *flags, "-O3", "-ffp-contract=off", "-c", REPO / "arena" / "hcost.c", "-o", work / "hcost.o")
    # The stack comes out of the arena's 64 MiB.  CPython raises RecursionError at 4 MB of it (Py_C_STACK_SIZE), so half of
    # CPython's own 16 MiB is ample, and the other half goes to the networks (2026-12-25).
    raw = work / f"{name}.raw.wasm"
    run(clang, "--target=wasm32-wasip1", "-z", "stack-size=8388608", "-Wl,--stack-first",
        "-Wl,--initial-memory=41943040", "-o", raw, work / "main.o", work / "frozen.o", work / "hnet.o", work / "hrules.o",
        work / "hcost.o",
        WASI / "libpython3.14.a",
        *link_flags())
    out = OUT / f"{name}.wasm"
    run("wasm-opt", "-Oz", "--strip-debug", "--strip-producers", "--enable-bulk-memory", "--enable-sign-ext",
        "--enable-nontrapping-float-to-int", "--enable-mutable-globals", "--enable-simd", raw, "-o", out)
    code = sum(len(c) for _, c, _ in entries)
    print(f"{out.relative_to(REPO)}: {out.stat().st_size:,} bytes; {len(entries)} modules, {code:,} bytes of them; "
          f"{sum(len(b) for b in files.values()):,} bytes of data")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kind", help="the player: expert, network, conservative, clown, expert-v2 or network-2")
    parser.add_argument("--name", help="the program's file name (default: the kind)")
    args = parser.parse_args()
    build(args.kind, args.name or args.kind)


if __name__ == "__main__":
    sys.exit(main())
