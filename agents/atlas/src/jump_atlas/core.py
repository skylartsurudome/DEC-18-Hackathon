"""Atlas core: the entry points used by agent.py, the REST API, the conductor and tests.

``run`` is the full simulation engine (``planner``). ``baseline.py`` is kept only as a reference.
"""

from __future__ import annotations

import json

from jump_shared import fixtures as fx
from jump_shared.contracts import (
    RSVP, AtlasInput, AtlasPlan, ConfirmedEvent, EventProposal, ExperienceBrief, SchedulingResult,
)

from . import chat, commit, planner
from .search import run_search


def run(inp: AtlasInput, catalog: dict | None = None, external: dict | None = None) -> AtlasPlan:
    """Plan an experience. Catalog precedence: explicit arg > inp.options_catalog > shared sample catalog.

    ``external``: facts from external marketplace agents (see adapters/external_agents.consult)."""
    if catalog is None:
        catalog = inp.options_catalog
    return planner.run(inp, catalog, external)


def run_payload(payload: dict) -> AtlasPlan:
    inp = AtlasInput.model_validate(payload)
    return run(inp)


def _search_and_plan(inp: AtlasInput):
    res = run_search(inp, inp.options_catalog)
    return res, planner.build_plan(inp, res)


def demo_input(with_schedule: bool = True) -> AtlasInput:
    """The shared Tahoe sample input (fictional people, illustrative prices), with Ordinal's example windows."""
    schedule = _demo_schedule() if with_schedule else None
    return AtlasInput(brief=_demo_brief(), schedule=schedule)


def _demo_brief() -> ExperienceBrief:
    """Load the example ExperienceBrief produced by Synapse (shared/events)."""
    from jump_shared.config import SHARED_DIR
    path = SHARED_DIR / "events" / "03_synapse_to_atlas.ExperienceBrief.json"
    return ExperienceBrief.model_validate(json.loads(path.read_text()))


def _demo_schedule() -> SchedulingResult | None:
    from jump_shared.config import SHARED_DIR
    path = SHARED_DIR / "events" / "05_ordinal_to_atlas.SchedulingResult.json"
    try:
        return SchedulingResult.model_validate(json.loads(path.read_text()))
    except (OSError, ValueError):
        return None


def summarize(result: AtlasPlan) -> str:
    return chat.summarize(result)


async def handle_chat(text: str) -> str:
    """ASI:One chat entry point.

    * a JSON object matching AtlasInput -> run on it
    * anything else -> run the labeled Tahoe sample (with tweaks read from the text) so people see value fast
    """
    return await chat.handle(text, demo_input, _search_and_plan)


# ------------------------------------------------------------------------------------------- commitment


def propose_payload(payload: dict) -> EventProposal:
    """{"plan": AtlasPlan} or {"input": AtlasInput}, plus optional "label", "group_id", "title"."""
    if "plan" in payload:
        plan = AtlasPlan.model_validate(payload["plan"])
    elif "input" in payload:
        plan = run_payload(payload["input"])
    else:
        plan = run(demo_input())
    return commit.propose(plan, payload.get("label", "best_overall"),
                          group_id=payload.get("group_id") or fx.GROUP_ID, title=payload.get("title"))


def rsvp_payload(payload: dict, proposal: EventProposal | None = None) -> tuple[EventProposal, dict]:
    """RSVP fields (event_id, user_id, status) plus optional "proposal" (used when no stored state exists)."""
    rsvp = RSVP.model_validate(payload.get("rsvp", payload))
    if proposal is None:
        if "proposal" not in payload:
            raise ValueError("Unknown event: include the EventProposal as `proposal`.")
        proposal = EventProposal.model_validate(payload["proposal"])
    return commit.apply_rsvp(proposal, rsvp)


def confirm_payload(payload: dict, proposal: EventProposal | None = None) -> ConfirmedEvent:
    if proposal is None:
        proposal = EventProposal.model_validate(payload["proposal"])
    return commit.confirm(proposal)
