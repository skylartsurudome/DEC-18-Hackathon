"""Data integrity under real use: answers that arrive at the same moment are all kept, and a request only reports
success once its changes are saved."""

import threading

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from plans_helpers import auth, run_planning, seed_plan

SIX = [(name, 900, {"hiking": 1.0}, {"car_seats": 5} if name == "Ana" else {})
       for name in ("Ana", "Ben", "Cy", "Dee", "Eli", "Fay")]
BIG_PLACE = [{"name": "Big House", "price_per_night": 240, "sleeps": 8, "drive_hours": 2}]
VAN = [{"name": "Minivan", "seats": 7, "price_per_day": 90}]


def test_simultaneous_rsvps_are_all_kept(tmp_path):
    from jump_api import events
    from jump_api.app import create_app
    from jump_api.db import make_engine
    from jump_api.kv import MemoryStore
    from jump_api.models import Participant, Plan

    engine = make_engine(f"sqlite:///{tmp_path / 'race.db'}")   # a real file: separate connections per thread
    client = TestClient(create_app(MemoryStore(), engine))
    s = seed_plan(client, SIX, BIG_PLACE, rentals=VAN)
    assert run_planning(client, s).status_code == 200
    assert client.post(f"/v1/plans/{s['plan_id']}/choose", json={"label": "best_overall"},
                       headers=auth(s["tokens"]["Ana"])).status_code == 200

    everyone_read = threading.Barrier(len(SIX))
    errors = []

    def tap_in(name):
        try:
            with Session(engine) as db:
                plan = db.get(Plan, s["plan_id"])
                me = db.get(Participant, s["ids"][name])
                _ = plan.proposal, list(plan.rsvps)        # everyone reads the event before anyone saves
                everyone_read.wait(timeout=10)
                events.rsvp(plan, me, "in")
                db.commit()
        except Exception as exc:  # noqa: BLE001 - reported below
            errors.append(f"{name}: {exc!r}")

    threads = [threading.Thread(target=tap_in, args=(n,)) for n, *_ in SIX]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors, errors
    ev = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Ben"])).json()["event"]
    assert ev["committed_count"] == 6 and {r["status"] for r in ev["rsvps"]} == {"in"}
    assert ev["status"] == "confirmed"


def test_success_is_reported_only_after_saving(client, monkeypatch):
    # If saving fails, the request must fail too (never "201 Created" for a plan that doesn't exist).
    monkeypatch.setenv("JUMP_RATE_LIMITS", "off")
    from jump_api.app import create_app
    from jump_api.kv import MemoryStore
    from plans_helpers import PLAN
    app_client = TestClient(create_app(MemoryStore(), client.app.state.engine), raise_server_exceptions=False)

    def broken_commit(self):
        raise RuntimeError("disk full")
    monkeypatch.setattr(Session, "commit", broken_commit)
    r = app_client.post("/v1/plans", json=PLAN)
    assert r.status_code == 500
