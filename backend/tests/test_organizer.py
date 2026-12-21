"""The organizer adds the places, activities and rentals Jump compares, and can fix the plan's settings.
Members can't; any change that affects the math marks old options as stale."""

from datetime import date

from plans_helpers import PLACE, add_place, auth, create_plan, join


def test_member_cannot_add_places(client):
    org = create_plan(client)
    ben = join(client, org["plan_id"], "Ben")
    pid = org["plan_id"]
    assert client.post(f"/v1/plans/{pid}/places", json=PLACE, headers=auth(ben["token"])).status_code == 403
    assert client.post(f"/v1/plans/{pid}/places", json=PLACE).status_code == 401
    assert client.patch(f"/v1/plans/{pid}", json={"title": "Mine now"}, headers=auth(ben["token"])).status_code == 403


def test_place_validation(client):
    org = create_plan(client)
    pid, tok = org["plan_id"], org["token"]
    bad = [{"url": "javascript:alert(1)"}, {"url": "ftp://example.com/x"}, {"price_per_night": 0},
           {"sleeps": 51}, {"drive_hours": 0}, {"features": ["helipad"]}, {"name": "   "}]
    for over in bad:
        r = client.post(f"/v1/plans/{pid}/places", json={**PLACE, **over}, headers=auth(tok))
        assert r.status_code == 422, over
    first = add_place(client, pid, tok, url="https://example.com/cabin", features=["hot_tub", "hot_tub"], fees=80)
    view = client.get(f"/v1/plans/{pid}", headers=auth(tok)).json()
    assert view["places"][0]["id"] == first["id"] and view["places"][0]["features"] == ["hot_tub"]
    for i in range(11):
        add_place(client, pid, tok, name=f"Place {i}")
    assert client.post(f"/v1/plans/{pid}/places", json=PLACE, headers=auth(tok)).status_code == 409


def test_activities_and_rentals(client):
    org = create_plan(client)
    pid, tok = org["plan_id"], org["token"]
    act = {"name": "Waterfall hike", "price_per_person": 10, "interest": "hiking"}
    r = client.post(f"/v1/plans/{pid}/activities", json=act, headers=auth(tok))
    assert r.status_code == 201
    assert client.post(f"/v1/plans/{pid}/activities", json={**act, "interest": "nope"},
                       headers=auth(tok)).status_code == 422
    van = {"name": "Minivan", "seats": 7, "price_per_day": 100}
    for _ in range(4):
        assert client.post(f"/v1/plans/{pid}/rentals", json=van, headers=auth(tok)).status_code == 201
    assert client.post(f"/v1/plans/{pid}/rentals", json=van, headers=auth(tok)).status_code == 409
    view = client.get(f"/v1/plans/{pid}", headers=auth(tok)).json()
    assert view["activities"][0]["hours"] == 2 and view["activities"][0]["weather_sensitive"] is False
    assert len(view["rentals"]) == 4 and view["rentals"][0]["mpg"] is None


def test_delete_items(client):
    a, b = create_plan(client), create_plan(client)
    place = add_place(client, a["plan_id"], a["token"])
    # someone else's organizer can't reach this plan's items through their own plan
    assert client.delete(f"/v1/plans/{b['plan_id']}/places/{place['id']}", headers=auth(b["token"])).status_code == 404
    assert client.delete(f"/v1/plans/{a['plan_id']}/places/{place['id']}", headers=auth(a["token"])).status_code == 204
    assert client.delete(f"/v1/plans/{a['plan_id']}/places/{place['id']}", headers=auth(a["token"])).status_code == 404
    assert client.delete(f"/v1/plans/{a['plan_id']}/spaceships/x", headers=auth(a["token"])).status_code == 404


def test_changes_clear_stale_options(client, session):
    from jump_api.models import Plan
    org = create_plan(client)
    pid, tok = org["plan_id"], org["token"]

    def make_planned():
        plan = session.get(Plan, pid)
        plan.results, plan.status = {"computed_at": "2027-01-01T00:00:00+00:00", "included": [], "plan": None}, "planned"
        session.commit()

    def is_cleared():
        session.expire_all()
        plan = session.get(Plan, pid)
        return plan.results is None and plan.status == "collecting"

    make_planned()
    place = add_place(client, pid, tok)
    assert is_cleared()
    make_planned()
    assert client.patch(f"/v1/plans/{pid}", json={"title": "Big Sur!"}, headers=auth(tok)).status_code == 200
    assert not is_cleared()   # a new title doesn't change the math
    assert client.patch(f"/v1/plans/{pid}", json={"nights_max": 3}, headers=auth(tok)).status_code == 200
    assert is_cleared()
    make_planned()
    assert client.delete(f"/v1/plans/{pid}/places/{place['id']}", headers=auth(tok)).status_code == 204
    assert is_cleared()


def test_organizer_removes_participant(client):
    org = create_plan(client)
    pid = org["plan_id"]
    stale = join(client, pid, "Ben")
    assert client.delete(f"/v1/plans/{pid}/participants/{stale['participant_id']}",
                         headers=auth(stale["token"])).status_code == 403   # members can't remove anyone
    assert client.delete(f"/v1/plans/{pid}/participants/{stale['participant_id']}",
                         headers=auth(org["token"])).status_code == 204
    # The row and the person's private answers are gone, so their old token is simply not valid anymore.
    r = client.put(f"/v1/plans/{pid}/me", json={"interests": {}, "budget_max": 300}, headers=auth(stale["token"]))
    assert r.status_code == 401
    assert [p["name"] for p in client.get(f"/v1/plans/{pid}").json()["participants"]] == ["Ana"]
    assert client.delete(f"/v1/plans/{pid}/participants/{org['participant_id']}",
                         headers=auth(org["token"])).status_code == 409   # the organizer can't remove themselves


def test_gas_price_optional(client):
    org = create_plan(client)
    pid, tok = org["plan_id"], org["token"]
    r = client.patch(f"/v1/plans/{pid}", json={"gas_price": 4.25, "destination": "Big Sur"}, headers=auth(tok))
    assert r.status_code == 200 and r.json()["gas_price"] == 4.25 and r.json()["destination"] == "Big Sur"
    r = client.patch(f"/v1/plans/{pid}", json={"gas_price": None}, headers=auth(tok))
    assert r.status_code == 200 and r.json()["gas_price"] is None
    assert client.patch(f"/v1/plans/{pid}", json={"gas_price": 99}, headers=auth(tok)).status_code == 422


def test_patch_follows_create_rules(client, session):
    from jump_api.models import Plan
    org = create_plan(client)
    pid, tok = org["plan_id"], org["token"]
    for body in ({"date_end": "2027-02-01"}, {"nights_min": 3, "nights_max": 2}, {"tz": "Mars/Olympus"},
                 {"title": None}, {"title": "  "}, {"date_start": "2001-01-01"}, {"status": "done"}):
        assert client.patch(f"/v1/plans/{pid}", json=body, headers=auth(tok)).status_code == 422, body
    # A plan whose dates have passed can still be renamed: date rules only apply when the dates change.
    plan = session.get(Plan, pid)
    plan.date_start, plan.date_end = date(2020, 1, 1), date(2020, 1, 31)
    session.commit()
    assert client.patch(f"/v1/plans/{pid}", json={"title": "Old trip"}, headers=auth(tok)).status_code == 200


def test_blank_names_are_rejected(client):
    from plans_helpers import PLAN
    assert client.post("/v1/plans", json={**PLAN, "organizer_name": "   "}).status_code == 422
    org = create_plan(client)
    assert client.post(f"/v1/plans/{org['plan_id']}/join", json={"name": "  "}).status_code == 422
