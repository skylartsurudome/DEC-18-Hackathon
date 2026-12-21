"""PersonalCalendar: one person's private, true-free-time model.

This object is what a personal Ordinal agent holds. It sees the person's calendar titles, workloads and
preferences, and answers questions about candidate windows with *public* information only (see privacy.py).

Slot statuses (higher wins when sources overlap):
    BUSY > PROTECTED > STUDY > SLEEP > FLEX > FREE
plus a separate "reserved" layer: invisible workload placed backwards from each deadline.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Optional

from jump_shared.contracts import AcademicWorkload, CalendarEvent, PersonalSchedulingPrefs, SchedulingConstraint

from . import privacy
from .timegrid import (
    DAY_NAMES, SLOTS_PER_HOUR, Grid, hours, in_daily_range, parse_hhmm, runs, to_slots,
)
from .workload import Estimate, estimate

FREE, FLEX, SLEEP, STUDY, PROTECTED, BUSY = range(6)
STATUS_NAME = {FREE: "free", FLEX: "flexible", SLEEP: "sleep", STUDY: "study", PROTECTED: "protected", BUSY: "busy"}

MIN_CHUNK_SLOTS = 4            # never reserve focus blocks shorter than 1 h (unless that is all that is left)
DEFAULT_MAX_EXTRA_FOCUS_H = 8  # extra focus hours per day on top of the person's routine study blocks
DEFAULT_WIND_DOWN_H = 1.0      # no reserved work in the last hour before sleep
DEFAULT_EXAM_REST_H = 2.0      # no reserved work in the last 2 h before an exam
TRIP_PREP_MIN = 30             # leave-home buffer before a trip (plus the person's extra travel buffer)
TRIP_RECOVERY_MIN = 30         # unpack / get home buffer after a trip
COMFORT_GAP_MIN = 60           # a gap this long between a commitment and departure feels comfortable


@dataclass
class Plan:
    reserved: list[Optional[str]]          # slot -> workload_id
    shortfall: dict[str, float]            # workload_id -> hours that could not be placed before the deadline
    estimates: dict[str, Estimate]

    @property
    def feasible(self) -> bool:
        return not any(v > 1e-6 for v in self.shortfall.values())


@dataclass
class Vote:
    """A personal agent's private evaluation of one window, reduced to public fields."""

    action: str                       # accept | reject
    public_reason: str = ""
    utility: float = 0.0
    sleep_ok: bool = True
    buffer_score: float = 1.0
    pref_score: float = 1.0
    flexible_overlap: bool = False
    replanned: bool = False
    estimated_workloads: int = 0      # unconfirmed estimates that this window depends on
    has_data: bool = True
    counter: Optional[tuple[datetime, datetime]] = None
    counter_reason: str = ""

    def as_public_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if k != "counter"}
        d["counter_start"] = self.counter[0].isoformat() if self.counter else None
        d["counter_end"] = self.counter[1].isoformat() if self.counter else None
        return d


@dataclass
class WindowSpec:
    """Public description of what is being scheduled (sent with every proposal)."""

    kind: str = "trip"                # trip | event
    travel_minutes: int = 0
    min_nights: Optional[int] = None
    max_nights: Optional[int] = None
    min_hours: Optional[float] = None
    max_hours: Optional[float] = None
    range_start: Optional[datetime] = None
    range_end: Optional[datetime] = None
    allowed_days: set[date] = field(default_factory=set)   # trip days that may be fully used (weekends, holidays)


