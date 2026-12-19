# Architecture

```
                 ┌──────────────── website (Next.js, frontend/) ────────────────┐
 browser ──────> │ pages (/ , /demo/*)   server routes (/api/agents/*, /demo/*/api)│
                 └───────────────────────────────┬──────────────────────────────┘
                                                 │ POST /v1/run {contract, payload}
                 ┌───────────────── backend (FastAPI, backend/jump_api) ────────┐
                 │ registry: contract name -> handler      key-value store       │
                 └───────┬──────────────┬──────────────┬──────────────┬─────────┘
                         ▼              ▼              ▼              ▼
                     Synapse  ──▶   Ordinal   ──▶   Atlas    ──▶  Nostalgia     (agents/*/src, plain Python)
```

## The API

`GET /health` and `POST /v1/run`. The request is `{"contract": str, "payload": object, "request_id"?: str}`; the
answer is `{"request_id", "contract", "ok", "payload", "error", "is_mock"}`.

| Status | Meaning |
|---|---|
| 200 | the engine ran; `payload` is the output contract, `is_mock` is true for sample data |
| 404 | unknown contract (the error lists the accepted names) |
| 422 | the payload failed validation or the engine rejected it (a plain-English `error`) |
| 413 | body over `JUMP_API_MAX_BODY` (default 5 MB) |
| 500 | unexpected engine error (logged on the server, never echoed back) |

Accepted contracts: `SynapseInput`, `SynapseAnalyze`, `ExperienceFeedback`, `OrdinalInput`, `SchedulingRequest`,
`AvailabilityRevisionRequest`, `OrdinalInsightsRequest`, `OrdinalFeedback`, `AtlasInput`, `AtlasDemo`,
`EventProposal`, `RSVP`, `ConfirmedEvent`, `NostalgiaInput`, `NostalgiaChatPaste`. When Atlas finds nothing
feasible, the backend asks Ordinal for revised windows once and re-plans. Event RSVPs and approved Synapse feedback
live in a small key-value store (`$JUMP_DATA_DIR/kv.json`, default `.jump-data/`); Plan 2 moves state to a database.

## The four engines

Plain Python packages, installed together by the root `pyproject.toml`, each a pure function from one shared
contract to another:

| Engine | Input | Output | Job |
|---|---|---|---|
| Synapse | `SynapseInput` (group, profiles, messages, inspirations) | `ExperienceBrief` | what the group wants, with consensus and budgets |
| Ordinal | `OrdinalInput` (request, calendars, workloads, prefs) | `SchedulingResult` | when everyone is genuinely free |
| Atlas | `AtlasInput` (brief, schedule, weights, catalog) | `AtlasPlan` | thousands of configurations simulated, three picks |
| Nostalgia | `NostalgiaInput` (experience memory) | `ExperienceRecap` | the story recap after the trip |

Handoffs: Synapse → Ordinal (`SchedulingRequest`), Synapse + Ordinal → Atlas, Atlas → Ordinal
(`AvailabilityRevisionRequest` when nothing fits), the chosen plan → Nostalgia (`ExperienceMemory`), Nostalgia →
Synapse (`ExperienceFeedback`, with approval). Example payloads for each hop live in `shared/events/`; JSON
Schemas in `shared/contracts/`. `python scripts/pipeline_offline.py` runs the whole chain in-process.

## LLM layer

`jump_shared.llm.get_llm()` picks Anthropic when credentials exist (`ANTHROPIC_API_KEY` or an `ant auth login`
profile), otherwise a mock. `llm.structured(system, user, PydanticModel)` returns a validated model or `None`, and
every engine handles `None` with a deterministic path. Default model: `claude-opus-5-5` (`JUMP_ANTHROPIC_MODEL` to
change). Use LLMs for language; use code for numbers.

## Privacy model

- Ordinal: calendar titles and workload details stay inside the person's own personal agent (in-process); only
  windows and `public_reason` strings cross between people. Tests enforce that titles never appear in outputs.
- Synapse: reads only conversations and inspiration users share; stores evidence references and short quotes.
- Nostalgia: only `approved_for_recap` media and approved quotes; private by default; everything removable;
  explicit tags only (no face recognition).
- Atlas: per-member budget caps are hard filters, never scores.
