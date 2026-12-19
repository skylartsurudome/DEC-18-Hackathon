"""Ordinal engine: OrdinalInput -> SchedulingResult.

    personal calendars (private)  ->  negotiation rounds (agents or in-process)  ->  scoring  ->  top 3 + modifications

The async ``solve`` takes any transport; ``solve_sync`` runs the in-process transport and works whether or not an
event loop is already running (chat handlers, tests, the offline pipeline).
"""

from __future__ import annotations

import asyncio
import concurrent.futures
from datetime import date, datetime, time
from typing import Any, Optional

from jump_shared.contracts import (
    AvailabilityWindow, NegotiationStep, OrdinalInput, ParticipantConflict, Provenance, SchedulingResult, SourceRef,
)

from . import VERSION, privacy
from .negotiation.coordinator import Coordinator, LocalTransport, Outcome, Transport
from .negotiation.personal_agent import PersonalEvaluator
from .personal import PersonalCalendar
from .scoring import Scored, explain
from .timegrid import DEFAULT_TZ, Grid

MAX_WINDOWS = 3


def evaluators_for(inp: OrdinalInput) -> dict[str, PersonalEvaluator]:
    prefs = {p.user_id: p for p in inp.prefs}
    return {uid: PersonalEvaluator(uid, inp.calendars, inp.workloads, prefs.get(uid))
            for uid in inp.request.participants}


def private_strings(inp: OrdinalInput) -> list[str]:
    """Everything that must never appear in an output: event titles, workload titles, course names."""
    out = [e.title for e in inp.calendars] + [w.title for w in inp.workloads]
    out += [w.course for w in inp.workloads if w.course]
    return [s for s in out if s and len(s.strip()) >= 3]


def data_mode(inp: OrdinalInput) -> tuple[str, list[SourceRef], list[str]]:
    srcs = {e.source for e in inp.calendars}
    fixture_wl = any(w.workload_id.startswith("wl_") and w.user_id.startswith("usr_") for w in inp.workloads) and \
        "fixture" in srcs
    notes: list[str] = []
    if srcs and srcs <= {"fixture"}:
        mode = "mock"
        notes.append("Sample data: fictional people and calendars (Tahoe fixture).")
    elif "fixture" in srcs:
        mode = "mixed"
        notes.append("Mix of sample (fixture) and caller-supplied calendars.")
    elif not srcs and not inp.workloads and not inp.prefs:
        mode = "mock"
        notes.append("No calendars were supplied: availability is unknown, not confirmed.")
    else:
        mode = "live"
    sources = [SourceRef(name="tahoe sample fixture" if s == "fixture" else f"{s} calendar", kind="fixture"
                         if s == "fixture" else "user", is_mock=s == "fixture") for s in sorted(srcs)]
    if inp.workloads:
        sources.append(SourceRef(name="workload estimator (heuristic + user/history blend)", kind="computed",
                                 is_mock=fixture_wl))
    return mode, sources, notes


def _overlap_share(a: Scored, b: Scored) -> float:
    lo, hi = max(a.cand.start, b.cand.start), min(a.cand.end, b.cand.end)
    inter = max(0.0, (hi - lo).total_seconds())
    shorter = min((a.cand.end - a.cand.start).total_seconds(), (b.cand.end - b.cand.start).total_seconds())
    return inter / shorter if shorter > 0 else 0.0


def pick_top(scored: list[Scored], k: int = MAX_WINDOWS) -> list[Scored]:
    """Distinct options: one per date range, and no option mostly contained in a better one.
    Windows meeting ``min_participants`` always come first (``scored`` is pre-sorted that way)."""
    out: list[Scored] = []
    for s in scored:
        if any(s.cand.pair == o.cand.pair or _overlap_share(s, o) > 0.5 for o in out):
            continue
        out.append(s)
        if len(out) >= k:
            break
    if len(out) < k:  # small search ranges: relax the overlap rule rather than return fewer options
        for s in scored:
            if len(out) >= k:
                break
            if all(s.cand.pair != o.cand.pair for o in out):
                out.append(s)
        out.sort(key=lambda s: (s.meets_min, s.score), reverse=True)
    return out


async def solve(inp: OrdinalInput, transport: Optional[Transport] = None, *, tz: str = DEFAULT_TZ,
                max_windows: int = MAX_WINDOWS, round_timeout: float = 5.0,
                extra_notes: list[str] | None = None, exclude: set[str] | None = None,
                must_include: list[str] | None = None) -> SchedulingResult:
    local = LocalTransport(evaluators_for(inp))
    transport = transport or local
    extra_notes = list(extra_notes or [])
    coord = Coordinator(inp.request, transport, tz, round_timeout=round_timeout)
    try:
        outcome = await coord.run()
        failed = transport is not local and bool(coord.silent)
    except Exception as exc:  # the live path must never take the answer down with it
        failed = True
        extra_notes.append(f"Live negotiation error ({type(exc).__name__}).")
    if failed:
        extra_notes.append("Personal agent(s) offline or slow: negotiation simulated in-process with the same "
                           "logic (fallback).")
        coord = Coordinator(inp.request, local, tz, round_timeout=round_timeout)
        outcome = await coord.run()
    pool = [s for s in outcome.scored if s.cand.window_id not in (exclude or set())
            and all(u in s.available for u in (must_include or []))]
    top = pick_top(pool, max_windows)
    if top:
        await coord.announce(top[0])
    return build_result(inp, outcome, top, extra_notes)


