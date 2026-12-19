"""Repo paths and environment loading shared by every Jump engine.

Environment lookup order (first wins):
  1. real environment variables
  2. the nearest ``.env`` walking up from the current directory
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED_DIR = REPO_ROOT / "shared"
FIXTURES_DIR = SHARED_DIR / "fixtures"

_loaded = False


def load_env() -> None:
    global _loaded
    if _loaded:
        return
    here = Path.cwd().resolve()
    for d in [here, *here.parents]:
        candidate = d / ".env"
        if candidate.is_file():
            load_dotenv(candidate, override=False)
            break
    _loaded = True


def env_flag(name: str, default: bool = False) -> bool:
    load_env()
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}
