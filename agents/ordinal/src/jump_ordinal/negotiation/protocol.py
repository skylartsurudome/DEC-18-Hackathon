"""Negotiation wire messages (uAgents ``Model`` = pydantic v1: primitive fields only, ISO strings for times).

Round r: coordinator -> each personal agent: ``WindowProposal``; personal agent -> coordinator: ``WindowVote``.
After convergence the coordinator sends ``NegotiationDone`` (no reply expected).

Privacy: a vote carries accept/reject, a public reason from a fixed vocabulary, optional counter-window times,
numeric comfort scores and the number of hours protected. Never titles, courses or explanations.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from uagents import Model, Protocol

PROTOCOL_NAME = "jump-ordinal-negotiation"
PROTOCOL_VERSION = "1.0.0"


class WindowProposal(Model):
    negotiation_id: str
    round: int
    timezone: str
    search_start: str                 # ISO date: first day of the search range
    search_end: str                   # ISO date: last day of the search range
    spec: Dict[str, Any]              # WindowSpec as primitives (kind, travel_minutes, nights/hours bounds, ...)
    windows: List[List[str]]          # [[window_id, start_iso, end_iso], ...]
    focus: List[str] = []             # window ids for which a counter-proposal is wanted when rejecting
    constraints: List[Dict[str, Any]] = []   # public SchedulingConstraint dicts from the request


class WindowVote(Model):
    negotiation_id: str
    round: int
    user_id: str
    has_data: bool
    hidden_workload_hours: float
    votes: List[Dict[str, Any]]       # {window_id, action, public_reason, utility, ..., counter_start, counter_end}


class NegotiationDone(Model):
    negotiation_id: str
    window_id: str
    start: str
    end: str
    summary: str
    note: Optional[str] = None


def negotiation_protocol() -> Protocol:
    return Protocol(name=PROTOCOL_NAME, version=PROTOCOL_VERSION)
