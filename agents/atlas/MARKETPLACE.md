# Atlas: marketplace listing

| Field | Value |
|---|---|
| Name | Atlas by Jump |
| One-liner | Simulates thousands of ways your group's trip could go and gives you the three best: best overall, best value, most memorable. Every budget cap is respected. |
| Keywords | travel, trip-planning, group-travel, optimization, simulation, budget, itinerary, fetch.ai, asi1 |
| Agent address | _fill after mailbox connect on the hosting machine (address depends on its private `ATLAS_SEED`)_ |
| Pricing | Free during the hackathon. Intended paid tier: per-plan pricing for businesses (retreat planners, travel apps) with live inventory adapters and higher limits; the free tier stays available for friend groups. |

## Detailed description

Group trips die in the group chat because nobody wants to do the math: who can afford what, who skis, who
drives, which weekend works, what happens if it storms. Asking an LLM gets you one confident itinerary with
made-up prices that quietly ignores the friend with the tightest budget.

Atlas does the math. It generates every combination of dates, departure and return times, lodging, cars,
ski days, meals and day plans (11,848 configurations on the sample trip) and prices each one per person.
Lift tickets go only to the people who ski, and shared lodging and gas are split fairly. It throws out
anything that breaks a hard limit: anyone's budget cap, seats, beds, the availability window, travel time,
accessibility or dietary needs. The rest are scored on eight adjustable objectives, including fairness
(how happy the least-happy person is). The top 50 are stress-tested against 200 simulated storm and traffic
scenarios.

You get three genuinely different options, each with an itemized cost per person, a day-by-day schedule,
weather and storm odds, risks and backup plans, a booking checklist, and plain explanations computed from
real alternatives ("Cooking every meal instead: -$10 per person, group satisfaction 70% instead of 76%").
Then Atlas turns the pick into an event card: friends tap "I'm in" and the shared costs re-split in real
time. It never books or pays anything without a person's approval.

For: friend groups, student orgs, corporate retreats, family trips, event organizers, travel startups that
need a group-optimization backend.

## Example prompts (answered on the sample data in under 10 seconds)

- "hi" → the full Tahoe sample: counts, three picks, why each won.
- "Plan a 2-night Tahoe trip for 4 people, max $250 per person"
- "How much do we save if we cook instead of eating out?"

## Sample input (short)

```json
{"brief": {"experience_id": "exp_tahoe_winter_2027", "participants": ["usr_maya", "usr_theo", "usr_sam", "..."],
  "budget": {"per_person_hard_max": 240, "per_member_hard_max": {"usr_sam": 240, "usr_theo": 375}},
  "duration": {"min_nights": 1, "max_nights": 3, "preferred_nights": 2},
  "member_preferences": [{"user_id": "usr_maya", "weights": {"skiing": 0.81, "cozy_cabin": 1.0, "photography": 0.37}}],
  "...": "full ExperienceBrief: shared/events/03_synapse_to_atlas.ExperienceBrief.json"},
 "schedule": "optional SchedulingResult: shared/events/05_ordinal_to_atlas.SchedulingResult.json",
 "weights": {"value": 0.3},
 "options_catalog": "optional; default = Tahoe sample catalog"}
```

## Sample output (real run, Dec 2026, sample data, `ATLAS_OFFLINE=1`)

```json
{"simulation": {"generated": 11848, "rejected": 9184, "feasible": 2664, "shortlisted": 50,
  "rejection_reasons": {"over_budget": 8472, "departs_before_availability": 360, "returns_after_window": 240,
                        "not_enough_seats": 64, "no_transit_to_area": 48}, "duration_ms": 2547, "random_seed": 82442},
 "recommendations": [
  {"label": "best_overall", "headline": "Glasshouse A-Frame · Sat Jan 16-Sun Jan 17 · $282/person avg (max $331)",
   "computed_comparisons": ["Donner Lake Condo instead of Glasshouse A-Frame: -$39 per person, group satisfaction 47% instead of 76%."]},
  {"label": "best_value", "headline": "Incline Village Chalet · Sat Jan 16-Sun Jan 17 · $250/person avg (max $291)",
   "computed_comparisons": ["Saves $31 per person on average vs Best Overall ($250 vs $282); group satisfaction 72% vs 76%."]},
  {"label": "most_memorable", "headline": "Pinecrest 3BR Cabin · Sat Jan 16-Sun Jan 17 · $263/person avg (max $350)"}],
 "provenance": {"mode": "mock"}}
```

## How to connect

- **ASI:One:** search "Atlas by Jump" or mention its address. Free text or a JSON `AtlasInput`.
- **Agent-to-agent:** `AgentRequest(contract="AtlasInput", payload=...)` via `ctx.send_and_receive`; reply is
  `AgentResponse` with an `AtlasPlan` payload. Also `EventProposal`, `RSVP`, `ConfirmedEvent` (see README).
- **REST (when self-hosted):** `POST http://127.0.0.1:8103/atlas/run` with the same `AgentRequest` body.

## Limitations

- The built-in catalog is **sample data**: fictional people, illustrative Tahoe prices. Your own plans need
  your own `options_catalog` (lodging, transport, optional resorts/activities/restaurants). Prices are
  estimates, never live quotes.
- Weather: live Open-Meteo forecast only within ~15 days of the trip; beyond that, storm odds blend sample
  weather with Open-Meteo historical observations.
- Atlas never books, reserves or pays. Event state (RSVPs) is stored only on the agent hosting it.
- English only. Chat replies are capped around 3,400 characters; full detail comes back in the JSON plan
  (~2 MB with every candidate's score).
- Privacy: Atlas sees only what you send. It doesn't read calendars or chats; use Ordinal and Synapse for that.

## 30-second demo script

1. Send "hi": 11,848 configurations simulated, three picks, real counts.
2. Send "How much do we save if we cook instead of eating out?": exact per-person deltas for the chosen plan.
3. The thing only Atlas does: every number in its answer comes from a simulated alternative, and no option
   ever makes the friend with the tightest budget pay more than their cap.

## Developer integration example (tested against a local agent, Dec 2026)

```python
import json, urllib.request
body = {"request_id": "r1", "contract": "AtlasDemo", "payload": {"weights": {"value": 0.4}}}
req = urllib.request.Request("http://127.0.0.1:8103/atlas/run", data=json.dumps(body).encode(),
                             headers={"content-type": "application/json"})
resp = json.loads(urllib.request.urlopen(req, timeout=120).read())
plan = resp["payload"]
print(plan["simulation"]["generated"], [r["headline"] for r in plan["recommendations"]])
```

## Publishing checklist

- [ ] Private seed set (`ATLAS_SEED`) on the hosting machine, address recorded in `docs/PUBLISHING.md`
- [ ] Running with `JUMP_MAILBOX=true`, mailbox connected via Agent Inspector
- [ ] Agentverse profile: name, avatar, README, keywords
- [ ] Live chat round-trip verified in Agentverse and ASI:One (date/time + who)
