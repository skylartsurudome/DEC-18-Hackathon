#!/usr/bin/env python3
"""Synapse: Jump agent entry point (Fetch.ai uAgent).

Run locally:          python agents/synapse/agent.py
Run with Agentverse:  JUMP_MAILBOX=true python agents/synapse/agent.py
                      then open the Agent Inspector link printed in the log and click "Connect" -> Mailbox.

Interfaces:
  * Agent Chat Protocol (ASI:One): free text or a SynapseInput JSON object
  * jump-synapse structured protocol: AgentRequest(contract="SynapseInput") -> AgentResponse(ExperienceBrief)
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
from jump_synapse.core import handle_chat, run_payload  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

agent = build_agent("synapse", version=VERSION, readme_path=HERE / "README.md")


async def on_synapseinput(ctx: Context, payload: dict):
    # run_payload is synchronous CPU work; keep the event loop responsive.
    return await asyncio.to_thread(run_payload, payload)


async def on_chat(ctx: Context, sender: str, text: str) -> str:
    return await handle_chat(text)


HANDLERS = {"SynapseInput": on_synapseinput}
attach_chat(agent, "synapse", on_chat)
attach_structured(agent, "synapse", HANDLERS)
attach_rest(agent, "synapse", HANDLERS, version=VERSION)

if __name__ == "__main__":
    agent.run()
