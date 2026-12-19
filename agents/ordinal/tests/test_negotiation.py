"""Personal-agent negotiation, in-process: each person's evaluator votes on windows; only public fields travel."""

import asyncio

from jump_ordinal import core, engine
from jump_ordinal.negotiation.coordinator import LocalTransport, fixture_evaluators

PEOPLE = ["usr_jordan", "usr_sam", "usr_leo"]


def _small_input():
    inp = core.demo_input()
    req = inp.request.model_copy(update={"participants": PEOPLE, "min_participants": 2})
    return inp.model_copy(update={"request": req})


def test_three_personal_agents_converge_in_process():
    inp = _small_input()
    res = engine.solve_sync(inp, transport=LocalTransport(fixture_evaluators(PEOPLE)))
    assert res.windows and len(res.windows[0].participants_available) == 3
    assert {s.actor for s in res.negotiation_log} >= {"ordinal"}
    assert any(s.action == "accept" and s.actor == "ordinal" for s in res.negotiation_log)
    assert any("in-process" in n for n in res.provenance.notes)


class _Dead:
    """A transport whose personal agents never answer."""
    mode = "agents"

    def actor(self, uid):
        return f"dead:{uid}"

    def has(self, uid):
        return True

    async def ask(self, uid, proposal, timeout):
        await asyncio.sleep(timeout + 5)

    async def done(self, uid, msg):
        return None


def test_timeout_falls_back_to_in_process_solver():
    inp = _small_input()
    res = engine.solve_sync(inp, transport=_Dead(), round_timeout=0.2)
    assert res.windows
    assert any("fallback" in n for n in res.provenance.notes)
    ref = engine.solve_sync(inp, transport=LocalTransport(engine.evaluators_for(inp)))
    assert [w.window_id for w in res.windows] == [w.window_id for w in ref.windows]
