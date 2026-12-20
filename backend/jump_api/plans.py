"""The plan API for real groups: create a plan, join it, answer, and view it (privacy-safe)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from jump_shared.contracts import SynapseInput

from .db import get_session
from .models import Participant, Plan
from .schemas import Answers, CreatePlan, JoinPlan, interests_list
from .security import current_participant, get_plan, hash_token, new_token, require_participant
from .views import me_view, plan_view

router = APIRouter(prefix="/v1")
MAX_PEOPLE = 30


def chat_suggestions(chat_text: str) -> dict:
    """Per-person interest weights read from a pasted chat. Only the weights are kept, never the chat."""
    from jump_synapse import core as synapse
    from jump_synapse.parsing import parse_chat
    group, messages = parse_chat(chat_text)
    if not messages:
        return {}
    brief = synapse.run(SynapseInput(group=group, messages=messages))
    names = {m.user_id: m.display_name for m in group.members}
    out = {}
    for mp in brief.member_preferences:
        name = names.get(mp.user_id)
        if not name:
            continue
        weights = {k: round(float(v), 3) for k, v in mp.weights.items() if float(v) > 0}
        out[name.strip().split()[0].lower()] = {"name": name, "interests": weights}
    return out


def unique_name(plan: Plan, name: str) -> str:
    taken = {p.name.lower() for p in plan.participants}
    base, n = name.strip(), 2
    candidate = base
    while candidate.lower() in taken:
        candidate = f"{base} {n}"
        n += 1
    return candidate


@router.get("/interests")
def interests() -> list[dict]:
    return interests_list()


@router.post("/plans", status_code=201)
def create_plan(body: CreatePlan, session: Session = Depends(get_session)) -> dict:
    plan = Plan(title=body.idea.strip()[:120], idea=body.idea.strip(), origin=body.origin, date_start=body.date_start,
                date_end=body.date_end, nights_min=body.nights_min, nights_max=body.nights_max, tz=body.tz,
                chat_suggestions=chat_suggestions(body.chat_text) if body.chat_text else {})
    token = new_token()
    organizer = Participant(name=body.organizer_name.strip(), role="organizer", token_hash=hash_token(token))
    plan.participants.append(organizer)
    session.add(plan)
    session.flush()
    return {"plan_id": plan.id, "participant_id": organizer.id, "token": token}


@router.get("/plans/{plan_id}")
def get_plan_view(plan: Plan = Depends(get_plan),
                  viewer: Optional[Participant] = Depends(current_participant)) -> dict:
    return plan_view(plan, viewer)


@router.post("/plans/{plan_id}/join", status_code=201)
def join_plan(body: JoinPlan, plan: Plan = Depends(get_plan), session: Session = Depends(get_session)) -> dict:
    if len(plan.participants) >= MAX_PEOPLE:
        raise HTTPException(409, f"This plan is full ({MAX_PEOPLE} people).")
    token = new_token()
    person = Participant(name=unique_name(plan, body.name), role="member", token_hash=hash_token(token))
    plan.participants.append(person)
    session.flush()
    return {"participant_id": person.id, "token": token}


@router.put("/plans/{plan_id}/me")
def save_answers(body: Answers, plan: Plan = Depends(get_plan),
                 me: Participant = Depends(require_participant)) -> dict:
    me.interests = dict(body.interests)
    me.budget_max = round(body.budget_max, 2)
    me.unavailable = [{"start": s.start.isoformat(), "end": s.end.isoformat()} for s in body.unavailable]
    me.unavailable_text = body.unavailable_text
    me.car_seats = body.car_seats
    me.answered_at = datetime.now(timezone.utc)
    return me_view(plan, me)
