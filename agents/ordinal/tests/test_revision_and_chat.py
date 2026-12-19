import asyncio
import json
from pathlib import Path

from jump_ordinal import core
from jump_shared.contracts import AvailabilityRevisionRequest

EVENTS = Path(__file__).resolve().parents[3] / "shared" / "events"


def test_revision_request_excludes_rejected_windows():
    first = core.run(core.demo_input())
    rejected = first.windows[0].window_id
    rev = AvailabilityRevisionRequest(experience_id=first.experience_id, reason="2 nights over Sam's cap",
                                      required_duration=core.demo_input().request.duration,
                                      rejected_window_ids=[rejected])
    out = core.run_revision_payload(rev.model_dump(mode="json"))
    assert out.windows and rejected not in {w.window_id for w in out.windows}
    assert any("Revision" in n for n in out.provenance.notes)


def test_shared_event_payloads_work():
    req = json.loads((EVENTS / "02_synapse_to_ordinal.SchedulingRequest.json").read_text())
    out = core.run_request_payload(req)
    assert out.windows[0].start.isoformat().startswith("2027-01-15T16:00")
    rev = json.loads((EVENTS / "07_atlas_to_ordinal.AvailabilityRevisionRequest.json").read_text())
    assert core.run_revision_payload(rev).windows


def test_chat_examples_are_short_and_labeled():
    prompts = ["hi", "When can my 6 friends do a 2-night trip in January? Jordan has a midterm on the 19th.",
               "I have an empty Sunday but two assignments and an exam Monday. How much time do I really have?",
               "Find the best 3 windows for a study group of 5 next week without touching anyone's protected study time."]
    for p in prompts:
        reply = asyncio.run(core.handle_chat(p))
        assert 100 < len(reply) < 3500
        assert "sample" in reply.lower()
    assert "2 h" in asyncio.run(core.handle_chat("how much free time does jordan have on sunday?"))


def test_chat_json_contracts():
    req = json.loads((EVENTS / "02_synapse_to_ordinal.SchedulingRequest.json").read_text())
    assert "Best windows" in asyncio.run(core.handle_chat(json.dumps(req)))
    assert "Best windows" in asyncio.run(core.handle_chat(core.demo_input().model_dump_json()))
    bad = asyncio.run(core.handle_chat('{"request": {"participants": 3}}'))
    assert "couldn't use that input" in bad and "Traceback" not in bad


def test_feedback_learns_preferences(tmp_path, monkeypatch):
    monkeypatch.setenv("ORDINAL_STORE", str(tmp_path / "learned.json"))
    ack = core.feedback_payload({"user_id": "usr_maya", "outcome": "declined", "reason": "too_early"})
    assert ack.learned["earliest_social_start"] == "10:00"
    inp, _ = core.input_for_request(core.demo_input().request)
    maya = next(p for p in inp.prefs if p.user_id == "usr_maya")
    assert maya.earliest_social_start == "10:00"
    none = core.feedback_payload({"user_id": "usr_maya", "outcome": "accepted"})
    assert none.learned == {}
