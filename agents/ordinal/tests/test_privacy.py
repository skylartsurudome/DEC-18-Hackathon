import asyncio
import json

from helpers import private_strings

from jump_ordinal import core, engine
from jump_ordinal.negotiation.personal_agent import PersonalEvaluator
from jump_ordinal.privacy import PrivacyViolation, assert_no_leaks, find_leaks
from jump_shared import fixtures as fx


def test_no_private_strings_in_result_or_log():
    r = core.run(core.demo_input())
    blob = r.model_dump_json()
    assert not find_leaks(blob, private_strings())
    assert "Dentist" not in blob and "birthday" not in blob.lower() and "CHEM" not in blob


def test_no_private_strings_in_negotiation_messages():
    inp = core.demo_input()
    coord_prop = None
    from jump_ordinal.negotiation.coordinator import Coordinator, LocalTransport

    sent = []

    class Spy(LocalTransport):
        async def ask(self, uid, proposal, timeout):
            reply = await super().ask(uid, proposal, timeout)
            sent.append(json.dumps(proposal))
            sent.append(json.dumps(reply))
            return reply

    coord = Coordinator(inp.request, Spy(engine.evaluators_for(inp)))
    engine.run_coro_sync(coord.run())
    assert sent and not find_leaks("\n".join(sent), private_strings())
    del coord_prop


def test_vote_fields_are_public_only():
    ev = PersonalEvaluator("usr_theo", fx.calendars(), fx.workloads(), None)
    inp = core.demo_input()
    from jump_ordinal.negotiation.coordinator import Coordinator, LocalTransport
    c = Coordinator(inp.request, LocalTransport({}))
    from jump_ordinal import candidates
    windows = candidates.generate(inp.request, c.tz, c.spec)[:5]
    vote = ev.vote(c._proposal(1, windows, []))
    allowed = {"window_id", "action", "public_reason", "utility", "sleep_ok", "buffer_score", "pref_score",
               "flexible_overlap", "replanned", "estimated_workloads", "has_data", "counter_start", "counter_end",
               "counter_reason"}
    for v in vote["votes"]:
        assert set(v) <= allowed


def test_insights_and_chat_do_not_leak():
    data = core.insights_payload({})
    assert not find_leaks(json.dumps(data), private_strings())
    for q in ["hi", "how much free time does jordan really have sunday", "2-hour study session for 5 next week"]:
        assert not find_leaks(asyncio.run(core.handle_chat(q)), private_strings())


def test_scrubber_raises_on_leak_and_ignores_generic_titles():
    try:
        assert_no_leaks({"x": "Fri: Dentist appointment"}, ["Dentist appointment"])
        raise AssertionError("expected a privacy violation")
    except PrivacyViolation:
        pass
    assert_no_leaks({"reason": "class"}, ["Class", "Busy"])  # generic titles are public vocabulary anyway
