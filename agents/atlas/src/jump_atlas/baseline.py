"""BASELINE Atlas engine: honest exhaustive enumeration over a small option space.

Created by the lead session so the pipeline works on day one. The Atlas owner
session replaces/extends it (richer itineraries, stochastic weather sims,
live data adapters, explainable comparisons, visualization feed). Keep the
signature ``run(inp: AtlasInput, catalog: dict) -> AtlasPlan``.

Every count in SimulationResult is the number actually generated/evaluated.
"""

from __future__ import annotations

import itertools
import time as _time
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from jump_shared.contracts import (
    Accommodation, ActivitySlot, AtlasInput, AtlasPlan, CandidateScore, ExpenseBreakdown, ExpenseItem,
    ExperienceCandidate, Location, Provenance, RankedExperience, SimulationResult, SourceRef, TransportPlan,
)
from jump_shared.ids import stable_id

from . import VERSION

PT = ZoneInfo("America/Los_Angeles")
DEFAULT_WEIGHTS = {"preference": 0.25, "value": 0.20, "fairness": 0.15, "logistics": 0.15,
                   "availability": 0.10, "weather": 0.05, "convenience": 0.05, "resilience": 0.05}


def _windows(inp: AtlasInput):
    if inp.schedule and inp.schedule.windows:
        return [(w.window_id, w.start, w.end, w.participants_available or inp.brief.participants) for w in inp.schedule.windows]
    d = inp.brief.preferred_dates.start if inp.brief.preferred_dates else datetime.now(PT).date()
    while d.weekday() != 4:
        d += timedelta(days=1)
    s = datetime.combine(d, time(16), PT)
    return [("win_default", s, s + timedelta(days=1, hours=23), inp.brief.participants)]


def _transport_options(cat, n_people):
    t = cat["transport"]
    owned = t["owned_vehicles"]
    rentals = {r["id"]: r for r in t["rentals"]}
    opts = []
    if owned:
        own = owned[0]
        opts.append(("own+compact", [(own["name"], own["seats"], own["mpg"], 0.0), (rentals["rent_compact"]["name"], 5, rentals["rent_compact"]["mpg"], rentals["rent_compact"]["price_per_day"])]))
    opts.append(("suv7", [(rentals["rent_suv7"]["name"], 7, rentals["rent_suv7"]["mpg"], rentals["rent_suv7"]["price_per_day"])]))
    opts.append(("minivan", [(rentals["rent_minivan"]["name"], 7, rentals["rent_minivan"]["mpg"], rentals["rent_minivan"]["price_per_day"])]))
    return [(k, v) for k, v in opts if sum(c[1] for c in v) >= n_people]


