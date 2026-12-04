"""Test-session setup shared by every test module.

OpenBLAS reserves roughly 32 MB of commit per thread at import and defaults to
one thread per logical core. On a 24-core host the suite then fails with
MemoryError at import while MCP servers are also running. Cap the math
libraries before numpy is imported by any test or by mechharness itself.
MCP stdio subprocesses use an environment allowlist, so pass the thread caps
and the checkout's Python path to them as well.
"""

import os
import sys
from importlib.util import find_spec
from pathlib import Path

import pytest

_SRC = str(Path(__file__).resolve().parents[1] / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_name, "1")


@pytest.fixture(scope="session", autouse=True)
def mcp_test_environment():
    if find_spec("mcp") is None:
        yield
        return

    from mcp.client import stdio

    source = Path(__file__).resolve().parents[1] / "src"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("PYTHONPATH", str(source), prepend=os.pathsep)
        patch.setattr(stdio, "DEFAULT_INHERITED_ENV_VARS", [
            *stdio.DEFAULT_INHERITED_ENV_VARS, "PYTHONPATH", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
        ])
        yield
