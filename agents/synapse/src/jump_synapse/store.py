"""Persistence for approved feedback preferences, keyed by user_id (any object with ``get``/``set``).

Only preferences the user approved (ExperienceFeedback.approved_by_user) are stored. No messages are stored.
"""

from __future__ import annotations

from typing import Any

from jump_shared.contracts import Preference, SynapseInput

from . import profiles as pf

KEY = "synapse:feedback_prefs"
MAX_USERS = 500   # the oldest people's preferences are dropped first (anyone can send feedback to the demos)


def load(storage: Any) -> dict[str, list[dict]]:
    try:
        data = storage.get(KEY)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def save_prefs(storage: Any, prefs: list[Preference]) -> None:
    data = load(storage)
    for p in prefs:
        rows = [r for r in data.pop(p.user_id, []) if r.get("value") != p.value]
        rows.append(p.model_dump(mode="json"))
        data[p.user_id] = rows[-50:]
    while len(data) > MAX_USERS:
        data.pop(next(iter(data)))
    storage.set(KEY, data)


def apply(storage: Any, inp: SynapseInput) -> SynapseInput:
    """Merge stored feedback preferences for members of this group (input profiles win on conflicts)."""
    data = load(storage)
    members = {m.user_id for m in inp.group.members}
    extra = []
    for uid, rows in data.items():
        if uid not in members:
            continue
        have = {p.value for prof in inp.profiles if prof.user_id == uid for p in prof.preferences}
        extra += [Preference.model_validate(r) for r in rows if r.get("value") not in have]
    if not extra:
        return inp
    return inp.model_copy(update={"profiles": pf.merge(inp.profiles, extra)})
