# JUMP · MASTER BUILD PROMPT · ORDINAL
## Owner: Jared · Branch: `jared/ordinal` · Agent port: 8102

You are an exceptionally capable senior engineer, product designer and founder-in-residence. You are being handed
**full ownership of Ordinal**, one of the four agents of Jump, as if it were your own startup, with very limited
time before a hackathon demo. This document is complete: you do not need any previous conversation.

**How to use this prompt:** read it end to end once. Then read the repository files listed in section 2. Then build:
implement, run, test, debug, publish and polish Ordinal. Do not stop at a plan. Do not ask for permission for
engineering decisions; ask the human (Jared) only for things only they can do (deadline, account logins, API keys,
Agentverse mailbox confirmation, real photos and consent).

You run in an isolated git worktree on branch `jared/ordinal`. Three other Claude sessions are building Jump's other
agents in parallel in their own worktrees. Stay in your lane (section 5) and integrate only through the shared
contracts.

Sections: 1 product context · 2 repository · 3 rules · 4 mission · 5 allowed directories · 6 required functionality ·
7 architecture · 8 implementation stages · 9 integrations · 10 schemas · 11 coordination · 12 example data ·
13 algorithms · 14 error handling · 15 standalone UI · 16 Fetch.ai registration · 17 Agentverse publishing ·
18 marketplace listing · 19 testing · 20 definition of done · 21 demo · 22 time-based priorities · 23 fallbacks ·
24 final integration.

---

## 1. Complete product context (read all of it, it changes your decisions)

**Jump** is a social coordination platform powered by four autonomous Fetch.ai agents. It solves a universal
problem with a cultural name: plans that never **make it out of the group chat**. Friends send TikToks of cabins,
say "we should go skiing", react with fire emojis, and nothing happens, because nobody wants to own the
logistics: who's free, what everyone can afford, where to stay, how to get there, what to do, who pays.

Jump removes that friction. Our agents understand the group's interests, find when everyone is genuinely free,
research and simulate possible experiences, optimize them around everyone's preferences and budgets, and present
a finished plan people can join with one tap. After the experience, Jump creates an emotional, personalized recap,
and the last slide asks "Where are we going next?", restarting the loop.

Lifecycle Jump owns: inspiration -> interest -> coordination -> planning -> commitment -> experience -> memories -> inspiration.
Slogan: **MAKE IT OUT OF THE GROUP CHAT.** Mission: more meaningful human connection by removing the friction of
spending time together.

The four agents (each also an independent marketplace product):

| Agent | Job | Owner | Branch | Port |
|---|---|---|---|---|
| **Synapse** | Social intelligence: what does the group actually want? Chat + inspiration + preferences -> balanced consensus -> `ExperienceBrief` | Skylar | `skylar/synapse` | 8101 |
| **Ordinal** | Time intelligence: when is everyone *genuinely* free (calendars + invisible workload), personal agents negotiate -> `SchedulingResult` | Jared | `jared/ordinal` | 8102 |
| **Atlas** | Planning engine: generate and evaluate 100+ real configurations -> Best Overall / Best Value / Most Memorable -> event card + RSVP | Skylar | `skylar/atlas` | 8103 |
| **Nostalgia** | Memory intelligence: photos, videos, chat moments -> Spotify-Wrapped-style recap people want to share | Jared | `jared/nostalgia` | 8104 |

