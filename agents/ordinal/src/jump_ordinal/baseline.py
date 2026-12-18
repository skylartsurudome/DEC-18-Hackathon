"""BASELINE Ordinal engine: candidate windows + calendar overlap + naive workload protection.

Created by the lead session so the pipeline works on day one. The Ordinal owner
session replaces/extends it (workload estimation model, per-person agents that
negotiate over uAgents, learned preferences). Keep the signature
``run(inp: OrdinalInput) -> SchedulingResult``.

Privacy rule already enforced here: calendar titles never appear in output.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from jump_shared.contracts import (
    AvailabilityWindow, NegotiationStep, OrdinalInput, ParticipantConflict, Provenance,
    SchedulingResult, SourceRef,
)
from jump_shared.ids import stable_id

from . import VERSION

PT = ZoneInfo("America/Los_Angeles")
PUBLIC_REASON = {"class": "class", "work": "work shift", "social": "prior commitment", "exercise": "prior commitment",
                 "appointment": "prior commitment", "travel": "travel", "other": "prior commitment"}


def _candidate_windows(inp: OrdinalInput) -> list[tuple[datetime, datetime, str]]:
    """Weekend templates inside the search range: Fri 16:00 -> Sun 15:00, Sat 08:00 -> Mon 15:00, Sat 08:00 -> Sun 18:00."""
    out = []
    d = inp.request.search_range.start
    while d <= inp.request.search_range.end:
        if d.weekday() == 4:  # Friday
            out.append((datetime.combine(d, time(16), PT), datetime.combine(d + timedelta(days=2), time(15), PT), "fri-sun"))
        if d.weekday() == 5:  # Saturday
            out.append((datetime.combine(d, time(8), PT), datetime.combine(d + timedelta(days=2), time(15), PT), "sat-mon"))
            out.append((datetime.combine(d, time(8), PT), datetime.combine(d + timedelta(days=1), time(18), PT), "sat-sun"))
        d += timedelta(days=1)
    return [w for w in out if w[1].date() <= inp.request.search_range.end + timedelta(days=1)]


def run(inp: OrdinalInput) -> SchedulingResult:
    req = inp.request
    travel = timedelta(minutes=req.travel_minutes_each_way or 0)
    windows: list[AvailabilityWindow] = []
    log: list[NegotiationStep] = []
    hidden: dict[str, float] = {}
    for i, (start, end, label) in enumerate(_candidate_windows(inp)):
        wid = stable_id("window", req.experience_id, start.isoformat(), end.isoformat())
        available, conflicts, protected = [], [], []
        students_with_exam = set()
        for uid in req.participants:
            busy = [e for e in inp.calendars if e.user_id == uid and e.start < end and e.end > start and not e.flexible]
            reason = PUBLIC_REASON.get(busy[0].kind, "prior commitment") if busy else None
            # Naive invisible-workload rule: an exam within 48h after the trip ends needs study time at home.
            for w in inp.workloads:
                if w.user_id != uid or w.kind not in ("exam", "assignment"):
                    continue
                if w.kind == "exam" and 0 <= (w.due_at - start).total_seconds() / 3600 < 24 * 7:
                    students_with_exam.add(uid)
                gap_h = (w.due_at - (end + travel)).total_seconds() / 3600
                due_inside = start <= w.due_at <= end + travel
                if due_inside or (w.kind == "exam" and 0 <= gap_h < 30):
                    reason = reason or "protected study time"
                    hidden[uid] = max(hidden.get(uid, 0), w.estimated_hours)
            if reason:
                conflicts.append(ParticipantConflict(user_id=uid, public_reason=reason))
                log.append(NegotiationStep(round=1, actor=uid, action="reject", window_id=wid, public_reason=reason))
            else:
                available.append(uid)
        if students_with_exam & set(available):
            protected.append("Leaves study time at home before an upcoming exam")
        share = len(available) / max(1, len(req.participants))
        nights = (end.date() - start.date()).days
        fit = 1.0 if req.duration.preferred_nights in (None, nights) else 0.85
        score = round(share * fit, 3)
        windows.append(AvailabilityWindow(
            window_id=wid, start=start, end=end, rank=0, participants_available=available,
            participants_unavailable=conflicts, feasibility_score=score, confidence=0.6,
            protected_time_respected=protected, travel_buffer_minutes=int(travel.total_seconds() // 60),
            explanation=f"{len(available)} of {len(req.participants)} available ({label}, {nights} nights).",
        ))
    windows.sort(key=lambda w: (w.feasibility_score, -w.start.timestamp()), reverse=True)
    top = windows[:3]
    for r, w in enumerate(top, 1):
        w.rank = r
        log.append(NegotiationStep(round=2, actor="ordinal", action="propose" if r > 1 else "accept",
                                   window_id=w.window_id, public_reason=w.explanation))
    mods = []
    if top and top[0].participants_unavailable:
        mods.append("Shift the window or shorten it so the remaining participants can join.")
    return SchedulingResult(
        experience_id=req.experience_id, windows=top, suggested_modifications=mods, negotiation_log=log,
        hidden_workload_hours=hidden, confidence=0.6,
        provenance=Provenance(mode="mock", generated_by=f"ordinal-baseline@{VERSION}",
                              sources=[SourceRef(name="input payload", kind="user")],
                              notes=["Baseline heuristic engine; replace with the full Ordinal engine."]),
    )
