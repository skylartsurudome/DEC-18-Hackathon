"""Ordinal core: the entry points used by agent.py, the REST API and tests.

``run`` is the engine. It currently delegates to ``baseline.run``; replace that
with the full engine while keeping the signature and the output contract.
"""

from __future__ import annotations

import json

from jump_shared import fixtures as fx
from jump_shared.contracts import OrdinalInput, SchedulingResult

from .baseline import run as _baseline_run


def run(inp: OrdinalInput, *args, **kwargs) -> SchedulingResult:
    return _baseline_run(inp, *args, **kwargs)


def run_payload(payload: dict) -> SchedulingResult:
    inp = OrdinalInput.model_validate(payload)
    return run(inp)


def run_request_payload(payload: dict) -> SchedulingResult:
    """Accept a bare SchedulingRequest (what Synapse sends). Ordinal supplies calendars itself.

    Until live calendar adapters exist, participants' data comes from the labeled sample fixture.
    """
    from jump_shared.contracts import SchedulingRequest
    req = SchedulingRequest.model_validate(payload)
    return run(OrdinalInput(request=req, calendars=fx.calendars(), workloads=fx.workloads(), prefs=fx.scheduling_prefs()))


def demo_input() -> OrdinalInput:
    """The shared Tahoe sample input (fictional people, illustrative prices)."""
    return OrdinalInput(request=_demo_request(), calendars=fx.calendars(), workloads=fx.workloads(),
                        prefs=fx.scheduling_prefs())


def _demo_request():
    from jump_shared.contracts import DateRange, DurationSpec, SchedulingRequest
    from datetime import date
    g = fx.group()
    return SchedulingRequest(experience_id=fx.EXPERIENCE_ID, group_id=g.group_id,
                             participants=[m.user_id for m in g.members], activity_type="ski_trip",
                             location_hint="Lake Tahoe", duration=DurationSpec(min_nights=1, max_nights=3, preferred_nights=2),
                             search_range=DateRange(start=date(2027, 1, 8), end=date(2027, 1, 24)),
                             min_participants=5, travel_minutes_each_way=210)


def summarize(result: SchedulingResult) -> str:
    r = result
    lines = ["**Best windows**"]
    for w in r.windows:
        lines.append(f"{w.rank}. {w.start:%a %b %d %I:%M %p} -> {w.end:%a %b %d %I:%M %p}: "
                     f"{len(w.participants_available)} available, score {w.feasibility_score:.2f}. {w.explanation}")
    if r.hidden_workload_hours:
        lines.append("Protected invisible workload (hours): " + ", ".join(f"{k}: {v:g}" for k, v in r.hidden_workload_hours.items()))
    lines += [f"Suggestion: {m}" for m in r.suggested_modifications]
    if result.provenance.mode != "live":
        lines.append(f"_Data mode: {result.provenance.mode} ({'; '.join(result.provenance.notes) or 'sample data'})_")
    return "\n".join(lines)


async def handle_chat(text: str) -> str:
    """ASI:One chat entry point.

    * a JSON object matching OrdinalInput -> run on it
    * anything else -> run the labeled Tahoe sample so people see value in 30 seconds
    """
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            result = run_payload(json.loads(stripped))
            return summarize(result)
        except Exception as exc:  # validation errors become a helpful reply
            return f"I couldn't read that as OrdinalInput: {str(exc)[:400]}"
    inp = demo_input()
    result = run(inp)
    return "Here's what I do, on a sample friend group (fictional data):\n\n" + summarize(result) + (
        "\n\nSend me a OrdinalInput JSON object to run on your own data.")
