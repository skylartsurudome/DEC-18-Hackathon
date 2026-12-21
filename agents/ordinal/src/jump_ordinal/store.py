"""Learned scheduling preferences (with consent). A small JSON file, gitignored; never contains calendar data.

Feedback -> preference nudges:
  too_early          -> earliest_social_start moves 1 h later (from 09:00 if unset)
  too_late           -> sleep_start moves 30 min earlier for scoring
  needs_more_buffer  -> extra_travel_buffer_minutes +15 (max 90)
  protect_exam_eve   -> protect_day_before_exam = True
  prefers_weekends   -> prefers_weekend_trips = True
User-set protected periods always win; learned values only fill in or nudge.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any

from jump_shared.contracts import PersonalSchedulingPrefs

from .models import OrdinalFeedback

_LOCK = threading.Lock()
MAX_USERS = 500   # the oldest people's nudges are dropped first


def _path() -> Path:
    return Path(os.getenv("ORDINAL_STORE") or
                Path(__file__).resolve().parents[2] / "agent_data" / "ordinal_learned.json")


def load() -> dict[str, dict[str, Any]]:
    """Learned nudges, or nothing if the file is missing or unreadable (scheduling never fails over this)."""
    try:
        p = _path()
        if not p.is_file():
            return {}
        data = json.loads(p.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _shift(hhmm: str | None, minutes: int, default: str) -> str:
    t = datetime.strptime(hhmm or default, "%H:%M") + timedelta(minutes=minutes)
    return t.strftime("%H:%M")


def record(fb: OrdinalFeedback) -> dict[str, Any]:
    if not fb.consent_to_learn or fb.outcome != "declined" or not fb.reason:
        return {}
    with _LOCK:
        data = load()
        cur = data.pop(fb.user_id, {})
        data[fb.user_id] = cur          # the newest stays; the oldest go past MAX_USERS
        while len(data) > MAX_USERS:
            data.pop(next(iter(data)))
        if fb.reason == "too_early":
            cur["earliest_social_start"] = _shift(cur.get("earliest_social_start"), 60, "09:00")
        elif fb.reason == "too_late":
            cur["sleep_start_nudge_min"] = cur.get("sleep_start_nudge_min", 0) - 30
        elif fb.reason == "needs_more_buffer":
            cur["extra_travel_buffer_minutes"] = min(90, cur.get("extra_travel_buffer_minutes", 0) + 15)
        elif fb.reason == "protect_exam_eve":
            cur["protect_day_before_exam"] = True
        elif fb.reason == "prefers_weekends":
            cur["prefers_weekend_trips"] = True
        cur["feedback_count"] = cur.get("feedback_count", 0) + 1
        try:
            _path().parent.mkdir(parents=True, exist_ok=True)
            _path().write_text(json.dumps(data, indent=2))
        except OSError:   # a read-only disk: nothing is learned, nothing breaks
            return {}
        return dict(cur)


def apply(prefs: PersonalSchedulingPrefs, learned: dict[str, Any] | None = None) -> PersonalSchedulingPrefs:
    learned = (learned if learned is not None else load()).get(prefs.user_id) or {}
    if not learned:
        return prefs
    upd: dict[str, Any] = {}
    if "earliest_social_start" in learned:
        cur = prefs.earliest_social_start
        upd["earliest_social_start"] = max(cur, learned["earliest_social_start"]) if cur else learned["earliest_social_start"]
    if learned.get("sleep_start_nudge_min"):
        upd["sleep_start"] = _shift(prefs.sleep_start, learned["sleep_start_nudge_min"], "00:00")
    if "extra_travel_buffer_minutes" in learned:
        upd["extra_travel_buffer_minutes"] = max(prefs.extra_travel_buffer_minutes, learned["extra_travel_buffer_minutes"])
    for k in ("protect_day_before_exam", "prefers_weekend_trips"):
        if learned.get(k):
            upd[k] = True
    return prefs.model_copy(update=upd)


_ = time
