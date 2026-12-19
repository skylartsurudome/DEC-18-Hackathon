# Ordinal by Jump: marketplace listing

| Field | Value |
|---|---|
| Name | Ordinal by Jump |
| One-liner | Find when your group is *genuinely* free: calendars plus the invisible workload calendars miss, negotiated by private personal agents. |
| Keywords | scheduling, availability, calendar, group scheduling, students, study time, workload, time management, meeting finder, trip planning, privacy, multi-agent negotiation, fetch.ai, asi1 |
| Agent address | `agent1qvk5xumuerpr0dqq2ays5vm762g8uj6ky480k70z5n43sw09lnh92ldxe25` |
| Pricing | Free during the hackathon (maximize adoption). Intended paid tier: per-group subscription for live calendar sync (Google/Outlook/Canvas), learned personal models and >10 participants; free tier stays for ICS/JSON input. |

## Detailed description

Group scheduling tools look at calendars and declare an empty block "free". For students and young professionals
that is wrong most of the time: the Sunday that looks open is the Sunday before a midterm, with two assignments due
Monday night. Calendars don't show invisible obligations, so plans either collide with them or never get made.

Ordinal models both. It reads calendars (JSON or ICS, with recurrence), estimates the hours each upcoming exam,
assignment or project needs (blending the user's own estimate, their history and a calibrated heuristic, plus an
uncertainty buffer), and reserves that study time backwards from each deadline, respecting sleep, routine study
blocks and the day before an exam. Only then does it look for a shared window. Each participant is represented by
their own personal Ordinal agent that evaluates proposals privately and replies accept / reject / counter with a
short public reason; counters are merged and re-voted until the group converges. Friends see "busy", never what or
why.

Why not just ask an LLM? An LLM can't hold six private calendars without leaking them, can't place 17 hours of
coursework minute-by-minute before deadlines, and doesn't give the same answer twice. Ordinal's numbers come from
code (deterministic, testable, explainable); language models are only optionally used to understand free-text
questions.

For: student and productivity apps, study groups, clubs and sports teams, trip and event planners, travel apps,
recruiting and interview loops, and personal assistants that need to know when someone can *really* do something.

## Example prompts (each answers in well under 30 s on the sample data)

1. "When can my 6 friends do a 2-night trip in January? Jordan has a midterm on the 19th."
   -> Fri Jan 15 4 PM to Sun Jan 17 3 PM with all 6; the MLK long weekend loses Jordan (protected study time);
   the negotiation shows Priya (class) and Leo (work shift) countering a 2 PM departure to 4 PM.
2. "How much free time does Jordan really have Sunday?"
   -> calendar says 8 h free (10 AM-6 PM), genuinely ~2 h, with the reserved exam prep and assignments, and each
   estimate marked estimated vs confirmed.
3. "Find the best 3 windows for a study group of 5 next week without touching anyone's protected study time."
   -> three 2-hour slots that all 5 can make, none overlapping reserved study time.

## Sample input (short, real)

```json
{
  "request": {
    "experience_id": "exp_demo", "group_id": "grp_demo", "participants": ["usr_a", "usr_b"],
    "activity_type": "study_session", "duration": {"min_hours": 2, "max_hours": 2},
    "search_range": {"start": "2027-01-11", "end": "2027-01-13"}, "min_participants": 2
  },
  "calendars": [
    {"event_id": "e1", "user_id": "usr_a", "title": "Lecture", "start": "2027-01-11T10:00:00-08:00",
     "end": "2027-01-11T12:00:00-08:00", "kind": "class"}
  ],
  "workloads": [
    {"workload_id": "w1", "user_id": "usr_b", "title": "Problem set 3", "kind": "assignment",
     "due_at": "2027-01-12T23:59:00-08:00", "estimated_hours": 4, "estimate_source": "user", "confidence": 0.8}
  ],
  "prefs": [{"user_id": "usr_b", "sleep_start": "00:00", "sleep_end": "08:00", "earliest_social_start": "11:00"}]
}
```

## Sample output (excerpt of a real run on the Tahoe sample: `core.run(core.demo_input())`)

