"""From a real group's answers to three options: Synapse reads interests, Ordinal finds dates, Atlas simulates every
configuration. Budgets stay private the whole way."""

import time
from datetime import datetime

from plans_helpers import auth, run_planning, seed_plan

PLACES = [
    {"name": "Cliff Cabin", "price_per_night": 300, "fees": 60, "sleeps": 4, "drive_hours": 3.0,
     "features": ["hot_tub", "fireplace"]},
    {"name": "Valley Motel", "price_per_night": 150, "sleeps": 4, "drive_hours": 3.2},
    {"name": "Ridge Yurts", "price_per_night": 210, "sleeps": 6, "drive_hours": 2.5, "features": ["lake_view"]},
]
ACTIVITIES = [{"name": "Waterfall hike", "price_per_person": 10, "interest": "hiking", "hours": 3,
               "weather_sensitive": True},
              {"name": "Cliffside dinner", "price_per_person": 45, "interest": "food"}]
TRIO = [("Ana", 333.33, {"hiking": 1.0, "cozy_cabin": 0.5}, {"car_seats": 5}),
        ("Ben", 444.44, {"food": 1.0, "wine": 0.6}),
        ("Cy", 555.55, {"hiking": 0.6, "photography": 1.0})]


def _options(client, seeded, as_name="Ana"):
    r = run_planning(client, seeded)
    assert r.status_code == 200, r.text
    view = client.get(f"/v1/plans/{seeded['plan_id']}", headers=auth(seeded["tokens"][as_name])).json()
    assert view["status"] == "planned"
    return view["options"]


def test_needs_answers_and_a_place(client):
    s = seed_plan(client, [("Ana", 300, {"hiking": 1.0}), ("Ben", None, {})])
    r = run_planning(client, s)
    assert r.status_code == 409 and "at least 2" in r.json()["error"]
    assert run_planning(client, s, as_name="Ben").status_code == 403
    client.put(f"/v1/plans/{s['plan_id']}/me", json={"interests": {"food": 1.0}, "budget_max": 300},
               headers=auth(s["tokens"]["Ben"]))
    assert run_planning(client, s).status_code == 409   # still no place


def test_options_respect_every_budget(client):
    s = seed_plan(client, TRIO, PLACES, ACTIVITIES, gas_price=4.25)
    opts = _options(client, s)
    assert opts["recommendations"], opts["blocker"]
    caps = {s["ids"][name]: budget for name, budget, *_ in TRIO}
    for rec in opts["recommendations"]:
        for uid, share in rec["candidate"]["expenses"]["per_member"].items():
            assert share <= caps[uid] + 1e-6


def test_options_never_leak_budgets(client):
    s = seed_plan(client, TRIO, PLACES, ACTIVITIES, gas_price=4.25)
    run_planning(client, s)
    as_ben = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Ben"])).text
    assert "333.33" not in as_ben and "555.55" not in as_ben and "444.44" in as_ben
    as_ana = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Ana"])).text
    assert "444.44" not in as_ana and "555.55" not in as_ana
    for word in ("$333", "$444", "$555", "hard cap", "under their"):
        assert word not in as_ana, word
    anonymous = client.get(f"/v1/plans/{s['plan_id']}").json()
    assert "options" not in anonymous


def test_simulation_is_real(client):
    s = seed_plan(client, TRIO, PLACES, ACTIVITIES, gas_price=4.25)
    opts = _options(client, s)
    sim = opts["simulation"]
    assert sim["generated"] >= 100
    # Every configuration is accounted for: plotted, or counted as over someone's budget (not plotted, so the
    # chart can't hint at anyone's limit).
    assert len(opts["points"]) + opts["hidden_points"] == sim["generated"]
    assert sim["feasible"] == sum(1 for p in opts["points"] if p[2] == 1)
    assert set(opts["picks"]) == {r["label"] for r in opts["recommendations"]}


def test_unanswered_people_are_named(client):
    s = seed_plan(client, [*TRIO, ("Leo", None, {})], PLACES, ACTIVITIES)
    opts = _options(client, s)
    assert opts["unanswered"] == ["Leo"]
    for rec in opts["recommendations"]:
        assert s["ids"]["Leo"] not in rec["candidate"]["expenses"]["per_member"]


def test_capacity_blocker_is_explained(client):
    s = seed_plan(client, TRIO, [{"name": "Tiny Studio", "price_per_night": 90, "sleeps": 2, "drive_hours": 1}])
    opts = _options(client, s)
    assert opts["recommendations"] == [] and "sleeps all 3" in opts["blocker"]


def test_plan_timezone_is_used(client):
    s = seed_plan(client, TRIO, PLACES, ACTIVITIES, tz="America/New_York", date_start="2027-01-04",
                  date_end="2027-01-31")
    opts = _options(client, s)
    start = opts["recommendations"][0]["candidate"]["start"]
    assert start.endswith("-05:00"), start


