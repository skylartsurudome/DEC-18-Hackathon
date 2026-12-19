"""Canvas LMS / UC Berkeley bCourses: upcoming assignments, quizzes and exams -> AcademicWorkload.

Token-based REST (``CANVAS_BASE_URL``, ``CANVAS_API_TOKEN``), read-only, the token's own user only:
    GET {base}/api/v1/planner/items?start_date=...&end_date=...&per_page=100
Each planner item has ``plannable_type`` (assignment | quiz | discussion_topic | ...), ``plannable`` (title, due_at,
points_possible), ``context_name`` (course) and ``submissions`` (submitted?). Hours are left at 0 so the estimator
fills them from the heuristic table; nothing here is a confirmed estimate.

Status: implemented against the documented Planner API, **not yet verified against a live Canvas account** (no
token configured). Errors (401, network) are reported as notes and the caller keeps going with other sources.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from datetime import date, datetime
from typing import Any

from jump_shared.contracts import AcademicWorkload
from jump_shared.ids import stable_id

EXAM = re.compile(r"\b(midterm|exam|final|test)\b", re.I)
PROJECT = re.compile(r"\b(project|milestone|proposal)\b", re.I)


def configured() -> bool:
    return bool(os.getenv("CANVAS_BASE_URL") and os.getenv("CANVAS_API_TOKEN"))


def items_to_workloads(items: list[dict[str, Any]], user_id: str) -> list[AcademicWorkload]:
    out = []
    for it in items:
        ptype = it.get("plannable_type")
        p = it.get("plannable") or {}
        title = p.get("title") or p.get("name") or "Coursework"
        due = p.get("due_at") or p.get("todo_date") or it.get("plannable_date")
        subs = it.get("submissions") or {}
        if ptype not in ("assignment", "quiz", "discussion_topic") or not due:
            continue
        if isinstance(subs, dict) and (subs.get("submitted") or subs.get("excused")):
            continue
        kind = "exam" if (ptype == "quiz" and EXAM.search(title)) or EXAM.search(title) else \
            "project" if PROJECT.search(title) else "reading" if ptype == "discussion_topic" else "assignment"
        out.append(AcademicWorkload(
            workload_id=stable_id("workload", user_id, "canvas", it.get("plannable_id") or title, due),
            user_id=user_id, course=it.get("context_name"), title=title, kind=kind,  # type: ignore[arg-type]
            due_at=datetime.fromisoformat(due.replace("Z", "+00:00")), estimated_hours=0.0,
            estimate_source="heuristic", confidence=0.5, confirmed=False))
    return out


def fetch_workloads(user_id: str, start: date, end: date, timeout: float = 10.0) -> list[AcademicWorkload]:
    base = os.environ["CANVAS_BASE_URL"].rstrip("/")
    token = os.environ["CANVAS_API_TOKEN"]
    q = urllib.parse.urlencode({"start_date": start.isoformat(), "end_date": end.isoformat(), "per_page": 100})
    url = f"{base}/api/v1/planner/items?{q}"
    items: list[dict] = []
    for _ in range(5):  # follow Link: rel="next" pagination, bounded
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (configured https base URL)
            items.extend(json.loads(resp.read().decode()))
            nxt = re.search(r'<([^>]+)>;\s*rel="next"', resp.headers.get("Link", ""))
        if not nxt:
            break
        url = nxt.group(1)
    return items_to_workloads(items, user_id)
