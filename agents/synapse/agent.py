#!/usr/bin/env python3
"""Synapse: Jump agent entry point (Fetch.ai uAgent).

Run locally:          python agents/synapse/agent.py
Run with Agentverse:  JUMP_MAILBOX=true python agents/synapse/agent.py
                      then open the Agent Inspector link printed in the log and click "Connect" -> Mailbox.

Interfaces:
  * Agent Chat Protocol (ASI:One): free text or a SynapseInput JSON object
  * jump-synapse structured protocol (AgentRequest -> AgentResponse):
        SynapseInput        -> ExperienceBrief   (main contract; ExperienceBrief.scheduling_request goes to Ordinal)
        SynapseAnalyze      -> SynapseAnalysis   (brief + per-person signals; used by the /synapse UI)
        ExperienceFeedback  -> UserProfile       (user-approved post-trip feedback updates preferences)
  * REST: GET /health, POST /synapse/run  (body = AgentRequest)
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

from jump_shared.runtime import attach_chat, attach_rest, attach_structured, build_agent  # noqa: E402
from jump_synapse import VERSION  # noqa: E402
from jump_shared.contracts import ExperienceFeedback, SynapseInput, UserProfile  # noqa: E402
from jump_synapse import profiles as pf  # noqa: E402
from jump_synapse import store  # noqa: E402
from jump_synapse.core import analyze_payload, handle_chat, run  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

agent = build_agent("synapse", version=VERSION, readme_path=HERE / "README.md")


async def on_synapseinput(ctx: Context, payload: dict):
    inp = store.apply(ctx.storage, SynapseInput.model_validate(payload))
    # the engine is synchronous CPU work (plus optional LLM/oEmbed I/O); keep the event loop responsive.
    return await asyncio.to_thread(run, inp)


async def on_analyze(ctx: Context, payload: dict):
    return await asyncio.to_thread(analyze_payload, payload)


async def on_feedback(ctx: Context, payload: dict):
    fb = ExperienceFeedback.model_validate(payload)
    prefs = pf.from_feedback(fb)
    if prefs:
        store.save_prefs(ctx.storage, prefs)
    ctx.logger.info("feedback for %s: %d preference updates stored (approved=%s)",
                    fb.experience_id, len(prefs), fb.approved_by_user)
    uid = fb.user_id or (prefs[0].user_id if prefs else "unknown")
    return UserProfile(user_id=uid, display_name=uid, preferences=[p for p in prefs if p.user_id == uid])


async def on_chat(ctx: Context, sender: str, text: str) -> str:
    return await handle_chat(text)


HANDLERS = {"SynapseInput": on_synapseinput, "SynapseAnalyze": on_analyze, "ExperienceFeedback": on_feedback}
attach_chat(agent, "synapse", on_chat)
attach_structured(agent, "synapse", HANDLERS)
attach_rest(agent, "synapse", HANDLERS, version=VERSION)

if __name__ == "__main__":
    agent.run()
