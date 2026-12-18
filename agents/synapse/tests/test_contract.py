"""Contract tests for synapse. Keep these green: they guarantee the other three agents can integrate."""

import asyncio

from jump_shared import fixtures as fx
from jump_shared.contracts import SynapseInput, ExperienceBrief
from jump_shared.envelope import pack_request, unpack
from jump_synapse import core


def test_demo_input_produces_valid_contract():
    inp = core.demo_input()
    out = core.run_payload(inp.model_dump(mode="json"))
    assert isinstance(out, ExperienceBrief)
    assert out.provenance.mode in ("mock", "mixed", "live")
    assert out.budget.per_person_hard_max == 240
    assert out.scheduling_request is not None
    assert out.participants and len(out.consensus.inclusion) == len(out.participants)


def test_envelope_round_trip():
    inp = core.demo_input()
    req = pack_request("SynapseInput", inp)
    out = core.run_payload(req.payload)
    assert out.experience_id == fx.EXPERIENCE_ID


def test_chat_handler_never_raises():
    for text in ["hi", "{not json", '{"unexpected": true}', ""]:
        reply = asyncio.run(core.handle_chat(text))
        assert isinstance(reply, str) and reply
