"""Ordinal core: the entry points used by the backend API, the offline pipeline and tests.

Stable entry points (other agents depend on them): ``run``, ``run_payload``, ``run_request_payload``, ``demo_input``,
``summarize``, ``handle_chat``. Extra: ``run_revision_payload`` (Atlas), ``insights_payload`` (UI),
``feedback_payload`` (learned preferences).
"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from typing import Any, Optional

from jump_shared import fixtures as fx
from jump_shared.contracts import (
    AvailabilityRevisionRequest, DateRange, DurationSpec, OrdinalInput, SchedulingRequest, SchedulingResult,
)

from . import adapters, engine, nl
from .chat import ChatIntent, day_index, parse_with_llm
from .scoring import display_name
from .timegrid import fmt_dt

log = logging.getLogger("jump.ordinal")

# experience_id -> the last OrdinalInput we solved, so Atlas revisions can re-run with the same people and data
_LAST_INPUTS: dict[str, OrdinalInput] = {}
_MAX_CACHE = 64


def _remember(inp: OrdinalInput) -> None:
    if len(_LAST_INPUTS) >= _MAX_CACHE:
        _LAST_INPUTS.pop(next(iter(_LAST_INPUTS)))
    _LAST_INPUTS[inp.request.experience_id] = inp


# ---------------------------------------------------------------------------
# Engine entry points
# ---------------------------------------------------------------------------


def run(inp: OrdinalInput, remember: bool = True, **kw: Any) -> SchedulingResult:
    """OrdinalInput -> SchedulingResult using in-process personal agents (deterministic, no network).
    ``remember`` keeps the input for a later AvailabilityRevisionRequest (the demos); real plans pass False, so
    nobody's schedule outlives the run."""
    if remember:
        _remember(inp)
    return engine.solve_sync(inp, **kw)


def run_payload(payload: dict) -> SchedulingResult:
    return run(OrdinalInput.model_validate(payload))


def input_for_request(req: SchedulingRequest) -> tuple[OrdinalInput, list[str]]:
    """A bare SchedulingRequest (what Synapse sends): Ordinal supplies calendars itself from its adapters
    (connected ICS files / Canvas when configured, otherwise the labeled sample fixture)."""
    data = adapters.load_for(req.participants, req.search_range)
    inp = OrdinalInput(request=req, calendars=data.calendars, workloads=data.workloads, prefs=data.prefs)
    return inp, data.notes


def run_request_payload(payload: dict) -> SchedulingResult:
    req = SchedulingRequest.model_validate(payload)
    inp, notes = input_for_request(req)
    _remember(inp)
    return engine.solve_sync(inp, extra_notes=notes)


def revision_input(rev: AvailabilityRevisionRequest) -> tuple[OrdinalInput, set[str], list[str]]:
    """Widen the search the way Atlas asked: new duration, explicit bounds or +/- 1 week, partial group allowed."""
    base = _LAST_INPUTS.get(rev.experience_id)
    notes: list[str] = []
    if base is None:
        if rev.experience_id != fx.EXPERIENCE_ID:
            raise ValueError(f"No earlier scheduling request for experience '{rev.experience_id}'. "
                             "Send an OrdinalInput or SchedulingRequest first.")
        base = demo_input()
    req = base.request.model_copy(deep=True)
    req.duration = rev.required_duration
    start = rev.earliest_start.date() if rev.earliest_start else req.search_range.start - timedelta(days=7)
    end = rev.latest_end.date() if rev.latest_end else req.search_range.end + timedelta(days=7)
    req.search_range = DateRange(start=start, end=end)
    if rev.must_include:
        req.participants = list(dict.fromkeys([*req.participants, *rev.must_include]))
    if not rev.earliest_start and not rev.latest_end:
        notes.append(f"Revision: searched {start:%b %d} to {end:%b %d} (one week wider each side).")
        req.min_participants = max(1, req.min_participants - 1)
        notes.append(f"Revision: partial groups allowed (minimum {req.min_participants} people).")
    notes.append(f"Revision requested by Atlas: {rev.reason[:160]}")
    inp = base.model_copy(update={"request": req})
    return inp, set(rev.rejected_window_ids), notes


def run_revision_payload(payload: dict) -> SchedulingResult:
    rev = AvailabilityRevisionRequest.model_validate(payload)
    inp, exclude, notes = revision_input(rev)
    return engine.solve_sync(inp, exclude=exclude, must_include=rev.must_include, extra_notes=notes)


