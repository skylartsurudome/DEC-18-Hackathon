"""The chosen option as an event: RSVPs, shared costs re-split among the people who are in, a calendar invite.

The event is Atlas's EventProposal stored on the plan. Nothing here books or pays for anything.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from jump_shared.contracts import RSVP, AtlasPlan, EventProposal, ExpenseBreakdown, to_payload

from .models import Participant, Plan

LATE_JOINER = "Ask the organizer to re-run the plan to include you."
PRICE_NOTE = "estimated from the prices entered for this plan"


class EventBlocked(Exception):
    """The request can't apply to this plan's event; the message says why."""


def _names(plan: Plan) -> dict[str, str]:
    return {p.id: p.name for p in plan.participants}


def _proposal(plan: Plan) -> EventProposal:
    return EventProposal.model_validate(plan.proposal)


def _store(plan: Plan, q: EventProposal) -> None:
    """Save the event with honest counts: confirmed once enough people are in, back to proposed when not."""
    from jump_atlas import commit
    g = commit.going(q)
    status = "confirmed" if len(g) >= q.min_participants else "proposed"
    q = q.model_copy(update={"committed_count": len(g), "price_per_person_estimate": commit.current_price(q),
                             "status": status})
    plan.proposal = to_payload(q)
    plan.status = status


def choose(plan: Plan, label: str) -> None:
    from jump_atlas import commit
    stored = (plan.results or {}).get("plan")
    if not stored or not stored.get("recommendations"):
        raise EventBlocked("Find your options first.")
    atlas_plan = AtlasPlan.model_validate(stored)
    if label not in {r.label for r in atlas_plan.recommendations}:
        raise EventBlocked("That option isn't in your current options.")
    _store(plan, commit.propose(atlas_plan, label, group_id=f"grp_{plan.id}"))


def rsvp(plan: Plan, person: Participant, status: str) -> str:
    """Record an RSVP; returns the one-line change message ("Ben is in. 2 committed; ...")."""
    from jump_atlas import commit
    if not plan.proposal:
        raise EventBlocked("No option has been chosen yet.")
    p = _proposal(plan)
    if person.id not in p.selected.candidate.participants:
        raise EventBlocked(LATE_JOINER)
    q, change = commit.apply_rsvp(p, RSVP(event_id=p.event_id, user_id=person.id, status=status), names=_names(plan))
    _store(plan, q)
    return change["message"]


def drop_person(plan: Plan, participant_id: str) -> None:
    """Someone was removed from the plan: their RSVP leaves the event and the costs re-split."""
    if not plan.proposal:
        return
    p = _proposal(plan)
    _store(plan, p.model_copy(update={"rsvps": [r for r in p.rsvps if r.user_id != participant_id]}))


def _share(base: ExpenseBreakdown, going: list[str], viewer: str) -> tuple[Optional[float], dict[str, float]]:
    """The viewer's share among the people who are in (counting the viewer, if they're invited but not in yet)."""
    from jump_atlas import commit
    if viewer not in base.per_member:
        return None, {}
    among = going if viewer in going else [*going, viewer]
    mine = commit.resplit(base, among) if going else base
    items: dict[str, float] = {}
    for it in mine.items:
        if viewer in it.split_among:
            items[it.category] = round(items.get(it.category, 0.0) + it.per_person, 2)
    return mine.per_member.get(viewer), items


def event_view(plan: Plan, viewer: Participant) -> Optional[dict[str, Any]]:
    from jump_atlas import commit
    if not plan.proposal:
        return None
    p = _proposal(plan)
    names = _names(plan)
    g = commit.going(p)
    c = p.selected.candidate
    my_share, my_items = _share(c.expenses, g, viewer.id)
    return {
        "event_id": p.event_id, "title": p.title, "location": p.location.name, "start": c.start.isoformat(),
        "end": c.end.isoformat(), "status": p.status, "committed_count": len(g),
        "min_participants": p.min_participants, "price_per_person": commit.current_price(p),
        "rsvps": [{"participant_id": r.user_id, "name": names[r.user_id], "status": r.status}
                  for r in p.rsvps if r.user_id in names],
        "option": to_payload(p.selected), "invited": viewer.id in c.participants,
        "trip_over": c.end < datetime.now(timezone.utc),
        "my_share": my_share, "my_share_items": my_items,
    }


def calendar(plan: Plan) -> str:
    from jump_atlas import commit
    if not plan.proposal:
        raise EventBlocked("No option has been chosen yet.")
    p = _proposal(plan)
    g = commit.going(p)
    base = p.selected.candidate.expenses
    return commit.ics(p, g, commit.resplit(base, g) if g else base, names=_names(plan), price_note=PRICE_NOTE,
                      confirmed=p.status == "confirmed")
