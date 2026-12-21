"""Helpers shared by the plan-flow tests."""

PLAN = {"organizer_name": "Ana", "idea": "Big Sur weekend in March, 4 of us", "date_start": "2027-03-01",
        "date_end": "2027-03-31", "nights_min": 1, "nights_max": 2}


def create_plan(client, **over):
    r = client.post("/v1/plans", json={**PLAN, **over})
    assert r.status_code == 201, r.text
    return r.json()


def auth(token):
    return {"X-Jump-Token": token}


def join(client, plan_id, name):
    r = client.post(f"/v1/plans/{plan_id}/join", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def answer(client, plan_id, token, **over):
    body = {"interests": {"hiking": 1.0}, "budget_max": 300, **over}
    r = client.put(f"/v1/plans/{plan_id}/me", json=body, headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()


PLACE = {"name": "Cliff Cabin", "price_per_night": 300, "sleeps": 6, "drive_hours": 3.0}


def add_place(client, plan_id, token, **over):
    r = client.post(f"/v1/plans/{plan_id}/places", json={**PLACE, **over}, headers=auth(token))
    assert r.status_code == 201, r.text
    return r.json()