def insights_payload(payload: dict) -> dict:
    """UI data: per-person week timelines (public labels only), day reports, workload estimates, the reveal."""
    if isinstance(payload.get("input"), dict):
        inp = OrdinalInput.model_validate(payload["input"])
    elif isinstance(payload.get("request"), dict):
        inp, _ = input_for_request(SchedulingRequest.model_validate(payload["request"]))
    else:
        inp = demo_input()
    overrides = payload.get("overrides") or {}
    if overrides:  # "tap to edit the estimate": a user-confirmed number replaces Ordinal's guess
        wls = []
        for w in inp.workloads:
            h = overrides.get(w.workload_id)
            if h is not None:
                w = w.model_copy(update={"estimated_hours": max(0.0, min(40.0, float(h))), "estimate_source": "user",
                                         "confirmed": True, "remaining_fraction": 1.0})
            wls.append(w)
        inp = inp.model_copy(update={"workloads": wls})
    first = date.fromisoformat(payload["first"]) if payload.get("first") else date(2027, 1, 15)
    last = date.fromisoformat(payload["last"]) if payload.get("last") else first + timedelta(days=3)
    focus_day = date.fromisoformat(payload["focus_day"]) if payload.get("focus_day") else None
    out = engine.insights(inp, first, last, payload.get("focus_user"), focus_day)
    mode, _, _ = engine.data_mode(inp)
    out["provenance_mode"] = mode
    return out


def feedback_payload(payload: dict):
    """Accept/decline feedback -> learned preference nudges (with consent). Returns OrdinalFeedbackAck."""
    from jump_shared.contracts import Provenance

    from . import VERSION, store
    from .models import OrdinalFeedback, OrdinalFeedbackAck
    fb = OrdinalFeedback.model_validate(payload)
    learned = store.record(fb)
    msg = ("Thanks: nothing learned (accepted, no reason, or no consent)." if not learned else
           "Learned: " + ", ".join(f"{k}={v}" for k, v in learned.items() if k != "feedback_count"))
    return OrdinalFeedbackAck(user_id=fb.user_id, learned=learned, message=msg,
                              provenance=Provenance(mode="live", generated_by=f"ordinal@{VERSION}",
                                                    notes=["Stored locally; contains no calendar data."]))


def insights_contract(payload: dict):
    from jump_shared.contracts import Provenance

    from . import VERSION
    from .models import OrdinalInsights
    data = insights_payload(payload)
    return OrdinalInsights(experience_id=payload.get("experience_id"), insights=data,
                           provenance=Provenance(mode=data.get("provenance_mode", "mock"),
                                                 generated_by=f"ordinal@{VERSION}",
                                                 notes=["Public labels only: no titles, courses or reasons."]))


def demo_input() -> OrdinalInput:
    """The shared Tahoe sample input (fictional people, illustrative data)."""
    return OrdinalInput(request=_demo_request(), calendars=fx.calendars(), workloads=fx.workloads(),
                        prefs=fx.scheduling_prefs())


def _demo_request(**over: Any) -> SchedulingRequest:
    g = fx.group()
    base = dict(experience_id=fx.EXPERIENCE_ID, group_id=g.group_id, participants=[m.user_id for m in g.members],
                activity_type="ski_trip", location_hint="Lake Tahoe",
                duration=DurationSpec(min_nights=1, max_nights=3, preferred_nights=2),
                search_range=DateRange(start=date(2027, 1, 8), end=date(2027, 1, 24)), min_participants=5,
                travel_minutes_each_way=210, preferred_days=["fri", "sat", "sun"])
    base.update(over)
    return SchedulingRequest(**base)


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------


