# JUMP
## Make it out of the group chat.

Jump is a social coordination platform powered by four autonomous Fetch.ai agents. It turns the plans
friends throw around in a group chat into real, scheduled, affordable experiences, then turns those
experiences into memories people want to share.

Built by **Skylar** and **Jared** at the **Fetch.ai Agentverse Winterhack (San Francisco)**.

> **If you are a Claude Code session:** read this file, then [`CLAUDE.md`](CLAUDE.md), then your assignment in
> [`prompts/`](prompts/). The launch scripts do this for you (see [Quick start](#3-quick-start)).

---

## Contents

1. [The vision](#1-the-vision)
2. [Status: what exists right now](#2-status-what-exists-right-now)
3. [Quick start](#3-quick-start)
4. [The complete user experience](#4-the-complete-user-experience)
5. [The four agents](#5-the-four-agents)
6. [Team, branches and ownership](#6-team-branches-and-ownership)
7. [Architecture](#7-architecture)
8. [Shared data contracts](#8-shared-data-contracts)
9. [Repository layout](#9-repository-layout)
10. [Development commands](#10-development-commands)
11. [Testing](#11-testing)
12. [Integration](#12-integration)
13. [Publishing to Agentverse and ASI:One](#13-publishing-to-agentverse-and-asione)
14. [Marketplace and hackathon strategy](#14-marketplace-and-hackathon-strategy)
15. [Hackathon priorities](#15-hackathon-priorities)
16. [The demo](#16-the-demo)
17. [Design direction](#17-design-direction)
18. [Rules we never break](#18-rules-we-never-break)
19. [Remaining work](#19-remaining-work)

---

## 1. The vision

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

## 2. Status: what exists right now

This table is updated on `main` during integration. Live per-agent status is in each `agents/<agent>/README.md`.

| Area | Status | Notes |
|---|---|---|
| Shared contracts (`shared/jump_shared/contracts.py`) | **Done** | 34 pydantic v2 models, JSON Schemas exported to `shared/contracts/` |
| Shared runtime (identity, chat protocol, structured protocol, REST, local resolver) | **Done, tested live** | All 4 agents + conductor exchanged real uAgent messages locally |
| LLM provider layer (Anthropic / ASI:One / mock) | **Done** | Falls back to mock; agents must keep deterministic fallbacks |
| Tahoe sample fixture (6 fictional friends, chat, calendars, catalog, completed trip) | **Done** | `shared/fixtures/tahoe/`, rebuilt by `scripts/build_fixtures.py` |
| Example handoff payloads | **Done** | `shared/events/01..10_*.json` |
| Synapse | **Baseline only** | Keyword + profile heuristic. Owner session builds the real engine |
| Ordinal | **Baseline only** | Weekend templates + overlap + naive exam rule. Owner builds the real engine |
| Atlas | **Baseline only** | Honest enumeration of 864 configs, 3 picks. Owner builds the real engine |
| Nostalgia | **Baseline only** | 9 evidence-backed slides. Owner builds the real engine + story UI |
| Conductor (end-to-end over uAgents) | **Done (basic)** | `backend/conductor/conductor.py` |
| Frontend (Next.js 16) | **Scaffold** | Routes per agent + API proxy; builds clean |
| Agentverse registration / ASI:One | **Not yet** | Requires each owner to connect the mailbox (see §13) |
| External marketplace agents (3 creators) | **Not yet** | Adapter points in `integrations/`, log in `docs/EXTERNAL_AGENTS.md` |

Baseline numbers on the Tahoe fixture today (sample data): Synapse picks cozy cabin + skiing + photography with
a $240 strictest hard cap; Ordinal's top window is Fri Jan 15 4 PM to Sun Jan 17 3 PM (6/6 available);
Atlas generates 864 configurations, rejects 740 (432 resort too far from lodging, 308 over budget), keeps 124
feasible and shortlists 3; Nostalgia builds 9 slides.

---

## 3. Quick start

### Requirements (macOS)

- Git, Python 3.10-3.13 (or [uv](https://docs.astral.sh/uv/), which installs Python for you), Node 20+
- [Claude Code](https://docs.claude.com/en/docs/claude-code): `npm install -g @anthropic-ai/claude-code`
- Optional: `brew install ffmpeg` (Nostalgia video), an Agentverse account (agentverse.ai), an ASI:One key

### Clone and set up once

```bash
git clone https://github.com/skylartsurudome/DEC-18-Hackathon.git jump
cd jump
bash scripts/setup.sh
```

`setup.sh` creates `.venv`, installs the shared package, and writes **private random agent seeds** into
`.env` (gitignored). Seeds define permanent agent addresses: back up your `.env`, never commit it.

### Launch your Claude sessions (one Terminal window each)

**Skylar**
```bash
bash scripts/launch-synapse.sh
```
```bash
bash scripts/launch-atlas.sh
```

**Jared**
```bash
bash scripts/launch-ordinal.sh
```
```bash
bash scripts/launch-nostalgia.sh
```

Each launcher creates (or reuses) an isolated git worktree at `../jump-worktrees/<agent>` on the agent's
branch, sets up its virtualenv, and starts Claude Code (Opus) with the agent's master prompt. Four sessions
never share a working directory, so they can run at the same time.

### Run everything locally

```bash
bash scripts/run-demo.sh          # 4 agents + conductor, runs the Tahoe pipeline over real uAgent messages
cd frontend && npm install && npm run dev    # http://localhost:3000
```

---

## 4. The complete user experience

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
   food, activities), rejects the ones that break hard constraints, and returns three distinct options:
   **Best Overall**, **Best Value**, **Most Memorable**, each with computed trade-offs.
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

## 5. The four agents

Each agent is a real Fetch.ai uAgent with its own identity, address, README, tests, marketplace listing and
standalone demo. Each must be useful **on its own** to other developers (we compete on marketplace adoption too).

### 5.1 SYNAPSE: social intelligence and group decision-making
*Owner: Skylar · branch `skylar/synapse` · port 8101 · prompt [`prompts/SKYLAR_SYNAPSE.md`](prompts/SKYLAR_SYNAPSE.md)*

Understands what a group actually wants to do together.
- **Group chat intelligence:** proposals, destinations, genuine vs tentative vs joking interest, commitments,
  negative preferences, budget limits, timing, abandoned plans, repeated suggestions, changes of opinion,
  disagreements, missing information, slang ("I'm down if it's not expensive", "lowkey let's do this").
  A reaction emoji is never a commitment.
- **Inspiration intake:** TikTok/Reels/YouTube/Pinterest links, screenshots, captions, exports the user shares.
  Connect signals (glass cabin + Tahoe ski video + South Lake restaurant -> "winter cabin trip"). Never pretend
  to access private likes or saves.
- **Preference profiles:** activities, budget sensitivity, food/diet, indoor/outdoor, adventure, distance,
  accessibility, social style, dislikes. Inspectable and correctable by the user.
- **Group consensus engine (key differentiator):** balances mean satisfaction, minimum satisfaction, preference
  strength, hard constraints, budget, enthusiasm, historical interest, fairness across past trips and quieter
  members, and explains how each person is included. Priorities are adjustable.
- **Forgotten plans:** "You've discussed Yosemite 7 times in 4 months..." (optional, respectful).
- **Outputs:** `ExperienceBrief` (+ `SchedulingRequest` for Ordinal): categories, ranked destinations, member
  preferences, constraints, budget bounds, dates, confidence, evidence, unresolved questions, consensus explanation.
- **Marketplace:** "Turn messy group conversations and conflicting preferences into one recommendation that
  balances everyone's needs." (team decisions, survey consensus, group purchasing, community management...)

### 5.2 ORDINAL: scheduling and personal time intelligence
*Owner: Jared · branch `jared/ordinal` · port 8102 · prompt [`prompts/JARED_ORDINAL.md`](prompts/JARED_ORDINAL.md)*

An empty calendar does not mean someone is free.
- **Integrations:** Google Calendar, manual availability and Canvas/bCourses imports first; Outlook/Apple via
  adapters later. Classes, work, exercise, sleep, travel, recurring commitments, task lists.
- **Invisible workload estimation:** the empty Sunday before a Chem 1A midterm with two Data 8 assignments
  due is really ~2 free hours, not 8. Estimates from user input, history, assignment type, deadline proximity,
  difficulty and buffers; always visible, editable, and marked estimated vs confirmed.
- **Personalized scheduling:** learns (with consent) that someone studies Sunday nights, avoids early mornings,
  protects the day before exams, prefers weekend trips.
- **Agent-to-agent negotiation (BAND / A2A showcase):** each person has a personal Ordinal agent; agents
  propose, reject and counter windows over uAgents, sharing only availability and public reasons, never
  event titles, grades or medical details.
- **Optimization:** participants, duration, travel, prep, academic conflicts, sleep, buffers, reliability ->
  top 3 windows with explanations, or the smallest change that improves attendance.
- **Outputs:** `SchedulingResult`: ranked windows, availability, feasibility, protected time, conflict reasons,
  alternatives, confidence, travel buffers. Accepts `SchedulingRequest`, `OrdinalInput`, `AvailabilityRevisionRequest`.
- **Marketplace:** "Discover genuine availability by accounting for calendars, invisible workloads, personal
  preferences and competing obligations."

### 5.3 ATLAS: autonomous experience planning and optimization
*Owner: Skylar · branch `skylar/atlas` · port 8103 · prompt [`prompts/SKYLAR_ATLAS.md`](prompts/SKYLAR_ATLAS.md)*

Turns interests + time into a realistic plan. Not an LLM itinerary: a structured simulation engine.
- **Research:** destinations, lodging, transport, driving, weather, hours, tickets, rentals, food, parking,
  accessibility, expense splitting, contingencies. One excellent demo (Tahoe) beats many shallow ones.
- **100+ simulation engine:** generates and actually evaluates every candidate configuration (departure/return
  times, lodging, vehicles, resorts, rentals, meals, budget allocations, weather scenarios, backups). Reports
  generated / rejected / feasible / shortlisted honestly. Code does the math; LLMs only extract, ideate, explain.
- **Scoring:** hard constraints filter first (budget per member, travel time, participants, accessibility,
  capacity, hours). Then weighted multi-objective scoring (default 25% preference, 20% value, 15% fairness,
  15% logistics, 10% availability, 5% weather, 5% convenience, 5% resilience), adjustable by the user.
- **Three distinct recommendations:** Best Overall, Best Value, Most Memorable, each with itemized costs,
  logistics, schedule, weather, reservations, compatibility, trade-offs, risks, backups, sources and freshness.
- **Explainable optimization:** "Leaving 2 hours earlier avoids a third night" with numbers taken from computed
  candidates only. Visualize the real process (candidate stream, rejections, cost-vs-satisfaction scatter).
- **Commitment:** event card, one-tap RSVP, live attendance, cost recalculation as people join, calendar
  invites, itinerary, responsibilities, re-planning on cancellations. No purchases without explicit approval.
- **Marketplace:** "Evaluate hundreds of experience configurations and get the three best options for your
  group's preferences, schedule and budget."

### 5.4 NOSTALGIA: personalized memory intelligence
*Owner: Jared · branch `jared/nostalgia` · port 8104 · prompt [`prompts/JARED_NOSTALGIA.md`](prompts/JARED_NOSTALGIA.md)*

The emotional climax and the growth loop.
- **Inputs (voluntarily contributed):** photos, short videos, approved chat messages and quotes, voice-note
  transcripts, itinerary, participants, locations, timestamps, reactions, favorites, expenses, captions, tags.
  Works without the other agents: any trip, family vacation, semester, season or hackathon.
- **Multimodal pipeline:** captioning, keyframes, transcription, duplicate/near-duplicate grouping, scene and
  activity classification, chronology, reaction analysis, quote extraction, moment ranking. A blurry photo of
  everyone laughing beats a perfect landscape. No unauthorized facial recognition, no sensitive inferences.
- **Humor and inside jokes:** high-reaction messages, running jokes, plan-vs-reality contrasts
  ("Three weeks of planning. Six alarms. Zero people awake for sunrise.") only when the data supports it.
  People can remove anything embarrassing and reject captions.
- **Slides:** Opening, How It Started, You Made It Out of the Group Chat, The Numbers, Funniest Moment, Quote of
  the Trip, Group Awards, Expectations vs Reality, Highlight Reel, Friendship Moment, The Next Adventure.
  Every stat must come from real inputs.
- **Design:** full-screen, mobile-first vertical stories, bold editorial type, dynamic palettes, smooth
  transitions, tap/swipe, progress bars, shareable exports. Original identity (Spotify Wrapped is a reference
  for *feel*, not a template to copy).
- **Sharing:** private by default; approve/remove/reorder/pin before export; image cards, vertical stories,
  embeds, recap data. Never auto-publish private media.
- **Marketplace:** "Transform photos, videos, conversations and shared experiences into a personalized recap
  people actually want to share."

---

## 6. Team, branches and ownership

| Developer | Agent | Branch | Worktree (default) | Owns |
|---|---|---|---|---|
| Skylar | Synapse | `skylar/synapse` | `../jump-worktrees/synapse` | `agents/synapse/**`, `frontend/src/app/synapse/**`, `frontend/src/components/synapse/**` |
| Skylar | Atlas | `skylar/atlas` | `../jump-worktrees/atlas` | `agents/atlas/**`, `frontend/src/app/atlas/**`, `frontend/src/components/atlas/**` |
| Jared | Ordinal | `jared/ordinal` | `../jump-worktrees/ordinal` | `agents/ordinal/**`, `frontend/src/app/ordinal/**`, `frontend/src/components/ordinal/**` |
| Jared | Nostalgia | `jared/nostalgia` | `../jump-worktrees/nostalgia` | `agents/nostalgia/**`, `frontend/src/app/nostalgia/**`, `frontend/src/components/nostalgia/**` |

**Shared (change only through a coordinated contract change, see §8):** `shared/**`, `scripts/**`,
`backend/**`, `docs/**`, root files, `frontend/src/lib/**`, `frontend/src/app/{page,layout}.tsx`, `frontend/package.json`.

All four branches start from the same foundation commit. `main` holds the foundation and receives merged work.

---

## 7. Architecture

```
                 ASI:One / other hackathon agents (Agent Chat Protocol, via Agentverse mailbox)
                                           |
   +-----------+   SchedulingRequest   +-----------+   SchedulingResult   +-----------+
   |  SYNAPSE  | --------------------> |  ORDINAL  | -------------------> |   ATLAS   |
   |   :8101   | ---------------------------- ExperienceBrief ----------> |   :8103   |
   +-----------+                       +-----------+ <-- Availability --  +-----------+
        ^                                 personal agents  RevisionRequest       |
        | ExperienceFeedback              negotiate (A2A)                         | ExperienceMemory
        |                                                                         v (after the trip)
        +---------------------------------------------------------------- +-------------+
                                                                          |  NOSTALGIA  |
                                                                          |    :8104    |
                                                                          +-------------+
   CONDUCTOR :8100 drives the pipeline over uAgents messages for the demo.
   FRONTEND (Next.js :3000) -> /api/* (server) -> agents' REST endpoints.
```

Every agent exposes three interfaces from one process (`shared/jump_shared/runtime.py`):

| Interface | For | Shape |
|---|---|---|
| Agent Chat Protocol (`AgentChatProtocol`, manifest published) | ASI:One, humans, other hackathon agents | free text, or a JSON object of the agent's input contract |
| Structured protocol `jump-<agent>` | other agents (A2A) | `AgentRequest{contract, payload}` -> `AgentResponse{ok, payload, is_mock}` |
| REST `GET /health`, `POST /<agent>/run` | our frontend, developers preferring HTTP | same `AgentRequest` / `AgentResponse` JSON |

Key technical decisions:
- **uAgents 0.27 messages are pydantic v1**; our contracts are pydantic v2. Contracts travel as JSON payloads in
  envelope models (`shared/jump_shared/envelope.py`). Never nest v2 models inside a uAgents `Model`.
- **Local-first resolution:** with `JUMP_LOCAL=true`, agents on the same machine reach each other on
  `127.0.0.1:810x` without the Almanac; everything else resolves through the global Almanac/Agentverse.
- **Mailbox for ASI:One:** `JUMP_MAILBOX=true` runs the agent with an Agentverse mailbox (see §13).
- **Model providers are swappable** (`shared/jump_shared/llm.py`): Anthropic (default `claude-opus-5-5`), ASI:One,
  or mock. Agents must always have a deterministic fallback so demos never die on an API error.
- **Honesty is a feature:** every output carries `provenance.mode` = `live` / `mock` / `mixed`.

Stack: Python 3.12 + uAgents + pydantic + (FastAPI only if needed) · Next.js 16 + React 19 + Tailwind 4 + motion ·
FFmpeg for video · persistence: JSON files / uAgents storage first, Supabase only if a feature truly needs it.

More: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## 8. Shared data contracts

Source of truth: [`shared/jump_shared/contracts.py`](shared/jump_shared/contracts.py) (contract version 1.0.0).
JSON Schemas: [`shared/contracts/`](shared/contracts/). Real example payloads: [`shared/events/`](shared/events/).

Core models: `UserProfile`, `GroupProfile`, `GroupMember`, `Preference`, `ExperienceIntent`, `GroupConsensus`,
`ExperienceBrief`, `SchedulingRequest`, `SchedulingConstraint`, `AcademicWorkload`, `CalendarEvent`,
`AvailabilityWindow`, `SchedulingResult`, `AvailabilityRevisionRequest`, `ExperienceCandidate`,
`SimulationResult`, `RankedExperience`, `AtlasPlan`, `EventProposal`, `RSVP`, `ConfirmedEvent`,
`ExpenseBreakdown`, `MediaContribution`, `ExperienceMemory`, `RecapSlide`, `ExperienceRecap`,
`ExperienceFeedback`, plus standalone inputs `SynapseInput`, `OrdinalInput`, `AtlasInput`, `NostalgiaInput`.

| Handoff | Contract | Example |
|---|---|---|
| anyone -> Synapse | `SynapseInput` | `shared/events/01_synapse_input.json` |
| Synapse -> Ordinal | `SchedulingRequest` | `02_synapse_to_ordinal.SchedulingRequest.json` |
| Synapse -> Atlas | `ExperienceBrief` | `03_synapse_to_atlas.ExperienceBrief.json` |
| anyone -> Ordinal | `OrdinalInput` | `04_ordinal_input.json` |
| Ordinal -> Atlas | `SchedulingResult` | `05_ordinal_to_atlas.SchedulingResult.json` |
| Atlas output | `AtlasPlan` | `06_atlas_output.AtlasPlan.json` |
| Atlas -> Ordinal | `AvailabilityRevisionRequest` | `07_atlas_to_ordinal.AvailabilityRevisionRequest.json` |
| Atlas/Jump -> Nostalgia | `ExperienceMemory` | `08_atlas_to_nostalgia.ExperienceMemory.json` |
| Nostalgia output | `ExperienceRecap` | `09_nostalgia_output.ExperienceRecap.json` |
| Nostalgia -> Synapse | `ExperienceFeedback` | `10_nostalgia_to_synapse.ExperienceFeedback.json` |

The experience ID (`exp_tahoe_winter_2027` in the fixture) survives from the first chat message to the recap.

**Changing a contract:** adding an optional field is always safe. Renaming/removing/retyping a field is a
coordinated change: make it on `main` in its own commit, bump `CONTRACT_VERSION`, re-run
`python scripts/export_schemas.py` and `python scripts/pipeline_offline.py --write`, tell the other sessions
to `bash scripts/sync.sh`. Details: [`docs/INTEGRATION.md`](docs/INTEGRATION.md).

---

## 9. Repository layout

```
README.md  CLAUDE.md  .env.example  .gitignore
agents/
  synapse/ ordinal/ atlas/ nostalgia/   agent.py · src/jump_<agent>/ · tests/ · fixtures/ · ui/ ·
                                        requirements.txt · README.md · MARKETPLACE.md · CLAUDE.md
shared/
  jump_shared/      contracts · envelope · runtime · llm · config · ids · fixtures loader (python package)
  contracts/        exported JSON Schemas
  fixtures/tahoe/   group, profiles, chat, inspirations, calendars, workloads, catalog, completed_trip, media/
  events/           example payload for every handoff
  tests/
backend/conductor/  end-to-end pipeline agent (integration)
frontend/           Next.js app (per-agent routes, API proxy)
integrations/       adapters for external marketplace agents and APIs
prompts/            the four master build prompts
scripts/            setup · launch-* · run-agent · run-demo · test-all · sync · build_fixtures · export_schemas ·
                    pipeline_offline · chat_test
docs/               ARCHITECTURE · INTEGRATION · PUBLISHING · DEMO · EXTERNAL_AGENTS
```

---

## 10. Development commands

```bash
bash scripts/setup.sh [agent]              # venv + deps + private seeds (safe to re-run)
bash scripts/run-agent.sh synapse          # run one agent (also: ordinal | atlas | nostalgia | conductor)
JUMP_MAILBOX=true bash scripts/run-agent.sh synapse   # run with Agentverse mailbox (ASI:One)
python scripts/chat_test.py synapse "hi"   # talk to a running agent over the chat protocol (like ASI:One)
bash scripts/run-demo.sh [--once]          # all agents + conductor + pipeline
python scripts/pipeline_offline.py         # whole pipeline in-process, no network
python scripts/pipeline_offline.py --write # refresh shared/events examples
python scripts/build_fixtures.py           # rebuild the Tahoe fixture
python scripts/export_schemas.py           # refresh shared/contracts/*.schema.json
bash scripts/sync.sh                       # merge origin/main into your branch (safe)
```
(Activate the venv first for `python ...` commands: `source .venv/bin/activate`.)

---

## 11. Testing

```bash
bash scripts/test-all.sh            # shared + all agents + offline pipeline
bash scripts/test-all.sh atlas      # shared + one agent
```
Every agent has `tests/test_contract.py`, which must stay green: it guarantees the other agents can integrate.
Add your own unit tests next to it. Never claim a test passes without running it.

---

## 12. Integration

1. Each owner keeps their agent's contract tests green and pushes their branch often.
2. When an agent reaches a demoable state, open a PR into `main` (or merge locally) touching only its owned paths.
3. After any merge to `main`, everyone runs `bash scripts/sync.sh`.
4. Integration session (any Claude session once its agent is done, coordinated by Skylar): wire the
   conductor, the frontend home flow and the event card, run `bash scripts/run-demo.sh`.

See [`docs/INTEGRATION.md`](docs/INTEGRATION.md).

---

## 13. Publishing to Agentverse and ASI:One

Summary (full checklist in [`docs/PUBLISHING.md`](docs/PUBLISHING.md)):
1. `bash scripts/setup.sh` (private seeds) and set `JUMP_MAILBOX=true` in `.env` (or per command).
2. `JUMP_MAILBOX=true bash scripts/run-agent.sh <agent>`. Open the **Agent Inspector** link in the log, click
   **Connect -> Mailbox -> Finish**. The agent is now registered on Agentverse with a mailbox.
3. On agentverse.ai, open the agent and complete the profile: name, avatar, the README (`agents/<agent>/README.md`
   is published automatically as the agent README), keywords/tags from `MARKETPLACE.md`.
4. Verify: chat with the agent in Agentverse / ASI:One, and from another machine with
   `python scripts/chat_test.py <agent1...address> "hi"`. Record the address in `docs/PUBLISHING.md`.
5. Keep the process running (laptop awake, or deploy to a host) during judging.

**An agent is only "published" when a live chat round-trip has been verified.** Do not claim otherwise.

---

## 14. Marketplace and hackathon strategy

- Four independently valuable agents, each demonstrable in 30 seconds via ASI:One with zero setup (send "hi"
  and get a useful result on sample data; send JSON to use your own).
- Each has `MARKETPLACE.md`: name, one-liner, long description, 3 example prompts, sample input/output,
  connection instructions, suggested pricing, limitations, demo script, integration example, verification checklist.
- Publish each agent as soon as its minimum version works. Don't wait for the full app.
- Integrate **at least three external agents from three different creators** where they genuinely change our
  output (weather, restaurants, transport pricing, captioning, transcription...). Record each in
  [`docs/EXTERNAL_AGENTS.md`](docs/EXTERNAL_AGENTS.md).
- Sponsor tracks to consider: Best Use of Fetch.ai, Most Popular Agent, BAND agent-to-agent communication
  (Ordinal negotiation, the conductor pipeline), Finch Skills, AdaL, Runware (Nostalgia visuals). Verify each
  track's current rules at the event before investing time.

---

## 15. Hackathon priorities

Check the submission deadline first and plan from the hours remaining.

**Priority 0 (required):** four working uAgents · isolated branches · shared contracts · Agentverse compatibility ·
marketplace docs · tests · sample data · end-to-end flow · real agent-to-agent messages · honest real-vs-mock labels.

**Priority 1 (high impact):** Synapse reading natural chat · Ordinal visibly protecting study time · Atlas
evaluating 100+ real candidates · three differentiated recommendations · one-tap RSVP · Nostalgia recap ·
external agent integrations · polished standalone demos.

**Priority 2 (if time):** live Google Calendar · live Canvas · social media import · advanced video · automated
preference learning · auth · persistent social graph · full expense management · relationship intelligence.

Never let an external integration block the core demo: every integration has a labeled fixture fallback.

---

## 16. The demo

1. **The problem:** a realistic group chat with months of abandoned plans; "Bro are we ever actually going to Tahoe?"
2. **Synapse:** consensus forms from chat + inspiration; budget limits surface; everyone's inclusion is explained.
3. **Ordinal:** one student looks free on Sunday; Ordinal finds the exam + assignments, protects study time and
   proposes a realistic window; personal agents negotiate visibly.
4. **Atlas:** hundreds of configurations evaluated and eliminated live; Best Overall / Best Value / Most Memorable
   with real computed trade-offs.
5. **Commitment:** event card; friends tap "I'm In"; attendance and per-person cost update. It made it out of the group chat.
6. **Nostalgia:** an explicitly labeled completed-trip example with real, voluntarily contributed media; the story
   ends on "Where are we going next?"

Script, timings and fallbacks: [`docs/DEMO.md`](docs/DEMO.md).

---

## 17. Design direction

Premium consumer social app, not an enterprise AI dashboard, not a chatbot. References for interaction quality:
Partiful, Airbnb, Apple, Spotify Wrapped, Instagram Stories, Strava, Linear, but our own identity: energetic,
youthful, spontaneous, intentional. Large photography, beautiful event cards, avatars, real-time participation,
generous spacing, strong type, smooth motion, mobile-first. Technical sophistication stays behind the scenes,
except where showing it is the point (Atlas simulation view, Ordinal negotiation view) for judges.
Navigation (consumer app): Home · Groups · Upcoming · Discover · Memories · Profile.

---

## 18. Rules we never break

- Never commit API keys, agent seeds, OAuth tokens, personal data or `.env` files.
- Never fabricate integrations, deployments, marketplace activity, simulation counts, stats or test results.
- Label mock data as mock (in payloads via `provenance`, and in the UI).
- Never treat a reaction emoji as a commitment; never infer sensitive traits; no unauthorized face recognition.
- Never share private calendar titles, grades or medical details between people.
- No real purchases, payments or binding reservations without explicit human approval.
- No fake urgency or fake social proof.
- Stay inside your owned directories; coordinate shared changes.

---

## 19. Remaining work

- [ ] Synapse full engine + standalone UI + Agentverse publish (Skylar)
- [ ] Atlas full simulation engine + visualization + event card + Agentverse publish (Skylar)
- [ ] Ordinal full engine + personal-agent negotiation + standalone UI + Agentverse publish (Jared)
- [ ] Nostalgia full engine + story UI + exports + Agentverse publish (Jared)
- [ ] Three external agents from three creators integrated and logged
- [ ] Integrated Jump flow in the frontend (home -> plan -> event card -> recap)
- [ ] Real demo media for the completed-trip example (voluntarily contributed)
- [ ] Demo rehearsal, recorded backup video, submission
