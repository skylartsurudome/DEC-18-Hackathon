# Ordinal: when everyone is genuinely free

**Find when a group is genuinely free: calendars plus the invisible workload calendars miss, negotiated by
private personal agents.**

An empty calendar is not free time. Ordinal estimates the work calendars don't show (exam prep, assignments,
projects), reserves study time backwards from each deadline, respects sleep, protected periods and travel buffers,
and then lets every person's **own personal agent** negotiate the best shared window. Only availability and a
short public reason ("class", "work shift", "protected study time") ever leave a personal agent: never event
titles, courses or explanations.

Ordinal is one of Jump's four engines (see the [root README](../../README.md)).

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

## Entry points (`src/jump_ordinal/core.py`)

- `run(OrdinalInput, tz=...) -> SchedulingResult` and `run_payload(dict)`: windows for the people whose data you send.
- `input_for_request(SchedulingRequest)` + `engine.solve_sync(...)`: Ordinal loads calendars itself from its
  adapters (ICS files, Canvas when configured, otherwise the labeled sample fixture).
- `run_revision_payload(dict)`: answers Atlas's `AvailabilityRevisionRequest` with revised windows.
- `insights_payload(dict)` / `insights_contract(dict)`: per-person timelines with public labels only (demo UI).
- `feedback_payload(dict)`: accept/decline feedback becomes learned preferences (with consent).
- `nl.extract(text)` + `nl.build_input(...)`: plain-English availability ("I work Sat 9-5, midterm Jan 20").
- `demo_input()`, `summarize(result)`, `handle_chat(text)`: the labeled Tahoe sample and a text interface.

Over HTTP, the backend serves this engine through `POST /v1/run` with the contracts `OrdinalInput`, `SchedulingRequest`, `AvailabilityRevisionRequest`, `OrdinalInsightsRequest`, `OrdinalFeedback` (see
`docs/ARCHITECTURE.md`).

## Code map (`src/jump_ordinal/`)

`core.py` entry points · `engine.py` orchestration · `timegrid.py` · `workload.py` · `personal.py` (private
per-person model) · `candidates.py` · `scoring.py` · `privacy.py` · `negotiation/` (coordinator, personal agents,
in-process) · `adapters/` (fixture, ics, canvas, manual) · `store.py` (learned preferences) · `nl.py` + `chat.py`
(plain-English input) · `baseline.py` (day-one reference, unused).

Env: `ORDINAL_ICS_DIR` (`<user_id>.ics` files), `CANVAS_BASE_URL` + `CANVAS_API_TOKEN` + `ORDINAL_CANVAS_USER`,
`ORDINAL_STORE`. The demo UI's offline recording is rebuilt with `python agents/ordinal/scripts/build_ui_snapshot.py`.

## Tests

`bash scripts/test-all.sh` from the repo root (or `cd agents/ordinal && python -m pytest -q tests`).

_Data honesty: every output says whether it used live or sample data (`provenance.mode`); a person without a
calendar is "unknown", never assumed free._
