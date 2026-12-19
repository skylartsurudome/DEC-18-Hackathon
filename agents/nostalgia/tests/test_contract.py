"""Contract tests for nostalgia. Keep these green: they guarantee the other three agents can integrate."""

import json
import asyncio

from jump_shared import fixtures as fx
from jump_shared.contracts import NostalgiaInput, ExperienceRecap
from jump_nostalgia import core


def test_demo_input_produces_valid_contract():
    inp = core.demo_input()
    out = core.run_payload(inp.model_dump(mode="json"))
    assert isinstance(out, ExperienceRecap)
    assert out.provenance.mode in ("mock", "mixed", "live")
    assert out.slides[0].kind == "opening"
    assert out.slides[-1].kind == "next_adventure"
    for s in out.slides:
        for st in s.stats:
            assert st.derived_from, "every stat must say how it was computed"


def test_json_round_trip():
    inp = core.demo_input()
    out = core.run_payload(json.loads(inp.model_dump_json()))
    assert out.experience_id == fx.EXPERIENCE_ID


def test_chat_handler_never_raises():
    for text in ["hi", "{not json", '{"unexpected": true}', ""]:
        reply = asyncio.run(core.handle_chat(text))
        assert isinstance(reply, str) and reply
