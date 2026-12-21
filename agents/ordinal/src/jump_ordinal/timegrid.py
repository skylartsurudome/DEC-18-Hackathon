"""15-minute slot grid in the group's timezone, plus small interval helpers.

All arithmetic happens in UTC (aware datetimes), so daylight-saving transitions never
create or lose slots. Wall-clock questions ("what local date is this slot?", "is it
19:00 yet?") are answered by converting to the grid's timezone at the boundary.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from functools import cached_property
from zoneinfo import ZoneInfo

SLOT_MINUTES = 15
SLOT = timedelta(minutes=SLOT_MINUTES)
SLOTS_PER_HOUR = 60 // SLOT_MINUTES
DEFAULT_TZ = "America/Los_Angeles"

DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def parse_hhmm(value: str | None, default: time | None = None) -> time | None:
    if not value:
        return default
    hh, _, mm = value.strip().partition(":")
    return time(int(hh) % 24, int(mm or 0))


def aware(dt: datetime, tz: ZoneInfo) -> datetime:
    """Naive datetimes are interpreted in ``tz``; aware ones are kept."""
    return dt.replace(tzinfo=tz) if dt.tzinfo is None else dt


def local_dt(d: date, t: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(d, t, tz)


def hours(slots: int) -> float:
    return slots / SLOTS_PER_HOUR


def to_slots(hours_: float) -> int:
    """Round hours to the nearest whole slot (half up)."""
    return int(hours_ * SLOTS_PER_HOUR + 0.5)


@dataclass(frozen=True)
class Grid:
    """Slots ``[start, end)``; slot ``i`` covers ``[start + i*15min, start + (i+1)*15min)``."""

    start: datetime  # aware, UTC
    end: datetime    # aware, UTC
    tz: ZoneInfo

    @classmethod
    def for_range(cls, first_day: date, last_day: date, tz_name: str = DEFAULT_TZ,
                  days_before: int = 3, days_after: int = 8) -> "Grid":
        tz = ZoneInfo(tz_name)
        start = local_dt(first_day - timedelta(days=days_before), time(0), tz).astimezone(timezone.utc)
        end = local_dt(last_day + timedelta(days=days_after), time(0), tz).astimezone(timezone.utc)
        return cls(start=start, end=end, tz=tz)

    @cached_property
    def n(self) -> int:
        return int((self.end - self.start) / SLOT)

    def index(self, dt: datetime, *, ceil: bool = False) -> int:
        """Slot index containing ``dt`` (floor) or the first slot starting at/after it (ceil), clamped."""
        dt = aware(dt, self.tz).astimezone(timezone.utc)
        delta = (dt - self.start) / SLOT
        i = int(delta) if delta >= 0 else int(delta) - (0 if delta == int(delta) else 1)
        if ceil and delta != int(delta):
            i += 1
        return max(0, min(self.n, i))

    def span(self, start: datetime, end: datetime) -> range:
        """Slots overlapping ``[start, end)``."""
        return range(self.index(start), self.index(end, ceil=True))

    def at(self, i: int) -> datetime:
        return (self.start + i * SLOT).astimezone(self.tz)

    @cached_property
    def local_dates(self) -> list[date]:
        return [self.at(i).date() for i in range(self.n)]

    @cached_property
    def local_times(self) -> list[time]:
        return [self.at(i).time() for i in range(self.n)]

    def day_span(self, d: date, start: time = time(0), end: time | None = None) -> range:
        s = local_dt(d, start, self.tz)
        e = local_dt(d, end, self.tz) if end is not None and end > start else local_dt(d + timedelta(days=1), end or time(0), self.tz)
        return self.span(s, e)


def runs(flags: list[bool], lo: int = 0, hi: int | None = None) -> list[tuple[int, int]]:
    """Maximal ``[a, b)`` runs of True in ``flags[lo:hi]``."""
    hi = len(flags) if hi is None else hi
    out: list[tuple[int, int]] = []
    a = None
    for i in range(lo, hi):
        if flags[i] and a is None:
            a = i
        elif not flags[i] and a is not None:
            out.append((a, i))
            a = None
    if a is not None:
        out.append((a, hi))
    return out


def in_daily_range(t: time, start: time, end: time) -> bool:
    """Is wall-clock ``t`` inside a daily range that may wrap midnight (e.g. 23:00-07:00)?"""
    if start == end:
        return False
    if start < end:
        return start <= t < end
    return t >= start or t < end


def fmt_dt(dt: datetime) -> str:
    """'Fri Jan 15, 4:00 PM' (no leading zero, portable)."""
    h = dt.hour % 12 or 12
    ampm = "AM" if dt.hour < 12 else "PM"
    mins = f":{dt.minute:02d}"
    return f"{dt:%a %b} {dt.day}, {h}{mins} {ampm}"


def fmt_time(dt: datetime) -> str:
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"
