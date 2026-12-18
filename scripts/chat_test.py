#!/usr/bin/env python3
"""Send an Agent Chat Protocol message to a running Jump agent, the way ASI:One does.

    python scripts/chat_test.py synapse "what does my group want to do?"
    python scripts/chat_test.py atlas "$(cat shared/events/03_synapse_to_atlas.ExperienceBrief.json | python -c 'import json,sys;print(json.dumps({"brief":json.load(sys.stdin)}))')"

Works locally (JUMP_LOCAL=true, the default) against agents started with their launch scripts.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared"))

from uagents import Agent, Context, Protocol  # noqa: E402
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, TextContent, chat_protocol_spec  # noqa: E402

from jump_shared.runtime import LocalFirstResolver, agent_address, chat_text  # noqa: E402

if len(sys.argv) < 3:
    raise SystemExit(__doc__)
target, text = sys.argv[1], sys.argv[2]
dest = agent_address(target) if not target.startswith("agent1") else target

client = Agent(name="jump-chat-tester", seed=os.getenv("CHAT_TESTER_SEED", "jump-chat-tester-local-only"), port=8199,
               endpoint=["http://127.0.0.1:8199/submit"], resolve=LocalFirstResolver(), publish_agent_details=False,
               enable_agent_inspector=False)
proto = Protocol(spec=chat_protocol_spec)


@client.on_event("startup")
async def send(ctx: Context) -> None:
    ctx.logger.info(f"-> {target} ({dest[:20]}...): {text[:120]}")
    await ctx.send(dest, chat_text(text, end_session=False))


@proto.on_message(ChatMessage)
async def reply(ctx: Context, sender: str, msg: ChatMessage) -> None:
    for c in msg.content:
        if isinstance(c, TextContent):
            print("\n" + c.text + "\n")
    os._exit(0)


@proto.on_message(ChatAcknowledgement)
async def ack(ctx: Context, sender: str, msg: ChatAcknowledgement) -> None:
    ctx.logger.info("acknowledged")


client.include(proto)

if __name__ == "__main__":
    client.run()
