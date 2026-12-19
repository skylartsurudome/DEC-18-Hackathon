"""Spawn personal Ordinal agents in a uAgents ``Bureau`` and talk to them over real uAgent messages.

Each personal agent is a real ``uagents.Agent`` with its own address (seed = HMAC(ORDINAL_SEED, user_id)) that
holds exactly one person's private calendar, workloads and preferences. They run in the Ordinal process (same event
loop, own HTTP server on ``ORDINAL_PERSONAL_PORT``, default 8110) and are deliberately **not** registered on the
Almanac: they only talk to their coordinator. Messages between Ordinal and its personal agents are signed uAgent
envelopes on the ``jump-ordinal-negotiation`` protocol.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from uagents import Bureau, Context
from uagents_core.registration import BatchRegistrationPolicy

from .coordinator import LocalTransport
from .personal_agent import PERSONAL_PORT, PersonalEvaluator, make_personal_agent, personal_address
from .protocol import NegotiationDone, WindowProposal, WindowVote

log = logging.getLogger("jump.ordinal.bureau")


class PrivateRegistration(BatchRegistrationPolicy):
    """Personal agents stay off the public Almanac: they only ever talk to their own coordinator."""

    async def register(self) -> None:
        return None

    def add_agent(self, agent_info: Any, identity: Any) -> None:
        return None


def fixture_evaluators(user_ids: Optional[list[str]] = None) -> dict[str, PersonalEvaluator]:
    """Personal agents for the people whose data Ordinal holds (the labeled sample fixture + any ICS files)."""
    from datetime import date

    from jump_shared import fixtures as fx
    from jump_shared.contracts import DateRange

    from .. import adapters

    ids = user_ids or [m.user_id for m in fx.group().members]
    data = adapters.load_for(ids, DateRange(start=date(2027, 1, 1), end=date(2027, 1, 31)))
    prefs = {p.user_id: p for p in data.prefs}
    return {u: PersonalEvaluator(u, data.calendars, data.workloads, prefs.get(u)) for u in ids}


def build_bureau(evaluators: dict[str, PersonalEvaluator], port: int = PERSONAL_PORT,
                 loop=None) -> tuple[Bureau, dict[str, str]]:
    bureau = Bureau(port=port, endpoint=[f"http://127.0.0.1:{port}/submit"], registration_policy=PrivateRegistration(),
                    host="127.0.0.1", loop=loop, log_level=logging.WARNING)
    addresses: dict[str, str] = {}
    for uid, ev in evaluators.items():
        agent = make_personal_agent(ev, port=port)
        bureau.add(agent)
        addresses[uid] = agent.address
        assert agent.address == personal_address(uid)
    return bureau, addresses


class AgentTransport:
    """Coordinator side over real uAgent messages; people without a personal agent fall back to in-process."""

    mode = "agents"

    def __init__(self, ctx: Context, addresses: dict[str, str], local: Optional[LocalTransport] = None):
        self.ctx = ctx
        self.addresses = addresses
        self.local = local

    def actor(self, user_id: str) -> str:
        return self.addresses.get(user_id) or f"personal-agent:{user_id}"

    def has(self, user_id: str) -> bool:
        return user_id in self.addresses or bool(self.local and self.local.has(user_id))

    async def ask(self, user_id: str, proposal: dict[str, Any], timeout: float) -> Optional[dict[str, Any]]:
        addr = self.addresses.get(user_id)
        if addr is None:
            return await self.local.ask(user_id, proposal, timeout) if self.local else None
        reply, status = await self.ctx.send_and_receive(addr, WindowProposal(**proposal), response_type=WindowVote,
                                                        timeout=max(1, int(timeout)))
        if reply is None:
            log.warning("personal agent %s... did not answer: %s", addr[:16], getattr(status, "detail", status))
            return None
        return reply.dict()  # type: ignore[union-attr]

    async def done(self, user_id: str, msg: dict[str, Any]) -> None:
        addr = self.addresses.get(user_id)
        if addr:
            await self.ctx.send(addr, NegotiationDone(**msg))
