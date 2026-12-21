"""Choosing an option makes an event card; friends tap "I'm in", the shared costs re-split among the people who
are in, and anyone in the plan can add the trip to their calendar."""

import re

from plans_helpers import auth, join, run_planning, seed_plan
from test_orchestrate import ACTIVITIES, PLACES, TRIO


def _planned(client, people=TRIO):
    s = seed_plan(client, people, PLACES, ACTIVITIES, gas_price=4.25)
    assert run_planning(client, s).status_code == 200
    return s


def _choose(client, s, label="best_overall", as_name="Ana"):
    return client.post(f"/v1/plans/{s['plan_id']}/choose", json={"label": label}, headers=auth(s["tokens"][as_name]))


def _rsvp(client, s, name, status):
    return client.post(f"/v1/plans/{s['plan_id']}/rsvp", json={"status": status}, headers=auth(s["tokens"][name]))


def test_choose_requires_options(client):
    s = seed_plan(client, TRIO, PLACES, ACTIVITIES)
    r = _choose(client, s)
    assert r.status_code == 409 and "options" in r.json()["error"]
    run_planning(client, s)
    assert _choose(client, s, as_name="Ben").status_code == 403
    assert _choose(client, s, label="cheapest").status_code == 422
    r = _choose(client, s)
    assert r.status_code == 200
    ev = r.json()
    assert ev["status"] == "proposed" and ev["committed_count"] == 0 and ev["option"]["label"] == "best_overall"
    assert ev["trip_over"] is False   # the trip's dates are in the future
    view = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Ben"])).json()
    assert view["status"] == "proposed" and view["event"]["event_id"] == ev["event_id"]
    assert "event" not in client.get(f"/v1/plans/{s['plan_id']}").json()


def test_rsvp_resplits_shared_costs(client):
    s = _planned(client)
    ev = _choose(client, s).json()
    lodging = next(i for i in ev["option"]["candidate"]["expenses"]["items"] if i["category"] == "lodging")
    r = _rsvp(client, s, "Ana", "in")
    assert r.status_code == 200 and r.json()["committed_count"] == 1
    assert r.json()["change"].startswith("Ana is in")
    r = _rsvp(client, s, "Ben", "in")
    body = r.json()
    assert body["committed_count"] == 2 and body["status"] == "confirmed"   # min_participants for 3 people is 2
    # the shared lodging is split between the two people who are in
    assert abs(body["my_share_items"]["lodging"] - lodging["total"] / 2) < 0.02
    assert "Ben is in" in body["change"] and not re.search(r"[A-Za-z0-9_-]{22}", body["change"])
    r = _rsvp(client, s, "Ben", "out")
    assert r.json()["status"] == "proposed" and r.json()["committed_count"] == 1


def test_late_joiner_cannot_rsvp(client):
    s = _planned(client)
    _choose(client, s)
    late = join(client, s["plan_id"], "Leo")
    r = client.post(f"/v1/plans/{s['plan_id']}/rsvp", json={"status": "in"}, headers=auth(late["token"]))
    assert r.status_code == 409 and r.json()["error"] == "Ask the organizer to re-run the plan to include you."
    assert client.post(f"/v1/plans/{s['plan_id']}/rsvp", json={"status": "in"}).status_code == 401
    assert _rsvp(client, s, "Ana", "definitely").status_code == 422


def test_ics_lists_only_people_in(client):
    s = _planned(client)
    pid = s["plan_id"]
    assert client.get(f"/v1/plans/{pid}/event.ics", headers=auth(s["tokens"]["Ana"])).status_code == 404
    _choose(client, s)
    _rsvp(client, s, "Ana", "in")
    _rsvp(client, s, "Ben", "maybe")
    r = client.get(f"/v1/plans/{pid}/event.ics", headers=auth(s["tokens"]["Ben"]))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    assert r.headers["content-disposition"] == f'attachment; filename="jump-{pid}.ics"'
    text = r.text
    assert "BEGIN:VCALENDAR" in text and "Ana" in text and "Ben" not in text
    assert "sample prices" not in text
    assert client.get(f"/v1/plans/{pid}/event.ics").status_code == 401


def test_event_view_hides_budgets(client):
    s = _planned(client)
    _choose(client, s)
    _rsvp(client, s, "Ana", "in")
    text = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Cy"])).text
    for budget in ("333.33", "444.44"):
        assert budget not in text
    ev = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Cy"])).json()["event"]
    assert [r["name"] for r in ev["rsvps"]] == ["Ana", "Ben", "Cy"]
    assert ev["my_share"] > 0 and ev["price_per_person"] > 0


def test_removed_person_leaves_the_event(client):
    s = _planned(client)
    _choose(client, s)
    _rsvp(client, s, "Ana", "in")
    _rsvp(client, s, "Cy", "in")
    r = client.delete(f"/v1/plans/{s['plan_id']}/participants/{s['ids']['Cy']}", headers=auth(s["tokens"]["Ana"]))
    assert r.status_code == 204
    ev = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Ana"])).json()["event"]
    assert ev["committed_count"] == 1 and "Cy" not in [x["name"] for x in ev["rsvps"]]
    assert ev["status"] == "proposed"
