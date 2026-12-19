"""Atlas on a real group's data: private budgets, organizer-entered places and activities, no invented numbers."""

import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from jump_shared.contracts import (
    AtlasInput, AvailabilityWindow, BudgetBounds, DurationSpec, MemberPreferenceSummary, Provenance, SchedulingResult,
)
from jump_atlas import core
from jump_atlas.search import run_search

PT = ZoneInfo("America/Los_Angeles")
PEOPLE = ["p_a", "p_b", "p_c"]
NAMES = {"p_a": "Ana", "p_b": "Ben", "p_c": "Cy"}
CAPS = {"p_a": 333.33, "p_b": 444.44, "p_c": 555.55}

CATALOG = {
    "origin": {"name": "Oakland"}, "destination": "Big Sur",
    "accommodations": [
        {"listing_id": "pl_cliff", "name": "Cliff Cabin", "price_per_night": 300, "fees": 60, "capacity": 4,
         "drive_minutes_from_origin": 180, "one_way_miles": 150, "features": ["hot_tub"]},
        {"listing_id": "pl_motel", "name": "Valley Motel", "price_per_night": 150, "fees": 0, "capacity": 4,
         "drive_minutes_from_origin": 200, "one_way_miles": 160, "features": []},
    ],
    "transport": {"owned_vehicles": [{"owner": "p_c", "name": "Cy's car", "seats": 5, "mpg": 28}],
                  "rentals": [{"id": "r_van", "name": "Minivan rental", "seats": 7, "price_per_day": 100, "mpg": 24}]},
    "activities": [
        {"id": "a_hike", "name": "Waterfall hike", "category": "hiking", "hours": 3, "cost_per_person": 10,
         "weather_sensitive": True, "tags": ["hiking"]},
        {"id": "a_dinner", "name": "Cliffside dinner", "category": "food", "hours": 2, "cost_per_person": 45,
         "weather_sensitive": False, "tags": ["food"]},
    ],
}


def real_input(**over) -> AtlasInput:
    brief = core._demo_brief()
    prefs = [MemberPreferenceSummary(user_id="p_a", weights={"hiking": 1.0, "cozy_cabin": 0.4}),
             MemberPreferenceSummary(user_id="p_b", weights={"food": 1.0}),
             MemberPreferenceSummary(user_id="p_c", weights={"hiking": 0.6, "photography": 0.4})]
    brief = brief.model_copy(update={
        "participants": PEOPLE, "member_preferences": prefs, "hard_constraints": [],
        "budget": BudgetBounds(per_person_hard_max=min(CAPS.values()), per_member_hard_max=CAPS),
        "duration": DurationSpec(min_nights=1, max_nights=2, preferred_nights=2)})
    windows = [
        AvailabilityWindow(window_id="w_fri", start=datetime(2027, 3, 5, 16, tzinfo=PT),
                           end=datetime(2027, 3, 7, 15, tzinfo=PT), rank=1, participants_available=PEOPLE,
                           feasibility_score=1.0, confidence=0.8, explanation="all free"),
        AvailabilityWindow(window_id="w_sat", start=datetime(2027, 3, 13, 8, tzinfo=PT),
                           end=datetime(2027, 3, 14, 18, tzinfo=PT), rank=2, participants_available=PEOPLE,
                           feasibility_score=0.9, confidence=0.8, explanation="all free"),
    ]
    schedule = SchedulingResult(experience_id=brief.experience_id, windows=windows, confidence=0.8,
                                provenance=Provenance(mode="live", generated_by="test"))
    kw = dict(brief=brief, schedule=schedule, options_catalog=CATALOG, names=NAMES)
    kw.update(over)
    return AtlasInput(**kw)


def all_text(plan) -> str:
    return json.dumps([r.model_dump(mode="json") for r in plan.recommendations]) + json.dumps(plan.provenance.notes)


def test_hidden_budgets_never_appear_in_text():
    plan = core.run(real_input(hide_budgets=True))
    assert plan.recommendations, "the motel + Cy's car fits every cap"
    text = all_text(plan)
    for cap in ("$333", "$444", "$555"):
        assert cap not in text
    assert not re.search(r"(?i)\bcap\b", text)


def test_open_budgets_still_explain_the_cap():   # the demo's behavior when budgets are not private
    text = all_text(core.run(real_input(hide_budgets=False)))
    assert re.search(r"(?i)\bcap\b", text)


def test_names_come_from_input():
    text = all_text(core.run(real_input(hide_budgets=True)))
    assert "P A" not in text and "P C" not in text
    assert any(n in text for n in NAMES.values())


def test_generic_activities_become_day_plans():
    res = run_search(real_input(), CATALOG)
    plans = {r.key[7] for r in res.feasible}
    assert {"act:a_hike", "act:a_dinner"} <= plans
    hike = {r.key[:7]: r for r in res.feasible if r.key[7] == "act:a_hike"}
    dinner = {r.key[:7]: r for r in res.feasible if r.key[7] == "act:a_dinner"}
    shared = set(hike) & set(dinner)
    assert shared
    k = sorted(shared)[0]
    assert hike[k].ev.sats["p_a"] > dinner[k].ev.sats["p_a"]   # Ana loves hiking
    assert dinner[k].ev.sats["p_b"] > hike[k].ev.sats["p_b"]   # Ben loves food


def test_no_gas_price_means_no_fuel_item():
    plan = core.run(real_input())
    for r in plan.recommendations:
        assert not [i for i in r.candidate.expenses.items if i.category == "fuel"]
    assert any("Gas isn't included" in n for n in plan.provenance.notes)


def test_no_food_price_means_no_food_item():
    plan = core.run(real_input())
    for r in plan.recommendations:
        assert not [i for i in r.candidate.expenses.items if i.label.startswith("Groceries")]
    assert any("Food isn't included" in n for n in plan.provenance.notes)


def test_unknown_weather_has_no_storm_odds():
    plan = core.run(real_input())
    for r in plan.recommendations:
        assert r.weather
        for w in r.weather:
            assert "No forecast" in w.summary and "%" not in w.summary


def test_tahoe_demo_unchanged():
    plan = core.run(core.demo_input())
    assert [r.label for r in plan.recommendations] == ["best_overall", "best_value", "most_memorable"]
    assert plan.simulation.generated >= 1000
    assert any(i.category == "fuel" for i in plan.recommendations[0].candidate.expenses.items)
