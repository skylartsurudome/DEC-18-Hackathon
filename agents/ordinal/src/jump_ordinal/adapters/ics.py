"""ICS import (Apple Calendar / Outlook exports, Google "secret address in iCal format", Canvas calendar feeds).

Standard library only. Supports: line unfolding, DTSTART/DTEND with TZID, UTC 'Z' or floating times, all-day
(VALUE=DATE) events, DURATION, RRULE (FREQ=DAILY/WEEKLY/MONTHLY, INTERVAL, COUNT, UNTIL, BYDAY), EXDATE,
STATUS:CANCELLED and TRANSP:TRANSPARENT. Titles stay inside the owner's calendar; only ``kind`` is ever public.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from jump_shared.contracts import CalendarEvent
from jump_shared.ids import stable_id

_DUR = re.compile(r"^([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")
_BYDAY = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}

KIND_RULES = [
    ("class", re.compile(r"\b(lecture|class|seminar|section|discussion|lab|tutorial|recitation|midterm|exam|final)\b", re.I)),
    ("work", re.compile(r"\b(shift|work|job|office hours)\b", re.I)),
    ("appointment", re.compile(r"\b(dentist|doctor|appointment|therapy|clinic|dr\.)\b", re.I)),
    ("exercise", re.compile(r"\b(gym|run|practice|training|yoga|basketball|soccer|swim|workout)\b", re.I)),
    ("travel", re.compile(r"\b(flight|train|travel|drive|airport)\b", re.I)),
    ("social", re.compile(r"\b(dinner|party|birthday|brunch|drinks|wedding|date)\b", re.I)),
]


class ICSError(ValueError):
    pass


def unfold(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw.startswith((" ", "\t")) and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return [ln for ln in lines if ln.strip()]


def _split(line: str) -> tuple[str, dict[str, str], str]:
    head, _, value = line.partition(":")
    name, *params = head.split(";")
    p = {}
    for x in params:
        k, _, v = x.partition("=")
        p[k.upper()] = v.strip('"')
    return name.upper(), p, value


def _tz(name: Optional[str], default: ZoneInfo) -> ZoneInfo:
    if not name:
        return default
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return default


def parse_dt(value: str, params: dict[str, str], default_tz: ZoneInfo) -> tuple[datetime, bool]:
    """-> (aware datetime, all_day)."""
    value = value.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        d = datetime.strptime(value[:8], "%Y%m%d")
        return d.replace(tzinfo=_tz(params.get("TZID"), default_tz)), True
    if value.endswith("Z"):
        return datetime.strptime(value[:-1], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc), False
    fmt = "%Y%m%dT%H%M%S" if len(value) >= 15 else "%Y%m%dT%H%M"
    return datetime.strptime(value, fmt).replace(tzinfo=_tz(params.get("TZID"), default_tz)), False


def parse_duration(value: str) -> timedelta:
    m = _DUR.match(value.strip())
    if not m:
        raise ICSError(f"bad DURATION {value!r}")
    sign, w, d, h, mi, s = m.groups()
    td = timedelta(weeks=int(w or 0), days=int(d or 0), hours=int(h or 0), minutes=int(mi or 0), seconds=int(s or 0))
    return -td if sign == "-" else td


def infer_kind(title: str) -> str:
    for kind, pat in KIND_RULES:
        if pat.search(title or ""):
            return kind
    return "other"


def _expand(start: datetime, rule: str, window_start: datetime, window_end: datetime,
            exdates: set[datetime], max_count: int = 1000) -> Iterable[datetime]:
    parts = dict(p.split("=", 1) for p in rule.split(";") if "=" in p)
    freq = parts.get("FREQ", "").upper()
    interval = int(parts.get("INTERVAL", "1") or 1)
    count = int(parts["COUNT"]) if "COUNT" in parts else None
    until = None
    if "UNTIL" in parts:
        u, _ = parse_dt(parts["UNTIL"], {}, start.tzinfo)  # type: ignore[arg-type]
        until = u if u.tzinfo else u.replace(tzinfo=start.tzinfo)
        if len(parts["UNTIL"]) == 8:
            until = until + timedelta(days=1)
    bydays = [_BYDAY[d[-2:]] for d in parts.get("BYDAY", "").split(",") if d[-2:] in _BYDAY]
    emitted = 0
    tz = start.tzinfo

    def ok(dt: datetime) -> bool:
        return (until is None or dt <= until)

    if freq == "WEEKLY":
        days = bydays or [start.weekday()]
        week0 = start.date() - timedelta(days=start.weekday())
        k = 0
        while emitted < max_count:
            wk = week0 + timedelta(weeks=k * interval)
            if datetime.combine(wk, time(0), tz) > window_end + timedelta(days=7) or (until and datetime.combine(wk, time(0), tz) > until):
                break
            for dow in sorted(days):
                d = wk + timedelta(days=dow)
                dt = datetime.combine(d, start.timetz().replace(tzinfo=None), tz)
                if dt < start:
                    continue
                if not ok(dt):
                    return
                if count is not None and emitted >= count:
                    return
                emitted += 1
                if dt not in exdates:
                    yield dt
            k += 1
    elif freq in ("DAILY", "MONTHLY", "YEARLY"):
        dt = start
        i = 0
        while emitted < max_count and dt <= window_end + timedelta(days=1):
            if not ok(dt) or (count is not None and emitted >= count):
                return
            if not bydays or dt.weekday() in bydays:
                emitted += 1
                if dt not in exdates:
                    yield dt
            i += 1
            if freq == "DAILY":
                dt = datetime.combine(start.date() + timedelta(days=i * interval), start.timetz().replace(tzinfo=None), tz)
            elif freq == "MONTHLY":
                m = start.month - 1 + i * interval
                y, mo = start.year + m // 12, m % 12 + 1
                try:
                    dt = start.replace(year=y, month=mo)
                except ValueError:
                    continue
            else:
                try:
                    dt = start.replace(year=start.year + i * interval)
                except ValueError:
                    continue
    else:
        if start not in exdates:
            yield start


def parse_ics(text: str, user_id: str, *, window_start: datetime, window_end: datetime,
              default_tz: str = "America/Los_Angeles", source: str = "apple") -> list[CalendarEvent]:
    """Parse one calendar into CalendarEvents for ``user_id`` within ``[window_start, window_end]``."""
    tz = ZoneInfo(default_tz)
    lines = unfold(text)
    if not any(ln.upper().startswith("BEGIN:VCALENDAR") for ln in lines):
        raise ICSError("not an iCalendar file (no BEGIN:VCALENDAR)")
    cal_tz = tz
    for ln in lines:
        if ln.upper().startswith("X-WR-TIMEZONE:"):
            cal_tz = _tz(ln.split(":", 1)[1].strip(), tz)
    events: list[CalendarEvent] = []
    cur: Optional[dict] = None
    for ln in lines:
        name, params, value = _split(ln)
        if name == "BEGIN" and value.upper() == "VEVENT":
            cur = {"exdates": set(), "params": {}}
            continue
        if name == "END" and value.upper() == "VEVENT" and cur is not None:
            events.extend(_finish(cur, user_id, cal_tz, window_start, window_end, source))
            cur = None
            continue
        if cur is None:
            continue
        if name in ("DTSTART", "DTEND"):
            cur[name] = parse_dt(value, params, cal_tz)
        elif name == "EXDATE":
            for v in value.split(","):
                cur["exdates"].add(parse_dt(v, params, cal_tz)[0])
        elif name in ("SUMMARY", "UID", "RRULE", "DURATION", "STATUS", "TRANSP", "CATEGORIES"):
            cur[name] = value.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ")
    return events


def _finish(ev: dict, user_id: str, tz: ZoneInfo, ws: datetime, we: datetime, source: str) -> list[CalendarEvent]:
    if "DTSTART" not in ev or ev.get("STATUS", "").upper() == "CANCELLED":
        return []
    start, all_day = ev["DTSTART"]
    if "DTEND" in ev:
        dur = ev["DTEND"][0] - start
    elif "DURATION" in ev:
        dur = parse_duration(ev["DURATION"])
    else:
        dur = timedelta(days=1) if all_day else timedelta(0)
    if dur <= timedelta(0):
        return []
    title = ev.get("SUMMARY", "Busy")
    kind = infer_kind(title + " " + ev.get("CATEGORIES", ""))
    flexible = all_day or ev.get("TRANSP", "").upper() == "TRANSPARENT"
    occurrences = list(_expand(start, ev["RRULE"], ws, we, ev["exdates"])) if "RRULE" in ev else [start]
    out = []
    for s in occurrences:
        e = s + dur
        if e < ws or s > we:
            continue
        out.append(CalendarEvent(event_id=stable_id("event", user_id, ev.get("UID", title), s.isoformat()),
                                 user_id=user_id, title=title, start=s, end=e, kind=kind,  # type: ignore[arg-type]
                                 flexible=flexible, source=source))  # type: ignore[arg-type]
    return out


def date_window(first: date, last: date, tz: str = "America/Los_Angeles") -> tuple[datetime, datetime]:
    z = ZoneInfo(tz)
    return (datetime.combine(first - timedelta(days=3), time(0), z),
            datetime.combine(last + timedelta(days=8), time(0), z))
