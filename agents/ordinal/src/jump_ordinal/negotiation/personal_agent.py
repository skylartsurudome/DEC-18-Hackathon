"""Personal Ordinal agents.

``PersonalEvaluator`` is the private brain: it holds one person's calendar, workloads and preferences and turns a
``WindowProposal`` into a ``WindowVote`` with public fields only. The same evaluator runs inside a real uAgent
(``make_personal_agent``) and in the in-process fallback, so both paths give identical answers.

Seeds are derived deterministically from ``ORDINAL_SEED`` + user_id with HMAC, so personal-agent addresses are
stable and private; nothing is hardcoded.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
from datetime import date, datetime
from typing import Any, Optional

from jump_shared.contracts import AcademicWorkload, CalendarEvent, PersonalSchedulingPrefs, SchedulingConstraint
from jump_shared.runtime import agent_seed

from ..personal import PersonalCalendar, Vote, WindowSpec
from ..timegrid import Grid
from .protocol import NegotiationDone, WindowProposal, WindowVote, negotiation_protocol

PERSONAL_PORT = int(os.getenv("ORDINAL_PERSONAL_PORT", "8110"))


def spec_to_dict(spec: WindowSpec) -> dict[str, Any]:
    return {"kind": spec.kind, "travel_minutes": spec.travel_minutes, "min_nights": spec.min_nights,
            "max_nights": spec.max_nights, "min_hours": spec.min_hours, "max_hours": spec.max_hours,
            "range_start": spec.range_start.isoformat() if spec.range_start else None,
            "range_end": spec.range_end.isoformat() if spec.range_end else None,
            "allowed_days": sorted(d.isoformat() for d in spec.allowed_days)}


def spec_from_dict(d: dict[str, Any]) -> WindowSpec:
    return WindowSpec(kind=d.get("kind", "trip"), travel_minutes=int(d.get("travel_minutes") or 0),
                      min_nights=d.get("min_nights"), max_nights=d.get("max_nights"), min_hours=d.get("min_hours"),
                      max_hours=d.get("max_hours"),
                      range_start=datetime.fromisoformat(d["range_start"]) if d.get("range_start") else None,
                      range_end=datetime.fromisoformat(d["range_end"]) if d.get("range_end") else None,
                      allowed_days={date.fromisoformat(x) for x in d.get("allowed_days", [])})


class PersonalEvaluator:
    def __init__(self, user_id: str, events: list[CalendarEvent], workloads: list[AcademicWorkload],
                 prefs: Optional[PersonalSchedulingPrefs]):
        self.user_id = user_id
        self.events = [e for e in events if e.user_id == user_id]
        self.workloads = [w for w in workloads if w.user_id == user_id]
        self.prefs = prefs
        self._cache: dict[str, PersonalCalendar] = {}

    def calendar(self, search_start: str, search_end: str, tz: str,
                 constraints: list[dict[str, Any]] | None = None) -> PersonalCalendar:
        cons = [SchedulingConstraint.model_validate(c) for c in (constraints or [])]
        key = hashlib.sha256(json.dumps([search_start, search_end, tz, constraints or []], sort_keys=True,
                                        default=str).encode()).hexdigest()
        if key not in self._cache:
            grid = Grid.for_range(date.fromisoformat(search_start), date.fromisoformat(search_end), tz)
            self._cache[key] = PersonalCalendar(self.user_id, grid, self.events, self.workloads, self.prefs, cons)
        return self._cache[key]

    def vote(self, proposal: dict[str, Any]) -> dict[str, Any]:
        spec = spec_from_dict(proposal["spec"])
        pc = self.calendar(proposal["search_start"], proposal["search_end"], proposal["timezone"],
                           proposal.get("constraints"))
        focus = set(proposal.get("focus") or [])
        votes = []
        for wid, s, e in proposal["windows"]:
            v: Vote = pc.evaluate(datetime.fromisoformat(s), datetime.fromisoformat(e), spec,
                                  with_counter=wid in focus)
            d = v.as_public_dict()
            d["window_id"] = wid
            votes.append(d)
        return {"negotiation_id": proposal["negotiation_id"], "round": proposal["round"], "user_id": self.user_id,
                "has_data": pc.has_data, "hidden_workload_hours": pc.hidden_workload_hours, "votes": votes}


# ---------------------------------------------------------------------------
# Real uAgents
# ---------------------------------------------------------------------------


def personal_seed(user_id: str) -> str:
    """HMAC(ORDINAL_SEED, user_id): stable, private, never hardcoded."""
    base = agent_seed("ordinal", quiet=True)
    return "ordinal-personal-" + hmac.new(base.encode(), user_id.encode(), hashlib.sha256).hexdigest()


def personal_address(user_id: str) -> str:
    from uagents.crypto import Identity
    return Identity.from_seed(personal_seed(user_id), 0).address


def make_personal_agent(evaluator: PersonalEvaluator, port: int = PERSONAL_PORT):
    """A real uAgent with its own address that answers WindowProposal with WindowVote."""
    from uagents import Agent, Context

    agent = Agent(name=f"ordinal-personal-{evaluator.user_id}", seed=personal_seed(evaluator.user_id),
                  port=port, endpoint=[f"http://127.0.0.1:{port}/submit"], publish_agent_details=False,
                  enable_agent_inspector=False)
    proto = negotiation_protocol()

    @proto.on_message(WindowProposal, replies={WindowVote})
    async def _on_proposal(ctx: Context, sender: str, msg: WindowProposal) -> None:
        data = await asyncio.to_thread(evaluator.vote, msg.dict())
        await ctx.send(sender, WindowVote(**data))

    @proto.on_message(NegotiationDone)
    async def _on_done(ctx: Context, sender: str, msg: NegotiationDone) -> None:
        ctx.logger.info("negotiation %s settled on %s", msg.negotiation_id, msg.window_id)

    agent.include(proto, publish_manifest=False)
    return agent
