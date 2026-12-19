#!/usr/bin/env python3
"""Nostalgia: Jump agent entry point (Fetch.ai uAgent).

Run locally:          python agents/nostalgia/agent.py
Run with Agentverse:  JUMP_MAILBOX=true python agents/nostalgia/agent.py
                      then open the Agent Inspector link printed in the log and click "Connect" -> Mailbox.

Interfaces:
  * Agent Chat Protocol (ASI:One): free text or a NostalgiaInput JSON object
  * jump-nostalgia structured protocol: AgentRequest(contract="NostalgiaInput") -> AgentResponse(ExperienceRecap)
  * jump-nostalgia structured protocol: AgentRequest(contract="NostalgiaChatPaste", payload={"text": ...})
    -> a recap built from a pasted group chat
  * REST: GET /health, POST /nostalgia/run  (body = AgentRequest)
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
from jump_nostalgia import VERSION  # noqa: E402
from jump_nostalgia.core import handle_chat, run_paste_payload, run_payload  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

agent = build_agent("nostalgia", version=VERSION, readme_path=HERE / "README.md")


async def on_nostalgiainput(ctx: Context, payload: dict):
    # run_payload is synchronous CPU work; keep the event loop responsive.
    return await asyncio.to_thread(run_payload, payload)


async def on_chat_paste(ctx: Context, payload: dict):
    return await asyncio.to_thread(run_paste_payload, payload)


async def on_chat(ctx: Context, sender: str, text: str) -> str:
    return await handle_chat(text)


HANDLERS = {"NostalgiaInput": on_nostalgiainput, "NostalgiaChatPaste": on_chat_paste}
attach_chat(agent, "nostalgia", on_chat)
attach_structured(agent, "nostalgia", HANDLERS)
attach_rest(agent, "nostalgia", HANDLERS, version=VERSION)

if __name__ == "__main__":
    agent.run()