def test_busy_dates_are_respected(client):
    # Only one weekend is in range, and Ben said he can't do it: the options go ahead without him and say so.
    ben = ("Ben", 444.44, {"food": 1.0}, {"unavailable": [{"start": "2027-01-08", "end": "2027-01-10"}]})
    s = seed_plan(client, [TRIO[0], ben, TRIO[2]], PLACES, ACTIVITIES, date_start="2027-01-08",
                  date_end="2027-01-10")
    opts = _options(client, s)
    assert opts["recommendations"]
    for rec in opts["recommendations"]:
        assert s["ids"]["Ben"] not in rec["candidate"]["participants"]
        assert opts["left_out"][rec["label"]] == ["Ben"]


def test_a_drivers_car_stays_home_with_them(client):
    # The only car is Ana's, and Ana can't do the one weekend in range: the others have no way there.
    ana = ("Ana", 333.33, {"hiking": 1.0}, {"car_seats": 5, "unavailable": [{"start": "2027-01-08", "end": "2027-01-10"}]})
    s = seed_plan(client, [ana, TRIO[1], TRIO[2]], PLACES, ACTIVITIES, date_start="2027-01-08", date_end="2027-01-10")
    opts = _options(client, s)
    assert not opts["recommendations"]
    assert "car" in opts["blocker"] and "rental" in opts["blocker"], opts["blocker"]


def test_busy_dates_are_not_kept_after_the_run(client):
    from jump_ordinal import core as ordinal_core
    s = seed_plan(client, TRIO, PLACES, ACTIVITIES)
    before = dict(ordinal_core._LAST_INPUTS)
    _options(client, s)
    assert ordinal_core._LAST_INPUTS == before, "Ordinal's demo cache must not hold a real group's schedules"


def test_late_answers_mark_options_out_of_date(client):
    s = seed_plan(client, [*TRIO, ("Leo", None, {})], PLACES, ACTIVITIES)
    assert _options(client, s)["out_of_date"] is False
    client.put(f"/v1/plans/{s['plan_id']}/me", json={"interests": {"hiking": 1.0}, "budget_max": 400},
               headers=auth(s["tokens"]["Leo"]))
    view = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Leo"])).json()
    assert view["options"]["out_of_date"] is True and view["options"]["unanswered"] == []


def test_eight_people_plan_in_under_ten_seconds(client):
    interests = [{"hiking": 1.0}, {"food": 1.0}, {"photography": 1.0, "hiking": 0.5}, {"wine": 1.0},
                 {"beach": 1.0}, {"food": 0.6, "spa": 1.0}, {"hiking": 0.7}, {"board_games": 1.0}]
    people = [(f"Friend {i}", 300 + 40 * i, interests[i], {"car_seats": 5} if i in (0, 3) else {}) for i in range(8)]
    places = [{"name": f"House {i}", "price_per_night": 250 + 60 * i, "sleeps": 8 + (i % 3), "drive_hours": 1.5 + i / 2}
              for i in range(6)]
    acts = [{"name": "Hike", "price_per_person": 0, "interest": "hiking"},
            {"name": "Tasting", "price_per_person": 35, "interest": "wine"},
            {"name": "Beach day", "price_per_person": 0, "interest": "beach", "weather_sensitive": True},
            {"name": "Dinner out", "price_per_person": 40, "interest": "food"}]
    rentals = [{"name": "Minivan", "seats": 7, "price_per_day": 95}, {"name": "12-seat van", "seats": 12,
                                                                      "price_per_day": 160, "mpg": 18}]
    s = seed_plan(client, people, places, acts, rentals, gas_price=4.1)
    t0 = time.perf_counter()
    r = run_planning(client, s)
    took = time.perf_counter() - t0
    assert r.status_code == 200, r.text
    assert took < 10, f"planning took {took:.1f}s"
    opts = r.json()["options"]
    print(f"\n8 people, 6 places: {opts['simulation']['generated']} configurations in {took:.1f}s")
    assert opts["simulation"]["generated"] >= 100 and opts["recommendations"]
    assert datetime.fromisoformat(opts["computed_at"])


def test_a_way_to_get_there_is_required(client):
    walkers = [("Ana", 300, {"hiking": 1.0}), ("Ben", 300, {"food": 1.0}), ("Cy", 300, {"hiking": 1.0})]
    s = seed_plan(client, walkers, PLACES)
    r = run_planning(client, s)
    assert r.status_code == 409 and "Nobody has a car" in r.json()["error"]
    head = auth(s["tokens"]["Ana"])
    client.post(f"/v1/plans/{s['plan_id']}/rentals", json={"name": "Coupe", "seats": 2, "price_per_day": 60},
                headers=head)
    r = run_planning(client, s)
    assert r.status_code == 409 and "seat 2 of the 3" in r.json()["error"]
