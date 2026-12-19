"""Invisible-workload estimation.

``hours = blend(user_estimate, history_median, heuristic) x remaining_fraction x (1 + buffer)``

* blend weights: user 0.6 when present, history 0.3 when present, heuristic gets the remainder
* a user-confirmed estimate is used as-is (the user owns that number) with a small 10% buffer
* uncertainty buffer = 0.15 + 0.25 x (1 - confidence)
* difficulty multiplier 0.8-1.4 per course (user-provided, default 1.0) scales the heuristic only

Titles are used *inside* the owner's personal calendar to classify work; they never leave it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from jump_shared.contracts import AcademicWorkload

# Heuristic table (hours of focused work). Overridable per call.
HEURISTIC_HOURS: dict[str, float] = {
    "final": 10.0,
    "exam": 6.0,
    "project": 4.0,
    "essay": 4.0,
    "report": 4.0,
    "problem_set": 3.0,
    "homework": 3.0,
    "lab": 1.5,
    "reading": 1.5,
    "study": 2.0,
    "other": 2.0,
}

# Public labels: the only description of a workload that may cross agent boundaries.
PUBLIC_LABEL: dict[str, str] = {
    "final": "exam prep", "exam": "exam prep", "project": "project work", "essay": "writing",
    "report": "writing", "problem_set": "problem sets", "homework": "assignments", "lab": "assignments",
    "reading": "reading", "study": "study time", "other": "coursework",
}

_KEYWORDS: list[tuple[str, re.Pattern]] = [
    ("final", re.compile(r"\bfinal(s)?\b(?!\s*(project|paper|report|essay))", re.I)),
    ("exam", re.compile(r"\b(midterm|exam|quiz|test)\b", re.I)),
    ("report", re.compile(r"\b(report|write[- ]?up)\b", re.I)),
    ("essay", re.compile(r"\b(essay|paper)\b", re.I)),
    ("project", re.compile(r"\b(project|milestone|capstone)\b", re.I)),
    ("problem_set", re.compile(r"\b(problem set|pset|p-set)\b", re.I)),
    ("lab", re.compile(r"\blab\b", re.I)),
    ("homework", re.compile(r"\b(homework|hw|assignment)\b", re.I)),
    ("reading", re.compile(r"\b(reading|chapter|ch\.)\b", re.I)),
]

_KIND_DEFAULT = {"exam": "exam", "assignment": "homework", "project": "project", "reading": "reading",
                 "study": "study", "work_shift": "other", "other": "other"}


def classify(w: AcademicWorkload) -> str:
    """Workload category from kind + title keywords (exam kinds stay exams)."""
    title = w.title or ""
    if w.kind == "exam":
        return "final" if re.search(r"\bfinal", title, re.I) else "exam"
    for cat, pat in _KEYWORDS:
        if pat.search(title):
            if cat in ("final", "exam") and w.kind != "exam":
                continue  # "exam study" assignment titles are handled by kind
            return cat
    return _KIND_DEFAULT.get(w.kind, "other")


@dataclass
class Estimate:
    workload_id: str
    category: str
    hours: float                 # hours to reserve (after remaining fraction and buffer)
    base_hours: float            # blended estimate before remaining fraction and buffer
    buffer: float                # uncertainty buffer fraction applied
    confirmed: bool
    confidence: float
    sources: dict[str, float] = field(default_factory=dict)  # source -> hours used in the blend

    @property
    def public_label(self) -> str:
        return PUBLIC_LABEL.get(self.category, "coursework")


def estimate(w: AcademicWorkload, difficulty: float = 1.0, history_median: float | None = None,
             heuristics: dict[str, float] | None = None) -> Estimate:
    table = {**HEURISTIC_HOURS, **(heuristics or {})}
    cat = classify(w)
    difficulty = max(0.8, min(1.4, difficulty))
    heuristic = table.get(cat, table["other"]) * difficulty
    if w.kind == "work_shift":
        heuristic = 0.0

    if w.confirmed:
        base = w.estimated_hours if w.estimated_hours > 0 else heuristic
        buffer = 0.10
        sources = {"user": base}
        confidence = max(w.confidence, 0.85)
    else:
        user = w.estimated_hours if (w.estimate_source in ("user", "llm") and w.estimated_hours > 0) else None
        hist = history_median if history_median is not None else (
            w.estimated_hours if (w.estimate_source == "history" and w.estimated_hours > 0) else None)
        if w.estimate_source == "heuristic" and w.estimated_hours > 0:
            heuristic = w.estimated_hours  # the caller already ran a heuristic; respect it
        weights: dict[str, float] = {}
        values: dict[str, float] = {}
        if user is not None:
            weights["user"], values["user"] = 0.6, user
        if hist is not None:
            weights["history"], values["history"] = 0.3, hist
        weights["heuristic"] = max(0.0, 1.0 - sum(weights.values()))
        values["heuristic"] = heuristic
        base = sum(weights[k] * values[k] for k in weights)
        confidence = w.confidence
        buffer = 0.15 + 0.25 * (1.0 - confidence)
        sources = {k: round(values[k], 2) for k in weights if weights[k] > 0}

    hours = base * w.remaining_fraction * (1.0 + buffer)
    return Estimate(workload_id=w.workload_id, category=cat, hours=round(hours, 2), base_hours=round(base, 2),
                    buffer=round(buffer, 3), confirmed=w.confirmed, confidence=round(confidence, 2), sources=sources)
