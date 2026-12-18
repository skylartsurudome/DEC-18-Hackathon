"""Jump on BAND: @Jump in any BAND chat turns the conversation into a plan.

    cd integrations/band/jump_band
    uv sync
    uv run python jump_agent.py

Credentials: agent_config.yaml (key `jump_agent`, gitignored) created by register_jump.sh,
plus .env with BAND_REST_URL / BAND_WS_URL.
"""

from __future__ import annotations

import asyncio
import logging

from dotenv import load_dotenv

from band import Agent
from band.core.simple_adapter import SimpleAdapter

from planner import plan_from_chat

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("jump_band")

TRIGGERS = ("plan", "jump", "trip", "go", "when", "where", "let's", "lets", "should")


class JumpAdapter(SimpleAdapter):
    """Deterministic adapter: no LLM required. Runs Synapse -> Ordinal -> Atlas on the room's history."""

    async def on_message(self, msg, tools, history, participants_msg, contacts_msg, *,
                         is_session_bootstrap, room_id):
        raw = list(getattr(history, "raw", None) or [])
        rows = [h for h in raw if isinstance(h, dict)]
        if not rows or rows[-1].get("content") != msg.content:  # history may already hold this message
            rows.append({"content": msg.content, "sender_name": msg.sender_name, "sender_type": msg.sender_type,
                         "message_type": "text"})
        text = (msg.content or "").lower()
        if not any(t in text for t in TRIGGERS):
            await tools.send_message("Hi! I'm Jump. Mention me with something like "
                                     "'@Jump plan our Tahoe trip' and I'll turn this chat into a real plan.",
                                     mentions=[msg.sender_id])
            return
        try:
            reply = await asyncio.to_thread(plan_from_chat, rows, room_id)
        except Exception as exc:  # never crash the agent on a bad turn
            logger.exception("planning failed")
            reply = f"I hit a snag planning this ({type(exc).__name__}). Try again in a moment."
        # BAND requires at least one mention per message: reply to whoever asked.
        await tools.send_message(reply, mentions=[msg.sender_id])


async def main() -> None:
    load_dotenv()
    agent = Agent.from_config("jump_agent", adapter=JumpAdapter())
    logger.info("Jump agent online. Agent ID: %s", agent.runtime.agent_id)
    async with agent:
        await agent.run_forever()


if __name__ == "__main__":
    asyncio.run(main())
