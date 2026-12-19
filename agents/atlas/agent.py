#!/usr/bin/env python3
"""Atlas: Jump agent entry point (Fetch.ai uAgent).

Run locally:          python agents/atlas/agent.py
Run with Agentverse:  JUMP_MAILBOX=true python agents/atlas/agent.py
                      then open the Agent Inspector link printed in the log and click "Connect" -> Mailbox.

Interfaces:
  * Agent Chat Protocol (ASI:One): free text or a AtlasInput JSON object
  * jump-atlas structured protocol + REST (POST /atlas/run, body = AgentRequest):
      contract="AtlasInput"      -> AtlasPlan        (asks Ordinal for new windows once if nothing is feasible)
      contract="AtlasDemo"       -> AtlasPlan        payload {"weights"?}: the labeled Tahoe sample
      contract="EventProposal"   -> EventProposal    payload {"plan": AtlasPlan} | {"input": AtlasInput}, "label"?
      contract="RSVP"            -> EventProposal    payload {"event_id","user_id","status"} (+ "proposal" if unknown)
      contract="ConfirmedEvent"  -> ConfirmedEvent   payload {"event_id"} (+ "proposal" if unknown), includes .ics
  * GET /health
State: event proposals live in ctx.storage keyed by event_id. Nothing is ever booked or paid.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(HERE.parents[1] / "shared"))

from uagents import Context  # noqa: E402

from jump_shared.contracts import AtlasInput, EventProposal, SchedulingResult  # noqa: E402
from jump_shared.envelope import pack_request, to_payload  # noqa: E402
from jump_shared.runtime import attach_chat, attach_rest, attach_structured, build_agent, call_agent  # noqa: E402
from jump_atlas import VERSION  # noqa: E402
from jump_atlas import core  # noqa: E402
from jump_atlas.adapters import external_agents  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

agent = build_agent("atlas", version=VERSION, readme_path=HERE / "README.md")


async def on_atlasinput(ctx: Context, payload: dict):
    # The engine is synchronous CPU work; keep the event loop responsive.
    inp = AtlasInput.model_validate(payload)
    external = None
    if external_agents.configured():
        place = (inp.brief.destination_candidates[0].name if inp.brief.destination_candidates else "the destination")
        days = sorted({w.start.date() + timedelta(days=i) for w in (inp.schedule.windows[:3] if inp.schedule else [])
                       for i in range((w.end.date() - w.start.date()).days + 1)})
        external = await external_agents.consult(ctx, place, days)
    plan = await asyncio.to_thread(core.run, inp, None, external)
    if plan.recommendations or plan.revision_request is None:
        return plan
    # Nothing feasible: ask Ordinal once for different windows, then re-plan. Degrade gracefully.
    note = ""
    try:
        resp = await call_agent(ctx, "ordinal", pack_request("AvailabilityRevisionRequest", plan.revision_request),
                                timeout=25)
        if resp.ok and resp.contract == "SchedulingResult":
            sched = SchedulingResult.model_validate(resp.payload)
            retry = await asyncio.to_thread(core.run, inp.model_copy(update={"schedule": sched}), None, external)
            retry.provenance.notes.append("Re-planned once with revised windows from Ordinal.")
            return retry
        note = f"Asked Ordinal for new windows; it could not revise ({(resp.error or resp.contract)[:160]})."
    except Exception as exc:  # Ordinal down / unreachable
        note = f"Asked Ordinal for new windows; no answer ({type(exc).__name__})."
    plan.provenance.notes.append(note)
    return plan


def _load(ctx: Context, event_id: str | None) -> EventProposal | None:
    if not event_id:
        return None
    raw = ctx.storage.get(f"event:{event_id}")
    return EventProposal.model_validate(raw) if raw else None


def _save(ctx: Context, p: EventProposal) -> None:
    ctx.storage.set(f"event:{p.event_id}", to_payload(p))


async def on_proposal(ctx: Context, payload: dict):
    p = await asyncio.to_thread(core.propose_payload, payload)
    existing = _load(ctx, p.event_id)
    if existing is not None:   # same plan proposed again: keep real RSVPs, never reset them
        p = p.model_copy(update={"rsvps": existing.rsvps, "committed_count": existing.committed_count,
                                 "price_per_person_estimate": existing.price_per_person_estimate,
                                 "status": existing.status})
    _save(ctx, p)
    return p


async def on_rsvp(ctx: Context, payload: dict):
    body = payload.get("rsvp", payload)
    p, change = core.rsvp_payload(payload, _load(ctx, body.get("event_id")))
    _save(ctx, p)
    ctx.logger.info("rsvp %s", change["message"])
    return p


async def on_confirm(ctx: Context, payload: dict):
    p = _load(ctx, payload.get("event_id"))
    ev = core.confirm_payload(payload, p)
    if p is not None:
        _save(ctx, p.model_copy(update={"status": "confirmed"}))
    return ev


async def on_demo(ctx: Context, payload: dict):
    """Run on the labeled Tahoe sample with optional weights (used by the /atlas weight sliders)."""
    inp = core.demo_input().model_copy(update={"weights": dict(payload.get("weights") or {})})
    return await asyncio.to_thread(core.run, inp)


async def on_chat(ctx: Context, sender: str, text: str) -> str:
    return await core.handle_chat(text)


HANDLERS = {"AtlasInput": on_atlasinput, "AtlasDemo": on_demo, "EventProposal": on_proposal, "RSVP": on_rsvp,
            "ConfirmedEvent": on_confirm}
attach_chat(agent, "atlas", on_chat)
attach_structured(agent, "atlas", HANDLERS)
attach_rest(agent, "atlas", HANDLERS, version=VERSION)

if __name__ == "__main__":
    agent.run()