def summarize(result: SchedulingResult, max_chars: int = 3400) -> str:
    r = result
    lines = ["**Best windows**"]
    for w in r.windows:
        miss = ", ".join(f"{display_name(c.user_id)} ({c.public_reason})" for c in w.participants_unavailable)
        lines.append(f"{w.rank}. **{fmt_dt(w.start)} → {fmt_dt(w.end)}**: {len(w.participants_available)} available"
                     f"{' · missing ' + miss if miss else ''} · score {w.feasibility_score:.2f} · "
                     f"confidence {w.confidence:.2f}")
    if r.windows:
        lines.append(f"_Why #1:_ {r.windows[0].explanation}")
    if r.suggested_modifications:
        lines.append("**Smallest change that adds people**")
        lines += [f"- {m}" for m in r.suggested_modifications]
    if r.hidden_workload_hours:
        lines.append("**Invisible workload protected (hours):** " + ", ".join(
            f"{display_name(k)} {v:g}" for k, v in sorted(r.hidden_workload_hours.items(), key=lambda kv: -kv[1])))
    counters = sum(1 for s in r.negotiation_log if s.action == "counter")
    rejects = sum(1 for s in r.negotiation_log if s.action == "reject")
    rounds = max((s.round for s in r.negotiation_log if s.action != "accept"), default=0)
    if r.negotiation_log:
        lines.append(f"**Negotiation:** {rounds} rounds, {rejects} rejections and {counters} counter-proposals "
                     f"between personal agents. Friends see 'busy', never what or why.")
    if result.provenance.mode != "live":
        lines.append(f"_Data: {result.provenance.mode}. {' '.join(result.provenance.notes[:2])}_")
    text = "\n".join(lines)
    return text if len(text) <= max_chars else text[: max_chars - 1] + "…"


NL_HOW_TO = ("Send your own group in plain English, e.g. \"4 of us want a 2-night trip in February. I have a final "
             "Feb 12; Sam works Sundays 10-4; Maya is away Feb 5-7\" (or an `OrdinalInput` JSON with real calendars).")

HOW_TO = ("Send your own data as an `OrdinalInput` JSON object (request + calendars + workloads + prefs; schema: "
          "`shared/contracts/OrdinalInput.schema.json`), or a `SchedulingRequest`.")

ABOUT = ("**Ordinal by Jump** finds when a group is *genuinely* free. An empty calendar is not free time: I estimate "
         "the invisible workload calendars miss (exam prep, assignments, projects), reserve study time before each "
         "deadline, respect sleep and protected time, and let each person's private agent negotiate. Only "
         "availability and a public reason ever leave a personal agent.\n\nTry: \"When can my 6 friends do a "
         "2-night trip in January?\", \"How much free time does Jordan really have Sunday?\", \"Find a 2-hour "
         "study session for a group of 5 next week\".")


def _free_time_reply(it: ChatIntent) -> str:
    inp = demo_input()
    dow = day_index(it.day)
    focus_day = None
    if dow is not None:  # that weekday in the sample week of Jan 15-21, 2027
        focus_day = date(2027, 1, 15) + timedelta(days=(dow - 4) % 7)
    data = engine.insights(inp, date(2027, 1, 15), date(2027, 1, 18), None, focus_day)
    rv = data["reveal"]
    if not rv:
        return "I couldn't find a sample day to analyze."
    name = display_name(rv["user_id"])
    d = date.fromisoformat(rv["date"])
    person = next(p for p in data["people"] if p["user_id"] == rv["user_id"])
    parts = [f"**{name}'s {d:%A, %b} {d.day}** (sample data, {rv['frame'][0]}–{rv['frame'][1]})",
             f"- Calendar says: **{rv['looked_free_hours']:g} h free**",
             f"- Genuinely free: **{rv['genuinely_free_hours']:g} h**"]
    if rv["breakdown"]:
        parts.append("- Reserved instead: " + ", ".join(f"{b['label']} {b['hours']:g} h" for b in rv["breakdown"]))
    if person["workloads"]:
        parts.append("**Estimates behind it** (estimated = Ordinal's guess, confirmed = the user set it):")
        for w in person["workloads"]:
            due = date.fromisoformat(w["due_at"][:10])
            parts.append(f"- {w['label']}: {w['hours']:g} h ({w['status']}, due {due:%a %b} {due.day})")
    parts.append("Ordinal places work backwards from each deadline, keeps the day before an exam protected, never "
                 "uses sleep or the last hour before bed, and caps extra focus at 8 h/day on top of routine study "
                 "blocks.")
    parts.append(HOW_TO)
    return "\n".join(parts)


