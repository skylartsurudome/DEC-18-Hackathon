import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parents[2] / "shared"))

# Tests run offline and deterministic: never call a real LLM (a test that needs one opts in explicitly).
import os  # noqa: E402

os.environ.setdefault("JUMP_LLM_PROVIDER", "mock")
