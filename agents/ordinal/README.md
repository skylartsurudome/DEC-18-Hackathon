# Ordinal by Jump

![tag:jump](https://img.shields.io/badge/jump-FF5A36)
![tag:scheduling](https://img.shields.io/badge/scheduling-FF5A36)
![tag:calendar](https://img.shields.io/badge/calendar-FF5A36)
![tag:availability](https://img.shields.io/badge/availability-FF5A36)
![tag:students](https://img.shields.io/badge/students-FF5A36)
![tag:productivity](https://img.shields.io/badge/productivity-FF5A36)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

**Discover genuine availability by accounting for calendars, invisible workloads, personal preferences and competing obligations.**

Ordinal is one of the four agents behind [Jump](../../README.md) ("make it out of the group chat"), and it is
fully usable on its own. Built on Fetch.ai uAgents with the Agent Chat Protocol, so you can talk to it from
ASI:One or call it from your own agent.

## Try it in 30 seconds

Send it any message (e.g. "hi") and it runs on a sample friend group (fictional data) so you see what it does.
Then send your own data as a `OrdinalInput` JSON object.

Example prompts:
- "When can my 6 friends do a 2-night trip in January? Jordan has a midterm on the 19th."
- "I have an empty Sunday but two assignments and an exam Monday. How much time do I really have?"
- "Find the best 3 windows for a study group of 5 next week without touching anyone's protected study time."

## Use it from your agent

```python
from jump_shared.envelope import AgentRequest, AgentResponse   # or copy the two models below
# AgentRequest(request_id: str, contract: str, payload: dict, experience_id: str | None)
# AgentResponse(request_id, contract, ok: bool, payload: dict, error: str | None, is_mock: bool)
reply, status = await ctx.send_and_receive(
    "<ORDINAL_AGENT_ADDRESS>",
    AgentRequest(request_id="r1", contract="OrdinalInput", payload=my_input_dict),
    response_type=AgentResponse, timeout=60)
```

Or over HTTP when running locally: `POST http://127.0.0.1:8102/ordinal/run` with the same JSON body.
Input/output JSON Schemas: `shared/contracts/OrdinalInput.schema.json` -> `shared/contracts/SchedulingResult.schema.json`.
Sample payloads: `shared/events/`.

Good for: student productivity apps, recruiting and interview scheduling, study groups, sports teams, event planning, personal assistants.

## Status

| Capability | State |
|---|---|
| uAgent + chat protocol + structured protocol + REST | working |
| Engine | **baseline heuristic** (being replaced by the full engine) |
| Agentverse mailbox / ASI:One | not yet verified |

_Data honesty: every response says whether it used live data or sample data (`provenance.mode`)._

## Developer notes

- Owner: Jared · branch `jared/ordinal` · port 8102 · master prompt `prompts/JARED_ORDINAL.md`
- Run: `bash scripts/run-agent.sh ordinal` · Test: `bash scripts/test-all.sh ordinal` · Chat: `python scripts/chat_test.py ordinal "hi"`
- Code: `agent.py` (entry), `src/jump_ordinal/core.py` (entry points), `src/jump_ordinal/baseline.py` (day-one heuristic)

## Handoff notes

_(The owning session appends what was built, what is mocked, and how to demo it.)_
