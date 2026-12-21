"""Entry point for hosting the Jump API as a Python service (see vercel.json and docs/DEPLOY.md).

The packages live in the source tree (backend/, shared/, agents/*/src), not in site-packages, so the engines'
sample data paths keep working. Put those folders on the import path, then load the app.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for folder in [ROOT / "backend", ROOT / "shared", *sorted((ROOT / "agents").glob("*/src"))]:
    sys.path.insert(0, str(folder))

from jump_api.main import app  # noqa: E402

__all__ = ["app"]
