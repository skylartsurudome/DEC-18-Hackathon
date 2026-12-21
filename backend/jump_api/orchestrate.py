"""From a real group's answers to three options.

Synapse reads everyone's interests, Ordinal finds dates around the days people said they can't do, and Atlas
generates and scores every trip configuration from the organizer's places, activities, rentals and the group's
own cars. Budgets go in as hard limits; nothing stored for the group to see names anyone's budget.
"""

from __future__ import annotations

import statistics
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from jump_shared.contracts import (
    AtlasInput, BudgetBounds, DateRange, DurationSpec, ExperienceBrief, GroupChatMessage, GroupMember, GroupProfile,
    OrdinalInput, Preference, SchedulingConstraint, SchedulingRequest, SchedulingResult, SynapseInput, UserProfile,
    to_payload,
)
from jump_synapse import lexicon

from .models import Participant, Plan, utcnow

ESTIMATED_MPG = 28              # a typical car; shown as an estimate wherever it affects a price
MILES_PER_DRIVE_HOUR = 48       # only when the organizer gave a drive time but no distance
ALL_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SHORT_RANGE_DAYS = 10           # a range this short means "these dates", weekdays included
MAX_DAY_PLANS = 4
# How much a place's features add to its "memorable" score (base 0.5, capped at 0.9). Atlas's Most Memorable pick
# compares these; they only ever come from what the organizer ticked.
FEATURE_MEMORABILITY = {"hot_tub": 0.1, "sauna": 0.1, "lakefront": 0.1, "lake_view": 0.08, "fireplace": 0.07,
                        "pool": 0.05}
# Interests that happen in the evening (a dinner isn't planned for 3 PM), unless the name says otherwise.
EVENING_INTERESTS = {"food", "nightlife", "concert", "karaoke", "movie", "board_games"}
DAYTIME_WORDS = ("breakfast", "brunch", "lunch", "picnic", "coffee", "cafe", "café", "bakery", "matinee")
NEED_ANSWERS = "Need at least 2 people's answers and 1 place first."
USER_NOTES = ("Gas isn't included", "Food isn't included")   # Atlas notes the group should see


class PlanningBlocked(Exception):
    """The plan can't be run yet; the message says what to add."""


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def answered(plan: Plan) -> list[Participant]:
    return [p for p in plan.participants if p.answered_at is not None and p.budget_max is not None]


def experience_id(plan: Plan) -> str:
    return f"exp_{plan.id}"


def group_id(plan: Plan) -> str:
    return f"grp_{plan.id}"


# ----------------------------------------------------------------------------------------------- engine inputs


def build_synapse_input(plan: Plan, people: list[Participant]) -> SynapseInput:
    gid = group_id(plan)
    profiles = []
    for p in people:
        prefs = [Preference(preference_id=f"pref_{p.id}_{k}", user_id=p.id, category=lexicon.OPTION_BY_KEY[k].category,
                            value=k, sentiment=1.0, strength=round(float(w), 3), kind="explicit", confidence=1.0,
                            user_confirmed=True)
                 for k, w in sorted((p.interests or {}).items()) if k in lexicon.OPTION_BY_KEY and float(w) > 0]
        profiles.append(UserProfile(user_id=p.id, display_name=p.name, timezone=plan.tz, preferences=prefs,
                                    budget_hard_max_usd=p.budget_max, has_car=bool(p.car_seats),
                                    car_seats=p.car_seats, willing_to_drive=bool(p.car_seats)))
    sender = next((p for p in people if p.role == "organizer"), people[0])
    idea = GroupChatMessage(message_id=f"msg_{plan.id}", group_id=gid, sender_id=sender.id,
                            sent_at=_aware(plan.created_at or utcnow()), text=plan.idea)
    group = GroupProfile(group_id=gid, name=plan.title,
                         members=[GroupMember(user_id=p.id, display_name=p.name, role=p.role) for p in people])
    return SynapseInput(experience_id=experience_id(plan), group=group, profiles=profiles, messages=[idea],
                        search_range=DateRange(start=plan.date_start, end=plan.date_end))


def build_ordinal_input(plan: Plan, people: list[Participant], brief: ExperienceBrief,
                        any_day: bool = False) -> OrdinalInput:
    from jump_ordinal.adapters.manual import parse_availability
    z = ZoneInfo(plan.tz)
    constraints: list[SchedulingConstraint] = []
    for p in people:
        for i, span in enumerate(p.unavailable or []):
            a, b = date.fromisoformat(span["start"]), date.fromisoformat(span["end"])
            constraints.append(SchedulingConstraint(
                constraint_id=f"busy_{p.id}_{i}", user_id=p.id, kind="busy", hard=True, public_reason="busy",
                start=datetime.combine(a, time(0), z), end=datetime.combine(b + timedelta(days=1), time(0), z)))
        if p.unavailable_text:
            constraints += parse_availability(p.unavailable_text, p.id, plan.date_start, plan.date_end, plan.tz)
    drives = [round(x.drive_hours * 60) for x in plan.places]
    req = SchedulingRequest(
        experience_id=brief.experience_id, group_id=brief.group_id, participants=[p.id for p in people],
        activity_type="trip", location_hint=plan.destination,
        duration=DurationSpec(min_nights=plan.nights_min, max_nights=plan.nights_max),
        search_range=DateRange(start=plan.date_start, end=plan.date_end), min_participants=len(people),
        travel_minutes_each_way=int(statistics.median(drives)) if drives else None, constraints=constraints,
        preferred_days=ALL_DAYS if any_day else [])
    return OrdinalInput(request=req)


