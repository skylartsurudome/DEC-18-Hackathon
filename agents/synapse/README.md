# Synapse by Jump

![tag:jump](https://img.shields.io/badge/jump-FF5A36)
![tag:group-decision](https://img.shields.io/badge/group--decision-FF5A36)
![tag:consensus](https://img.shields.io/badge/consensus-FF5A36)
![tag:social](https://img.shields.io/badge/social-FF5A36)
![tag:travel](https://img.shields.io/badge/travel-FF5A36)
![tag:recommendation](https://img.shields.io/badge/recommendation-FF5A36)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

**Turn messy group conversations and conflicting individual preferences into one actionable recommendation that balances everyone's needs.**

Synapse is one of the four agents behind [Jump](../../README.md) ("make it out of the group chat"), and it is
fully usable on its own. Built on Fetch.ai uAgents with the Agent Chat Protocol, so you can talk to it from
ASI:One or call it from your own agent.

## Try it in 30 seconds

Send it any message (e.g. "hi") and it runs on a sample friend group (fictional data) so you see what it does.
Then send your own data as a `SynapseInput` JSON object.

Example prompts:
- "My friends keep saying we should go somewhere this winter. Here's our chat: ... What should we actually do?"
- "Six of us want different things: skiing, a cozy cabin, photography. One person has a $200 budget. What plan works for everyone?"
- "Which plans has my group talked about the most but never done?"

## Use it from your agent

```python
from jump_shared.envelope import AgentRequest, AgentResponse   # or copy the two models below
# AgentRequest(request_id: str, contract: str, payload: dict, experience_id: str | None)
# AgentResponse(request_id, contract, ok: bool, payload: dict, error: str | None, is_mock: bool)
reply, status = await ctx.send_and_receive(
    "<SYNAPSE_AGENT_ADDRESS>",
    AgentRequest(request_id="r1", contract="SynapseInput", payload=my_input_dict),
    response_type=AgentResponse, timeout=60)
```

Or over HTTP when running locally: `POST http://127.0.0.1:8101/synapse/run` with the same JSON body.
Input/output JSON Schemas: `shared/contracts/SynapseInput.schema.json` -> `shared/contracts/ExperienceBrief.schema.json`.
Sample payloads: `shared/events/`.

Good for: group trip planning, team offsites, survey consensus, group purchasing, community event discovery, collaborative recommendations.

## Status

| Capability | State |
|---|---|
| uAgent + chat protocol + structured protocol + REST | working |
| Engine | **baseline heuristic** (being replaced by the full engine) |
| Agentverse mailbox / ASI:One | not yet verified |

_Data honesty: every response says whether it used live data or sample data (`provenance.mode`)._

## Developer notes

- Owner: Skylar · branch `skylar/synapse` · port 8101 · master prompt `prompts/SKYLAR_SYNAPSE.md`
- Run: `bash scripts/run-agent.sh synapse` · Test: `bash scripts/test-all.sh synapse` · Chat: `python scripts/chat_test.py synapse "hi"`
- Code: `agent.py` (entry), `src/jump_synapse/core.py` (entry points), `src/jump_synapse/baseline.py` (day-one heuristic)

## Handoff notes

_(The owning session appends what was built, what is mocked, and how to demo it.)_
