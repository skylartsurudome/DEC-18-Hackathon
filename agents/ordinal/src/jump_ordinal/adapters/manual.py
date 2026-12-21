"""Manual availability: free text like "busy until after finals" or "free weekends except the 23rd" ->
public SchedulingConstraints. LLM-assisted when configured, regex fallback always."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from jump_shared.contracts import SchedulingConstraint
from jump_shared.ids import stable_id

_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                       "dec"], 1)}
_DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


class _Span(BaseModel):
    start: date
    end: date
    hard: bool = True
    reason: str = "prior commitment"


class _Parsed(BaseModel):
    busy: list[_Span] = []


def _ord_day(text: str, ref: date) -> Optional[date]:
    m = re.search(r"\b(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text)
    if not m:
        m2 = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})\b", text)
        if not m2:
            return None
        mon, day = _MONTHS[m2.group(1)], int(m2.group(2))
    else:
        mon = _MONTHS[m.group(1)] if m.group(1) else ref.month
        day = int(m.group(2))
    try:
        d = date(ref.year, mon, day)
    except ValueError:
        return None
    return d if d >= ref - timedelta(days=31) else date(ref.year + 1, mon, day)


def parse_availability(text: str, user_id: str, first: date, last: date, tz: str = "America/Los_Angeles",
                       finals_end: Optional[date] = None) -> list[SchedulingConstraint]:
    """Regex fallback covering the common phrasings. Reasons are generic on purpose (they are public)."""
    z = ZoneInfo(tz)
    t = text.lower()
    out: list[SchedulingConstraint] = []

    def add(a: date, b: date, reason: str, hard: bool = True, kind: str = "busy") -> None:
        out.append(SchedulingConstraint(
            constraint_id=stable_id("constraint", user_id, a.isoformat(), b.isoformat(), reason), user_id=user_id,
            kind=kind, start=datetime.combine(a, time(0), z), end=datetime.combine(b + timedelta(days=1), time(0), z),
            hard=hard, public_reason=reason))  # type: ignore[arg-type]

    if re.search(r"busy until after (finals|exams)", t) and finals_end:
        add(first, finals_end, "exams", kind="protected")
    m = re.search(r"busy until (?:the )?(.+)", t)
    if m and not out:
        d = _ord_day(m.group(1), first)
        if d:
            add(first, d, "prior commitment")
    if "weekends" in t and "free" in t:
        except_day = _ord_day(t.split("except", 1)[1], first) if "except" in t else None
        d = first
        while d <= last:
            if d.weekday() < 5:
                add(d, d, "weekdays busy", hard=False, kind="preference")
            d += timedelta(days=1)
        if except_day:
            add(except_day, except_day, "prior commitment")
    for dname, dow in _DAYS.items():
        if re.search(rf"\bno {dname}[a-z]*s\b|\bnot on {dname}[a-z]*s\b|\b{dname}[a-z]*s are out\b", t):
            d = first
            while d <= last:
                if d.weekday() == dow:
                    add(d, d, "prior commitment")
                d += timedelta(days=1)
    return out
