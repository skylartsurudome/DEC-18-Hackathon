"""Who is going, what they can pay, what they like. Read defensively: missing data -> neutral."""

from __future__ import annotations

from datetime import date
from typing import Optional

from jump_shared.contracts import ExperienceBrief

SKI_THRESHOLD = 0.2


def display_names(user_ids: list[str]) -> dict[str, str]:
    """First names from the shared fixture profiles when the ids match; otherwise derived from the id."""
    names: dict[str, str] = {}
    try:
        from jump_shared import fixtures as fx
        names = {p.user_id: p.display_name.split()[0] for p in fx.profiles()}
    except Exception:  # pragma: no cover - fixtures missing
        names = {}
    out = {}
    for u in user_ids:
        out[u] = names.get(u) or u.removeprefix("usr_").replace("_", " ").title()
    return out


class Constraints:
    """Hard constraints parsed from the brief. Everything here is a filter, never a score."""

    def __init__(self, brief: ExperienceBrief):
        b = brief.budget
        self.caps: dict[str, Optional[float]] = {
            u: b.per_member_hard_max.get(u, b.per_person_hard_max) for u in brief.participants}
        self.max_drive_minutes: Optional[float] = None
        self.min_participants = 1
        self.required: set[str] = set()
        self.accessibility: set[str] = set()
        self.dietary: set[str] = set()
        self.min_capacity = 0
        self.blackouts: set[date] = set()
        for hc in brief.hard_constraints:
            v = (hc.value or "").strip()
            try:
                if hc.type == "max_budget_per_person":
                    cap = float(v.replace("$", ""))
                    for u in (hc.applies_to or brief.participants):
                        cur = self.caps.get(u)
                        self.caps[u] = cap if cur is None else min(cur, cap)
                elif hc.type == "max_travel_hours":
                    self.max_drive_minutes = float(v) * 60
                elif hc.type == "min_participants":
                    self.min_participants = max(self.min_participants, int(float(v)))
                elif hc.type == "required_participant":
                    self.required |= set(hc.applies_to or ([v] if v else []))
                elif hc.type == "accessibility" and v:
                    self.accessibility.add(v)
                elif hc.type == "dietary" and v:
                    self.dietary.add(v.lower())
                elif hc.type == "lodging_capacity":
                    self.min_capacity = max(self.min_capacity, int(float(v)))
                elif hc.type == "date_blackout":
                    self.blackouts.add(date.fromisoformat(v[:10]))
            except (TypeError, ValueError):
                continue  # unparseable constraint values are ignored, not guessed

    def cap(self, uid: str) -> Optional[float]:
        return self.caps.get(uid)


def preference_weights(brief: ExperienceBrief) -> dict[str, dict[str, float]]:
    prefs = {m.user_id: dict(m.weights) for m in brief.member_preferences}
    return {u: prefs.get(u, {}) for u in brief.participants}


def skiers(weights: dict[str, dict[str, float]]) -> set[str]:
    return {u for u, w in weights.items() if w.get("skiing", 0) > SKI_THRESHOLD}