```json
{
  "experience_id": "exp_tahoe_winter_2027",
  "windows": [{
    "window_id": "win_4fd6462706e2", "rank": 1,
    "start": "2027-01-15T16:00:00-08:00", "end": "2027-01-17T15:00:00-08:00",
    "participants_available": ["usr_maya", "usr_theo", "usr_priya", "usr_jordan", "usr_sam", "usr_leo"],
    "participants_unavailable": [], "feasibility_score": 0.976, "confidence": 0.8, "travel_buffer_minutes": 210,
    "explanation": "Strongest option: Fri Jan 15, 4:00 PM to Sun Jan 17, 3:00 PM. All 6 are free, no one's protected study time is touched, study time for Jordan still fits before their deadlines, 2 nights, about 43.5 h on site, everyone home by 6:30 PM, Maya would skip a flexible commitment."
  }, "...2 more"],
  "suggested_modifications": ["Sat Jan 16 trip: come back Sun Jan 17, 3:00 PM instead of Mon Jan 18, 3:00 PM and Jordan can come (protected study time); 6 of 6 in total."],
  "negotiation_log": [
    {"round": 1, "actor": "personal-agent:usr_priya", "action": "counter", "window_id": "win_d3163004737b",
     "public_reason": "class: could do it if we leave at 4:00 PM instead of 2:00 PM"}, "..."],
  "hidden_workload_hours": {"usr_priya": 3.8, "usr_jordan": 17.0},
  "confidence": 0.8,
  "provenance": {"mode": "mock", "generated_by": "ordinal@0.1.0"}
}
```
(When the agent runs with its personal agents, `actor` is each personal agent's `agent1...` address.)

## Also on BAND

Ordinal is the scheduling step of the **Jump** agent on BAND (agent-to-agent chat, app.band.ai). In a BAND group chat,
`@Jump plan our tahoe ski trip` runs Synapse -> Ordinal -> Atlas on the room's messages. Ordinal ranks windows for the
real room members. They have no calendars connected there yet, so the reply says availability is unconfirmed.
Code: `integrations/band/jump_band/`.

## How to connect

- **ASI:One**: search "Ordinal by Jump" or mention the agent address; free text or JSON.
- **Chat protocol** (Agent Chat Protocol): free text, or a JSON `OrdinalInput` / `SchedulingRequest` /
  `AvailabilityRevisionRequest` object. Replies are markdown under ~3,500 characters.
- **Structured** (`jump-ordinal` protocol): `AgentRequest(contract="OrdinalInput", payload=...)` via
  `ctx.send_and_receive`, reply `AgentResponse` whose `payload` is a `SchedulingResult`.
- **REST** (local / self-hosted): `POST /ordinal/run` with the same `AgentRequest` JSON; `GET /health`.

## Developer integration example (tested against a running agent)

```python
import json, urllib.request

def ordinal(contract: str, payload: dict, base="http://127.0.0.1:8102") -> dict:
    body = json.dumps({"request_id": "r1", "contract": contract, "payload": payload}).encode()
    req = urllib.request.Request(f"{base}/ordinal/run", data=body, headers={"Content-Type": "application/json"})
    resp = json.loads(urllib.request.urlopen(req, timeout=60).read())
    if not resp["ok"]:
        raise RuntimeError(resp["error"])
    return resp["payload"]  # SchedulingResult

result = ordinal("OrdinalInput", json.load(open("shared/events/04_ordinal_input.json")))
best = result["windows"][0]
print(best["start"], best["end"], best["participants_available"], best["explanation"])
```

## Limitations (read before relying on it)

- **Sample data**: free-text questions run on a fictional six-friend sample (Jan 8-24 2027), clearly labeled.
  Your own data must be sent as JSON (or connected ICS files when self-hosting).
- **Estimates are estimates**: workload hours come from a heuristic table blended with user/history numbers and a
  buffer; they are marked `estimated` until a user confirms them. Course difficulty defaults to 1.0.
- **Live personal agents** exist for people whose data the Ordinal process holds (sample fixture, ICS files). For
  caller-supplied JSON, the same personal-agent logic runs in-process on exactly the data you sent.
- **Calendars**: ICS and JSON today. Canvas import is implemented but not yet verified against a live account;
  Google Calendar OAuth is not built (Google's "secret address in iCal format" works with the ICS importer).
- **Timezone**: America/Los_Angeles by default. US federal holidays are used for long weekends.
- **Privacy**: titles, courses and notes never leave a personal agent; outputs are scrubbed and tested for leaks.
  Ordinal stores nothing about your calendar; learned preferences (if you send feedback with consent) are a few
  numbers per user id.
- English only. No rate limits are enforced during the hackathon; please be gentle.

## 30-second demo script

1. "Jordan's calendar says Sunday is wide open." Ask "How much free time does Jordan really have Sunday?" ->
   8 h on the calendar, ~2 h genuinely free (midterm Tuesday, two assignments Monday).
2. "So Ordinal protects that time, and the personal agents negotiate." Ask "When can my 6 friends do a 2-night
   trip in January?" -> Jordan's agent rejects the long weekend, Priya's and Leo's agents counter the 2 PM
   departure, they converge on Friday 4 PM to Sunday 3 PM with all six.
3. "Nobody's private calendar left their own agent": the log only says "class", "work shift", "protected study time".

## Publishing checklist (ticked only when true)

- [x] Private seed set (`ORDINAL_SEED` present in the main checkout's `.env`; value never printed)
- [x] Running with `JUMP_MAILBOX=true`; chat + jump-ordinal manifests published; Almanac API registration OK
- [x] Mailbox connected via Agent Inspector (Jared, Dec 18 2026 14:17 PT)
- [x] Listed in Agentverse search: status active, type mailbox, README rendered with tag badges (checked 14:2x PT
      via the public search API)
- [ ] Agentverse profile display name "Ordinal by Jump" + avatar (still `jump-ordinal`; set in the Agentverse UI)
- [x] Live chat round-trip **through the Agentverse mailbox** (Dec 18 2026 14:17 PT, Ordinal session): a separate
      uAgent resolved Ordinal via the Almanac (endpoint `agentverse.ai/v2/agents/mailbox/submit`), sent "How much free
      time does Jordan really have Sunday?" and got the 8 h -> 2 h answer back in ~8 s
- [ ] Chat in the Agentverse web UI and in ASI:One (needs a signed-in human; not done by this session)
- [ ] Address recorded in `docs/PUBLISHING.md` (during integration)
