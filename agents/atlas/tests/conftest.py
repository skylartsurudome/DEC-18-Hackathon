import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parents[2] / "shared"))

import os

# Deterministic tests: no network weather (the adapter has its own live smoke test, skipped offline).
os.environ.setdefault("ATLAS_OFFLINE", "1")

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def demo():
    """One offline run on the Tahoe sample (search + plan), shared by the tests."""
    from jump_atlas import core, planner
    from jump_atlas.search import run_search
    inp = core.demo_input()
    res = run_search(inp, None)
    return inp, res, planner.build_plan(inp, res)
