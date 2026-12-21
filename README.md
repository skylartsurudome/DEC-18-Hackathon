# JUMP
## Make it out of the group chat.

Jump turns the plans friends throw around in a group chat into real, scheduled, affordable trips, then turns those
trips into memories people want to share. Built by **Skylar** and **Jared**.

## The vision

Everyone knows this moment. A friend sends a TikTok of an incredible cabin. Someone says "we should
do a ski trip." Someone mentions Japan next summer. Everyone reacts, everyone is "down", and then nothing
happens. Nobody wants to own the logistics: who is free, what everyone can afford, where to stay, how to get
there, what to do, who pays for what. The idea sinks under hundreds of messages.

It happens so often that people are surprised when something actually **makes it out of the group chat**.

People want more time with their friends, stronger relationships and new experiences. The administrative
burden of making those happen is the friction. **Jump removes it.**

Our agents understand what the group is interested in, find when everyone is *genuinely* available, research
and simulate the possible experiences, optimize them around everyone's preferences and budgets, and present a
finished plan that anyone can join with one tap. After the trip, Jump builds a personalized, emotional recap
of what happened, and the last slide asks: *where are we going next?*

**Jump owns the whole lifecycle of an experience:**

```
Inspiration -> Interest -> Coordination -> Planning -> Commitment -> Experience -> Memories -> (next) Inspiration
   Synapse      Synapse      Ordinal        Atlas        Atlas        (life)      Nostalgia      Nostalgia -> Synapse
```

**Slogan:** MAKE IT OUT OF THE GROUP CHAT.
**Mission:** increase meaningful human connection by removing the friction of spending time together.

---

## The experience we're building

Six college friends share a group chat. For months they've sent TikToks about Lake Tahoe, skiing, cabins,
road trips and restaurants. One has a tight budget. One has a car. One has a midterm coming up. Two have work
schedules that conflict. Then someone sends:

> "Bro are we ever actually going to Tahoe?"

1. **Synapse** recognizes a real opportunity (not a joke, not a passing reaction). It reads the authorized
   conversation and shared inspiration, understands each person's interests, constraints and enthusiasm, and
   forms a balanced group consensus.
2. **Ordinal** works out when everyone is *genuinely* free, including invisible workload like an exam the day
   after a seemingly empty Sunday. Personal agents negotiate a window without revealing private details.
3. **Atlas** generates and evaluates hundreds of real trip configurations (dates, lodging, transport, resorts,
   food, activities), rejects the ones that break hard constraints, and returns up to three distinct options:
   **Best Overall**, **Best Value** (costs less) and **Most Memorable** (more memorable), each with computed
   trade-offs. A label only appears when an option actually earns it.
4. Jump shows a beautiful **event card**:

```
LAKE TAHOE · Jan 15-17
6 of 6 friends available · $187 est. per person · two cars · 3-bedroom cabin
skiing + cozy cabin night · no major academic conflicts
[I'm In]  [See Alternatives]  [Suggest Changes]  [Can't Make It]
```
   (illustrative numbers). The first "I'm In" creates momentum; each new commit lowers the per-person cost and
   the card updates. No questionnaires. No fake urgency.
5. **Nostalgia** activates after the trip: from voluntarily contributed photos, videos, chat moments and
   quotes, it builds a Spotify-Wrapped-style story: how it started, how long it took to make it out of the group
   chat, the numbers, the funniest moment, the quote of the trip, group awards, expectations vs reality, the
   highlight reel, a friendship moment, and finally **"Where are we going next?"**, which starts the loop again.

---

## What exists today

- **Four engines, merged and tested** (`agents/`): Synapse (what the group wants), Ordinal (when everyone is
  genuinely free), Atlas (thousands of trip configurations simulated, three picks), Nostalgia (the recap story).
  Each is a plain Python package; `python scripts/pipeline_offline.py` runs them end to end on a fictional sample
  group.
- **A backend** (`backend/jump_api`, FastAPI) that serves all four engines over one endpoint.
- **A website** (`frontend/`, Next.js) with a demo page per engine at `/demo`, on clearly labeled sample data.
  Each demo falls back to a labeled recording when the backend is off.
- **Not built yet:** plan links that real friend groups can use (join, answer, choose, RSVP, recap), a database,
  and hosting. That is the next plan: `docs/superpowers/plans/2026-12-19-jump-plan-2-real-groups.md`.

## Quick start

Requirements: Git, Python 3.10-3.13 (or [uv](https://docs.astral.sh/uv/)), Node 20+.

```bash
bash scripts/setup.sh        # .venv, engines + backend (editable), frontend deps, .env from .env.example
bash scripts/dev.sh          # backend on :8000 + website on :3000; open http://localhost:3000/demo
bash scripts/test-all.sh     # every test suite + the offline pipeline
```

Browser smoke check of the demos (with the site running on port 3100):
`node scripts/smoke_demo.mjs --base=http://localhost:3100 --expect=live` (or `--expect=offline` with the backend
stopped).

No API keys are needed: every engine has a deterministic path. Set `ANTHROPIC_API_KEY` in `.env` to enable the
optional language features.

## How it fits together

```
browser ──> Next.js (frontend/, :3000) ──/api/agents/*──> FastAPI (backend/jump_api, :8000) ──> four engines
                                                          POST /v1/run {contract, payload}      (agents/*/src)
```

The website never talks to the engines directly: its server routes call `POST /v1/run` on the backend with a
contract name (`SynapseInput`, `AtlasInput`, `RSVP`, ...) and a JSON payload. Contracts are pydantic models in
`shared/jump_shared/contracts.py`.

## Repository layout

```
agents/<engine>/     src/jump_<engine>/ (engine) · tests/ · fixtures/ · scripts/ · README.md
backend/jump_api/    FastAPI app: /health, /v1/run, the contract registry, a small key-value store
backend/tests/       API tests
shared/jump_shared/  contracts (source of truth) · llm · fixtures loader · ids · config
shared/contracts/    exported JSON Schemas        shared/events/  example payload for every handoff
shared/fixtures/     the fictional Tahoe sample group
frontend/            Next.js 16 website
scripts/             setup · dev · test-all · smoke_demo · pipeline_offline · build_fixtures · export_schemas
docs/                ARCHITECTURE.md · superpowers/ (design and plans)
```

More: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Contributing

Work on a branch, keep `bash scripts/test-all.sh` green, and write the failing test before the fix. Read
`CLAUDE.md` for the rules every change follows (honesty, privacy, contracts, deterministic fallbacks).

## Design direction

Premium consumer social app, not an enterprise AI dashboard, not a chatbot. References for interaction quality:
Partiful, Airbnb, Apple, Spotify Wrapped, Instagram Stories, Strava, Linear, but our own identity: energetic,
youthful, spontaneous, intentional. Large photography, beautiful event cards, avatars, real-time participation,
generous spacing, strong type, smooth motion, mobile-first. Technical sophistication stays behind the scenes,
except where showing it is the point (Atlas simulation view, Ordinal negotiation view) for curious users.
Navigation (consumer app): Home · Groups · Upcoming · Discover · Memories · Profile.

---

## Rules we never break

- Never commit API keys, tokens, personal data or `.env` files.
- Never fabricate integrations, deployments, usage numbers, simulation counts, stats or test results.
- Label sample data as sample (in payloads via `provenance`, and in the UI).
- Never treat a reaction emoji as a commitment; never infer sensitive traits; no face recognition.
- Never share a friend's budget, calendar details, grades or medical details with the group.
- No purchases, payments or binding reservations without explicit human approval.
- No fake urgency or fake social proof.
