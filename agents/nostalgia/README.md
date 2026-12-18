# Nostalgia by Jump

![tag:jump](https://img.shields.io/badge/jump-FF5A36)
![tag:memories](https://img.shields.io/badge/memories-FF5A36)
![tag:recap](https://img.shields.io/badge/recap-FF5A36)
![tag:photos](https://img.shields.io/badge/photos-FF5A36)
![tag:storytelling](https://img.shields.io/badge/storytelling-FF5A36)
![tag:social](https://img.shields.io/badge/social-FF5A36)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

**Transform photos, videos, conversations and shared experiences into a personalized, emotionally engaging recap people actually want to share.**

Nostalgia is one of the four agents behind [Jump](../../README.md) ("make it out of the group chat"), and it is
fully usable on its own. Built on Fetch.ai uAgents with the Agent Chat Protocol, so you can talk to it from
ASI:One or call it from your own agent.

## Try it in 30 seconds

Send it any message (e.g. "hi") and it runs on a sample friend group (fictional data) so you see what it does.
Then send your own data as a `NostalgiaInput` JSON object.

Example prompts:
- "Make a recap of our Tahoe trip from these photos and our group chat."
- "What was the funniest moment of our trip, based on the chat reactions?"
- "Create group awards for our hackathon team from our messages and photos."

## Use it from your agent

```python
from jump_shared.envelope import AgentRequest, AgentResponse   # or copy the two models below
# AgentRequest(request_id: str, contract: str, payload: dict, experience_id: str | None)
# AgentResponse(request_id, contract, ok: bool, payload: dict, error: str | None, is_mock: bool)
reply, status = await ctx.send_and_receive(
    "<NOSTALGIA_AGENT_ADDRESS>",
    AgentRequest(request_id="r1", contract="NostalgiaInput", payload=my_input_dict),
    response_type=AgentResponse, timeout=60)
```

Or over HTTP when running locally: `POST http://127.0.0.1:8104/nostalgia/run` with the same JSON body.
Input/output JSON Schemas: `shared/contracts/NostalgiaInput.schema.json` -> `shared/contracts/ExperienceRecap.schema.json`.
Sample payloads: `shared/events/`.

Good for: travel apps, event platforms, weddings, sports teams, universities, festivals, family photo apps, hackathon organizers.

## Status

| Capability | State |
|---|---|
| uAgent + chat protocol + structured protocol + REST | working |
| Engine | **baseline heuristic** (being replaced by the full engine) |
| Agentverse mailbox / ASI:One | not yet verified |

_Data honesty: every response says whether it used live data or sample data (`provenance.mode`)._

## Developer notes

- Owner: Jared · branch `jared/nostalgia` · port 8104 · master prompt `prompts/JARED_NOSTALGIA.md`
- Run: `bash scripts/run-agent.sh nostalgia` · Test: `bash scripts/test-all.sh nostalgia` · Chat: `python scripts/chat_test.py nostalgia "hi"`
- Code: `agent.py` (entry), `src/jump_nostalgia/core.py` (entry points), `src/jump_nostalgia/baseline.py` (day-one heuristic)

## Handoff notes

_(The owning session appends what was built, what is mocked, and how to demo it.)_
