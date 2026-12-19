"""Privacy boundary: what may leave a personal agent, and a scrubber that proves nothing else did.

Only these cross agent boundaries: availability (accept / reject / counter), a *public reason* from the fixed
vocabulary below, counter-window times, numeric utilities and the number of hours protected. Never event titles,
course names, workload titles, grades, appointment types or personal explanations.
"""

from __future__ import annotations

import json
import re
from typing import Iterable

# Calendar event kind -> public reason. "appointment" deliberately maps to the generic phrase.
EVENT_REASON = {
    "class": "class",
    "work": "work shift",
    "social": "prior commitment",
    "exercise": "prior commitment",
    "appointment": "prior commitment",
    "travel": "travel",
    "other": "prior commitment",
}

PROTECTED_STUDY = "protected study time"
SLEEP = "outside their waking hours"
UNKNOWN = "no calendar connected"
DEADLINE = "protected study time"

PUBLIC_REASONS = frozenset({
    *EVENT_REASON.values(), PROTECTED_STUDY, SLEEP, UNKNOWN, "blackout", "busy", "travel buffer",
    "flexible commitment", "prefers later starts", "outside the search range",
})


class PrivacyViolation(AssertionError):
    pass


def public_reason(kind: str | None) -> str:
    return EVENT_REASON.get(kind or "other", "prior commitment")


def safe_reason(text: str | None, fallback: str = "prior commitment") -> str:
    """Constraint reasons supplied by a caller are public by contract, but keep them short and single-line."""
    if not text:
        return fallback
    text = re.sub(r"\s+", " ", text).strip()
    return text[:80] or fallback


GENERIC_WORDS = frozenset({"busy", "free", "class", "classes", "work", "shift", "meeting", "lunch", "dinner", "study",
                           "studying", "travel", "event", "appointment", "other", "blocked", "hold", "tbd", "home",
                           "sleep", "exam", "lab", "homework", "assignment", "project", "reading", "trip"})


def private_strings(titles: Iterable[str]) -> list[str]:
    """Distinct private strings worth checking. Generic words that are also part of Ordinal's public vocabulary
    (a calendar entry titled just "Class" or "Busy") are skipped: matching them would be a false alarm."""
    keep = set()
    for t in titles:
        t = (t or "").strip()
        if len(t) < 3 or t.lower() in GENERIC_WORDS or t.lower() in PUBLIC_REASONS:
            continue
        keep.add(t)
    return sorted(keep, key=len, reverse=True)


def find_leaks(blob: str | dict | list, secrets: Iterable[str]) -> list[str]:
    text = blob if isinstance(blob, str) else json.dumps(blob, default=str)
    leaks = []
    for s in private_strings(secrets):
        pat = re.compile(r"(?<![A-Za-z0-9])" + re.escape(s) + r"(?![A-Za-z0-9])", re.I)
        if pat.search(text):
            leaks.append(s)
    return leaks


def assert_no_leaks(blob: str | dict | list, secrets: Iterable[str]) -> None:
    leaks = find_leaks(blob, secrets)
    if leaks:
        raise PrivacyViolation(f"{len(leaks)} private string(s) would leave Ordinal")
