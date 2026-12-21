"""Creating, joining and viewing plans: tokens instead of accounts, and other people's private answers stay private."""

from sqlalchemy import inspect, text

from plans_helpers import PLAN, answer, auth, create_plan, join

CHAT = "Ana: we should do Tahoe this winter\nBen: down if it's cheap, I love hiking\nAna: cozy cabin pls"


def test_create_plan_returns_token_and_never_stores_chat(client, engine):
    out = create_plan(client, chat_text=CHAT)
    assert out["plan_id"] and out["participant_id"] and len(out["token"]) >= 40
    view = client.get(f"/v1/plans/{out['plan_id']}", headers=auth(out["token"])).json()
    assert view["is_organizer"] is True and view["me"]["name"] == "Ana"
    with engine.connect() as c:
        for table in inspect(engine).get_table_names():
            for row in c.execute(text(f"SELECT * FROM {table}")):
                assert "down if it's cheap" not in str(row), table
                assert "cozy cabin pls" not in str(row), table


def test_chat_becomes_interest_suggestions(client, session):
    from jump_api.models import Plan
    out = create_plan(client, chat_text=CHAT)
    plan = session.get(Plan, out["plan_id"])
    assert {"ana", "ben"} <= set(plan.chat_suggestions)
    assert plan.chat_suggestions["ben"]["name"] == "Ben"


def test_others_budgets_are_hidden(client):
    org = create_plan(client)
    answer(client, org["plan_id"], org["token"], budget_max=333.33)
    ben = join(client, org["plan_id"], "Ben")
    answer(client, org["plan_id"], ben["token"], budget_max=444.44, unavailable=[{"start": "2027-03-06", "end": "2027-03-07"}])
    as_ben = client.get(f"/v1/plans/{org['plan_id']}", headers=auth(ben["token"])).text
    assert "333.33" not in as_ben and "444.44" in as_ben
    as_ana = client.get(f"/v1/plans/{org['plan_id']}", headers=auth(org["token"])).text
    assert "444.44" not in as_ana and "2027-03-06" not in as_ana
    assert "token_hash" not in as_ana


def test_view_without_token_is_minimal(client):
    org = create_plan(client)
    view = client.get(f"/v1/plans/{org['plan_id']}").json()
    assert view["title"] and view["participants"][0]["name"] == "Ana"
    for key in ("places", "me", "options", "event", "activities", "rentals"):
        assert key not in view


def test_unknown_plan_404(client):
    assert client.get("/v1/plans/nope-nope-nope").status_code == 404


def test_duplicate_names_are_numbered(client):
    org = create_plan(client)
    join(client, org["plan_id"], "Sam")
    second = join(client, org["plan_id"], "sam")
    names = [p["name"] for p in client.get(f"/v1/plans/{org['plan_id']}").json()["participants"]]
    assert names == ["Ana", "Sam", "sam 2"] and second["participant_id"]


def test_answers_validate(client):
    org = create_plan(client)
    pid, tok = org["plan_id"], org["token"]
    bad = [{"interests": {"not_a_thing": 1.0}, "budget_max": 300},
           {"interests": {"hiking": 1.0}, "budget_max": 5},
           {"interests": {"hiking": 2.0}, "budget_max": 300},
           {"interests": {"hiking": 1.0}, "budget_max": 300, "car_seats": 1},
           {"interests": {"hiking": 1.0}, "budget_max": 300, "unavailable": [{"start": "2027-03-09", "end": "2027-03-08"}]}]
    for body in bad:
        assert client.put(f"/v1/plans/{pid}/me", json=body, headers=auth(tok)).status_code == 422, body
    assert client.post(f"/v1/plans/{pid}/join", json={"name": "x" * 61}).status_code == 422
    assert client.post("/v1/plans", json={**PLAN, "date_end": "2027-02-01"}).status_code == 422
    assert client.post("/v1/plans", json={**PLAN, "date_end": "2027-12-31"}).status_code == 422   # > 120 days
    assert client.post("/v1/plans", json={**PLAN, "tz": "Mars/Olympus"}).status_code == 422


def test_answers_need_a_token(client):
    org = create_plan(client)
    r = client.put(f"/v1/plans/{org['plan_id']}/me", json={"interests": {}, "budget_max": 300})
    assert r.status_code == 401


def test_token_from_another_plan_is_rejected(client):
    a, b = create_plan(client), create_plan(client)
    r = client.put(f"/v1/plans/{a['plan_id']}/me", json={"interests": {}, "budget_max": 300}, headers=auth(b["token"]))
    assert r.status_code == 403


def test_join_suggests_interests_from_chat(client):
    org = create_plan(client, chat_text=CHAT)
    ben = join(client, org["plan_id"], "Ben Lee")
    me = client.get(f"/v1/plans/{org['plan_id']}", headers=auth(ben["token"])).json()["me"]
    assert me["suggested_interests"]


def test_plan_holds_at_most_30(client):
    org = create_plan(client)
    for i in range(29):
        join(client, org["plan_id"], f"Friend {i}")
    assert client.post(f"/v1/plans/{org['plan_id']}/join", json={"name": "One more"}).status_code == 409


def test_interests_list(client):
    keys = {i["key"] for i in client.get("/v1/interests").json()}
    assert {"hiking", "skiing", "food"} <= keys and "low_cost" not in keys


def test_validation_errors_read_like_sentences(client):
    org = create_plan(client)
    r = client.put(f"/v1/plans/{org['plan_id']}/me", json={"interests": {}, "budget_max": 5}, headers=auth(org["token"]))
    assert r.status_code == 422 and r.json()["error"] == "Budget must be at least 10."
    r = client.post("/v1/plans", json={**PLAN, "date_end": "2027-02-01"})
    assert r.json()["error"] == "The end date is before the start date."
    r = client.post(f"/v1/plans/{org['plan_id']}/join", json={"name": ""})
    assert r.json()["error"] == "Name can't be empty."
    r = client.post("/v1/plans", json={k: v for k, v in PLAN.items() if k != "idea"})
    assert r.json()["error"] == "Plan idea is required."


def test_duplicate_long_names_still_fit():
    from types import SimpleNamespace

    from jump_api.plans import NAME_MAX, unique_name
    long = "A" * NAME_MAX
    plan = SimpleNamespace(participants=[SimpleNamespace(name=long)])
    second = unique_name(plan, long)
    assert second.endswith(" 2") and len(second) <= NAME_MAX
    plan.participants.append(SimpleNamespace(name=second))
    assert unique_name(plan, long).endswith(" 3")