def memorability(features: list[str]) -> float:
    return round(min(0.9, 0.5 + sum(FEATURE_MEMORABILITY.get(f, 0.0) for f in set(features))), 2)


def catalog_for_plan(plan: Plan, people: list[Participant]) -> tuple[dict, list[str]]:
    """Atlas's catalog, built only from what the organizer entered and the group answered. Returns (catalog, notes)."""
    notes: list[str] = []
    accs, guessed_miles = [], []
    for x in plan.places:
        miles = x.distance_miles
        if miles is None:
            miles = round(x.drive_hours * MILES_PER_DRIVE_HOUR)
            guessed_miles.append(x.name)
        feats = list(x.features or [])
        accs.append({"listing_id": x.id, "name": x.name, "location": plan.destination or x.name,
                     "price_per_night": float(x.price_per_night),
                     "fees": float(x.fees or 0), "capacity": int(x.sleeps), "bedrooms": x.bedrooms,
                     "drive_minutes_from_origin": round(x.drive_hours * 60), "one_way_miles": float(miles),
                     "area": "main", "features": feats, "url": x.url, "memorability": memorability(feats)})
    if plan.gas_price is not None and guessed_miles:
        notes.append(f"Gas for {', '.join(guessed_miles)} assumes about {MILES_PER_DRIVE_HOUR} miles per hour of "
                     "driving (no distance was entered).")
    owned = [{"owner": p.id, "name": f"{p.name}'s car", "seats": int(p.car_seats), "mpg": ESTIMATED_MPG,
              "mpg_estimated": True} for p in people if p.car_seats]
    rentals = [{"id": r.id, "name": r.name, "seats": int(r.seats), "price_per_day": float(r.price_per_day),
                "mpg": float(r.mpg or ESTIMATED_MPG), "mpg_estimated": r.mpg is None} for r in plan.rentals]
    acts = [activity_for_atlas(a) for a in plan.activities]
    catalog: dict[str, Any] = {
        "origin": {"name": plan.origin or "home"}, "destination": plan.destination or plan.title,
        "accommodations": accs, "activities": acts, "day_plan_mode": "per_activity",
        "transport": {"owned_vehicles": owned, "rentals": rentals, "transit": [], "gas_price_per_gallon": plan.gas_price},
    }
    if len(acts) >= 2:   # one day per activity, plus a day that fits in as much of the list as time allows
        catalog["day_plans"] = [{"id": f"act:{a['id']}", "label": a["name"], "activities": [a["id"]]}
                                for a in acts[:MAX_DAY_PLANS]]
        catalog["day_plans"].append({"id": "all", "label": "The full list",
                                     "activities": [a["id"] for a in acts]})
    return catalog, notes


def activity_for_atlas(a) -> dict:
    act = {"id": a.id, "name": a.name, "category": a.interest, "tags": [a.interest], "hours": float(a.hours),
           "cost_per_person": float(a.price_per_person), "weather_sensitive": bool(a.weather_sensitive)}
    if a.interest in EVENING_INTERESTS and not any(w in a.name.lower() for w in DAYTIME_WORDS):
        act["time_of_day"] = "evening"
    elif not a.weather_sensitive:
        act["daylight"] = False   # indoors: not cut off at sunset
    return act


def build_atlas_input(plan: Plan, people: list[Participant], brief: ExperienceBrief, schedule: SchedulingResult,
                      catalog: dict) -> AtlasInput:
    caps = {p.id: float(p.budget_max) for p in people}
    brief = brief.model_copy(update={
        "participants": [p.id for p in people], "title": plan.title,
        "budget": BudgetBounds(per_person_hard_max=min(caps.values()), per_member_hard_max=caps),
        "duration": DurationSpec(min_nights=plan.nights_min, max_nights=plan.nights_max),
        # Exact caps come from the budget bounds; the organizer controls places directly, so nothing else is
        # inferred as a hard rule from the plan's one-line idea.
        "hard_constraints": [],
    })
    return AtlasInput(brief=brief, schedule=schedule, options_catalog=catalog, hide_budgets=True,
                      names={p.id: p.name for p in people})


