"""Runware generative art for recap slides and award badges (decorative, AI-generated, labeled).

Nostalgia never calls Runware itself. The shared generator (``integrations/runware/generate_assets.py --only
nostalgia``) renders stylized backgrounds and badge emblems once, caches them under
``frontend/public/generated/nostalgia/`` and records each in ``frontend/public/generated/manifest.json`` with its
prompt, model, cost and ``ai_generated: true``. This module only reads that manifest, so tests and the agent cost
nothing at run time and never regenerate.

Rules: art is decoration, never a memory. It contains no people's faces (the prompts say so), it never replaces a
contributed photo, and every slide that uses it carries the label "AI-generated art (Runware)".

Env: ``NOSTALGIA_ART=off`` disables art; ``NOSTALGIA_ART_MANIFEST=<path>`` reads another manifest (tests).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from jump_shared.config import REPO_ROOT
from jump_shared.contracts import ExperienceMemory

from .models import RecapArt
from .util import AGENT_DIR

SHARED_MANIFEST = REPO_ROOT / "frontend" / "public" / "generated" / "manifest.json"
# Nostalgia-owned snapshot of our own entries, so the recap keeps its art even if the shared manifest.json is
# regenerated or not merged yet. The image files themselves live in frontend/public/generated/nostalgia/.
SNAPSHOT = AGENT_DIR / "fixtures" / "runware_art.json"
PUBLIC_DIR = REPO_ROOT / "frontend" / "public"
LABEL = "AI-generated art (Runware)"

# Slide backgrounds the generator makes. Winter/mountain scenes only fit experiences that look like one.
WINTER_ONLY = {"opening", "made_it_out", "numbers", "awards", "expectations_vs_reality", "friendship"}
WINTER_WORDS = ("tahoe", "ski", "snow", "mountain", "cabin", "lake", "winter", "alpine", "chalet", "lodge")
# Engine award id -> badge asset id. Awards without a fitting emblem keep the UI's icon.
BADGES = {
    "award_photographer": "award_photographer",
    "award_alarm": "award_alarm_clock",
    "award_chef": "award_chef",
    "award_navigator": "award_navigator",
    "award_made_it_happen": "award_made_it_happen",
    "award_plan_b": "award_planner",
}


def enabled() -> bool:
    return os.getenv("NOSTALGIA_ART", "on").lower() not in {"0", "false", "no", "off"}


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load() -> dict[str, RecapArt]:
    """Nostalgia's Runware assets whose image file exists on disk, keyed by asset id."""
    if not enabled():
        return {}
    override = os.getenv("NOSTALGIA_ART_MANIFEST")
    entries = _read(Path(override)) if override else {**_read(SNAPSHOT), **_read(SHARED_MANIFEST)}
    out: dict[str, RecapArt] = {}
    for asset_id, e in entries.items():
        if not isinstance(e, dict) or e.get("group") != "nostalgia" or not e.get("ai_generated"):
            continue
        uri = str(e.get("path") or "")
        if not uri.startswith("/generated/") or ".." in uri or not uri.endswith((".webp", ".png", ".jpg")):
            continue
        if not override and not (PUBLIC_DIR / uri.lstrip("/")).is_file():
            continue
        out[asset_id] = RecapArt(asset_id=asset_id, uri=uri, provider=str(e.get("provider") or "Runware"),
                                 model=e.get("model"), prompt=e.get("prompt"), label=LABEL)
    return out


def is_winter(mem: ExperienceMemory) -> bool:
    d = mem.destination
    text = " ".join(str(x) for x in (mem.title, d.name, getattr(d, "region", None), getattr(d, "address", None))
                    if x).lower()
    return any(w in text for w in WINTER_WORDS)


def background_for(kind: str, assets: dict[str, RecapArt], winter: bool) -> Optional[RecapArt]:
    if kind in WINTER_ONLY and not winter:
        return None
    return assets.get(f"bg_{kind}")


def badges_for(award_ids: list[str], assets: dict[str, RecapArt]) -> dict[str, RecapArt]:
    return {aid: assets[BADGES[aid]] for aid in award_ids if BADGES.get(aid) in assets}