def build_result(inp: OrdinalInput, outcome: Outcome, top: list[Scored], extra_notes: list[str]) -> SchedulingResult:
    req = inp.request
    n = len(req.participants)
    windows: list[AvailabilityWindow] = []
    for rank, s in enumerate(top, 1):
        protected = []
        if s.replanned:
            protected.append(f"Re-planned study time still fits before every deadline ({len(s.replanned)} "
                             f"{'person' if len(s.replanned) == 1 else 'people'})")
        if any(r == privacy.PROTECTED_STUDY for _, r in s.unavailable):
            protected.append("Protected study time was not overridden: affected people are listed as unavailable")
        elif s.available:
            protected.append("No protected study time, sleep or exam-eve overlaps for anyone who is available")
        windows.append(AvailabilityWindow(
            window_id=s.cand.window_id, start=s.cand.start, end=s.cand.end, rank=rank,
            participants_available=s.available,
            participants_unavailable=[ParticipantConflict(user_id=u, public_reason=r) for u, r in s.unavailable],
            feasibility_score=s.score, confidence=s.confidence, protected_time_respected=protected,
            travel_buffer_minutes=outcome.spec.travel_minutes if outcome.spec.kind == "trip" else 0,
            explanation=explain(s, n, outcome.spec, rank)))
    # suggest a change only where it adds people beyond what the chosen windows already offer
    covered = {}
    for s in top:
        covered[s.cand.pair] = max(covered.get(s.cand.pair, 0), len(s.available))
    full = bool(top) and not top[0].unavailable
    mods = []
    for _, text, pair, n_after in outcome.modifications:
        if covered.get(pair, -1) >= n_after:
            continue
        if full and n_after < n:
            continue  # a full-group option already exists; partial-group tweaks are noise
        mods.append(text)
    mods = mods[:3]
    if top and not top[0].meets_min:
        mods.insert(0, f"No window reaches the minimum of {req.min_participants} people in this range; "
                       f"try a wider date range or a shorter trip.")
    mode, sources, notes = data_mode(inp)
    neg_note = (f"Negotiation: {outcome.rounds} round(s) between {n} personal agents "
                f"({'real uAgent messages' if outcome.mode == 'agents' else 'in-process personal agents (simulated messaging)'}), "
                f"{outcome.elapsed_s * 1000:.0f} ms.")
    notes = notes + [neg_note] + outcome.notes + extra_notes
    if outcome.mode == "agents":
        sources.append(SourceRef(name="Ordinal personal agents (uAgents)", kind="agent"))
    result = SchedulingResult(
        experience_id=req.experience_id, windows=windows, suggested_modifications=mods,
        negotiation_log=outcome.log,
        hidden_workload_hours={u: round(h, 1) for u, h in outcome.hidden_hours.items() if h > 0},
        confidence=top[0].confidence if top else 0.3,
        provenance=Provenance(mode=mode, generated_by=f"ordinal@{VERSION}", sources=sources, notes=notes),
    )
    privacy.assert_no_leaks(result.model_dump(mode="json"), private_strings(inp))
    return result


def run_coro_sync(coro):
    """Run a coroutine to completion from sync code, even inside a running event loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def solve_sync(inp: OrdinalInput, **kw: Any) -> SchedulingResult:
    return run_coro_sync(solve(inp, **kw))


# ---------------------------------------------------------------------------
# Insights for the UI and chat: per-person timelines, day reports, workload estimates (public labels only)
# ---------------------------------------------------------------------------


def insights(inp: OrdinalInput, first: date, last: date, focus_user: Optional[str] = None,
             focus_day: Optional[date] = None, tz: str = DEFAULT_TZ) -> dict:
    req = inp.request
    grid = Grid.for_range(req.search_range.start, req.search_range.end, tz)
    prefs = {p.user_id: p for p in inp.prefs}
    people = []
    reveal = None
    for uid in req.participants:
        pc = PersonalCalendar(uid, grid, inp.calendars, inp.workloads, prefs.get(uid), req.constraints)
        entry = {"user_id": uid, "has_data": pc.has_data, "hidden_workload_hours": pc.hidden_workload_hours,
                 "timeline": pc.timeline(first, last), "workloads": pc.workload_summary(),
                 "days": [pc.day_report(d) for d in _days(first, last)]}
        people.append(entry)
    # the reveal: the person/day with the biggest gap between "looks free" and "genuinely free"
    best = None
    for p in people:
        for d in p["days"]:
            # rank by invisible workload Ordinal had to reserve (not by protected days, which are obvious)
            gap = sum(b["hours"] for b in d["breakdown"] if b["label"] != privacy.PROTECTED_STUDY
                      and b["label"] not in privacy.EVENT_REASON.values())
            if (focus_user and p["user_id"] != focus_user) or (focus_day and d["date"] != focus_day.isoformat()):
                continue
            if best is None or gap > best[0]:
                best = (gap, p["user_id"], d)
    if best:
        reveal = {"user_id": best[1], **best[2]}
    from .negotiation.personal_agent import personal_address
    agents = {}
    for uid in req.participants:
        try:
            agents[uid] = personal_address(uid)  # public addresses of the personal agents (not secrets)
        except Exception:  # pragma: no cover
            pass
    out = {"first": first.isoformat(), "last": last.isoformat(), "timezone": tz, "people": people, "reveal": reveal,
           "agents": agents}
    privacy.assert_no_leaks(out, private_strings(inp))
    return out


def _days(a: date, b: date) -> list[date]:
    from datetime import timedelta
    return [a + timedelta(days=i) for i in range((b - a).days + 1)]


_ = (datetime, time, NegotiationStep)