# ----------------------------------------------------------------------------------------------------- the run


def _seat_check(plan: Plan, people: list[Participant]) -> None:
    own = sum(int(p.car_seats or 0) for p in people)
    biggest_rental = max((int(r.seats) for r in plan.rentals), default=0)
    if not own and not biggest_rental:
        raise PlanningBlocked("Nobody has a car on this plan yet. Add a rental, or ask whoever can drive to add "
                              "their car's seats in their answers.")
    if own + biggest_rental < len(people):
        raise PlanningBlocked(f"The cars on this plan seat {own + biggest_rental} of the {len(people)} of you. "
                              "Add a bigger rental, or ask another driver to add their car.")


def _private_points(compact: dict) -> tuple[list, dict, int]:
    """Drop configurations rejected for someone's budget from the chart (their prices would hint at a limit)."""
    reasons = compact["reasons"]
    over = reasons.index("over_budget") if "over_budget" in reasons else None
    points, moved, hidden = [], {}, 0
    for i, p in enumerate(compact["points"]):
        if over is not None and p[3] == over:
            hidden += 1
            continue
        moved[i] = len(points)
        points.append(p)
    picks = {label: moved[i] for label, i in compact["picks"].items() if i in moved}
    return points, picks, hidden


def _blocker(plan: Plan, people: list[Participant], atlas: dict) -> Optional[str]:
    if atlas.get("recommendations"):
        return None
    sim = atlas.get("simulation", {})
    rejections = sim.get("rejection_reasons", {})
    if not sim.get("generated"):   # dates exist, but no car comes along on any of them (a car comes with its owner)
        return ("On the dates that work, nobody who's coming has a car with enough seats. Add a rental, or ask "
                "someone who's coming to add their car's seats in their answers.")
    if all(x.sleeps < len(people) for x in plan.places) and rejections.get("lodging_capacity"):
        return f"No place on the list sleeps all {len(people)} of you."
    reason = (atlas.get("revision_request") or {}).get("reason") or "No trip setup passed every check."
    if rejections.get("over_budget"):
        reason += " Try cheaper places or fewer nights, or ask people to double-check their budgets."
    return reason


def run_planning(plan: Plan) -> dict:
    """Run the three engines on the plan as it is now. Stores the privacy-safe results and returns them."""
    from jump_atlas import core as atlas
    from jump_atlas.compact import compact_plan
    from jump_ordinal import core as ordinal
    from jump_synapse import core as synapse

    people = answered(plan)
    if len(people) < 2 or not plan.places:
        raise PlanningBlocked(NEED_ANSWERS)
    _seat_check(plan, people)

    brief = synapse.run(build_synapse_input(plan, people))
    span_days = (plan.date_end - plan.date_start).days + 1
    any_day = span_days <= SHORT_RANGE_DAYS
    schedule = ordinal.run(build_ordinal_input(plan, people, brief, any_day), tz=plan.tz)
    notes: list[str] = []
    if not schedule.windows and not any_day:
        any_day = True
        schedule = ordinal.run(build_ordinal_input(plan, people, brief, any_day), tz=plan.tz)
        if schedule.windows:
            notes.append(f"Weekends alone don't fit a {plan.nights_min}-night trip, so these dates include weekdays.")

    results: dict[str, Any] = {
        "computed_at": utcnow().isoformat(), "included": [p.id for p in people],
        "unanswered": [p.name for p in plan.participants if p.answered_at is None],
        "plan": None, "points": [], "reasons": [], "picks": {}, "hidden_points": 0, "notes": notes, "blocker": None,
    }
    if not schedule.windows:
        results["blocker"] = (f"These dates don't leave room for a {plan.nights_min}-night trip. Widen the dates or "
                              "allow fewer nights.")
    else:
        catalog, cat_notes = catalog_for_plan(plan, people)
        atlas_plan = atlas.run(build_atlas_input(plan, people, brief, schedule, catalog))
        compact = compact_plan(to_payload(atlas_plan))
        for rec in compact["plan"].get("recommendations", []):   # per-person satisfaction scores stay private
            feats = rec["candidate"].get("features", {})
            rec["candidate"]["features"] = {k: v for k, v in feats.items() if not k.startswith("sat:")}
        points, picks, hidden = _private_points(compact)
        prov_notes = compact["plan"].get("provenance", {}).get("notes", [])
        results.update(plan=compact["plan"], points=points, reasons=compact["reasons"], picks=picks,
                       hidden_points=hidden, blocker=_blocker(plan, people, compact["plan"]),
                       notes=notes + cat_notes + [n for n in prov_notes if n.startswith(USER_NOTES)])
    # The engines' own inputs and outputs (brief, schedule) hold everyone's budgets and busy dates: they're used for
    # this run only and never stored. Only the privacy-safe results are kept.
    plan.results = results
    if plan.proposal is None:
        plan.status = "planned"
    return results
