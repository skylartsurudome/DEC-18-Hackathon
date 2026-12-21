# Architecture

```
                 ┌──────────────── website (Next.js, frontend/) ─────────────────────┐
 browser ──────> │ pages (/, /new, /p/[id], /demo/*)                                     │
                 │ server routes: /api/v1/* (plan API proxy), /api/agents/*, /demo/*/api │
                 └───────────────────────────────┬──────────────────────────────────┘
                                                 │ /v1/plans/...   /v1/media/...   /v1/run
                 ┌───────────────── backend (FastAPI, backend/jump_api) ────────────┐
                 │ plan API · orchestrate · events · memories/recap · rate limits    │
                 │ database (SQLite / Postgres) · photo store (disk / Supabase)       │
                 │ registry: contract name -> handler (demos)   key-value store       │
                 └───────┬──────────────┬──────────────┬──────────────┬─────────────┘
                         ▼              ▼              ▼              ▼
                     Synapse  ──▶   Ordinal   ──▶   Atlas    ──▶  Nostalgia     (agents/*/src, plain Python)
```

## The plan API (real groups)

No accounts: creating or joining a plan returns a private token that the browser keeps (`localStorage`) and sends
as `X-Jump-Token`; only its SHA-256 hash is stored. The organizer's token carries organizer powers.

| Route | Who | What |
|---|---|---|
| `GET /v1/interests` | anyone | the interest list for the answer form |
| `POST /v1/plans` | anyone | start a plan (optional pasted chat: read once to suggest interests, never stored) |
| `GET /v1/plans/{id}` | anyone with the link | without a token: title, dates, who's in; with one: everything you may see |
| `POST /v1/plans/{id}/join` | anyone with the link | add yourself (a duplicate name becomes "Sam 2") |
| `PUT /v1/plans/{id}/me` | you | your answers: interests, budget (private), days you can't do, car seats |
| `DELETE /v1/plans/{id}/me` | you (not the organizer) | leave the plan: your answers, RSVP, photos and messages are deleted |
| `PATCH /v1/plans/{id}`, `POST/DELETE .../places|activities|rentals`, `DELETE .../participants/{pid}` | organizer | the plan's settings and what to compare |
| `POST /v1/plans/{id}/plan` | organizer | run Synapse, Ordinal and Atlas on the answers (`orchestrate.py`) |
| `POST /v1/plans/{id}/choose`, `POST .../rsvp`, `GET .../event.ics` | organizer / you / you | the event card, RSVPs with re-split costs, the calendar invite |
| `POST/GET .../memories`, `DELETE .../memories/{mid}` | you | photos (GPS removed) and favorite messages |
| `POST/GET /v1/plans/{id}/recap` | organizer / you | Nostalgia's recap story from the group's memories |
| `DELETE /v1/plans/{id}` | organizer | delete the plan, everything in it, and every photo |
| `GET /v1/media/{key}?exp&sig` | signed link | a photo (local store; Supabase signs its own links) |

The website's privacy page (`frontend/src/app/(product)/privacy/page.tsx`) describes these rules in plain words:
change the code and that page together.

Privacy rules the views enforce: nobody sees another person's budget or unavailable dates; configurations rejected
for someone's budget are counted but not plotted; options carry no per-person satisfaction scores; the engines'
brief and schedule (everyone's budgets and busy dates) are used for one run and never stored. Leaving a plan, or
being removed, deletes that person's answers, reply, photos, messages and chat suggestion, and the recap.
Every write counts against a per-IP limit; the expensive ones also have per-IP limits and per-plan limits that only
the plan's members count against (a stranger can't use up a plan's limits). Request bodies are capped
(photos 11 MB, `/v1/run` 5 MB, everything else 1 MB). Errors are `{"ok": false, "error": "<a sentence>"}`.

## The engine API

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
feasible, the backend asks Ordinal for revised windows once and re-plans. The demos' scratch state (the demo event
card's RSVPs, approved Synapse feedback, Ordinal's consented scheduling nudges) lives in `$JUMP_DATA_DIR` (default
`.jump-data/`): `kv.json` keeps the newest 1,000 keys and `ordinal_learned.json` the newest 500 people. Real plans
live in the database, never there.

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
