"""A public site needs limits: per-IP and per-plan rate limits, body caps, and the organizer can delete a plan
(and every photo in it)."""

from plans_helpers import PLAN, auth, create_plan, join
from test_recap import _event, _get_media, _upload, photo


def test_eleventh_plan_in_an_hour_is_429(client):
    for _ in range(10):
        create_plan(client)
    r = client.post("/v1/plans", json=PLAN)
    assert r.status_code == 429 and r.json()["ok"] is False
    assert int(r.headers["retry-after"]) > 0
    # another visitor (a different client IP) is not affected
    other = client.post("/v1/plans", json=PLAN, headers={"x-forwarded-for": "203.0.113.9, 10.0.0.1"})
    assert other.status_code == 201


def test_the_proxys_own_ip_header_wins(client):
    for _ in range(10):
        create_plan(client)
    # a platform proxy rewrote X-Forwarded-For, but the website's own header still names the visitor
    r = client.post("/v1/plans", json=PLAN, headers={"x-jump-client-ip": "203.0.113.20", "x-forwarded-for": "testclient"})
    assert r.status_code == 201


def test_failed_attempts_still_count(client):
    for _ in range(10):
        assert client.post("/v1/plans", json={**PLAN, "date_end": "2020-01-01"}).status_code == 422
    assert client.post("/v1/plans", json=PLAN).status_code == 429


def test_per_plan_limits(client, monkeypatch):
    from jump_api import ratelimit
    monkeypatch.setitem(ratelimit.RULES, ("POST", "/v1/plans/{plan_id}/plan"), ("plan_run", None, 2))
    org = create_plan(client)
    other = create_plan(client)
    for _ in range(2):
        assert client.post(f"/v1/plans/{org['plan_id']}/plan", headers=auth(org["token"])).status_code == 409
    assert client.post(f"/v1/plans/{org['plan_id']}/plan", headers=auth(org["token"])).status_code == 429
    assert client.post(f"/v1/plans/{other['plan_id']}/plan", headers=auth(other["token"])).status_code == 409


def test_strangers_cannot_use_up_a_plans_limits(client, monkeypatch):
    from jump_api import ratelimit
    monkeypatch.setitem(ratelimit.RULES, ("POST", "/v1/plans/{plan_id}/plan"), ("plan_run", None, 2))
    org = create_plan(client)
    for i in range(5):   # someone without a token for this plan, from many addresses
        r = client.post(f"/v1/plans/{org['plan_id']}/plan", headers={"x-forwarded-for": f"198.51.100.{i}"})
        assert r.status_code == 401
    assert client.post(f"/v1/plans/{org['plan_id']}/plan", headers=auth(org["token"])).status_code == 409


def test_every_write_counts_toward_the_address_limit(client, monkeypatch):
    from jump_api import ratelimit
    monkeypatch.setattr(ratelimit, "WRITE_LIMIT", 4)
    org = create_plan(client)
    for _ in range(3):   # a per-plan action still counts for the address
        assert client.post(f"/v1/plans/{org['plan_id']}/plan", headers=auth(org["token"])).status_code == 409
    assert client.post(f"/v1/plans/{org['plan_id']}/plan", headers=auth(org["token"])).status_code == 429


def test_plan_runs_are_capped_per_address(client, monkeypatch):
    from jump_api import ratelimit
    monkeypatch.setitem(ratelimit.RULES, ("POST", "/v1/plans/{plan_id}/plan"), ("plan_run", 2, 20))
    a, b = create_plan(client), create_plan(client)
    assert client.post(f"/v1/plans/{a['plan_id']}/plan", headers=auth(a["token"])).status_code == 409
    assert client.post(f"/v1/plans/{b['plan_id']}/plan", headers=auth(b["token"])).status_code == 409
    assert client.post(f"/v1/plans/{b['plan_id']}/plan", headers=auth(b["token"])).status_code == 429
    elsewhere = {**auth(a["token"]), "x-forwarded-for": "203.0.113.5"}
    assert client.post(f"/v1/plans/{a['plan_id']}/plan", headers=elsewhere).status_code == 409


def test_unknown_plans_leave_no_records_of_their_own(client, session):
    from sqlalchemy import select

    from jump_api.models import RateEvent
    for i in range(3):
        client.post(f"/v1/plans/nope{i}/plan", headers={"x-jump-token": "not-a-token"})
    client.post("/v1/plans/" + "y" * 400 + "/memories", headers={"x-forwarded-for": "z" * 300})
    keys = session.scalars(select(RateEvent.key)).all()
    assert keys and all(k.startswith("ip:") and len(k) <= 128 for k in keys)


def test_reads_are_not_limited(client, monkeypatch):
    from jump_api import ratelimit
    monkeypatch.setitem(ratelimit.RULES, ("POST", "/v1/plans/{plan_id}/join"), ("join", 1, None))
    org = create_plan(client)
    join(client, org["plan_id"], "Ben")
    assert client.post(f"/v1/plans/{org['plan_id']}/join", json={"name": "Cy"}).status_code == 429
    for _ in range(5):
        assert client.get(f"/v1/plans/{org['plan_id']}").status_code == 200


def test_json_body_over_1mb_is_413(client):
    org = create_plan(client)
    r = client.put(f"/v1/plans/{org['plan_id']}/me", headers=auth(org["token"]),
                   json={"interests": {}, "budget_max": 300, "unavailable_text": "x" * 1_100_000})
    assert r.status_code == 413 and r.json()["ok"] is False


def test_delete_plan_removes_everything(client):
    s = _event(client)
    pid = s["plan_id"]
    _upload(client, s, "Ben", photo())
    url = client.get(f"/v1/plans/{pid}/memories", headers=auth(s["tokens"]["Ana"])).json()[0]["url"]
    assert _get_media(client, url).status_code == 200
    r = client.delete(f"/v1/plans/{pid}", headers=auth(s["tokens"]["Ana"]))
    assert r.status_code == 204
    assert client.get(f"/v1/plans/{pid}").status_code == 404
    assert _get_media(client, url).status_code == 404
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session
    from jump_api.models import Memory, Participant, Place
    with Session(client.app.state.engine) as db:
        for model in (Participant, Place, Memory):
            assert db.scalar(select(func.count()).select_from(model).where(model.plan_id == pid)) == 0


def test_member_cannot_delete(client):
    org = create_plan(client)
    ben = join(client, org["plan_id"], "Ben")
    assert client.delete(f"/v1/plans/{org['plan_id']}", headers=auth(ben["token"])).status_code == 403
    assert client.delete(f"/v1/plans/{org['plan_id']}").status_code == 401
    assert client.get(f"/v1/plans/{org['plan_id']}").status_code == 200


def test_old_rate_records_are_deleted(session):
    from datetime import timedelta

    from sqlalchemy import func, select

    from jump_api import ratelimit
    from jump_api.models import RateEvent, utcnow
    old = utcnow() - timedelta(days=2)
    session.add(RateEvent(bucket="join", key="ip:198.51.100.7", at=old))
    session.commit()
    ratelimit._last_sweep = 0.0
    ratelimit.check(session, "write", "ip:203.0.113.1", 300)
    session.commit()
    assert session.scalar(select(func.count()).select_from(RateEvent).where(RateEvent.at < utcnow() - timedelta(days=1))) == 0