def _intent_input(it: ChatIntent) -> OrdinalInput:
    inp = demo_input()
    req = inp.request
    over: dict[str, Any] = {}
    parts = req.participants
    if it.group_size and 1 < it.group_size < len(parts):
        parts = parts[: it.group_size]
        over["participants"] = parts
        over["min_participants"] = max(1, it.group_size - 1)
    if it.intent == "event":
        hrs = it.hours or 2.0
        rng = (date(2027, 1, 11), date(2027, 1, 17)) if it.next_week else (date(2027, 1, 11), date(2027, 1, 22))
        over.update(activity_type="meetup", location_hint=None, travel_minutes_each_way=0,
                    duration=DurationSpec(min_hours=hrs, max_hours=hrs), search_range=DateRange(start=rng[0], end=rng[1]),
                    preferred_days=[it.day] if it.day else [], min_participants=over.get("min_participants",
                                                                                          len(parts)))
    elif it.nights:
        n = max(1, min(4, it.nights))
        over["duration"] = DurationSpec(min_nights=n, max_nights=n, preferred_nights=n)
    if over:
        inp = inp.model_copy(update={"request": _demo_request(**{**req.model_dump(), **over})})
    return inp


def _within_range(result: SchedulingResult, last: date, keep: int = 3) -> SchedulingResult:
    """Plain-English requests mean 'back by the end of the range': drop windows that run past it, re-rank."""
    inside = [w for w in result.windows if w.end.date() <= last] or result.windows
    ranked = [w.model_copy(update={"rank": i + 1}) for i, w in enumerate(inside[:keep])]
    return result.model_copy(update={"windows": ranked})


def _nights(w) -> int:
    return (w.end.date() - w.start.date()).days


def nl_reply(built: "nl.Built", result: SchedulingResult, method: str,
             full_length: Optional[SchedulingResult] = None) -> str:
    """Reply for a plain-English request: header, a table of windows, protected study time, what was understood."""
    sc, req = built.scenario, built.inp.request
    n = len(req.participants)
    shape = (f"{req.duration.preferred_nights}-night trip" if sc.kind == "trip"
             else f"{req.duration.max_hours:g}-hour get-together")
    rng = f"{req.search_range.start:%b %-d} – {req.search_range.end:%b %-d, %Y}"
    lines = [f"**Your group: {n} people, {shape}, {rng}** (computed from your message, not sample data)", ""]
    if result.windows:
        lines += ["| # | When | Who can come | Can't come |", "|---|---|---|---|"]
        for w in result.windows:
            miss = ", ".join(f"{display_name(c.user_id)} ({c.public_reason})" for c in w.participants_unavailable)
            span = f" ({_nights(w)} night{'s' if _nights(w) != 1 else ''})" if sc.kind == "trip" else ""
            lines.append(f"| {w.rank} | {fmt_dt(w.start)} → {fmt_dt(w.end)}{span} | {len(w.participants_available)}/{n}: "
                         f"{', '.join(display_name(u) for u in w.participants_available)} | {miss or '–'} |")
    else:
        lines.append("No window fits enough people in that range. Try a wider date range or a shorter plan.")
    if full_length is not None and full_length.windows:
        w = full_length.windows[0]
        miss = ", ".join(f"{display_name(c.user_id)} ({c.public_reason})" for c in w.participants_unavailable)
        lines += ["", f"**For the full {req.duration.preferred_nights} nights:** {fmt_dt(w.start)} → {fmt_dt(w.end)} "
                      f"with {len(w.participants_available)}/{n}" + (f"; can't come: {miss}" if miss else "")]
    prot = []
    for d in sc.deadlines:
        u = nl.uid(d.person)
        hrs = result.hidden_workload_hours.get(u)
        due = d.due.astimezone(nl.ZoneInfo(nl.TZ))
        txt = f"{d.person}: {d.title} {due:%a %b %-d}"
        if hrs:
            txt += f" → ~{hrs:g} h of {'prep' if d.kind == 'exam' else 'work'} reserved before it"
        if d.kind == "exam":
            txt += f"; {due - timedelta(days=1):%a %b %-d} kept free (day before the exam)"
        prot.append(txt)
    if prot:
        lines += ["", "**Protected study time:** " + " · ".join(prot)]
    if result.suggested_modifications:
        lines += ["", "**Smallest change that adds people:** " + result.suggested_modifications[0]]
    understood = built.understood + [f"Friend {i}: not named, no info (assumed free, unconfirmed)"
                                     for i in range(n - built.unnamed + 1, n + 1)]
    lines += ["", f"**What I understood** ({'rules' if method == 'rules' else 'LLM extraction, checked by code'}): "
              + " · ".join(understood)]
    if sc.notes:
        lines.append("_Notes: " + " ".join(sc.notes) + "_")
    lines += ["", "Wrong? Reply with a corrected line (e.g. \"Sam works Sat 9-1\"). Times are Pacific. "
              "For real calendars, send an `OrdinalInput` JSON with each person's events."]
    return "\n".join(lines)


