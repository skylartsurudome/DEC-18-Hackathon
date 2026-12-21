"""The backend serves all four engines over one endpoint, with honest errors and persistent event state."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jump_shared.contracts import AtlasPlan, ExperienceBrief, ExperienceRecap, SchedulingResult

EVENTS = Path(__file__).resolve().parents[2] / "shared" / "events"
OUTPUT = {"SynapseInput": ExperienceBrief, "OrdinalInput": SchedulingResult, "SchedulingRequest": SchedulingResult,
          "AtlasInput": AtlasPlan, "NostalgiaInput": ExperienceRecap}


def run(client, contract, payload, **kw):
    return client.post("/v1/run", json={"contract": contract, "payload": payload, **kw})


def example(contract, name):
    if name:
        return json.loads((EVENTS / name).read_text())
    if contract == "AtlasInput":
        from jump_atlas import core
    else:
        from jump_nostalgia import core
    return json.loads(core.demo_input().model_dump_json())


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.parametrize("contract,name", [
    ("SynapseInput", "01_synapse_input.json"), ("OrdinalInput", "04_ordinal_input.json"),
    ("SchedulingRequest", "02_synapse_to_ordinal.SchedulingRequest.json"),
    ("AtlasInput", None), ("NostalgiaInput", None),
])
def test_each_engine_runs(client, contract, name):
    r = run(client, contract, example(contract, name), request_id="r1")
    body = r.json()
    assert r.status_code == 200, body.get("error")
    assert body["ok"] is True and body["request_id"] == "r1"
    OUTPUT[contract].model_validate(body["payload"])
    assert body["is_mock"] is True          # the sample data is labeled as such


def test_scheduling_request_negotiates_in_process(client):
    r = run(client, "SchedulingRequest", example("SchedulingRequest", "02_synapse_to_ordinal.SchedulingRequest.json"))
    assert r.json()["payload"]["negotiation_log"]


def test_unknown_contract_404(client):
    r = run(client, "Nope", {})
    assert r.status_code == 404
    assert r.json()["ok"] is False and "AtlasInput" in r.json()["error"]


def test_bad_payload_422(client):
    r = run(client, "AtlasInput", {"nope": 1})
    assert r.status_code == 422
    assert r.json()["ok"] is False and r.json()["error"]


def test_malformed_request_422(client):
    r = client.post("/v1/run", content=b"{not json", headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["ok"] is False


def test_body_too_large_413(client):
    r = run(client, "AtlasInput", {"blob": "x" * 6_000_000})
    assert r.status_code == 413 and r.json()["ok"] is False


def test_rsvp_state_survives_restart(tmp_path):
    from jump_api.app import create_app
    from jump_api.kv import JsonFileStore
    c1 = TestClient(create_app(JsonFileStore(tmp_path / "kv.json")))
    plan = run(c1, "AtlasDemo", {}).json()["payload"]
    proposal = run(c1, "EventProposal", {"plan": plan, "label": "best_overall"}).json()["payload"]
    eid = proposal["event_id"]
    assert run(c1, "RSVP", {"event_id": eid, "user_id": "usr_theo", "status": "in"}).json()["payload"]["committed_count"] == 1
    c2 = TestClient(create_app(JsonFileStore(tmp_path / "kv.json")))
    r = run(c2, "RSVP", {"event_id": eid, "user_id": "usr_maya", "status": "in"})
    assert r.status_code == 200 and r.json()["payload"]["committed_count"] == 2


def test_unknown_event_rsvp_is_a_clear_422(client):
    r = run(client, "RSVP", {"event_id": "evt_missing", "user_id": "usr_theo", "status": "in"})
    assert r.status_code == 422 and "proposal" in r.json()["error"]


def test_synapse_feedback_is_remembered(client):
    inp = example("SynapseInput", "01_synapse_input.json")

    def leo_hiking():
        brief = run(client, "SynapseInput", inp).json()["payload"]
        return next(m for m in brief["member_preferences"] if m["user_id"] == "usr_leo")["weights"].get("hiking", 0)

    before = leo_hiking()
    fb = {"experience_id": "exp_tahoe_winter_2027", "user_id": "usr_leo", "loved": ["hiking"], "approved_by_user": True}
    assert run(client, "ExperienceFeedback", fb).status_code == 200
    assert leo_hiking() > before + 0.2


def test_hosting_entry_point_loads_the_app():
    # vercel.json's api service starts from api_entry.py at the repo root (see docs/DEPLOY.md)
    import runpy
    from pathlib import Path
    module = runpy.run_path(str(Path(__file__).resolve().parents[2] / "api_entry.py"))
    assert module["app"].title == "Jump API"
