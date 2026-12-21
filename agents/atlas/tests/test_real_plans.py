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


def test_tahoe_demo_still_plans():
    plan = core.run(core.demo_input())
    labels = [r.label for r in plan.recommendations]
    assert labels[:2] == ["best_overall", "best_value"]
    if "most_memorable" not in labels:   # only when Best Overall is itself the most memorable option
        assert any("already the most memorable" in n for n in plan.provenance.notes)
    assert plan.simulation.generated >= 1000
    assert any(i.category == "fuel" for i in plan.recommendations[0].candidate.expenses.items)


def _group_input(people, catalog):
    brief = core._demo_brief().model_copy(update={
        "participants": people, "hard_constraints": [],
        "member_preferences": [MemberPreferenceSummary(user_id=u, weights={"hiking": 1.0}) for u in people],
        "budget": BudgetBounds(per_person_hard_max=2000, per_member_hard_max={u: 2000 for u in people}),
        "duration": DurationSpec(min_nights=1, max_nights=1)})
    base = real_input()
    return AtlasInput(brief=brief, schedule=base.schedule.model_copy(update={"windows": [
        w.model_copy(update={"participants_available": people}) for w in base.schedule.windows]}),
        options_catalog=catalog, names={u: f"Friend {i}" for i, u in enumerate(people)}, hide_budgets=True)


def test_two_friends_cars_can_carry_the_group():
    people = [f"p_{i}" for i in range(8)]
    cars = [{"owner": "p_0", "name": "Friend 0's car", "seats": 5, "mpg": 28, "mpg_estimated": True},
            {"owner": "p_1", "name": "Friend 1's car", "seats": 5, "mpg": 28, "mpg_estimated": True}]
    catalog = {**CATALOG, "accommodations": [
        {"listing_id": "pl_big", "name": "Big House", "price_per_night": 400, "capacity": 10,
         "drive_minutes_from_origin": 120, "one_way_miles": 100}],
        "transport": {"owned_vehicles": cars, "rentals": [], "gas_price_per_gallon": 4.0}}
    plan = core.run(_group_input(people, catalog))
    assert plan.recommendations, "two 5-seat cars carry 8 people without a rental"
    tr = plan.recommendations[0].candidate.transport
    assert tr.mode == "multi_car" and set(tr.drivers) == {"p_0", "p_1"}
    gas = [i for i in plan.recommendations[0].candidate.expenses.items if i.category == "fuel"]
    assert gas and gas[0].total == round(2 * (200 / 28 * 4.0), 2)   # both cars burn gas, round trip
    assert "estimated" in gas[0].label and "28 mpg" in gas[0].label


def test_a_car_only_comes_with_its_owner():
    # Cy can't make the second weekend, so Cy's car can't carry the others then: only the rental can.
    inp = real_input()
    windows = list(inp.schedule.windows)
    windows[1] = windows[1].model_copy(update={"participants_available": ["p_a", "p_b"]})
    inp = inp.model_copy(update={"schedule": inp.schedule.model_copy(update={"windows": windows})})
    result = run_search(inp, CATALOG)
    second = [r.skeleton for r in result.records if r.skeleton.window.window_id == "w_sat"]
    assert second and all("Cy's car" not in [c["name"] for c in r.transport.cars] for r in second)
    assert any("Cy's car" in [c["name"] for c in r.skeleton.transport.cars]
               for r in result.records if r.skeleton.window.window_id == "w_fri")
    # with no rental at all, the second weekend has no way there (and isn't counted as if it had)
    no_rental = {**CATALOG, "transport": {**CATALOG["transport"], "rentals": []}}
    result = run_search(inp, no_rental)
    assert not [r for r in result.records if r.skeleton.window.window_id == "w_sat"]


def test_fleet_is_sized_to_the_people_coming():
    cars = [{"owner": "p_a", "name": "Ana's car", "seats": 2, "mpg": 30},
            {"owner": "p_b", "name": "Ben's car", "seats": 2, "mpg": 30}]
    catalog = {**CATALOG, "transport": {"owned_vehicles": cars, "rentals": []}}
    inp = real_input()
    windows = [w.model_copy(update={"participants_available": ["p_a", "p_b"]}) if w.window_id == "w_sat" else w
               for w in inp.schedule.windows]
    inp = inp.model_copy(update={"schedule": inp.schedule.model_copy(update={"windows": windows})})
    result = run_search(inp, catalog)
    cars_used = {w: {len(r.skeleton.transport.cars) for r in result.records if r.skeleton.window.window_id == w}
                 for w in ("w_fri", "w_sat")}
    assert cars_used == {"w_fri": {2}, "w_sat": {1}}, "three people need both cars; two fit in one"