async def handle_chat(text: str, transport_factory: Optional[Any] = None) -> str:
    """Text chat entry point.

    * JSON matching OrdinalInput / SchedulingRequest / AvailabilityRevisionRequest -> run on it
    * a question -> the labeled Tahoe sample, shaped by the question (trip length, event hours, group size, day)
    ``transport_factory(inp)`` may return a live negotiation transport (the agent passes one); default in-process.
    """
    stripped = (text or "").strip()
    if stripped.startswith("{"):
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            return f"That looks like JSON but I couldn't parse it ({exc.msg} at char {exc.pos}). {HOW_TO}"
        try:
            if "request" in payload:
                result = run_payload(payload)
            elif "participants" in payload and "search_range" in payload:
                result = run_request_payload(payload)
            elif "required_duration" in payload:
                result = run_revision_payload(payload)
            else:
                return ("I couldn't tell which contract that is. I accept `OrdinalInput` ({request, calendars, "
                        "workloads, prefs}), `SchedulingRequest` or `AvailabilityRevisionRequest`. " + HOW_TO)
            return summarize(result)
        except Exception as exc:  # validation errors become a helpful reply, never a stack trace
            msg = str(exc).splitlines()
            return f"I couldn't use that input: {' '.join(msg[:3])[:400]}\n\n{HOW_TO}"
    try:
        if stripped:
            sc, method = nl.extract(stripped)
            if sc.has_constraints:
                built = nl.build_input(sc)
                # caller-described people run in-process on exactly what they said (never the sample agents)
                result = _within_range(run(built.inp, max_windows=8), built.inp.request.search_range.end)
                meal = getattr(built.scenario, "meal", None)
                if meal and built.scenario.kind == "event":
                    lo, hi = {"breakfast": (7, 10), "lunch": (11, 14), "dinner": (17, 21)}[meal]
                    wide = engine.solve_sync(built.inp, max_windows=40)
                    keep = [w for w in wide.windows if lo <= w.start.astimezone(nl.ZoneInfo(nl.TZ)).hour <= hi]
                    if keep:
                        keep = [w.model_copy(update={"rank": i + 1}) for i, w in enumerate(keep[:3])]
                        result = result.model_copy(update={"windows": keep})
                full = None
                pref = built.inp.request.duration.preferred_nights
                if pref and result.windows and all(_nights(w) < pref for w in result.windows):
                    r2 = built.inp.request.model_copy(update={
                        "duration": DurationSpec(min_nights=pref, max_nights=pref, preferred_nights=pref),
                        "min_participants": min(2, len(built.inp.request.participants))})
                    alt = engine.solve_sync(built.inp.model_copy(update={"request": r2}), max_windows=3)
                    days = built.inp.request.preferred_days
                    keep = [w for w in alt.windows if not days or w.start.strftime("%a").lower() in days] or alt.windows
                    full = alt.model_copy(update={"windows": keep[:1]})
                return nl_reply(built, result, method, full)
        it = parse_with_llm(stripped) if stripped else ChatIntent()
        if it.intent == "about":
            return ABOUT
        if it.intent == "free_time":
            return _free_time_reply(it)
        inp = _intent_input(it)
        transport = transport_factory(inp) if transport_factory else None
        if transport is not None:
            result = await engine.solve(inp, transport)
        else:
            result = run(inp)
        head = ("Your message didn't say who is busy when, so here's what I do on a **sample friend group (fictional "
                "data)**:\n\n")
        reveal = ""
        if it.intent in ("trip", "sample"):
            data = engine.insights(inp, date(2027, 1, 15), date(2027, 1, 18), None, date(2027, 1, 17))
            rv = data["reveal"]
            if rv and rv["looked_free_hours"] - rv["genuinely_free_hours"] >= 2:
                reveal = (f"\n\n**Empty calendar ≠ free:** {display_name(rv['user_id'])}'s Sunday looks "
                          f"{rv['looked_free_hours']:g} h free but is {rv['genuinely_free_hours']:g} h genuinely free "
                          f"(exam prep + assignments before a Tuesday midterm).")
        return head + summarize(result) + reveal + "\n\n" + NL_HOW_TO
    except Exception as exc:  # never a stack trace in chat
        log.exception("chat failed")
        return f"Ordinal hit a snag on that one ({type(exc).__name__}). Try \"hi\" for a sample. {HOW_TO}"
