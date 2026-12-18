"""Shared foundation tests: fixtures validate, IDs are stable, envelopes round-trip."""

import json
from pathlib import Path

import pytest

from jump_shared import fixtures as fx
from jump_shared.contracts import CONTRACTS, ExperienceBrief, SchedulingRequest
from jump_shared.envelope import AgentResponse, pack_request, pack_response, unpack
from jump_shared.ids import stable_id

EVENTS = Path(__file__).resolve().parents[1] / "events"


def test_fixtures_load_and_validate():
    g = fx.group()
    assert len(g.members) == 6
    member_ids = {m.user_id for m in g.members}
    assert {p.user_id for p in fx.profiles()} == member_ids
    msgs = fx.messages()
    assert all(m.group_id == g.group_id for m in msgs)
    assert any(m.message_id == "msg_025" for m in msgs), "trigger message must exist"
    assert {e.user_id for e in fx.calendars()} <= member_ids
    assert fx.completed_trip().experience_id == fx.EXPERIENCE_ID
    assert fx.catalog()["_notice"].startswith("SAMPLE")


def test_every_media_item_is_marked_placeholder_until_replaced():
    for m in fx.completed_trip().media:
        assert m.experience_id == fx.EXPERIENCE_ID
        assert m.approved_for_recap


@pytest.mark.parametrize("path", sorted(EVENTS.glob("*.json")), ids=lambda p: p.name)
def test_event_examples_validate(path):
    name = path.stem.split(".")[-1]
    data = json.loads(path.read_text())
    if name in CONTRACTS:
        CONTRACTS[name].model_validate(data)


def test_experience_id_survives_every_handoff():
    ids = set()
    for p in EVENTS.glob("*.json"):
        d = json.loads(p.read_text())
        for key in ("experience_id",):
            if key in d:
                ids.add(d[key])
        if "request" in d:
            ids.add(d["request"]["experience_id"])
    assert ids == {fx.EXPERIENCE_ID}


def test_envelope_round_trip():
    brief = ExperienceBrief.model_validate(json.loads((EVENTS / "03_synapse_to_atlas.ExperienceBrief.json").read_text()))
    req = pack_request("ExperienceBrief", brief)
    assert req.experience_id == brief.experience_id
    resp = pack_response(req.request_id, brief, is_mock=True)
    again = unpack(AgentResponse.parse_raw(resp.json()), ExperienceBrief)
    assert again == brief


def test_error_response_raises():
    resp = AgentResponse(request_id="r", contract="X", ok=False, error="boom")
    with pytest.raises(RuntimeError):
        unpack(resp, SchedulingRequest)


def test_stable_ids_are_deterministic():
    assert stable_id("experience", "a", 1) == stable_id("experience", "a", 1)
    assert stable_id("experience", "a", 1).startswith("exp_")