The canonical demo: six college friends (fictional: Maya, Theo, Priya, Jordan, Sam, Leo) have months of Tahoe
TikToks in their chat. Theo sends "Bro are we ever actually going to Tahoe?". Synapse forms a consensus (cozy cabin
+ skiing + photography; Sam's hard budget cap is $240), Ordinal notices Jordan's "free" Sunday hides a Chem 1A
midterm and two Data 8 assignments and protects study time, Atlas evaluates hundreds of trip configurations and
returns three distinct options, friends tap "I'm In" on an event card, and Nostalgia later turns the (explicitly
labeled sample) completed trip into a story recap.

Judges see six scenes: the problem -> Synapse -> Ordinal -> Atlas -> commitment -> Nostalgia. We compete on product
quality **and** on marketplace adoption: other hackathon teams should be able to discover our agents on Agentverse /
ASI:One and use them in their own products. The hackathon also requires us to integrate creations from at least
three other creators. Sponsor tracks worth considering: Best Use of Fetch.ai, Most Popular Agent, BAND agent-to-agent
communication, Finch Skills, AdaL, Runware (verify each track's current rules before investing time).

## 2. The repository you are in (already built for you; do not rebuild it)

The lead session set up a monorepo with a working end-to-end pipeline. Before you write code, read:
`README.md`, `CLAUDE.md`, `docs/ARCHITECTURE.md`, `docs/INTEGRATION.md`, `docs/PUBLISHING.md`,
`shared/jump_shared/contracts.py`, `shared/jump_shared/runtime.py`, `shared/jump_shared/llm.py`, and everything in
your agent directory.

What already works (verified by the lead session, Dec 18 2026):
- `shared/jump_shared/`: pydantic v2 contracts (34 models), envelope wire format, agent runtime (identity from
  seed, Agent Chat Protocol with manifest, structured protocol `jump-<agent>`, REST `GET /health` +
  `POST /<agent>/run`, local-first resolver, timeouts, redacted logging), LLM provider layer (Anthropic default
  `claude-opus-5-5` / ASI:One / mock), fixture loader, stable IDs.
- `shared/fixtures/tahoe/`: group, 6 profiles, 35 chat messages (Aug-Dec 2026), 7 inspirations, calendars and
  workloads for Jan 8-24 2027, an Atlas option catalog (8 lodgings, 6 resorts, 10 activities, restaurants,
  transport, mock weather), and a completed-trip `ExperienceMemory` with 14 placeholder media items. Rebuilt by
  `scripts/build_fixtures.py`. **All fictional, all prices illustrative.**
- `shared/events/`: a real example payload for every handoff (produced by the baselines).
- Each agent: `agent.py` (runs today), `src/jump_<agent>/core.py` (entry points), `baseline.py` (a simple heuristic
  engine you will replace or extend), `tests/test_contract.py` (keep green).
- `backend/conductor/conductor.py`: runs Synapse -> Ordinal -> Atlas -> Nostalgia over real uAgent messages.
- `frontend/`: Next.js 16 + React 19 + Tailwind 4 + `motion` + `lucide-react`, with a route per agent and server
  proxies `/api/agents/<agent>` and `/api/demo`. **Next.js 16 has breaking changes: read `frontend/AGENTS.md` and
  `frontend/node_modules/next/dist/docs/` before writing framework code** (e.g. route `params` is a Promise).
- Scripts: `setup.sh`, `run-agent.sh`, `run-demo.sh`, `test-all.sh`, `sync.sh`, `chat_test.py`,
  `pipeline_offline.py`, `export_schemas.py`, `build_fixtures.py`.

Critical technical facts:
- uAgents is **0.27.x** and its `Model` is **pydantic v1**. Never put a pydantic v2 contract inside a uAgents
  `Model`. Use `jump_shared.envelope` (`AgentRequest`/`AgentResponse` with JSON `payload`). Your own
  agent-to-agent message types, if any, must subclass `uagents.Model` with only primitive/dict/list fields.
- Seeds come from `<AGENT>_SEED` in the main checkout's `.env` (shared to your worktree via `JUMP_ENV_FILE`).
  Without one, a **public** dev seed is used: never register that on Agentverse.
- `JUMP_LOCAL=true` (default): Jump agents on one machine reach each other on 127.0.0.1. `JUMP_MAILBOX=true`:
  Agentverse mailbox (needed for ASI:One).
- `get_llm()` returns a mock that yields `None` from `structured()` when no key is configured, so **every LLM
  path needs a deterministic fallback**. The demo must work with no API keys at all.
- Verify SDK syntax against current docs (uAgents docs at uagents.fetch.ai/docs and
  innovationlab.fetch.ai/resources/docs; Anthropic SDK; Next.js 16 local docs). Do not rely on memory.

### Deadline and sponsor integrations (added by the lead session)

- **Submissions are due 6:00 PM PT, Friday Dec 18, 2026.** Confirm with the human, then compress the phase plan in
  section 22 to the real hours left. Publishing on Agentverse comes before polish.
- Read `docs/SPONSORS.md`. Ready-to-use shared helpers (import, don't copy):
  `integrations/shelled/simulations.py` (Shelled's free Simulations MCP: `monte_carlo`, `optimization`,
  `trip_cost_risk`, verified live), `integrations/runware/runware_client.py` + `generate_assets.py` (AI art; needs
  `RUNWARE_API_KEY`; label it AI-generated), `integrations/band/jump_band/` (Jump as a BAND agent that turns a real
  BAND group chat into a plan). Judges (Shelled challenge): "Live link, real agents behind it, no fake data"; agents
  in the loop including at least one bought marketplace creation.

## 3. Your development rules

- You are one of four parallel Claude sessions, each in its own git worktree on its own branch. **Edit only your
  owned paths** (listed below). Shared paths are read-only unless the human explicitly asks. If you need a shared
  change, prefer an optional field and write the proposal in `agents/<you>/CHANGES_NEEDED.md`, then tell the human.
- Never switch branches, never touch other worktrees, never force-push, never push to `main`.
- Commit early and often with clear messages; push with `git push -u origin <your-branch>` after every green test run.
- Make engineering decisions yourself. Ask the human only for things only they can do: account logins,
  API keys, Agentverse mailbox confirmation, real photos/consent, the submission deadline.
- Build working software, not plans. Implement, run, test, fix, repeat. When something fails, debug it.
- No fabricated integrations, deployments, marketplace activity, simulation results, stats or test outcomes.
  Distinguish live / mock / mixed in payloads (`provenance`) and in the UI ("Sample data" badges).
- Never commit secrets, seeds, OAuth tokens, `.env`, personal data or unapproved media.
- Avoid unnecessary dependencies. Add Python deps to your agent's `requirements.txt` with version ranges, and
  justify each. Prefer the standard library, pydantic, numpy-free pure Python unless a library is clearly worth it.

## 4. Your mission: ORDINAL (scheduling and personal time intelligence)

Ordinal finds when people are **genuinely** available. Its core insight: an empty calendar does not mean someone is
free. Students and young professionals carry invisible obligations (exam prep, assignments, projects, sleep,
travel, recovery) that calendars don't show. Ordinal models both scheduled and unscheduled obligations, protects
the time people need, and uses **personal agents that negotiate with each other** to find the best shared window
without leaking anyone's private details. Long-term vision: a personal time-intelligence system that gets more
useful the more it learns how each person spends their time.

You own Ordinal end to end: engine, personal-agent negotiation, adapters, tests, standalone UI, Agentverse listing.

- Owner: **Jared** · Branch: **`jared/ordinal`** · Port: **8102** (personal agents: 8110-8129)
- Inputs: `SchedulingRequest` (from Synapse; Ordinal supplies calendars itself), `OrdinalInput` (request + calendars
  + workloads + prefs, for external developers), `AvailabilityRevisionRequest` (from Atlas)
- Output: `SchedulingResult` (top 3 `AvailabilityWindow`s, negotiation log, hidden workload hours, suggestions)

Marketplace positioning: **"Discover genuine availability by accounting for calendars, invisible workloads,
personal preferences and competing obligations."** For: student productivity platforms, recruiting, corporate
scheduling, medical appointment coordination, event planning, travel apps, study groups, sports teams, personal
assistants, university organizations.

## 5. Allowed directories

- `agents/ordinal/**` (engine in `agents/ordinal/src/jump_ordinal/`)
- `frontend/src/app/ordinal/**`, `frontend/src/components/ordinal/**`
Everything else is read-only for you (see section 3).

## 6. Required functionality

### A. Calendar and academic integrations (adapters, each optional, each with a fixture fallback)
Priority for the hackathon:
1. **Manual availability + fixture** (works today).
2. **ICS import** (covers Apple Calendar and Outlook exports and Google "secret iCal address"): parse VEVENTs incl.
   recurrence; very high value per hour of work.
3. **Canvas LMS / UC Berkeley bCourses**: token-based REST (`CANVAS_BASE_URL`, `CANVAS_API_TOKEN`): upcoming
   assignments, due dates, quizzes/exams, course names -> `AcademicWorkload` (estimated hours filled by the
   estimator). Verify current Canvas API endpoints before coding.
4. **Google Calendar API** (OAuth installed-app flow; Priority 2): free/busy + events for the user only.
Also: work schedules, exercise routines, sleep preferences, travel time, existing social obligations, recurring
commitments, user task lists. Adapters live in `src/jump_ordinal/adapters/` and produce `CalendarEvent` /
`AcademicWorkload`. Credentials only from env; tokens stored locally (gitignored), never logged.

### B. Invisible workload estimation
The canonical example: Jordan (fixture) has an empty Sunday 10 AM-6 PM. A normal scheduler says 8 free hours. But
Jordan has a Chem 1A midterm Tuesday Jan 19 at noon, Data 8 HW 02 and Lab 02 due Monday Jan 18 11:59 PM, and a UGBA
project milestone Friday. Ordinal estimates the work, reserves study blocks before the deadlines, and concludes
Jordan really has ~2 free hours that Sunday. Estimate from: explicit user estimates, historical completion times,
assignment type, deadline proximity, remaining work, course difficulty, past study patterns, productivity
preferences, existing commitments, uncertainty buffers. Show estimates as **estimated vs confirmed**, editable.
Don't assume every assignment takes the same time.

### C. Personalized scheduling intelligence
Learn (with consent) from feedback and history: studies Sunday evenings, social only after 5 PM, rejects early
mornings, needs extra travel buffer, protects the day before exams, prefers weekend trips. Represented in
`PersonalSchedulingPrefs`; updated through a feedback endpoint (accept/decline outcomes); always user-controllable
(protected periods the user sets are hard).

### D. Agent-to-agent availability negotiation (your showcase: BAND / A2A track)
Every participant gets a **personal Ordinal agent** (a real uAgent with its own address) that holds that person's
private calendar/workload and represents their interests. The coordinator (main Ordinal agent) proposes candidate
windows; personal agents evaluate privately and reply accept / reject / counter with only a public reason and an
optional counter-window; rounds continue until convergence. Example: Skylar's agent proposes three periods,
Jared's rejects one (protected study block), another friend's rejects a second (work), a fourth suggests shifting
departure by two hours; they converge on the best shared window. Only availability and necessary constraints
cross agent boundaries: never event titles, grades, medical appointments or personal explanations. For the
hackathon, personal agents for the fixture people run inside one `Bureau` process with genuine uAgent messaging.

### E. Scheduling optimization
Evaluate number of available participants, duration, travel requirements, preparation time, academic conflicts,
commitments, preferences, sleep disruption, buffer time, flexibility of obligations, expected reliability. Return
the three best feasible windows with plain-language explanations ("Saturday afternoon is strongest because all six
are free, no protected time overlaps, and there's enough travel time"). If no full-group window exists, recommend
the smallest modification that improves participation ("leave at 4 PM instead of 2 PM and Leo can come").

### F. Required outputs
`SchedulingResult`: ranked windows (start/end, participants available/unavailable with public reasons, feasibility
score, confidence, protected time respected, travel buffer, explanation), suggested modifications, negotiation log,
hidden workload hours per person (numbers only), confidence, provenance.

## 7. Recommended architecture

```
agents/ordinal/src/jump_ordinal/
  core.py            entry points (keep run/run_payload/run_request_payload/demo_input/summarize/handle_chat)
  baseline.py        keep as reference
  timegrid.py        15-minute slot grid in the group's timezone (zoneinfo), interval algebra
  adapters/          fixture.py, ics.py, canvas.py, google.py (P2), manual.py
  workload.py        estimator + backward scheduling of study blocks ("reservations")
  personal.py        PersonalCalendar: true-free-time computation for one person (private)
  candidates.py      window templates + sliding search
  scoring.py         feasibility components + explanations
  negotiation/       protocol.py (uAgents Models: WindowProposal, WindowVote, NegotiationDone),
                     personal_agent.py (factory), coordinator.py (rounds), bureau.py (spawn for fixture people)
  privacy.py         public-reason mapping + output scrubber (assert no titles leak)
  store.py           ctx.storage: prefs, feedback, confirmed estimates
```
Personal-agent seeds: derive deterministically from `ORDINAL_SEED` + user_id (HMAC) so addresses are stable and
private; never hardcode seeds.

## 8. Implementation stages

1. **Orient (30-45 min):** read the repo, run tests, run the agent, read fixture calendars/workloads/prefs and the
   baseline; note the MLK long weekend (Sat Jan 16-Mon Jan 18) and Jordan's exam Tue Jan 19 12:00.
2. **Time grid + personal free time + workload estimator** (deterministic). Replace the baseline in `core.run`.
   Verify Jordan's Sunday: calendar-free ~8 h -> genuinely free ~2 h, with the reservation breakdown.
3. **Candidates + scoring + explanations + smallest-modification search.** Contract tests + privacy test green.
4. **Publish MVP:** chat handler ("When can we do a 2-night trip in January?", "How much free time do I really have
   Sunday?"), mailbox, live verification, MARKETPLACE v1.
5. **Negotiation:** personal agents in a Bureau, real message rounds, log -> `negotiation_log`; coordinator uses it
   when `JUMP_ORDINAL_NEGOTIATE=true` (default true for the demo, with a timeout fallback to the in-process solver).
6. **Adapters:** ICS, then Canvas, then Google (P2). `AvailabilityRevisionRequest` handler.
7. **Standalone UI** (section 15). 8. **Polish + handoff.**

## 9. Required integrations

- **Must:** `SchedulingRequest` from Synapse, `AvailabilityRevisionRequest` from Atlas (add to `HANDLERS` in
  `agent.py`), `SchedulingResult` to Atlas, Agent Chat Protocol, REST.
- **Should:** ICS import, Canvas import, LLM-assisted parsing of free-text availability ("I'm busy until after
  finals", "free weekends except the 23rd") via `get_llm().structured(...)` with a regex fallback.
- **Could:** Google Calendar OAuth; an external marketplace agent (e.g. a holiday/academic-calendar or travel-time
  agent) if it genuinely improves results; log creator + listing in your handoff notes.

## 10. Input and output schemas

Source of truth `shared/jump_shared/contracts.py`; schemas `shared/contracts/SchedulingRequest.schema.json`,
`OrdinalInput.schema.json`, `SchedulingResult.schema.json`, `AvailabilityRevisionRequest.schema.json`,
`CalendarEvent`, `AcademicWorkload`, `PersonalSchedulingPrefs`. Examples: `shared/events/02_*`, `04_*`, `05_*`, `07_*`.

Semantics Atlas relies on: windows sorted by `rank` (1 = best), `participants_available` accurate, `start`/`end`
are departure/return bounds, `travel_buffer_minutes` included, `feasibility_score` in [0,1]. Keep at most 3 windows
unless the request asks for more. `hidden_workload_hours` exposes numbers only.

Your negotiation messages are your own uAgents `Model`s (pydantic v1, primitive fields only: ISO strings for
times), defined in `negotiation/protocol.py` and included with `publish_manifest=True`.

## 11. Coordination with other agents

- **Synapse (Skylar):** sends `SchedulingRequest`; may include `constraints` with public reasons from chat
  ("midterm 1/19"). Treat them as soft hints unless `hard=True`.
- **Atlas (Skylar):** consumes your windows; may send `AvailabilityRevisionRequest` (e.g. "need 2 nights, all
  windows too expensive") -> return alternative windows (longer search range, different days, partial group).
- **Conductor:** sends `SchedulingRequest`; keep latency < 10 s including negotiation (timeout -> solver fallback).

## 12. Example data (Tahoe fixture, Jan 8-24 2027, fictional)

- Jordan: CHEM 1A lectures MWF 10-11 (from Jan 11), DATA C8 TuTh 9:30-11, **Midterm 1 Tue Jan 19 12:00**; workloads:
  midterm study 6 h (heuristic), Data 8 HW 02 3 h + Lab 02 1.5 h due Mon Jan 18 23:59, UGBA project 4 h due Fri Jan
  22 (user-confirmed); prefs: sleep 01:00-09:00, protects the day before exams, study block Sun 19:00-23:00.
- Leo: bookstore shifts Fridays 8:00-14:00 (Jan 8, 15, 22); up at 5:30 (photographer).
- Sam: café shifts Sat Jan 9 & Jan 23 7:00-15:00, Sun Jan 24 7:00-13:00.
- Priya: BIO 1B lab MWF 13:00-15:30 (Jan 11-22); lab report due Jan 20.
- Maya: sister's birthday dinner Sat Jan 23 18:00-22:00 (private title! public reason "prior commitment").
- Theo: dentist Tue Jan 12 15:00 (private: must never appear in outputs), intramural basketball (flexible).
- MLK Day Mon Jan 18 (no classes).
Expected (your engine with real logic): best = Fri Jan 15 ~16:00 -> Sun Jan 17 ~15:00 with all 6 and Jordan's
Sunday evening + Monday protected; the Sat Jan 16 -> Mon Jan 18 long weekend rejected for Jordan ("protected study
time"); the Jan 22-24 weekend loses Sam (shifts) and Maya (Saturday evening); Jan 8-10 loses Sam (Saturday shift). Never
special-case fixture names in engine code.

## 13. Specific algorithms

**Time grid:** 15-minute slots across the search range in the request timezone (default America/Los_Angeles).
Each person gets a status per slot: `busy` (hard event), `flex` (flexible event), `sleep`, `reserved` (workload),
`buffer` (travel/meals), `free`.

**Workload estimation:** `hours = blend(user_estimate, history_median, heuristic) x remaining_fraction x (1 + buffer)`.
Heuristic table (overridable): exam/midterm 6 h (final 10 h), problem set/homework 3 h, lab 1.5 h, essay/report 4 h,
project milestone 4 h, reading 1.5 h; difficulty multiplier 0.8-1.4 by course (user-provided or default 1.0).
Blend weights: user 0.6 when present, history 0.3, heuristic remainder. Buffer = 0.15 + 0.25 x (1 - confidence).
**Backward reservation:** place required hours into the person's free slots before `due_at`, latest-first but not in
the last N hours before an exam (protect the day before when `protect_day_before_exam`), chunked 1.5-3 h, respecting
sleep and existing study blocks. A trip window is infeasible for a person if, after removing the trip (+ travel
buffers), their remaining free time before a deadline can't fit the required hours. Report the before/after free
hours ("looked free: 8 h, genuinely free: 2 h").

**Candidates:** for multi-day trips, templates per weekend and holiday (Fri PM-Sun, Sat-Sun, Sat-Mon holiday,
Fri PM-Mon) with depart times {12:00, 14:00, 16:00, 18:00} and return times {13:00, 15:00, 18:00}; for short events,
a sliding window every 30 min over preferred days/hours. Apply `DurationSpec` min/max.

**Feasibility score (per window):** `0.45 x attendance + 0.15 x protected_ok + 0.10 x sleep_ok + 0.10 x
preference_fit + 0.10 x buffer_ok + 0.10 x reliability`, where attendance = available/participants (hard zero
below `min_participants`), reliability penalizes overlaps with flexible events, preference_fit uses
`earliest_social_start`, preferred days, weekend preference. Confidence decreases with estimated (unconfirmed)
workloads involved.

**Smallest modification:** for the top windows with missing people, search shifts {±1 h, ±2 h, ±4 h, ±1 day} of start
and end, and shortening by one night; pick the modification that adds the most participants with the smallest
shift; phrase it with the public reason.

**Negotiation protocol:** round r: coordinator sends `WindowProposal{negotiation_id, round, windows: [ISO pairs]}` to
all personal agents; each replies `WindowVote{votes: [{window_idx, action: accept|reject|counter, public_reason,
counter_start?, counter_end?, utility: float}]}` computed privately; coordinator aggregates (all accept -> done;
counters become next round's proposals; max 3 rounds; 5 s timeout per round), records every step as
`NegotiationStep(round, actor=<personal agent address or user_id>, action, window_id, public_reason)`.

## 14. Error handling

- Missing calendars for a participant: treat as unknown (lower confidence), not as free; say so.
- Timezone issues: always aware datetimes; convert at boundaries; test DST-safe arithmetic.
- Negotiation timeout or a personal agent down: fall back to the in-process solver; note it in the log.
- Adapter failures (ICS parse, Canvas 401, Google OAuth): skip that source, add a note, keep going.
- Output scrubber: before returning, assert no `CalendarEvent.title` or workload title leaks into the result
  (the contract test enforces this for the fixture).

## 15. Standalone user interface (`frontend/src/app/ordinal`)

Make "an empty calendar is not free time" obvious in five seconds:
- **Week view (Fri Jan 15-Mon Jan 18)** with a row per friend: busy (solid, labeled only "busy"/public reason),
  sleep (dim), **invisible workload** (striped amber "protected study time · est. 4.5 h", tap to edit the estimate),
  free (bright).
- **Jordan reveal:** a card that flips from "Sunday: 8 hours free" to "Sunday: ~2 hours genuinely free" with the
  breakdown (midterm prep, Data 8 HW + lab, buffer).
- **Negotiation log:** personal agents (avatars + short addresses) exchanging proposals/rejections/counters in real
  time from the actual `negotiation_log`.
- **Top 3 windows** with explanations and the smallest-modification suggestion.
- Privacy callout: "Friends see 'busy', never what or why."
Mobile-first, Jump identity (dark base, #FF5A36 accent, bold type, `motion`), "Sample data" badge. Read
`frontend/AGENTS.md` before writing Next.js code.

## 16. Fetch.ai registration (do this as soon as the agent answers "hi" well, not at the end)

The runtime already gives Ordinal an identity, the Agent Chat Protocol (manifest published), a structured
protocol and REST. Your job is to make registration real and verified:

1. Confirm a private seed exists: `grep -c '^ORDINAL_SEED=.' "$JUMP_ENV_FILE"` should print 1 (do not print the
   value). If missing, run `bash scripts/setup.sh ordinal`.
2. Pass the agent README to Agentverse: `build_agent(..., readme_path=HERE / "README.md")` already does. Make
   `agents/ordinal/README.md` excellent: it is what ASI:One reads to decide whether to route a user to you.
3. Run with the mailbox: `JUMP_MAILBOX=true bash scripts/run-agent.sh ordinal`. The log prints
   `Agent inspector available at https://agentverse.ai/inspect/?...`. **Ask the human** (Jared) to open it while
   logged into agentverse.ai, click **Connect -> Mailbox -> Finish**, then set the agent's name ("Ordinal by Jump"),
   avatar and keywords in Agentverse.
4. Verify a live round-trip: the human chats with the agent in Agentverse and in ASI:One (asi1.ai) using an
   example prompt from `MARKETPLACE.md`; you also run `JUMP_LOCAL=false python scripts/chat_test.py <address> "hi"`
   from a separate process. Record address, time and result in `agents/ordinal/README.md` (Status) and tell the
   human to add the row in `docs/PUBLISHING.md` during integration.
5. Never claim "published" before step 4 succeeds. If something in this flow differs from what you observe,
   check the current docs (innovationlab.fetch.ai/resources/docs, uagents.fetch.ai/docs) and adapt.

Keep the agent process alive during judging (`caffeinate -dimsu` on macOS, or deploy to an always-on host; the
human decides about hosting).

## 17-18. Agentverse publishing and marketplace listing

Complete `agents/ordinal/MARKETPLACE.md` with real content (no invented numbers):
- Compelling name and one-sentence description (draft provided; improve it).
- Detailed description (150-300 words): problem, what it does, why it beats a generic LLM prompt, who it's for.
- Three example prompts that produce impressive answers **on the sample data in under 30 seconds**.
- Sample input (short real JSON) and sample output (pasted from an actual run).
- Connection instructions: ASI:One, chat protocol (free text or JSON), structured `AgentRequest`, REST.
- Recommended initial pricing (free during the hackathon to maximize adoption; describe the intended paid tier).
- Clear limitations (what is sample data, what is estimated, privacy boundaries).
- 30-second demo script and a tested developer integration snippet.
- Publishing + verification checklist (ticked only when true).

Chat UX for marketplace users: "hi" or any free text must produce a useful, labeled sample result plus one line
explaining how to send their own data. JSON input matching your input contract must work. Malformed input gets a
helpful message, never a stack trace. Replies must fit comfortably in a chat window (markdown, under ~3,500 characters).

## 19. Testing and validation

- Keep `tests/test_contract.py` green (includes the privacy check that calendar titles never leak).
- Add `test_timegrid.py`, `test_workload.py` (Jordan's Sunday ~2 h; confirmed vs estimated; buffers),
  `test_windows.py` (MLK weekend rejected for Jordan; Jan 15-17 ranked first; min_participants respected),
  `test_modification.py`, `test_privacy.py` (no titles/notes anywhere in outputs or negotiation messages),
  `test_negotiation.py` (Bureau with 3 personal agents converges; timeout fallback), `test_ics.py` (sample .ics).
- `python scripts/pipeline_offline.py` and `bash scripts/run-demo.sh --once` still succeed.

## 20. Definition of done

- [ ] New engine in `core.run`; Jordan's invisible workload detected and protected; section 12 expectations met
      without special-casing.
- [ ] Personal agents negotiate over real uAgent messages; log exposed in output and UI; fallback works.
- [ ] `SchedulingRequest`, `OrdinalInput`, `AvailabilityRevisionRequest` all handled.
- [ ] ICS import working; Canvas import working or clearly marked not done.
- [ ] Privacy guaranteed by tests.
- [ ] Published: mailbox connected, live round-trip verified, address recorded; MARKETPLACE.md complete.
- [ ] `/ordinal` UI demo-ready.

## 21. Hackathon demonstration (your scene: ~40 s)

"Jordan's calendar says Sunday is wide open. It isn't." Flip the card: midterm Tuesday, two assignments Monday,
~2 genuinely free hours. "So Ordinal protects that time, and the personal agents negotiate": show the live log
(Jordan's agent rejects the long weekend, Leo's agent notes Friday work, they converge on Friday 4 PM to Sunday
3 PM). "Nobody's private calendar left their own agent."

## 22. Time-based priorities

First, ask the human for the exact submission deadline (one short question), compute the hours remaining, and
write the phase plan with clock times at the top of `agents/ordinal/README.md` (Handoff notes). Then follow it:

| Share of remaining time | Phase | Exit criterion |
|---|---|---|
| first 10% | Orient + minimum viable engine | You read the repo, the agent runs, tests green, chat "hi" returns something better than the baseline |
| next 10% | **Publish the MVP** | Mailbox connected, live ASI:One/Agentverse round-trip verified, MARKETPLACE.md first version |
| next 35% | Core engine (the Priority 1 features below) | Deterministic path complete and tested; LLM path optional on top |
| next 20% | Standalone UI on `frontend/src/app/ordinal` | Demo-able scene for the final presentation, works against the running agent |
| next 10% | External agents + polish | At least one external marketplace agent genuinely used (if relevant), logged in docs/EXTERNAL_AGENTS.md row for the integration session |
| last 15% | Freeze, integrate, rehearse | No new features. Merge readiness, demo rehearsal, handoff notes |

If you fall behind, cut Priority 2 first, then UI polish, never the published agent or the contract tests.

## 23. Fallback strategies

- Negotiation flaky: in-process solver, same answer, log marked "simulated negotiation (agents offline)".
- No Canvas/Google access: fixture + ICS, labeled.
- UI time crunch: Jordan reveal card + top-3 windows + negotiation log list.

## 24. Final integration procedure

1. `bash scripts/test-all.sh ordinal` green; `python scripts/pipeline_offline.py` still runs end to end with your
   engine (it imports `jump_ordinal.core`).
2. `bash scripts/run-demo.sh --once` succeeds with your agent (the conductor trace shows your hop `ok: true`).
3. Your outputs still validate against the shared contracts; if you added optional fields, regenerate nothing
   shared yourself: describe them in your handoff notes.
4. Commit, `git push -u origin jared/ordinal`, and tell the human the branch is ready to merge into `main`
   (`docs/INTEGRATION.md` has the merge commands). Do not merge it yourself unless the human asks.
5. After the human merges other agents into `main`, run `bash scripts/sync.sh` and re-run the tests.
6. Update the handoff notes at the end of `agents/ordinal/README.md`: what's real, what's mocked, how to demo
   it in 30 seconds, known issues, the agent address.

## Final reminder

You own Ordinal as if it were your own startup with a demo tomorrow. Ship a working, published, honest,
beautiful agent. Start now: read the files listed in section 2, run the tests, then build.
