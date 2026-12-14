# Copyright (c) 2026 Athena Decision Systems SAS.
"""What several test files share."""
import pytest


@pytest.fixture(scope="session")
def compile_arena(tmp_path_factory):
    """compile_arena("hnet"): arena/hnet.c compiled for this Python as the module _hnet, as our arena programs build it
    in (no fused multiply-adds)."""
    import importlib.util
    import subprocess
    import sys
    import sysconfig
    from pathlib import Path

    def compiled(name):
        source = Path(__file__).resolve().parents[2] / "arena" / f"{name}.c"
        target = tmp_path_factory.mktemp(name) / (f"_{name}" + sysconfig.get_config_var("EXT_SUFFIX"))
        compiler = (sysconfig.get_config_var("CC") or "cc").split()[0]
        flags = ["-O2", "-ffp-contract=off", "-shared", "-fPIC", "-I", sysconfig.get_paths()["include"]]
        if sys.platform == "darwin":
            flags += ["-undefined", "dynamic_lookup"]
        done = subprocess.run([compiler, *flags, str(source), "-o", str(target)], capture_output=True, text=True)
        if done.returncode:
            pytest.fail(f"arena/{name}.c does not compile with {compiler}: {done.stderr}")
        spec = importlib.util.spec_from_file_location(f"_{name}", target)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    return compiled


@pytest.fixture(scope="module")
def hnet(compile_arena):
    return compile_arena("hnet")
