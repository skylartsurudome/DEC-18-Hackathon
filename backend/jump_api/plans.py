"""The plan API for real groups: create a plan, join it, answer, and view it (privacy-safe)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from jump_shared.contracts import SynapseInput

from . import events, orchestrate
from .db import SessionDep
from .media import MediaStore
from .memories import delete_media, get_media
from .recap import forget_recap as recap_forget
from .models import Activity, Participant, Place, Plan, Rental
from .schemas import (Answers, ChooseOption, CreatePlan, JoinPlan, NewActivity, NewPlace, NewRental, PatchPlan,
                      RsvpBody, check_dates, interests_list)
from .security import current_participant, get_plan, hash_token, new_token, require_organizer, require_participant
from .views import activity_view, me_view, place_view, plan_view, rental_view

router = APIRouter(prefix="/v1")
MAX_PEOPLE = 30
LIMITS = {"places": 12, "activities": 12, "rentals": 4}
ITEMS = {"places": Place, "activities": Activity, "rentals": Rental}
# Plan settings the engines use: changing one makes computed options stale. Title, destination and origin are labels.
ENGINE_FIELDS = {"date_start", "date_end", "nights_min", "nights_max", "tz", "gas_price"}


def mark_stale(plan: Plan) -> None:
    """Options computed from old inputs are dropped. A chosen event stays: it is a snapshot of one option."""
    plan.results = None
    if plan.proposal is None:
        plan.status = "collecting"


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


NAME_MAX = 60   # the column's size


def unique_name(plan: Plan, name: str) -> str:
    """The name, or "Name 2", "Name 3"... if someone in the plan already has it (always within the column's size)."""
    taken = {p.name.lower() for p in plan.participants}
    base, n = name.strip()[:NAME_MAX], 2
    candidate = base
    while candidate.lower() in taken:
        suffix = f" {n}"
        candidate = base[:NAME_MAX - len(suffix)].rstrip() + suffix
        n += 1
    return candidate


@router.get("/interests")
def interests() -> list[dict]:
    return interests_list()


@router.post("/plans", status_code=201)
def create_plan(body: CreatePlan, session: Session = SessionDep) -> dict:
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
def join_plan(body: JoinPlan, plan: Plan = Depends(get_plan), session: Session = SessionDep) -> dict:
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
    me.car_seats = body.car_seats
    me.answered_at = datetime.now(timezone.utc)
    _forget_suggestion(plan, me)   # the chat-based suggestion has done its job: your own answers replace it
    return me_view(plan, me)


@router.patch("/plans/{plan_id}")
def update_plan(body: PatchPlan, plan: Plan = Depends(get_plan), me: Participant = Depends(require_organizer)) -> dict:
    changes = body.model_dump(exclude_unset=True)
    if changes.keys() & {"date_start", "date_end", "nights_min", "nights_max"}:
        try:
            check_dates(changes.get("date_start", plan.date_start), changes.get("date_end", plan.date_end),
                        changes.get("nights_min", plan.nights_min), changes.get("nights_max", plan.nights_max),
                        check_past=bool(changes.keys() & {"date_start", "date_end"}))
        except ValueError as exc:
            raise HTTPException(422, str(exc))
    stale = any(key in ENGINE_FIELDS and getattr(plan, key) != value for key, value in changes.items())
    for key, value in changes.items():
        setattr(plan, key, value)
    if stale:
        mark_stale(plan)
    return plan_view(plan, me)


def _add(plan: Plan, kind: str, item) -> None:
    items = getattr(plan, kind)
    if len(items) >= LIMITS[kind]:
        raise HTTPException(409, f"A plan can compare up to {LIMITS[kind]} {kind}. Remove one first.")
    items.append(item)
    mark_stale(plan)


@router.post("/plans/{plan_id}/places", status_code=201)
def add_place(body: NewPlace, plan: Plan = Depends(get_plan), _: Participant = Depends(require_organizer),
              session: Session = SessionDep) -> dict:
    place = Place(**body.model_dump())
    _add(plan, "places", place)
    session.flush()
    return place_view(place)


@router.post("/plans/{plan_id}/activities", status_code=201)
def add_activity(body: NewActivity, plan: Plan = Depends(get_plan), _: Participant = Depends(require_organizer),
                 session: Session = SessionDep) -> dict:
    activity = Activity(**body.model_dump())
    _add(plan, "activities", activity)
    session.flush()
    return activity_view(activity)


@router.post("/plans/{plan_id}/rentals", status_code=201)
def add_rental(body: NewRental, plan: Plan = Depends(get_plan), _: Participant = Depends(require_organizer),
               session: Session = SessionDep) -> dict:
    rental = Rental(**body.model_dump())
    _add(plan, "rentals", rental)
    session.flush()
    return rental_view(rental)


@router.delete("/plans/{plan_id}", status_code=204)
def delete_plan(plan: Plan = Depends(get_plan), _: Participant = Depends(require_organizer),
                session: Session = SessionDep, store: MediaStore = Depends(get_media)) -> Response:
    """Delete the plan and everything in it: people, answers, places, options, the event, photos and the recap."""
    delete_media(store, list(plan.memories))
    session.delete(plan)
    return Response(status_code=204)


@router.delete("/plans/{plan_id}/participants/{participant_id}", status_code=204)
def remove_participant(participant_id: str, plan: Plan = Depends(get_plan),
                       me: Participant = Depends(require_organizer), session: Session = SessionDep,
                       store: MediaStore = Depends(get_media)):
    """For removing a stale duplicate (someone who joined again on a new phone). Their answers go with them."""
    person = session.get(Participant, participant_id)
    if person is None or person.plan_id != plan.id:
        raise HTTPException(404, "That person isn't in this plan.")
    if person.id == me.id:
        raise HTTPException(409, "You're the organizer, so you can't remove yourself.")
    _remove_person(plan, person, store)
    return Response(status_code=204)


@router.delete("/plans/{plan_id}/me", status_code=204)
def leave_plan(plan: Plan = Depends(get_plan), me: Participant = Depends(require_participant),
               store: MediaStore = Depends(get_media)) -> Response:
    """Leave the plan: your answers, RSVP, photos and messages are deleted."""
    if me.role == "organizer":
        raise HTTPException(409, "You're the organizer: delete the plan instead.")
    _remove_person(plan, me, store)
    return Response(status_code=204)


def _remove_person(plan: Plan, person: Participant, store: MediaStore) -> None:
    """Everything of theirs goes: answers, RSVP, photos and messages, their chat-based suggestions, and the recap
    (it quoted them; the organizer makes it again). Options computed with their answers are dropped too."""
    theirs = [m for m in plan.memories if m.participant_id == person.id]
    delete_media(store, theirs)
    for m in theirs:
        plan.memories.remove(m)
    _forget_suggestion(plan, person)
    plan.participants.remove(person)
    events.drop_person(plan, person.id)
    recap_forget(plan)
    mark_stale(plan)


def _forget_suggestion(plan: Plan, person: Participant) -> None:
    first = (person.name.strip().split() or [""])[0].lower()
    if first in (plan.chat_suggestions or {}):
        plan.chat_suggestions = {k: v for k, v in plan.chat_suggestions.items() if k != first}


@router.delete("/plans/{plan_id}/{kind}/{item_id}", status_code=204)
def delete_item(kind: str, item_id: str, plan: Plan = Depends(get_plan), _: Participant = Depends(require_organizer),
                session: Session = SessionDep):
    model = ITEMS.get(kind)
    item = session.get(model, item_id) if model is not None else None
    if item is None or item.plan_id != plan.id:
        raise HTTPException(404, "That item isn't in this plan.")
    getattr(plan, kind).remove(item)
    mark_stale(plan)
    return Response(status_code=204)


@router.post("/plans/{plan_id}/plan")
def make_options(plan: Plan = Depends(get_plan), me: Participant = Depends(require_organizer)) -> dict:
    """Run Synapse, Ordinal and Atlas on everyone's answers (a few seconds) and return the plan with its options."""
    try:
        orchestrate.run_planning(plan)
    except orchestrate.PlanningBlocked as exc:
        raise HTTPException(409, str(exc))
    return plan_view(plan, me)


@router.post("/plans/{plan_id}/choose")
def choose_option(body: ChooseOption, plan: Plan = Depends(get_plan),
                  me: Participant = Depends(require_organizer)) -> dict:
    """Send one option to the group as an event card. Nothing is booked or paid."""
    try:
        events.choose(plan, body.label)
    except events.EventBlocked as exc:
        raise HTTPException(409, str(exc))
    return events.event_view(plan, me)


@router.post("/plans/{plan_id}/rsvp")
def rsvp(body: RsvpBody, plan: Plan = Depends(get_plan), me: Participant = Depends(require_participant)) -> dict:
    try:
        change = events.rsvp(plan, me, body.status)
    except events.EventBlocked as exc:
        raise HTTPException(409, str(exc))
    return {**events.event_view(plan, me), "change": change}


@router.get("/plans/{plan_id}/event.ics")
def calendar_invite(plan: Plan = Depends(get_plan), _: Participant = Depends(require_participant)) -> Response:
    try:
        body = events.calendar(plan)
    except events.EventBlocked as exc:
        raise HTTPException(404, str(exc))
    return Response(body, media_type="text/calendar",
                    headers={"content-disposition": 'attachment; filename="jump-trip.ics"'})