class PersonalCalendar:
    def __init__(self, user_id: str, grid: Grid, events: list[CalendarEvent], workloads: list[AcademicWorkload],
                 prefs: Optional[PersonalSchedulingPrefs] = None, constraints: list[SchedulingConstraint] | None = None,
                 *, difficulty: dict[str, float] | None = None,
                 max_extra_focus_hours: float = DEFAULT_MAX_EXTRA_FOCUS_H,
                 wind_down_hours: float = DEFAULT_WIND_DOWN_H, exam_rest_hours: float = DEFAULT_EXAM_REST_H):
        self.user_id = user_id
        self.grid = grid
        self.events = [e for e in events if e.user_id == user_id]
        self.workloads = [w for w in workloads if w.user_id == user_id]
        self.constraints = [c for c in (constraints or []) if c.user_id in (None, user_id)]
        self.has_prefs = prefs is not None
        self.prefs = prefs or PersonalSchedulingPrefs(user_id=user_id)
        # Dates a person stated themselves ("busy the 9th-10th") are data too, even with no calendar connected.
        own_constraints = any(c.user_id == user_id for c in self.constraints)
        self.has_data = bool(self.events or self.workloads or prefs is not None or own_constraints)
        self.max_extra_slots = to_slots(max_extra_focus_hours)
        self.difficulty = difficulty or {}
        self.soft_constraints: list[SchedulingConstraint] = []

        n = grid.n
        self.status = [FREE] * n
        self.reason: list[Optional[str]] = [None] * n
        self.event_busy = [False] * n          # what a plain calendar app would show as busy
        self.no_reserve = [False] * n          # wind-down / pre-exam rest

        self.sleep_start = parse_hhmm(self.prefs.sleep_start, time(0))
        self.sleep_end = parse_hhmm(self.prefs.sleep_end, time(8))
        self.earliest_social = parse_hhmm(self.prefs.earliest_social_start)

        lt = grid.local_times
        wind_start = (datetime.combine(date(2000, 1, 2), self.sleep_start)
                      - timedelta(hours=wind_down_hours)).time()
        for i in range(n):
            if in_daily_range(lt[i], self.sleep_start, self.sleep_end):
                self._mark(i, SLEEP)
            elif wind_down_hours and in_daily_range(lt[i], wind_start, self.sleep_start):
                self.no_reserve[i] = True

        self._apply_study_blocks()
        for e in self.events:
            st = FLEX if e.flexible else BUSY
            for i in grid.span(e.start, e.end):
                self._mark(i, st, privacy.public_reason(e.kind))
                self.event_busy[i] = True
        for c in self.constraints:
            self._apply_constraint(c)

        self.estimates: dict[str, Estimate] = {}
        self.exam_days: set[date] = set()
        for w in self.workloads:
            est = estimate(w, difficulty=self.difficulty.get(w.course or "", 1.0))
            self.estimates[w.workload_id] = est
            if est.category in ("exam", "final"):
                due_local = w.due_at.astimezone(grid.tz)
                self.exam_days.add(due_local.date())
                for i in grid.span(w.due_at - timedelta(hours=exam_rest_hours), w.due_at):
                    self.no_reserve[i] = True
                if self.prefs.protect_day_before_exam:
                    for i in grid.day_span(due_local.date() - timedelta(days=1)):
                        self._mark(i, PROTECTED, privacy.PROTECTED_STUDY)
        self.base_plan = self.reserve()

    # ------------------------------------------------------------------ building
    def _mark(self, i: int, st: int, reason: Optional[str] = None) -> None:
        if st >= self.status[i]:
            self.status[i] = st
            if reason:
                self.reason[i] = reason

    def _apply_study_blocks(self) -> None:
        for spec in self.prefs.study_blocks:
            try:
                day_s, _, rng = spec.strip().partition(" ")
                a, _, b = rng.partition("-")
                dow = DAY_NAMES.index(day_s.lower()[:3])
                t0, t1 = parse_hhmm(a), parse_hhmm(b)
            except (ValueError, IndexError):
                continue
            for d in sorted(set(self.grid.local_dates)):
                if d.weekday() == dow:
                    for i in self.grid.day_span(d, t0, t1):
                        self._mark(i, STUDY, privacy.PROTECTED_STUDY)

    def _apply_constraint(self, c: SchedulingConstraint) -> None:
        if c.start is None or c.end is None:
            return
        if not c.hard or c.kind == "preference":
            self.soft_constraints.append(c)
            return
        st = PROTECTED if c.kind in ("protected", "deadline", "blackout", "sleep") else BUSY
        for i in self.grid.span(c.start, c.end):
            self._mark(i, st, privacy.safe_reason(c.public_reason))

    # ------------------------------------------------------------------ reservations
    def _reservable(self, i: int, blocked: Optional[range]) -> bool:
        if blocked is not None and blocked.start <= i < blocked.stop:
            return False
        return self.status[i] in (FREE, STUDY) and not self.no_reserve[i]

    def reserve(self, blocked: Optional[range] = None) -> Plan:
        """Backward (latest-first) placement of every workload before its deadline, EDF order."""
        g = self.grid
        dates = g.local_dates
        reserved: list[Optional[str]] = [None] * g.n
        extra: dict[date, int] = defaultdict(int)
        shortfall: dict[str, float] = {}
        order = sorted(self.workloads, key=lambda w: w.due_at, reverse=True)
        for w in order:
            est = self.estimates[w.workload_id]
            need = to_slots(est.hours)
            if need <= 0:
                continue
            due_i = g.index(w.due_at)
            if due_i <= 0:
                continue  # already past
            pending: list[int] = []
            tent: dict[date, int] = defaultdict(int)

            def commit() -> None:
                nonlocal need
                for j in pending:
                    reserved[j] = w.workload_id
                    if self.status[j] != STUDY:
                        extra[dates[j]] += 1
                need -= len(pending)

            i = due_i - 1
            while i >= 0 and need > 0:
                d = dates[i]
                ok = (reserved[i] is None and self._reservable(i, blocked)
                      and (self.status[i] == STUDY or extra[d] + tent[d] < self.max_extra_slots))
                if ok:
                    pending.append(i)
                    if self.status[i] != STUDY:
                        tent[d] += 1
                    if len(pending) >= need:
                        commit()
                        pending, tent = [], defaultdict(int)
                else:
                    if len(pending) >= MIN_CHUNK_SLOTS:
                        commit()
                    pending, tent = [], defaultdict(int)
                i -= 1
            if need > 0 and len(pending) >= min(need, MIN_CHUNK_SLOTS):
                commit()
            if need > 0:
                shortfall[w.workload_id] = hours(need)
        return Plan(reserved=reserved, shortfall=shortfall, estimates=self.estimates)

    @property
    def hidden_workload_hours(self) -> float:
        return round(sum(1 for r in self.base_plan.reserved if r) / SLOTS_PER_HOUR, 2)

    # ------------------------------------------------------------------ evaluating windows
    def away_span(self, start: datetime, end: datetime, spec: WindowSpec) -> range:
        extra = self.prefs.extra_travel_buffer_minutes
        if spec.kind == "trip":
            a = start - timedelta(minutes=TRIP_PREP_MIN + extra)
            b = end + timedelta(minutes=spec.travel_minutes + TRIP_RECOVERY_MIN + extra)
        else:
            a = start - timedelta(minutes=spec.travel_minutes + extra)
            b = end + timedelta(minutes=spec.travel_minutes)
        return self.grid.span(a, b)

    def evaluate(self, start: datetime, end: datetime, spec: WindowSpec, *, with_counter: bool = True) -> Vote:
        if not self.has_data:
            return Vote(action="accept", public_reason=privacy.UNKNOWN, utility=0.5, has_data=False)
        span = self.away_span(start, end, spec)
        reason = self._blocking_reason(span, spec)
        flex = any(self.status[i] == FLEX for i in span)
        replanned = False
        if reason is None:
            touched = any(self.base_plan.reserved[i] for i in span)
            if touched:
                replanned = True
                plan = self.reserve(blocked=span)
                if not plan.feasible:
                    reason = privacy.DEADLINE
        sleep_ok, buffer_score, pref_score = self._comfort(start, end, span, spec)
        n_est = self._estimates_in_play(start, end)
        if reason is not None:
            vote = Vote(action="reject", public_reason=reason, utility=0.0, sleep_ok=sleep_ok,
                        buffer_score=buffer_score, pref_score=pref_score, flexible_overlap=flex,
                        estimated_workloads=n_est)
            if with_counter:
                c = self.counter(start, end, spec)
                if c is not None:
                    vote.counter = c
                    vote.counter_reason = reason
            return vote
        utility = 0.55 + 0.15 * sleep_ok + 0.1 * buffer_score + 0.15 * pref_score - 0.1 * flex - 0.05 * replanned
        return Vote(action="accept", public_reason="free" if not flex else privacy.EVENT_REASON["exercise"],
                    utility=round(max(0.0, min(1.0, utility)), 3), sleep_ok=sleep_ok, buffer_score=buffer_score,
                    pref_score=pref_score, flexible_overlap=flex, replanned=replanned, estimated_workloads=n_est)

    def _blocking_reason(self, span: range, spec: WindowSpec) -> Optional[str]:
        worst, reason = -1, None
        for i in span:
            st = self.status[i]
            blocking = st in (BUSY, PROTECTED, STUDY) or (st == SLEEP and spec.kind != "trip")
            if blocking and st > worst:
                worst = st
                reason = privacy.SLEEP if st == SLEEP else (self.reason[i] or "busy")
                if st == BUSY:
                    break
        return reason

    def _comfort(self, start: datetime, end: datetime, span: range, spec: WindowSpec) -> tuple[bool, float, float]:
        tz = self.grid.tz
        s_local, e_local = start.astimezone(tz), end.astimezone(tz)
        home = (end + timedelta(minutes=spec.travel_minutes)).astimezone(tz)
        awake_at = lambda t: not in_daily_range(t, self.sleep_start, self.sleep_end)  # noqa: E731
        wake_plus = (datetime.combine(date(2000, 1, 1), self.sleep_end) + timedelta(minutes=30)).time()
        sleep_ok = awake_at(s_local.time()) and awake_at(home.time()) and not in_daily_range(
            s_local.time(), self.sleep_end, wake_plus)
        # buffer: comfortable gap between the last hard commitment and the start of the span
        comfy = to_slots((COMFORT_GAP_MIN + self.prefs.extra_travel_buffer_minutes) / 60)
        before = range(max(0, span.start - comfy), span.start)
        after = range(span.stop, min(self.grid.n, span.stop + comfy // 2))
        tight = any(self.status[i] == BUSY for i in before) or any(self.status[i] == BUSY for i in after)
        buffer_score = 0.9 if tight else 1.0
        pref = 1.0
        if self.earliest_social and s_local.time() < self.earliest_social:
            pref -= 0.4
        if spec.kind == "trip" and self.prefs.prefers_weekend_trips and spec.allowed_days:
            days = {s_local.date() + timedelta(days=k) for k in range(1, (e_local.date() - s_local.date()).days + 1)}
            if any(d not in spec.allowed_days for d in days):
                pref -= 0.2
        for c in self.soft_constraints:
            if c.start and c.end and c.start < end and c.end > start:
                pref -= 0.2
        return bool(sleep_ok), buffer_score, max(0.0, pref)

    def _estimates_in_play(self, start: datetime, end: datetime) -> int:
        horizon = end + timedelta(days=4)
        return sum(1 for w in self.workloads
                   if not self.estimates[w.workload_id].confirmed and start - timedelta(days=2) <= w.due_at <= horizon)

    # ------------------------------------------------------------------ counters
    def counter(self, start: datetime, end: datetime, spec: WindowSpec) -> Optional[tuple[datetime, datetime]]:
        """Smallest shift of this window that this person can accept (private search, public answer)."""
        for s, e in variants(start, end, spec):
            v = self.evaluate(s, e, spec, with_counter=False)
            if v.action == "accept":
                return s, e
        return None

    # ------------------------------------------------------------------ reports (public numbers + public labels)
    def day_report(self, d: date, frame: tuple[time, time] = (time(10), time(18))) -> dict:
        span = self.grid.day_span(d, frame[0], frame[1])
        looked = sum(1 for i in span if not self.event_busy[i] and self.status[i] != SLEEP)
        genuine = sum(1 for i in span if self.status[i] == FREE and not self.base_plan.reserved[i])
        breakdown: dict[str, float] = defaultdict(float)
        for i in span:
            wid = self.base_plan.reserved[i]
            if wid:
                breakdown[self.estimates[wid].public_label] += 0.25
            elif self.status[i] in (PROTECTED, STUDY):
                breakdown[privacy.PROTECTED_STUDY] += 0.25
            elif self.status[i] in (BUSY, FLEX):
                breakdown[self.reason[i] or "busy"] += 0.25
        return {"date": d.isoformat(), "frame": [frame[0].strftime("%H:%M"), frame[1].strftime("%H:%M")],
                "looked_free_hours": hours(looked), "genuinely_free_hours": hours(genuine),
                "breakdown": [{"label": k, "hours": round(v, 2)} for k, v in sorted(breakdown.items(), key=lambda kv: -kv[1])],
                "reserved_today_hours": round(sum(1 for i in self.grid.day_span(d) if self.base_plan.reserved[i]) / SLOTS_PER_HOUR, 2)}

    def workload_summary(self) -> list[dict]:
        """Public view of each estimate: label, hours, estimated vs confirmed, due date. No titles or courses."""
        out = []
        for w in sorted(self.workloads, key=lambda w: w.due_at):
            est = self.estimates[w.workload_id]
            out.append({"workload_id": w.workload_id, "label": est.public_label, "hours": est.hours,
                        "base_hours": est.base_hours, "buffer": est.buffer, "confirmed": est.confirmed,
                        "status": "confirmed" if est.confirmed else "estimated", "due_at": w.due_at.isoformat(),
                        "unplaced_hours": self.base_plan.shortfall.get(w.workload_id, 0.0)})
        return out

    def timeline(self, first: date, last: date) -> list[dict]:
        """Segments for the UI week view. Labels are public only."""
        g = self.grid
        lo = g.day_span(first).start
        hi = g.day_span(last).stop
        def key(i: int) -> tuple[str, str]:
            wid = self.base_plan.reserved[i]
            if wid:
                return "reserved", self.estimates[wid].public_label
            st = self.status[i]
            if st == FREE:
                return "free", ""
            if st == SLEEP:
                return "sleep", ""
            if st in (STUDY, PROTECTED):
                return "protected", privacy.PROTECTED_STUDY
            if st == FLEX:
                return "flexible", "flexible commitment"
            return "busy", self.reason[i] or "busy"
        segs: list[dict] = []
        cur, a = None, lo
        for i in range(lo, hi + 1):
            k = key(i) if i < hi else None
            if k != cur:
                if cur is not None:
                    segs.append({"start": g.at(a).isoformat(), "end": g.at(i).isoformat(),
                                 "status": cur[0], "label": cur[1]})
                cur, a = k, i
        return segs


def variants(start: datetime, end: datetime, spec: WindowSpec) -> list[tuple[datetime, datetime]]:
    """Candidate modifications ordered by size: shift start or end by 1 h, 2 h, 4 h, 1 day; shorten by a night."""
    H, D = timedelta(hours=1), timedelta(days=1)
    out: list[tuple[float, tuple[datetime, datetime]]] = []
    for mag, delta in ((1, H), (2, 2 * H), (4, 4 * H), (24, D)):
        for sign in (1, -1):
            out.append((mag, (start + sign * delta, end)))
            out.append((mag + 0.1, (start, end + sign * delta)))
            out.append((mag + 0.2, (start + sign * delta, end + sign * delta)))
    if spec.kind == "trip":
        out.append((12, (start, end - D)))
        out.append((12.1, (start + D, end)))
        for mag, delta in ((26, D + 2 * H), (28, D + 4 * H)):
            out.append((mag, (start + delta, end)))
    out.sort(key=lambda x: x[0])
    keep = []
    for _, (s, e) in out:
        if e <= s or not _respects(s, e, spec):
            continue
        keep.append((s, e))
    return keep


def _respects(s: datetime, e: datetime, spec: WindowSpec) -> bool:
    if spec.range_start and s < spec.range_start:
        return False
    if spec.range_end and e > spec.range_end:
        return False
    if spec.kind == "trip":
        tz = s.tzinfo
        nights = (e.date() - s.date()).days
        if spec.min_nights is not None and nights < spec.min_nights:
            return False
        if spec.max_nights is not None and nights > spec.max_nights:
            return False
        if nights < 1:
            return False
        del tz
    else:
        h = (e - s).total_seconds() / 3600
        if spec.min_hours is not None and h < spec.min_hours - 1e-6:
            return False
        if spec.max_hours is not None and h > spec.max_hours + 1e-6:
            return False
    return True