def run(inp: AtlasInput, catalog: dict) -> AtlasPlan:
    t0 = _time.perf_counter()
    brief = inp.brief
    weights = {**DEFAULT_WEIGHTS, **inp.weights}
    prefs = {m.user_id: m.weights for m in brief.member_preferences}
    hard_max = brief.budget.per_person_hard_max
    gas = catalog["transport"]["gas_price_per_gallon"]
    weather = {w["date"]: w for w in catalog.get("weather", [])}
    skiers_all = [u for u in brief.participants if prefs.get(u, {}).get("skiing", 0) > 0.1]

    candidates: list[ExperienceCandidate] = []
    scores: list[CandidateScore] = []
    rejections: dict[str, int] = {}

    combos = itertools.product(_windows(inp), catalog["accommodations"], catalog["resorts"],
                               _transport_options(catalog, len(brief.participants)), ["groceries", "mixed"])
    for (wid, start, end, people), acc, resort, (tkey, cars), food in combos:
        cid = stable_id("candidate", wid, acc["listing_id"], resort["id"], tkey, food)
        n = len(people)
        nights = max(1, (end.date() - start.date()).days)
        days = nights + 1
        skiers = [u for u in skiers_all if u in people]
        miles = catalog["transport"]["one_way_miles"][acc["area"]] * 2
        items = [
            ExpenseItem(category="lodging", label=f"{acc['name']} x{nights} nights + fees",
                        total=acc["price_per_night"] * nights + acc["fees"], split_among=people, per_person=0),
            ExpenseItem(category="fuel", label="Gas (round trip)", split_among=people, per_person=0,
                        total=round(sum(miles / c[2] * gas for c in cars), 2)),
            ExpenseItem(category="food", label="Groceries" if food == "groceries" else "Groceries + one dinner out",
                        split_among=people, per_person=0,
                        total=n * days * catalog["groceries_per_person_per_day"] + (n * 30 if food == "mixed" else 0)),
        ]
        rental_cost = sum(c[3] for c in cars) * nights
        if rental_cost:
            items.append(ExpenseItem(category="transport", label="Car rental", total=rental_cost, split_among=people, per_person=0))
        if skiers:
            items.append(ExpenseItem(category="tickets", label=f"{resort['name']} lift + rental x{len(skiers)}",
                                     total=(resort["lift_ticket"] + resort["rental"]) * len(skiers), split_among=skiers, per_person=0))
        for it in items:
            it.per_person = round(it.total / len(it.split_among), 2)
        per_member = {u: round(sum(i.per_person for i in items if u in i.split_among), 2) for u in people}
        total = round(sum(i.total for i in items), 2)
        exp = ExpenseBreakdown(items=items, total=total, per_person=round(total / n, 2), per_member=per_member)
        worst = max(per_member.values())

        reason = None
        if acc["capacity"] < n:
            reason = "lodging_capacity"
        elif resort["area"] != acc["area"]:
            reason = "resort_too_far_from_lodging"
        elif hard_max and any(v > (brief.budget.per_member_hard_max.get(u, hard_max)) for u, v in per_member.items()):
            reason = "over_budget"
        if reason:
            rejections[reason] = rejections.get(reason, 0) + 1
            scores.append(CandidateScore(candidate_id=cid, feasible=False, rejected_reason=reason, cost_per_person=worst))
            continue

        feats = set(acc["features"])
        sats = {}
        for u in people:
            w = prefs.get(u, {})
            s = 0.5
            s += 0.25 * w.get("skiing", 0) * resort["memorability"]
            s += 0.25 * w.get("cozy_cabin", 0) * (1 if {"hot_tub", "fireplace"} & feats else 0.3)
            s += 0.2 * w.get("photography", 0) * (1 if {"lake_view", "lakefront", "glass_wall"} & feats else 0.5)
            s += 0.1 * w.get("food", 0) * (1 if food == "mixed" else 0.6)
            sats[u] = max(0.0, min(1.0, s))
        mean_sat = sum(sats.values()) / n
        comp = {
            "preference": mean_sat,
            "value": max(0.0, 1 - worst / (hard_max or 400)),
            "fairness": min(sats.values()),
            "logistics": 1 - (acc["drive_minutes_from_origin"] - 180) / 120,
            "availability": n / len(brief.participants),
            "weather": 0.6 if weather.get(start.date().isoformat(), {}).get("snow_in", 0) > 6 else 0.9,
            "convenience": 1.0 if len(cars) == 1 else 0.7,
            "resilience": 0.8 if "fireplace" in feats or "hot_tub" in feats else 0.5,
        }
        total_score = round(sum(weights[k] * v for k, v in comp.items()), 4)
        comp["memorability"] = (acc.get("memorability", 0.5) + resort["memorability"]) / 2
        cand = ExperienceCandidate(
            candidate_id=cid, experience_id=brief.experience_id,
            destination=Location(name=acc["location"], region="Lake Tahoe", lat=acc["lat"], lon=acc["lon"]),
            window_id=wid, start=start, end=end, participants=people,
            transport=TransportPlan(mode="multi_car" if len(cars) > 1 else "rental", vehicles=[c[0] for c in cars],
                                    depart_at=start, return_at=end, travel_minutes_each_way=acc["drive_minutes_from_origin"]),
            accommodation=Accommodation(listing_id=acc["listing_id"], name=acc["name"],
                                        location=Location(name=acc["location"]), nights=nights, capacity=acc["capacity"],
                                        bedrooms=acc["bedrooms"], price_per_night=acc["price_per_night"], fees=acc["fees"],
                                        image_url=acc.get("image"), features=acc["features"]),
            activities=[ActivitySlot(activity_id=f"{cid}_ski", name=f"Ski/snowboard at {resort['name']}", category="skiing",
                                     start=start + timedelta(hours=17), end=start + timedelta(hours=23), participants=skiers,
                                     weather_sensitive=True)],
            expenses=exp, features={k: round(v, 4) for k, v in comp.items()},
        )
        candidates.append(cand)
        scores.append(CandidateScore(candidate_id=cid, feasible=True, total=total_score, components=comp,
                                     cost_per_person=worst, satisfaction=round(mean_sat, 4)))

    by_id = {c.candidate_id: c for c in candidates}
    feasible = [s for s in scores if s.feasible]
    recs: list[RankedExperience] = []
    if feasible:
        best = max(feasible, key=lambda s: s.total)
        value = max((s for s in feasible if s.candidate_id != best.candidate_id
                     and by_id[s.candidate_id].accommodation.listing_id != by_id[best.candidate_id].accommodation.listing_id),
                    key=lambda s: s.satisfaction / max(1, s.cost_per_person), default=best)
        used = {by_id[best.candidate_id].accommodation.listing_id, by_id[value.candidate_id].accommodation.listing_id}
        memorable = max((s for s in feasible if by_id[s.candidate_id].accommodation.listing_id not in used),
                        key=lambda s: s.components.get("memorability", 0), default=best)
        for rank, (label, s) in enumerate([("best_overall", best), ("best_value", value), ("most_memorable", memorable)], 1):
            c = by_id[s.candidate_id]
            delta = round(s.cost_per_person - best.cost_per_person, 2)
            recs.append(RankedExperience(
                label=label, rank=rank, candidate=c, score=s,
                headline=f"{c.accommodation.name} · ${s.cost_per_person:.0f}/person (max share)",
                why_selected={"best_overall": "Highest weighted score across preference, value, fairness and logistics.",
                              "best_value": "Highest satisfaction per dollar among feasible plans.",
                              "most_memorable": "Most distinctive lodging + activities that still pass every hard constraint."}[label],
                computed_comparisons=[] if label == "best_overall" else
                [f"{'+' if delta >= 0 else '-'}${abs(delta):.2f} per person vs Best Overall"],
            ))
    gen = len(scores)
    sim = SimulationResult(
        experience_id=brief.experience_id, run_id=stable_id("run", brief.experience_id, gen), generated=gen,
        rejected=gen - len(feasible), feasible=len(feasible), shortlisted=len(recs), rejection_reasons=rejections,
        weights=weights, scores=scores, duration_ms=int((_time.perf_counter() - t0) * 1000),
        provenance=Provenance(mode="mock", generated_by=f"atlas-baseline@{VERSION}",
                              sources=[SourceRef(name="tahoe sample catalog", kind="fixture", is_mock=True)]),
    )
    return AtlasPlan(experience_id=brief.experience_id, recommendations=recs, simulation=sim,
                     provenance=Provenance(mode="mock", generated_by=f"atlas-baseline@{VERSION}",
                                           sources=[SourceRef(name="tahoe sample catalog", kind="fixture", is_mock=True)],
                                           notes=["Baseline enumeration engine; illustrative prices."]))
