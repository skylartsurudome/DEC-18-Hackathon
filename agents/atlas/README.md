# Atlas by Jump

![tag:jump](https://img.shields.io/badge/jump-FF5A36)
![tag:travel](https://img.shields.io/badge/travel-FF5A36)
![tag:trip-planning](https://img.shields.io/badge/trip--planning-FF5A36)
![tag:optimization](https://img.shields.io/badge/optimization-FF5A36)
![tag:simulation](https://img.shields.io/badge/simulation-FF5A36)
![tag:group-travel](https://img.shields.io/badge/group--travel-FF5A36)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

**Evaluate hundreds of possible experience configurations and identify the three best options for your group's preferences, schedule and budget.**

Atlas is one of the four agents behind [Jump](../../README.md) ("make it out of the group chat"), and it is
fully usable on its own. Built on Fetch.ai uAgents with the Agent Chat Protocol, so you can talk to it from
ASI:One or call it from your own agent.

## Try it in 30 seconds

Send it any message (e.g. "hi") and it runs on a sample friend group (fictional data) so you see what it does.
Then send your own data as a `AtlasInput` JSON object.

Example prompts:
- "Plan a 2-night Tahoe ski trip for 6 people leaving from Berkeley, max $240 per person for one of us."
- "Give me the best overall, best value and most memorable version of this weekend trip."
- "How much do we save if we cook instead of eating out, and what do we lose?"

## Use it from your agent

```python
from jump_shared.envelope import AgentRequest, AgentResponse   # or copy the two models below
# AgentRequest(request_id: str, contract: str, payload: dict, experience_id: str | None)
# AgentResponse(request_id, contract, ok: bool, payload: dict, error: str | None, is_mock: bool)
reply, status = await ctx.send_and_receive(
    "<ATLAS_AGENT_ADDRESS>",
    AgentRequest(request_id="r1", contract="AtlasInput", payload=my_input_dict),
    response_type=AgentResponse, timeout=60)
```

Or over HTTP when running locally: `POST http://127.0.0.1:8103/atlas/run` with the same JSON body.
Input/output JSON Schemas: `shared/contracts/AtlasInput.schema.json` -> `shared/contracts/AtlasPlan.schema.json`.
Sample payloads: `shared/events/`.

Good for: travel startups, corporate retreats, student organizations, family vacations, event organizers, group expense optimization.

## Status

| Capability | State |
|---|---|
| uAgent + chat protocol + structured protocol + REST | working |
| Engine | **baseline heuristic** (being replaced by the full engine) |
| Agentverse mailbox / ASI:One | not yet verified |

_Data honesty: every response says whether it used live data or sample data (`provenance.mode`)._

## Developer notes

- Owner: Skylar · branch `skylar/atlas` · port 8103 · master prompt `prompts/SKYLAR_ATLAS.md`
- Run: `bash scripts/run-agent.sh atlas` · Test: `bash scripts/test-all.sh atlas` · Chat: `python scripts/chat_test.py atlas "hi"`
- Code: `agent.py` (entry), `src/jump_atlas/core.py` (entry points), `src/jump_atlas/baseline.py` (day-one heuristic)

## Handoff notes

_(The owning session appends what was built, what is mocked, and how to demo it.)_
