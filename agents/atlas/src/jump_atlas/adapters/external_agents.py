"""External Agentverse marketplace agents (hackathon requirement: other creators' agents).

Atlas consults them over the official Agent Chat Protocol with a timeout, parses their free-text answers
deterministically, and lets the parsed facts change the simulation (e.g. a weather agent's storm calls shift
the Monte Carlo storm odds). Never blocking: no address configured / no reply / unparseable -> skipped, labeled.

Configure (env, comma-separated `role=address[|creator]`):
    ATLAS_EXTERNAL_AGENTS="weather=agent1q...|Some Team"
Replies only arrive when Atlas itself is reachable (JUMP_MAILBOX=true or a public endpoint).

Candidates found via the public Agentverse search API on 2026-12-18 (active, Agent Chat Protocol; NOT yet
verified with a live round-trip from Atlas, so nothing is enabled by default):
    "Weather Wind Cloud Temperature"  agent1qvyhacx8ej9kxj3l3tsjmxfgsnkcw4fr2029tdlenruk9nyjuaxru9fj5pp
    "WeatherMCPServer"                agent1qgggh8wy6ux2xwkc267cfpxk390c4ve0ts23yz5d9l6qsnckyvs2zpx08gq
    "Smart Trip Planner"              agent1qdq96u8ukn6hua5ag5ay3nmcy4wjujt52mn552k77st3r8rvf0wj2d7mc9l
"""

from __future__ import annotations

import os
import re
from datetime import date, datetime, timezone
from typing import Optional
from uuid import uuid4

from jump_shared.contracts import SourceRef

ROLES = ("weather",)
TIMEOUT_S = 12


def configured() -> dict[str, tuple[str, Optional[str]]]:
    out: dict[str, tuple[str, Optional[str]]] = {}
    for part in os.getenv("ATLAS_EXTERNAL_AGENTS", "").split(","):
        if "=" not in part:
            continue
        role, rest = part.split("=", 1)
        addr, _, creator = rest.strip().partition("|")
        if addr.startswith("agent1"):
            out[role.strip()] = (addr, creator or None)
    return out


async def ask(ctx, address: str, text: str, timeout: int = TIMEOUT_S) -> Optional[str]:
    """One chat-protocol question; returns the reply text or None. Never raises."""
    try:
        from uagents_core.contrib.protocols.chat import ChatMessage, TextContent
        msg = ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                          content=[TextContent(type="text", text=text)])
        reply, _status = await ctx.send_and_receive(address, msg, response_type=ChatMessage, timeout=timeout)
        if reply is None:
            return None
        return " ".join(c.text for c in reply.content if getattr(c, "type", "") == "text").strip() or None
    except Exception:
        return None


_STORM = re.compile(r"(storm|blizzard|heavy snow|snow showers|\b\d+(?:\.\d+)?\s*(?:in|inch|inches|cm)\b of snow)", re.I)


def parse_weather(text: str, days: list[date]) -> dict[str, float]:
    """Per-day storm probability from a weather agent's free text. Only days the text actually mentions."""
    out: dict[str, float] = {}
    chunks = re.split(r"(?<=[.\n;])\s+", text)
    for d in days:
        keys = {d.strftime("%A").lower(), d.strftime("%a").lower(), d.strftime("%b %-d").lower(),
                d.strftime("%B %-d").lower(), d.isoformat()}
        hits = [c for c in chunks if any(k in c.lower() for k in keys)]
        if not hits:
            continue
        out[d.isoformat()] = 0.8 if any(_STORM.search(c) for c in hits) else 0.15
    return out


async def consult(ctx, place: str, days: list[date]) -> dict:
    """Ask configured agents; returns {"storm_prob": {...}, "sources": [SourceRef], "notes": [...]}."""
    result: dict = {"storm_prob": {}, "sources": [], "notes": []}
    agents = configured()
    if "weather" in agents and days:
        addr, creator = agents["weather"]
        q = (f"Weather forecast for {place} for {days[0]:%A %B %-d} to {days[-1]:%A %B %-d %Y}: "
             f"expected snowfall and storms per day?")
        text = await ask(ctx, addr, q)
        now = datetime.now(timezone.utc)
        if text:
            sp = parse_weather(text, days)
            result["storm_prob"] = sp
            result["sources"].append(SourceRef(name="external weather agent", kind="agent", creator=creator,
                                               agent_address=addr, retrieved_at=now, is_mock=False))
            result["notes"].append(f"External weather agent {addr[:14]}... answered; it mentioned "
                                   f"{len(sp)} of {len(days)} trip days" + (" (used in storm odds)." if sp else "."))
        else:
            result["notes"].append(f"External weather agent {addr[:14]}... did not answer within {TIMEOUT_S} s; "
                                   "skipped.")
    return result
