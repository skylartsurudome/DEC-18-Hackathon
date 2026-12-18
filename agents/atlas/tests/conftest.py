import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parents[2] / "shared"))

import os

# Deterministic tests: no network weather (the adapter has its own live smoke test, skipped offline).
os.environ.setdefault("ATLAS_OFFLINE", "1")
