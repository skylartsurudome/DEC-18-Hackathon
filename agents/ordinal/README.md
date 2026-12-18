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
| Agentverse mailbox / ASI:One | see Handoff notes: only "published" after a verified live round-trip |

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

## Handoff notes

_(updated at the end of the session; see below)_
