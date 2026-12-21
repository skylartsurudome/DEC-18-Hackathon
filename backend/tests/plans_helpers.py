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


def seed_plan(client, people, places=(), activities=(), rentals=(), gas_price=None, **plan_over):
    """people: [(name, budget or None (= joined, not answered), interests, extra answer fields)], the first is the
    organizer. Returns {"plan_id", "tokens": {name: token}, "ids": {name: participant_id}}."""
    (org_name, *_), rest = people[0], people[1:]
    org = create_plan(client, organizer_name=org_name, **plan_over)
    pid = org["plan_id"]
    tokens, ids = {org_name: org["token"]}, {org_name: org["participant_id"]}
    for name, *_ in rest:
        j = join(client, pid, name)
        tokens[name], ids[name] = j["token"], j["participant_id"]
    for name, budget, interests, *extra in people:
        if budget is not None:
            answer(client, pid, tokens[name], budget_max=budget, interests=interests, **(extra[0] if extra else {}))
    head = auth(tokens[org_name])
    for body in places:
        add_place(client, pid, tokens[org_name], **body)
    for body in activities:
        assert client.post(f"/v1/plans/{pid}/activities", json=body, headers=head).status_code == 201
    for body in rentals:
        assert client.post(f"/v1/plans/{pid}/rentals", json=body, headers=head).status_code == 201
    if gas_price is not None:
        assert client.patch(f"/v1/plans/{pid}", json={"gas_price": gas_price}, headers=head).status_code == 200
    return {"plan_id": pid, "tokens": tokens, "ids": ids}


def run_planning(client, seeded, as_name=None):
    name = as_name or next(iter(seeded["tokens"]))
    return client.post(f"/v1/plans/{seeded['plan_id']}/plan", headers=auth(seeded["tokens"][name]))
