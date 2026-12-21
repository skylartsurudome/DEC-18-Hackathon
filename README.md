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
- **Plans for real friend groups.** Start a plan at `/new` and drop the link in the group chat. Friends join
  with just a name (no accounts: each device keeps a private token), say what they're into, the days they can't
  do and the most they'd spend. Budgets stay private: friends only ever see "fits everyone's budget". The
  organizer adds the places (with the prices they see), activities and rentals; Jump runs Synapse, Ordinal and
  Atlas on the group's own answers and shows up to three options; the organizer sends one to the group; friends
  tap "I'm in" and shared costs re-split; everyone can add it to their calendar. Afterwards, photos (GPS removed)
  and favorite messages become Nostalgia's recap story.
- **A backend** (`backend/jump_api`, FastAPI): the plan API (`/v1/plans/...`, SQLite locally, Postgres in
  production), private photo storage with signed links, rate limits, and the four engines over `/v1/run`.
- **A website** (`frontend/`, Next.js): the landing page, `/new`, the plan page `/p/<id>`, and a demo page per
  engine at `/demo` on clearly labeled sample data.
- **Privacy and terms pages** (`/privacy`, `/terms`) that describe exactly what the code does. They are drafts
  that need a lawyer's review before a public launch.
- **Hosting, configured but not deployed:** `vercel.json` (the website public, the API private behind it) and
  [`docs/DEPLOY.md`](docs/DEPLOY.md), the steps to put Jump online with Vercel and Supabase. Verified locally with
  `vercel dev --local`; nothing is deployed yet.

## Quick start

Requirements: Git, Python 3.10-3.13 (or [uv](https://docs.astral.sh/uv/)), Node 20+.

```bash
bash scripts/setup.sh        # .venv, engines + backend (editable), frontend deps, .env from .env.example
bash scripts/dev.sh          # backend on :8000 + website on :3000; open http://localhost:3000 and start a plan
bash scripts/test-all.sh     # every test suite + the offline pipeline
```

Browser checks (with the built site running on port 3100 and the backend on 8000):
`node scripts/e2e_plan_flow.mjs --base=http://localhost:3100` walks a real plan through two browsers (organizer
and friend), and `node scripts/smoke_demo.mjs --base=http://localhost:3100 --expect=live` checks the demos (or
`--expect=offline` with the backend stopped). Run the backend with `JUMP_RATE_LIMITS=off` when you repeat them
locally: creating plans is limited to 10 an hour per visitor.

No API keys are needed: every engine has a deterministic path. Set `ANTHROPIC_API_KEY` in `.env` to enable the
optional language features.

## How it fits together

```
browser ──> Next.js (frontend/, :3000) ──/api/v1/*──────> FastAPI (backend/jump_api, :8000) ──> database, photos
                                      ──/api/agents/*──>   /v1/plans/...  /v1/run           ──> four engines
```

The browser never talks to the backend directly: the website's server routes proxy the plan API (`/api/v1/*`)
and the demos' engine calls (`/api/agents/*`). The plan API turns a group's answers into the engines' contracts
(pydantic models in `shared/jump_shared/contracts.py`); `POST /v1/run` runs any engine on a contract directly.

## Repository layout

```
agents/<engine>/     src/jump_<engine>/ (engine) · tests/ · fixtures/ · scripts/ · README.md
backend/jump_api/    FastAPI app: the plan API (plans, orchestrate, events, memories, recap), database models,
                     photo storage, rate limits, /v1/run with the contract registry
backend/tests/       API tests
shared/jump_shared/  contracts (source of truth) · llm · fixtures loader · ids · config
shared/contracts/    exported JSON Schemas        shared/events/  example payload for every handoff
shared/fixtures/     the fictional Tahoe sample group
frontend/            Next.js 16 website
scripts/             setup · dev · test-all · smoke_demo · pipeline_offline · build_fixtures · export_schemas
docs/                ARCHITECTURE.md · DEPLOY.md · superpowers/ (design and plans)
vercel.json          hosting: the website and the API as two services (api_entry.py starts the API)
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
