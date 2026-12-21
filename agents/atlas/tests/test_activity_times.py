"""Organizer activities happen at sensible times, and a day is only chosen for an activity that can happen on it."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

from jump_shared.contracts import (
    AtlasInput, AvailabilityWindow, BudgetBounds, DurationSpec, MemberPreferenceSummary, Provenance, SchedulingResult,
)
from jump_atlas import catalog as catmod
from jump_atlas import core
from jump_atlas.search import run_search

PT = ZoneInfo("America/Los_Angeles")
PEOPLE = ["p_ana", "p_ben"]
CATALOG = {
    "origin": {"name": "Oakland"}, "destination": "Big Sur", "day_plan_mode": "per_activity",
    "accommodations": [{"listing_id": "pl_yurt", "name": "Ridge Yurts", "price_per_night": 200, "capacity": 4,
                        "drive_minutes_from_origin": 150, "one_way_miles": 120}],
    "transport": {"owned_vehicles": [{"owner": "p_ana", "name": "Ana's car", "seats": 5, "mpg": 28}]},
    "activities": [
        {"id": "a_hike", "name": "Waterfall hike", "category": "hiking", "tags": ["hiking"], "hours": 3,
         "cost_per_person": 0, "weather_sensitive": True},
        {"id": "a_dinner", "name": "Cliffside dinner", "category": "food", "tags": ["food"], "hours": 2,
         "cost_per_person": 45, "time_of_day": "evening"},
        {"id": "a_museum", "name": "Aquarium", "category": "museum", "tags": ["museum"], "hours": 4,
         "cost_per_person": 30, "daylight": False},
    ],
    "day_plans": [{"id": "act:a_hike", "label": "Waterfall hike", "activities": ["a_hike"]},
                  {"id": "act:a_dinner", "label": "Cliffside dinner", "activities": ["a_dinner"]},
                  {"id": "act:a_museum", "label": "Aquarium", "activities": ["a_museum"]},
                  {"id": "all", "label": "As much of the list as fits", "activities": ["a_hike", "a_dinner"]}],
}


def _input() -> AtlasInput:
    brief = core._demo_brief().model_copy(update={
        "participants": PEOPLE, "hard_constraints": [],
        "member_preferences": [MemberPreferenceSummary(user_id="p_ana", weights={"hiking": 1.0}),
                               MemberPreferenceSummary(user_id="p_ben", weights={"food": 1.0, "museum": 0.5})],
        "budget": BudgetBounds(per_person_hard_max=1000, per_member_hard_max={u: 1000 for u in PEOPLE}),
        "duration": DurationSpec(min_nights=2, max_nights=2)})
    # Fri noon to Sun 6 PM: leaving at 10, 12 or 2 means arriving 12:30, 2:30 or 4:30 on Friday.
    w = AvailabilityWindow(window_id="w_mar19", start=datetime(2027, 3, 19, 12, tzinfo=PT),
                           end=datetime(2027, 3, 21, 18, tzinfo=PT), rank=1, participants_available=PEOPLE,
                           feasibility_score=1.0, confidence=0.8, explanation="all free")
    schedule = SchedulingResult(experience_id=brief.experience_id, windows=[w], confidence=0.8,
                                provenance=Provenance(mode="live", generated_by="test"))
    return AtlasInput(brief=brief, schedule=schedule, options_catalog=CATALOG, hide_budgets=True,
                      names={"p_ana": "Ana", "p_ben": "Ben"})


def _feasible():
    inp = _input()
    return [r for r in run_search(inp, catmod.load(CATALOG)).records if r.reason is None]


def test_a_chosen_day_plan_always_happens():
    hikes = [r for r in _feasible() if r.key[-1] == "act:a_hike"]
    assert hikes
    for r in hikes:   # whatever time they arrive, Ana's hike lands on a day it fits (not dropped on arrival day)
        assert [a["id"] for a in r.ev.detail["member_acts"]["p_ana"]] == ["a_hike"], r.key


def test_dinner_is_in_the_evening_and_replaces_cooking():
    dinners = [r for r in _feasible() if r.key[-1] in ("act:a_dinner", "all")]
    assert dinners
    for r in dinners:
        for placed in r.ev.detail["slots_by_member"].values():
            for a, start, end in placed:
                if a["id"] == "a_dinner":
                    assert time(18, 30) <= start.time() and end.time() <= time(23, 0)
    plan = core.run(_input())
    for rec in plan.recommendations:
        dinner_days = {s.start.date() for s in rec.candidate.activities if s.name == "Cliffside dinner"}
        cook = {m.at.date() for m in rec.candidate.meals if m.label == "Cook dinner together"}
        assert not dinner_days & cook


def test_indoor_activities_are_not_cut_off_at_sunset():
    museums = [r for r in _feasible() if r.key[-1] == "act:a_museum"]
    assert museums and all(r.ev.detail["member_acts"]["p_ben"] for r in museums)


def test_texts_fit_any_trip():
    plan = core.run(_input())
    text = " ".join(" ".join(r.backup_plans + r.risks + r.computed_comparisons + r.tradeoffs)
                    for r in plan.recommendations)
    assert "sledding" not in text and "Atlas" not in text
    assert "2 nights instead of 2" not in text
    assert "no weather forecast" in text


def test_a_group_dinner_is_one_sitting():
    for r in _feasible():
        starts = {start for placed in r.ev.detail["slots_by_member"].values() for a, start, _ in placed
                  if a["id"] == "a_dinner"}
        assert len(starts) <= 1, r.key


def test_labels_mean_what_they_say():
    plan = core.run(_input())
    by = {r.label: r for r in plan.recommendations}
    best = by["best_overall"]
    if "best_value" in by:
        assert by["best_value"].candidate.expenses.per_person < best.candidate.expenses.per_person
    if "most_memorable" in by:
        assert by["most_memorable"].candidate.features["memorability"] > best.candidate.features["memorability"]


def test_other_dates_are_never_called_impossible_because_of_a_clock_time():
    # Two windows that open at different times: holding the departure clock time fixed while switching windows is an
    # artifact of the search grid, not a reason those dates don't work.
    inp = _input()
    later = inp.schedule.windows[0].model_copy(update={
        "window_id": "w_mar26", "start": datetime(2027, 3, 26, 16, tzinfo=PT), "end": datetime(2027, 3, 28, 18, tzinfo=PT),
        "rank": 2})
    inp = inp.model_copy(update={"schedule": inp.schedule.model_copy(update={"windows": [inp.schedule.windows[0], later]})})
    plan = core.run(inp)
    import re
    text = [t for r in plan.recommendations for t in r.computed_comparisons + r.tradeoffs]
    assert not [t for t in text if re.match(r"^\w{3} \w{3} \d+-\w{3} \w{3} \d+ isn't possible", t)], text
