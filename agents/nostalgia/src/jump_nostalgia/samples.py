"""Bundled sample inputs (all fictional)."""

from __future__ import annotations

import json
from functools import lru_cache

from jump_shared.contracts import ExperienceMemory, NostalgiaInput

from .util import AGENT_DIR

SAMPLES_DIR = AGENT_DIR / "fixtures"


@lru_cache(maxsize=None)
def _load(name: str) -> dict:
    return json.loads((SAMPLES_DIR / name).read_text())


def hackathon_memory() -> ExperienceMemory:
    return ExperienceMemory.model_validate(_load("hackathon.sample.json"))


def hackathon_input(viewer_user_id: str | None = None) -> NostalgiaInput:
    return NostalgiaInput(memory=hackathon_memory(), viewer_user_id=viewer_user_id)
