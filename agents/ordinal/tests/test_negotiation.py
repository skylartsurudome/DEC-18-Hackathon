"""Real uAgent negotiation: a coordinator agent and 3 personal agents in one Bureau, signed messages, no network."""

import asyncio

from jump_ordinal import core, engine
from jump_ordinal.negotiation.bureau import AgentTransport, PrivateRegistration, fixture_evaluators
from jump_ordinal.negotiation.coordinator import LocalTransport
from jump_ordinal.negotiation.personal_agent import make_personal_agent

PEOPLE = ["usr_jordan", "usr_sam", "usr_leo"]


def _small_input():
    inp = core.demo_input()
    req = inp.request.model_copy(update={"participants": PEOPLE, "min_participants": 2})
    return inp.model_copy(update={"request": req})


def test_bureau_with_three_personal_agents_converges():
    from uagents import Agent, Bureau

    async def scenario():
        loop = asyncio.get_running_loop()
        bureau = Bureau(port=8127, endpoint=["http://127.0.0.1:8127/submit"], registration_policy=PrivateRegistration(),
                        host="127.0.0.1", loop=loop, shutdown_timeout=1)
        evs = fixture_evaluators(PEOPLE)
        addresses = {}
        for uid in PEOPLE:
            a = make_personal_agent(evs[uid], port=8127)
            bureau.add(a)
            addresses[uid] = a.address
        coord = Agent(name="ordinal-test-coordinator", seed="ordinal-test-coordinator-seed", port=8127,
                      endpoint=["http://127.0.0.1:8127/submit"], publish_agent_details=False,
                      enable_agent_inspector=False)
        done: asyncio.Future = loop.create_future()

        @coord.on_event("startup")
        async def go(ctx):
            try:
                inp = _small_input()
                res = await engine.solve(inp, AgentTransport(ctx, addresses))
                done.set_result(res)
            except Exception as exc:  # pragma: no cover
                done.set_exception(exc)

        bureau.add(coord)
        loop.create_task(bureau.run_async())
        return await asyncio.wait_for(done, timeout=40), addresses

    # Run in a daemon thread with its own loop: uAgents' teardown (status updates, dispatcher drain) can take a
    # while and is not what this test is about, so we never block on it.
    import concurrent.futures
    import threading
    fut: concurrent.futures.Future = concurrent.futures.Future()

    def runner():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            fut.set_result(loop.run_until_complete(scenario()))
        except Exception as exc:  # pragma: no cover
            fut.set_exception(exc)

    threading.Thread(target=runner, daemon=True).start()
    res, addresses = fut.result(timeout=60)
    assert res.windows and len(res.windows[0].participants_available) == 3
    actors = {s.actor for s in res.negotiation_log}
    assert set(addresses.values()) <= actors                       # steps come from real agent addresses
    assert any("real uAgent messages" in n for n in res.provenance.notes)
    assert any(s.action == "accept" and s.actor == "ordinal" for s in res.negotiation_log)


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
