"""Contract tests for atlas. Keep these green: they guarantee the other three agents can integrate."""

import asyncio

from jump_shared import fixtures as fx
from jump_shared.contracts import AtlasInput, AtlasPlan
from jump_shared.envelope import pack_request, unpack
from jump_atlas import core


def test_demo_input_produces_valid_contract():
    inp = core.demo_input()
    out = core.run_payload(inp.model_dump(mode="json"))
    assert isinstance(out, AtlasPlan)
    assert out.provenance.mode in ("mock", "mixed", "live")
    s = out.simulation
    assert s.generated == len(s.scores) and s.generated == s.rejected + s.feasible
    labels = [r.label for r in out.recommendations]
    assert len(set(labels)) == len(labels)
    budget = inp.brief.budget
    for r in out.recommendations:
        for uid, share in r.candidate.expenses.per_member.items():
            cap = budget.per_member_hard_max.get(uid, budget.per_person_hard_max)
            assert cap is None or share <= cap + 1e-6, f"{uid} pays {share} > cap {cap}"


def test_envelope_round_trip():
    inp = core.demo_input()
    req = pack_request("AtlasInput", inp)
    out = core.run_payload(req.payload)
    assert out.experience_id == fx.EXPERIENCE_ID


def test_chat_handler_never_raises():
    for text in ["hi", "{not json", '{"unexpected": true}', ""]:
        reply = asyncio.run(core.handle_chat(text))
        assert isinstance(reply, str) and reply
