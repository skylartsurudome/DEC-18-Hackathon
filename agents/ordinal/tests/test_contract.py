"""Contract tests for ordinal. Keep these green: they guarantee the other three agents can integrate."""

import asyncio

from jump_shared import fixtures as fx
from jump_shared.contracts import OrdinalInput, SchedulingResult
from jump_shared.envelope import pack_request, unpack
from jump_ordinal import core


def test_demo_input_produces_valid_contract():
    inp = core.demo_input()
    out = core.run_payload(inp.model_dump(mode="json"))
    assert isinstance(out, SchedulingResult)
    assert out.provenance.mode in ("mock", "mixed", "live")
    assert 1 <= len(out.windows) <= 3
    titles = {e.title for e in fx.calendars()}
    blob = out.model_dump_json()
    assert not any(t in blob for t in titles), "private calendar titles must never leave Ordinal"


def test_envelope_round_trip():
    inp = core.demo_input()
    req = pack_request("OrdinalInput", inp)
    out = core.run_payload(req.payload)
    assert out.experience_id == fx.EXPERIENCE_ID


def test_chat_handler_never_raises():
    for text in ["hi", "{not json", '{"unexpected": true}', ""]:
        reply = asyncio.run(core.handle_chat(text))
        assert isinstance(reply, str) and reply
