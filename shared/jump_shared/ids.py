"""Stable identifiers. Prefixes make IDs self-describing in logs and payloads."""

from __future__ import annotations

import hashlib
import uuid

PREFIXES = {
    "experience": "exp",
    "group": "grp",
    "user": "usr",
    "event": "evt",
    "intent": "int",
    "candidate": "cand",
    "window": "win",
    "recap": "rcp",
    "slide": "sld",
    "media": "med",
    "message": "msg",
    "request": "req",
    "run": "run",
    "preference": "pref",
    "constraint": "con",
    "workload": "wl",
}


def new_id(kind: str) -> str:
    """Random ID, e.g. new_id('experience') -> 'exp_3f9c2a1b7d4e'."""
    return f"{PREFIXES.get(kind, kind)}_{uuid.uuid4().hex[:12]}"


def stable_id(kind: str, *parts: object) -> str:
    """Deterministic ID from content, so re-running on the same input yields the same ID."""
    digest = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:12]
    return f"{PREFIXES.get(kind, kind)}_{digest}"
