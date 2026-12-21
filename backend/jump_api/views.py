"""What each person may see of a plan. Other people's budgets, unavailable dates and notes never leave the server."""

from __future__ import annotations

from typing import Any, Optional

from .models import Activity, Participant, Place, Plan, Rental
from .schemas import INTEREST_KEYS


def _first(name: str) -> str:
    return (name.strip().split() or [""])[0].lower()


def suggested_interests(plan: Plan, person: Participant) -> dict[str, float]:
    s = (plan.chat_suggestions or {}).get(_first(person.name)) or {}
    return {k: round(min(1.0, float(v)), 2) for k, v in (s.get("interests") or {}).items()
            if k in INTEREST_KEYS and float(v) > 0}


def place_view(x: Place) -> dict[str, Any]:
    return {"id": x.id, "name": x.name, "url": x.url, "price_per_night": x.price_per_night, "fees": x.fees,
            "sleeps": x.sleeps, "bedrooms": x.bedrooms, "drive_hours": x.drive_hours,
            "distance_miles": x.distance_miles, "features": x.features or []}


def activity_view(a: Activity) -> dict[str, Any]:
    return {"id": a.id, "name": a.name, "price_per_person": a.price_per_person, "interest": a.interest,
            "hours": a.hours, "weather_sensitive": a.weather_sensitive}


def rental_view(r: Rental) -> dict[str, Any]:
    return {"id": r.id, "name": r.name, "seats": r.seats, "price_per_day": r.price_per_day, "mpg": r.mpg}


def me_view(plan: Plan, p: Participant) -> dict[str, Any]:
    return {"id": p.id, "name": p.name, "role": p.role, "interests": p.interests or {}, "budget_max": p.budget_max,
            "unavailable": p.unavailable or [], "unavailable_text": p.unavailable_text, "car_seats": p.car_seats,
            "answered": p.answered_at is not None, "suggested_interests": suggested_interests(plan, p)}


def plan_view(plan: Plan, viewer: Optional[Participant]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": plan.id, "title": plan.title, "idea": plan.idea, "date_start": plan.date_start.isoformat(),
        "date_end": plan.date_end.isoformat(), "status": plan.status,
        "participants": [{"id": p.id, "name": p.name, "role": p.role, "answered": p.answered_at is not None}
                         for p in plan.participants],
    }
    if viewer is None:
        return out
    out.update({
        "destination": plan.destination, "origin": plan.origin, "tz": plan.tz, "nights_min": plan.nights_min,
        "nights_max": plan.nights_max, "gas_price": plan.gas_price,
        "me": me_view(plan, viewer), "is_organizer": viewer.role == "organizer",
        "places": [place_view(x) for x in plan.places],
        "activities": [activity_view(a) for a in plan.activities],
        "rentals": [rental_view(r) for r in plan.rentals],
        "options": None, "event": None, "recap_ready": plan.recap is not None,
    })
    return out
