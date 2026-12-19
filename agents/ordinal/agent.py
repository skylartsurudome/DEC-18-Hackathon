#!/usr/bin/env python3
"""Ordinal: Jump agent entry point (Fetch.ai uAgent) + its personal agents.

Run locally:          python agents/ordinal/agent.py
Run with Agentverse:  JUMP_MAILBOX=true python agents/ordinal/agent.py
                      then open the Agent Inspector link printed in the log and click "Connect" -> Mailbox.

Interfaces:
  * Agent Chat Protocol (ASI:One): free text or a JSON contract (OrdinalInput / SchedulingRequest / revision)
  * jump-ordinal structured protocol: AgentRequest(contract=...) -> AgentResponse
      OrdinalInput, SchedulingRequest, AvailabilityRevisionRequest -> SchedulingResult
      OrdinalInsightsRequest -> OrdinalInsights (UI)        OrdinalFeedback -> OrdinalFeedbackAck
  * REST: GET /health, POST /ordinal/run  (body = AgentRequest)

Personal agents (JUMP_ORDINAL_NEGOTIATE=true, the default): one real uAgent per person whose calendar Ordinal holds,
in a Bureau on ORDINAL_PERSONAL_PORT (8110), same process and event loop. SchedulingRequests and chat questions are
negotiated with them over uAgent messages; if any is slow or down, Ordinal falls back to the in-process solver.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(HERE.parents[1] / "shared"))

from uagents import Context  # noqa: E402

from jump_shared.config import env_flag  # noqa: E402
from jump_shared.contracts import SchedulingRequest  # noqa: E402
from jump_shared.runtime import attach_chat, attach_rest, attach_structured, build_agent  # noqa: E402
from jump_ordinal import VERSION, core, engine  # noqa: E402
from jump_ordinal.negotiation.coordinator import LocalTransport  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("jump.ordinal.agent")

NEGOTIATE = env_flag("JUMP_ORDINAL_NEGOTIATE", True)
PERSONAL: dict[str, str] = {}      # user_id -> personal agent address (filled at startup)

agent = build_agent("ordinal", version=VERSION, readme_path=HERE / "README.md")


def live_transport(ctx: Context, inp):
    """Real uAgent negotiation when every participant has a personal agent and the data is Ordinal-held."""
    if not (NEGOTIATE and PERSONAL) or not all(u in PERSONAL for u in inp.request.participants):
        return None
    from jump_ordinal.negotiation.bureau import AgentTransport
    return AgentTransport(ctx, PERSONAL, LocalTransport(engine.evaluators_for(inp)))


async def on_ordinalinput(ctx: Context, payload: dict):
    # Caller-supplied calendars: personal evaluation runs in-process on exactly the data they sent.
    return await asyncio.to_thread(core.run_payload, payload)


async def on_schedulingrequest(ctx: Context, payload: dict):
    req = SchedulingRequest.model_validate(payload)
    inp, notes = core.input_for_request(req)
    core._remember(inp)
    transport = live_transport(ctx, inp)
    if transport is None:
        return await asyncio.to_thread(engine.solve_sync, inp, extra_notes=notes)
    return await engine.solve(inp, transport, extra_notes=notes)


async def on_revision(ctx: Context, payload: dict):
    return await asyncio.to_thread(core.run_revision_payload, payload)


async def on_insights(ctx: Context, payload: dict):
    return await asyncio.to_thread(core.insights_contract, payload)


async def on_feedback(ctx: Context, payload: dict):
    return await asyncio.to_thread(core.feedback_payload, payload)


async def on_chat(ctx: Context, sender: str, text: str) -> str:
    return await core.handle_chat(text, transport_factory=lambda inp: live_transport(ctx, inp))


HANDLERS = {"OrdinalInput": on_ordinalinput, "SchedulingRequest": on_schedulingrequest,
            "AvailabilityRevisionRequest": on_revision, "OrdinalInsightsRequest": on_insights,
            "OrdinalFeedback": on_feedback}
attach_chat(agent, "ordinal", on_chat)
attach_structured(agent, "ordinal", HANDLERS)
attach_rest(agent, "ordinal", HANDLERS, version=VERSION)


def main() -> None:
    if not NEGOTIATE:
        agent.run()
        return
    from jump_ordinal.negotiation.bureau import build_bureau, fixture_evaluators
    loop = asyncio.get_event_loop_policy().get_event_loop()
    bureau, addresses = build_bureau(fixture_evaluators(), loop=loop)
    PERSONAL.update(addresses)
    for uid, addr in addresses.items():
        log.info("personal agent %s -> %s", uid, addr)

    async def both() -> None:
        await asyncio.gather(agent.run_async(), bureau.run_async())

    try:
        loop.run_until_complete(both())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
