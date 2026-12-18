"""Determinism, performance, scale, honest counters, generic catalogs, chat UX."""

import asyncio
import time

from jump_atlas import core


def test_determinism(demo):
    inp, _, plan = demo
    again = core.run(inp)
    assert [s.total for s in again.simulation.scores] == [s.total for s in plan.simulation.scores]
    assert [r.candidate.candidate_id for r in again.recommendations] == \
        [r.candidate.candidate_id for r in plan.recommendations]
    assert again.simulation.random_seed == plan.simulation.random_seed


def test_scale_and_honest_counters(demo):
    _, res, plan = demo
    s = plan.simulation
    assert s.generated >= 1000
    assert s.generated == len(s.scores) == s.rejected + s.feasible
    assert sum(s.rejection_reasons.values()) == s.rejected
    assert sum(1 for x in s.scores if x.feasible) == s.feasible
    assert s.shortlisted <= s.feasible


def test_performance_under_5s():
    t = time.perf_counter()
    core.run(core.demo_input())
    assert time.perf_counter() - t < 5.0


def test_weights_change_the_ranking():
    base = core.run(core.demo_input())
    inp = core.demo_input().model_copy(update={"weights": {"value": 1.0, "preference": 0.05}})
    cheap = core.run(inp)
    assert cheap.simulation.weights["value"] > base.simulation.weights["value"]
    assert cheap.recommendations[0].candidate.expenses.per_person <= base.recommendations[0].candidate.expenses.per_person


def test_generic_catalog_city_weekend():
    cat = {
        "_notice": "SAMPLE DATA, illustrative",
        "origin": {"name": "San Francisco"}, "destination": "Los Angeles",
        "accommodations": [
            {"listing_id": "h1", "name": "Downtown Loft", "price_per_night": 220, "capacity": 4,
             "drive_minutes_from_origin": 360, "features": ["full_kitchen"], "memorability": 0.6},
            {"listing_id": "h2", "name": "Venice Bungalow", "price_per_night": 300, "capacity": 5,
             "drive_minutes_from_origin": 380, "features": ["hot_tub"], "memorability": 0.8}],
        "transport": {"owned_vehicles": [], "rentals": [
            {"id": "r1", "name": "Sedan", "seats": 5, "price_per_day": 70, "mpg": 32}],
            "gas_price_per_gallon": 5.1, "one_way_miles": {"main": 380}},
        "activities": [{"id": "a1", "name": "Griffith sunset hike", "category": "outdoors", "hours": 2,
                        "cost_per_person": 0, "tags": ["photography", "sunset"], "weather_sensitive": True}],
        "restaurants": [{"id": "x1", "name": "Taco place", "cost_per_person": 18}],
    }
    inp = core.demo_input(with_schedule=False)
    brief = inp.brief.model_copy(update={
        "participants": inp.brief.participants[:4],
        "member_preferences": inp.brief.member_preferences[:4],
        "budget": inp.brief.budget.model_copy(update={"per_member_hard_max": {}, "per_person_hard_max": 600}),
        "hard_constraints": []})
    plan = core.run(inp.model_copy(update={"brief": brief, "options_catalog": cat}))
    assert plan.simulation.generated > 0 and plan.recommendations
    assert plan.recommendations[0].candidate.accommodation.listing_id in {"h1", "h2"}


def test_chat_replies_fit_and_never_raise():
    for text in ["hi", "plan 3 nights, max $300 for everyone", "{not json", '{"unexpected": true}', "",
                 "how much do we save if we cook?"]:
        reply = asyncio.run(core.handle_chat(text))
        assert isinstance(reply, str) and reply and len(reply) <= 3500
    assert "doesn't parse" in asyncio.run(core.handle_chat("{not json"))


def test_external_weather_agent_changes_storm_odds():
    from datetime import date
    from jump_atlas.adapters import external_agents
    days = [date(2027, 1, 16), date(2027, 1, 17)]
    sp = external_agents.parse_weather("Saturday: heavy snow, 10 inches of snow. Sunday Jan 17: clear and sunny.", days)
    assert sp == {"2027-01-16": 0.8, "2027-01-17": 0.15}
    base = core.run(core.demo_input())
    ext = core.run(core.demo_input(), None, {"storm_prob": {"2027-01-17": 0.95}, "sources": [], "notes": ["x"]})
    assert "x" in ext.provenance.notes
    assert [s.total for s in ext.simulation.scores] != [s.total for s in base.simulation.scores]
