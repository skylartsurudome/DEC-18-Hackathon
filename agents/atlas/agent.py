#!/usr/bin/env python3
"""Atlas: Jump agent entry point (Fetch.ai uAgent).

Run locally:          python agents/atlas/agent.py
Run with Agentverse:  JUMP_MAILBOX=true python agents/atlas/agent.py
                      then open the Agent Inspector link printed in the log and click "Connect" -> Mailbox.

Interfaces:
  * Agent Chat Protocol (ASI:One): free text or a AtlasInput JSON object
  * jump-atlas structured protocol: AgentRequest(contract="AtlasInput") -> AgentResponse(AtlasPlan)
  * REST: GET /health, POST /atlas/run  (body = AgentRequest)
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
from jump_atlas import VERSION  # noqa: E402
from jump_atlas.core import handle_chat, run_payload  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

agent = build_agent("atlas", version=VERSION, readme_path=HERE / "README.md")


async def on_atlasinput(ctx: Context, payload: dict):
    # run_payload is synchronous CPU work; keep the event loop responsive.
    return await asyncio.to_thread(run_payload, payload)


async def on_chat(ctx: Context, sender: str, text: str) -> str:
    return await handle_chat(text)


HANDLERS = {"AtlasInput": on_atlasinput}
attach_chat(agent, "atlas", on_chat)
attach_structured(agent, "atlas", HANDLERS)
attach_rest(agent, "atlas", HANDLERS, version=VERSION)

if __name__ == "__main__":
    agent.run()
