"""Candidate windows from public information only (the request), before anyone's private data is consulted.

Trips: templates per weekend and holiday (Fri PM-Sun, Sat-Sun, Sat-Mon holiday, Fri PM-Mon holiday, ...) with
departures {08:00 (non-Friday), 12:00, 14:00, 16:00, 18:00} and returns {13:00, 15:00, 18:00}.
Short events: a sliding window every 30 minutes over the preferred days, 08:00-23:00.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from jump_shared.contracts import SchedulingRequest
from jump_shared.ids import stable_id

from .personal import WindowSpec
from .timegrid import DAY_NAMES, local_dt

TRIP_DEPARTS = (time(8), time(12), time(14), time(16), time(18))
TRIP_RETURNS = (time(13), time(15), time(18))
EVENT_DAY_START, EVENT_DAY_END = time(8), time(23)


@dataclass(frozen=True)
class Candidate:
    window_id: str
    start: datetime
    end: datetime
    label: str                 # e.g. "fri-sun", "sat-mon (holiday)", "event"

    @property
    def pair(self) -> tuple[date, date]:
        return self.start.date(), self.end.date()


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    d = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def us_holidays(year: int) -> dict[date, str]:
    """US federal holidays (observed). Enough for long-weekend detection; no external calls."""
    def observed(d: date) -> date:
        return d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d
    h = {
        observed(date(year, 1, 1)): "New Year's Day",
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Presidents' Day",
        _last_weekday(year, 5, 0): "Memorial Day",
        observed(date(year, 6, 19)): "Juneteenth",
        observed(date(year, 7, 4)): "Independence Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        _nth_weekday(year, 10, 0, 2): "Indigenous Peoples' Day",
        observed(date(year, 11, 11)): "Veterans Day",
        _nth_weekday(year, 11, 3, 4): "Thanksgiving",
        observed(date(year, 12, 25)): "Christmas Day",
    }
    h[_nth_weekday(year, 11, 3, 4) + timedelta(days=1)] = "Day after Thanksgiving"
    return h


def holidays_between(a: date, b: date) -> dict[date, str]:
    out: dict[date, str] = {}
    for y in range(a.year, b.year + 1):
        out.update({d: n for d, n in us_holidays(y).items() if a <= d <= b})
    return out


def is_trip(req: SchedulingRequest) -> bool:
    d = req.duration
    return any(v is not None for v in (d.min_nights, d.max_nights, d.preferred_nights)) or (
        d.min_hours is None and d.max_hours is None)


def window_spec(req: SchedulingRequest, tz: ZoneInfo) -> WindowSpec:
    rs = local_dt(req.search_range.start, time(0), tz)
    re_ = local_dt(req.search_range.end + timedelta(days=1), time(0), tz)
    allowed = allowed_trip_days(req)
    if is_trip(req):
        d = req.duration
        lo = d.min_nights if d.min_nights is not None else (d.preferred_nights or 1)
        hi = d.max_nights if d.max_nights is not None else max(lo, d.preferred_nights or lo)
        return WindowSpec(kind="trip", travel_minutes=req.travel_minutes_each_way or 0, min_nights=lo,
                          max_nights=hi, range_start=rs, range_end=re_ + timedelta(hours=20), allowed_days=allowed)
    return WindowSpec(kind="event", travel_minutes=req.travel_minutes_each_way or 0, min_hours=req.duration.min_hours,
                      max_hours=req.duration.max_hours or req.duration.min_hours, range_start=rs, range_end=re_,
                      allowed_days=allowed)


def allowed_trip_days(req: SchedulingRequest) -> set[date]:
    a, b = req.search_range.start, req.search_range.end + timedelta(days=1)
    hol = holidays_between(a, b)
    pref = {p.lower()[:3] for p in req.preferred_days if p.lower()[:3] in DAY_NAMES}
    any_day = pref >= set(DAY_NAMES)   # every day listed: trips may run through weekdays, Fridays included
    out = set()
    d = a
    while d <= b:
        if any_day or d.weekday() >= 5 or d in hol or (DAY_NAMES[d.weekday()] in pref
                                                      and DAY_NAMES[d.weekday()] not in ("fri",)):
            out.add(d)
        d += timedelta(days=1)
    return out


def trip_candidates(req: SchedulingRequest, tz: ZoneInfo, spec: WindowSpec) -> list[Candidate]:
    hol = holidays_between(req.search_range.start, req.search_range.end + timedelta(days=4))
    allowed = spec.allowed_days
    out: list[Candidate] = []
    d = req.search_range.start
    while d <= req.search_range.end:
        # a trip may start on any day whose following days are all "free days" (weekends, holidays, preferred)
        for nights in range(spec.min_nights or 1, (spec.max_nights or 3) + 1):
            end_day = d + timedelta(days=nights)
            if end_day > req.search_range.end + timedelta(days=1):
                continue
            inner = [d + timedelta(days=k) for k in range(1, nights + 1)]
            if not all(x in allowed for x in inner):
                continue
            starts_on_free_day = d in allowed
            if not starts_on_free_day and d.weekday() != 4 and (d + timedelta(days=1)) not in hol:
                continue  # weekday departures only on Fridays or the eve of a holiday
            label = f"{DAY_NAMES[d.weekday()]}-{DAY_NAMES[end_day.weekday()]}"
            if any(x in hol for x in [d, *inner]):
                label += " (holiday)"
            departs = TRIP_DEPARTS if starts_on_free_day else TRIP_DEPARTS[1:]
            for dep in departs:
                for ret in TRIP_RETURNS:
                    s, e = local_dt(d, dep, tz), local_dt(end_day, ret, tz)
                    out.append(Candidate(stable_id("window", req.experience_id, s.isoformat(), e.isoformat()),
                                         s, e, label))
        d += timedelta(days=1)
    return out


def event_candidates(req: SchedulingRequest, tz: ZoneInfo, spec: WindowSpec) -> list[Candidate]:
    hours_options = sorted({h for h in (spec.min_hours, spec.max_hours) if h} or {2.0})
    pref = {p.lower()[:3] for p in req.preferred_days if p.lower()[:3] in DAY_NAMES}
    out: list[Candidate] = []
    d = req.search_range.start
    while d <= req.search_range.end:
        if not pref or DAY_NAMES[d.weekday()] in pref:
            for h in hours_options:
                t = local_dt(d, EVENT_DAY_START, tz)
                last = local_dt(d, EVENT_DAY_END, tz) - timedelta(hours=h)
                while t <= last:
                    e = t + timedelta(hours=h)
                    out.append(Candidate(stable_id("window", req.experience_id, t.isoformat(), e.isoformat()),
                                         t, e, "event"))
                    t += timedelta(minutes=30)
        d += timedelta(days=1)
    return out


def generate(req: SchedulingRequest, tz: ZoneInfo, spec: WindowSpec) -> list[Candidate]:
    return trip_candidates(req, tz, spec) if spec.kind == "trip" else event_candidates(req, tz, spec)


def make_candidate(req_experience_id: str, s: datetime, e: datetime, label: str) -> Candidate:
    return Candidate(stable_id("window", req_experience_id, s.isoformat(), e.isoformat()), s, e, label)
