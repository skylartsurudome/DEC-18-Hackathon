# Jump architecture

## Processes

| Process | Port | Entry | Notes |
|---|---|---|---|
| Conductor | 8100 | `backend/conductor/conductor.py` | Demo pipeline driver; REST `POST /conductor/run` |
| Synapse | 8101 | `agents/synapse/agent.py` | |
| Ordinal | 8102 | `agents/ordinal/agent.py` | May spawn per-person agents (suggest 8110-8119) |
| Atlas | 8103 | `agents/atlas/agent.py` | |
| Nostalgia | 8104 | `agents/nostalgia/agent.py` | |
| Frontend | 3000 | `frontend/` (Next.js 16) | Server routes proxy to agents |
| Chat tester | 8199 | `scripts/chat_test.py` | Local stand-in for ASI:One |

## One agent, three interfaces

`shared/jump_shared/runtime.py` builds every agent:

```python
agent = build_agent("atlas", version=VERSION, readme_path=HERE / "README.md")
attach_chat(agent, "atlas", on_chat)              # AgentChatProtocol (ASI:One), manifest published
attach_structured(agent, "atlas", HANDLERS)       # protocol "jump-atlas": AgentRequest -> AgentResponse
attach_rest(agent, "atlas", HANDLERS)             # GET /health, POST /atlas/run
agent.run()
```

- **Identity:** `Identity.from_seed(<AGENT>_SEED)`. Same seed = same `agent1...` address forever.
  Without a seed, a public development seed is used and a warning is logged: never register those.
- **Resolution:** `LocalFirstResolver` maps the five Jump addresses derived from local seeds to
  `http://127.0.0.1:<port>/submit` when `JUMP_LOCAL=true`; everything else goes through `GlobalResolver`
  (Almanac API + name service). Cross-machine calls (Skylar's Synapse -> Jared's Ordinal) need mailbox mode or
  a public endpoint, plus the peer's address (record addresses in `docs/PUBLISHING.md`).
- **Mailbox:** `JUMP_MAILBOX=true` -> `Agent(mailbox=True)`, no local endpoint. Connect once via the Agent
  Inspector link (Connect -> Mailbox). Required for ASI:One to reach the agent.
- **Timeouts:** chat 60 s (`JUMP_CHAT_TIMEOUT`), structured 120 s (`JUMP_STRUCTURED_TIMEOUT`). Handlers that do
  CPU work run in `asyncio.to_thread` so the event loop keeps acknowledging messages.
- **Errors:** handler exceptions become `AgentResponse(ok=False, error=...)` (redacted) or a friendly chat reply.
  Agents never crash on bad input.
- **Logging:** `redact()` strips key-looking strings. Never log seeds, tokens, private messages in full.

## Envelope (why)

uAgents 0.27 `Model` is pydantic v1 (`pydantic.v1`). Our contracts are pydantic v2 for modern validation,
JSON Schema export and Anthropic structured outputs. Nesting v2 inside v1 fails, so:

```python
from jump_shared.envelope import pack_request, unpack
req = pack_request("SchedulingRequest", brief.scheduling_request)     # AgentRequest (v1) with payload dict
resp = await call_agent(ctx, "ordinal", req)                          # ctx.send_and_receive under the hood
schedule = unpack(resp, SchedulingResult)                             # v2 contract, validated
```

## LLM layer

`jump_shared.llm.get_llm()` picks: Anthropic (if `ANTHROPIC_API_KEY`/`ant auth login` profile) -> ASI:One
(if `ASI_ONE_API_KEY`) -> mock. `llm.structured(system, user, PydanticModel)` returns a validated model or
`None`. Agents must handle `None` with a deterministic path. Default Claude model: `claude-opus-5-5`
(`JUMP_ANTHROPIC_MODEL` to change). Use LLMs for language; use code for numbers.

## Data and persistence

Hackathon default: fixtures + uAgents `ctx.storage` (per-agent JSON) + files under `agents/<agent>/output/`
(gitignored). Introduce Supabase only for a feature that needs multi-user persistence (RSVPs across devices).

## Privacy model

- Ordinal: calendar titles and workload details stay inside the person's own agent; only windows and
  `public_reason` strings cross agent boundaries. Tests enforce that titles never appear in outputs.
- Synapse: reads only conversations/inspiration users authorize; stores evidence references, short quotes.
- Nostalgia: only `approved_for_recap` media and approved quotes; private by default; removable everything;
  explicit tags only (no face recognition).
