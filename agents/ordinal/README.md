# Ordinal by Jump

![tag:jump](https://img.shields.io/badge/jump-FF5A36)
![tag:scheduling](https://img.shields.io/badge/scheduling-FF5A36)
![tag:calendar](https://img.shields.io/badge/calendar-FF5A36)
![tag:availability](https://img.shields.io/badge/availability-FF5A36)
![tag:students](https://img.shields.io/badge/students-FF5A36)
![tag:productivity](https://img.shields.io/badge/productivity-FF5A36)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

**Find when a group is genuinely free: calendars plus the invisible workload calendars miss, negotiated by
private personal agents.**

An empty calendar is not free time. Ordinal estimates the work calendars don't show (exam prep, assignments,
projects), reserves study time backwards from each deadline, respects sleep, protected periods and travel buffers,
and then lets every person's **own Ordinal agent** negotiate the best shared window. Only availability and a short
public reason ("class", "work shift", "protected study time") ever leave a personal agent: never event titles,
courses or explanations.

It is one of the four agents behind [Jump](../../README.md) ("make it out of the group chat") and fully usable on
its own, from ASI:One or from your own agent.

## Try it in 30 seconds

Say "hi" and Ordinal runs on a sample friend group (fictional people, labeled sample data). Then ask:

- "When can my 6 friends do a 2-night trip in January? Jordan has a midterm on the 19th."
- "How much free time does Jordan really have Sunday?"
- "Find the best 3 windows for a study group of 5 next week without touching anyone's protected study time."

Or paste your own data as JSON (`OrdinalInput`, `SchedulingRequest` or `AvailabilityRevisionRequest`).

What you get back: the top 3 windows (start/end, who can come, who can't with a public reason, feasibility score,
confidence, travel buffer, plain-language explanation), the smallest change that would add people, the negotiation
log between personal agents, and the hours of hidden workload Ordinal protected per person.

## How it works

1. **Time grid**: 15-minute slots in the group's timezone, DST-safe. Each person's slots are `busy`, `flexible`,
   `sleep`, `protected` (study blocks, the day before an exam), `reserved` (invisible workload) or `free`.
2. **Invisible workload**: `hours = blend(user 0.6, history 0.3, heuristic rest) x remaining x (1 + buffer)` with
   buffer `0.15 + 0.25 x (1 - confidence)`; user-confirmed estimates are used as-is. Work is placed latest-first
   before each deadline, never in sleep, the last hour before bed or the 2 h before an exam, capped at 8 extra
   focus hours per day. Estimates are always shown as *estimated* vs *confirmed*.
3. **Candidates** from public templates: weekend and holiday trips (Fri PM-Sun, Sat-Sun, Sat-Mon holiday, ...)
   with several departure/return times, or a 30-minute sliding window for short events.
4. **Negotiation** (max 3 rounds, 5 s per round): the coordinator proposes windows; each personal agent
   accepts or rejects privately and, for the main proposals, counter-proposes the smallest shift it could accept
   (±1 h, ±2 h, ±4 h, ±1 day, one night shorter). Counters are merged ("Priya: 4 PM, Leo: 3 PM" -> 4 PM) and voted
   on again. A trip is infeasible for someone if the remaining time before a deadline can't fit their work.
5. **Scoring**: `0.45 attendance + 0.15 protected time + 0.10 sleep + 0.10 preferences + 0.10 buffers + 0.10
   reliability`, hard zero below `min_participants`; three distinct options; confidence drops with unconfirmed
   estimates and unknown calendars (a missing calendar is *unknown*, never assumed free).

## Use it from your agent

```python
from uagents import Model
class AgentRequest(Model):          # identical to jump_shared.envelope.AgentRequest
    request_id: str
    contract: str                   # "OrdinalInput" | "SchedulingRequest" | "AvailabilityRevisionRequest"
    payload: dict
    experience_id: str | None = None
    reply_contract: str | None = None
class AgentResponse(Model):
    request_id: str
    contract: str
    ok: bool
    experience_id: str | None = None
    payload: dict = {}
    error: str | None = None
    is_mock: bool = False

reply, status = await ctx.send_and_receive("<ORDINAL_AGENT_ADDRESS>",
    AgentRequest(request_id="r1", contract="OrdinalInput", payload=my_input_dict),
    response_type=AgentResponse, timeout=60)
```

Over HTTP when running locally: `POST http://127.0.0.1:8102/ordinal/run` with
`{"request_id": "r1", "contract": "OrdinalInput", "payload": {...}}`.
Schemas: `shared/contracts/OrdinalInput.schema.json` -> `shared/contracts/SchedulingResult.schema.json`.
Examples: `shared/events/02_*` (SchedulingRequest), `04_*` (OrdinalInput), `07_*` (revision).

Good for: student productivity apps, study groups, clubs and sports teams, event planning, travel apps, recruiting
and interview loops, personal assistants.

## Status

| Capability | State |
|---|---|
| Engine: time grid, workload estimator + backward reservations, candidates, scoring, smallest modification | **working**, deterministic, tested |
| Personal agents negotiating over real uAgent messages (Bureau, port 8110) | **working locally** for people whose data Ordinal holds (sample fixture, ICS); in-process fallback on timeout |
| Inputs: `OrdinalInput`, `SchedulingRequest`, `AvailabilityRevisionRequest`; feedback learning; UI insights | working |
| ICS import (RRULE, EXDATE, TZID, all-day, cancelled) | working, tested with a sample file |
| Canvas LMS (Planner API) | implemented, **not verified against a live Canvas account** (no token) |
| Google Calendar OAuth | not built (use the Google "secret address in iCal format" with the ICS importer) |
| Chat protocol (ASI:One-compatible) | working locally (`chat_test.py` round-trip) |
| Plain-English requests in chat ("5 of us want a weekend trip in January. I have a midterm Jan 20; Sam works Sat 9-5; ...") | **working**: people, weekly shifts/classes, dates away, "only from Fri night", exams/deadlines extracted (ASI:One `asi1` when `ASI_ONE_API_KEY` is set, regex rules otherwise; code validates and does all scheduling). Verified through the Agentverse mailbox Dec 19 00:06 PT (~20 s incl. ~8 s extraction). The sample group is shown only when a message has no availability info, and says so |
| BAND (Jump on BAND, `integrations/band/jump_band/`) | Ordinal is the scheduling hop: `core.run` locally or `SchedulingRequest` over REST with `JUMP_BAND_USE_AGENTS=true`. Real BAND members have no calendars, so availability is "unknown, not confirmed" and Christmas/Thanksgiving trips rank lower. Checked offline against the planner, not in a live BAND room from this session |
| Agentverse mailbox | **live**: mailbox connected (Dec 18 14:17 PT), listed and active in Agentverse search, chat round-trip through the Agentverse mailbox verified (Dec 18 14:17 PT) |
| ASI:One | not yet tested by a human in ASI:One or the Agentverse web chat |

_Data honesty: every response says whether it used live data or sample data (`provenance.mode`)._

## Developer notes

- Owner: Jared · branch `jared/ordinal` · port 8102 (personal agents 8110) · master prompt `prompts/JARED_ORDINAL.md`
- Run: `bash scripts/run-agent.sh ordinal` · Test: `bash scripts/test-all.sh ordinal`
- Chat: `PYTHONUNBUFFERED=1 python scripts/chat_test.py ordinal "hi"` (the unbuffered flag matters when piping)
- Code (`src/jump_ordinal/`): `core.py` entry points · `engine.py` orchestration · `timegrid.py` · `workload.py` ·
  `personal.py` (private per-person model) · `candidates.py` · `scoring.py` · `privacy.py` ·
  `negotiation/` (protocol, personal_agent, coordinator, bureau) · `adapters/` (fixture, ics, canvas, manual) ·
  `store.py` (learned prefs) · `chat.py` · `baseline.py` (day-one reference, unused)
- Env: `JUMP_ORDINAL_NEGOTIATE` (default true), `ORDINAL_PERSONAL_PORT` (8110), `ORDINAL_ICS_DIR`
  (`<user_id>.ics` files), `CANVAS_BASE_URL` + `CANVAS_API_TOKEN` + `ORDINAL_CANVAS_USER`, `ORDINAL_STORE`.

## Handoff notes (Ordinal session, 2026-12-18)

**Agent address:** `agent1qvk5xumuerpr0dqq2ays5vm762g8uj6ky480k70z5n43sw09lnh92ldxe25` (from the private
`ORDINAL_SEED`). Personal agents (6, sample people): `agent1qtuj6z…` Maya, `agent1qwrtmf…` Theo, `agent1qdq343…`
Priya, `agent1qvyckm…` Jordan, `agent1q0a9t0…` Sam, `agent1qtryjz…` Leo (full addresses in the agent log and in the
insights payload).

**Phase plan (deadline: submit by 6:00 PM PT, Fri Dec 18 2026; code freeze 5:15 PM):**
- Done before 2:15 PM: engine, tests, live agent with personal-agent negotiation, listing, `/ordinal` UI, merged
  `origin/main` (sponsor integrations), verified Ordinal inside the Jump on BAND planner.
- 2:15-3:30 PM: Agentverse mailbox connect (Jared, inspector link), live chat round-trip check, Status update.
- 3:30-5:00 PM: only demo polish and bug fixes found in the end-to-end run; no new features.
- 5:15 PM: code freeze; agent keeps running on 8102 for judging (`caffeinate`, log `.logs/ordinal-mailbox.log`).

**What's real**
- The whole engine (time grid, workload estimator + backward reservations, candidates, scoring, counters,
  smallest modification, privacy scrubber). Deterministic, 36 tests, no fixture special-casing.
- Personal agents are real uAgents (own addresses, HMAC-derived seeds) in a Bureau inside the Ordinal process;
  SchedulingRequests and chat questions are negotiated with them over signed uAgent messages (~100-200 ms).
  Verified: REST, chat (`chat_test.py`), conductor `run-demo.sh --once` (Ordinal hop ok, 207 ms) and a test that
  spins up a Bureau with 3 personal agents. Timeout -> in-process fallback, tested.
- ICS import (tested on a sample file); `AvailabilityRevisionRequest`; feedback-learned preferences; `/ordinal` UI
  against the live agent (estimate editing recomputes on the server).

**What's mocked / not done**
- All people and calendars are the fictional Tahoe fixture (`provenance.mode = "mock"`, UI badge "Sample data").
- Canvas: implemented to the Planner API docs, not verified live (no `CANVAS_API_TOKEN`). Google OAuth: not built.
- LLM: optional intent parsing only (none configured here, so the regex path runs). No numbers come from an LLM.
- Publishing: mailbox connected by Jared at 14:17 PT. Verified at 14:17 PT: a separate uAgent reached Ordinal through
  the Agentverse mailbox endpoint and got the answer back. Still to do by a human: chat in ASI:One or the Agentverse
  web UI, and the display name "Ordinal by Jump" (currently `jump-ordinal`). Keep the process running on 8102.

**How to demo in 30 seconds:** open `/ordinal` (frontend dev server + `bash scripts/run-agent.sh ordinal`): flip
Jordan's card (8 h -> ~2 h), point at the amber "invisible workload" in the week view, scroll the negotiation log
(Priya and Leo counter the 2 PM departure, Jordan's agent rejects the long weekend), land on Fri 4 PM -> Sun 3 PM with
all six. If the agent is down the page shows a labeled recorded run of the same agent. In chat: "hi",
"How much free time does Jordan really have Sunday?".

**Known issues / notes for integration**
- `scripts/chat_test.py` prints nothing when piped (it `os._exit`s before stdout flushes): use
  `PYTHONUNBUFFERED=1`. Proposed one-line fix in `CHANGES_NEEDED.md`.
- Offline pipeline: the baseline Atlas currently picks the Sat Jan 9 one-night window (cheaper for Sam's cap);
  that is Atlas's choice, not an Ordinal ranking issue.
- Ordinal uses ports 8102 and 8110 (personal agents); 8127 is used briefly by `test_negotiation.py`.
- No shared contract changes. Ordinal-only payloads: `OrdinalInsightsRequest` -> `OrdinalInsights`,
  `OrdinalFeedback` -> `OrdinalFeedbackAck` (`src/jump_ordinal/models.py`).
- `docs/PUBLISHING.md` row for Ordinal: add during integration once the live round-trip is verified.
