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

## 23. Fallback strategies

- Negotiation flaky: in-process solver, same answer, log marked "simulated negotiation (agents offline)".
- No Canvas/Google access: fixture + ICS, labeled.
- UI time crunch: Jordan reveal card + top-3 windows + negotiation log list.
