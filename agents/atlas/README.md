# Atlas by Jump

![tag:jump](https://img.shields.io/badge/jump-FF5A36)
![tag:travel](https://img.shields.io/badge/travel-FF5A36)
![tag:trip-planning](https://img.shields.io/badge/trip--planning-FF5A36)
![tag:optimization](https://img.shields.io/badge/optimization-FF5A36)
![tag:simulation](https://img.shields.io/badge/simulation-FF5A36)
![tag:group-travel](https://img.shields.io/badge/group--travel-FF5A36)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

**Evaluate thousands of possible trip configurations and get the three best options for your group's preferences, schedule and budget.**

Atlas is a planning engine, not an LLM itinerary. It generates every combination of dates, departure and
return times, lodging, cars, ski days, meals and day plans; filters each person's hard limits (budget caps,
seats, beds, availability, travel time); prices every option per person; scores the survivors on eight
adjustable objectives; stress-tests the top 50 against 200 simulated weather and traffic scenarios; and
returns three genuinely different picks: **Best Overall, Best Value, Most Memorable**. Every number in its
explanations comes from a computed candidate ("Cooking every meal instead: -$10 per person, group
satisfaction 70% instead of 76%").

Atlas is one of the four agents behind [Jump](../../README.md) ("make it out of the group chat") and works on
its own. Built on Fetch.ai uAgents with the Agent Chat Protocol.

## Try it in 30 seconds

Say "hi". Atlas plans a sample trip: six fictional Berkeley students going to Lake Tahoe, with illustrative
prices. You'll see the simulation counts, the three picks, and why each one won.

Prompts that work on the sample data:
- "Plan a 2-night Tahoe trip for 4 people, max $250 per person"
- "How much do we save if we cook instead of eating out?"
- "We're on a tight budget, what's the best value?"
- "Which plan holds up best if there's a storm?"

To plan your own trip, send an `AtlasInput` JSON object (schema below).

## What a reply looks like (real run, sample data)

> I simulated **11,848 trip configurations** in 2.5 s: 9,184 rejected, 2,664 feasible, top 50 stress-tested
> with weather/traffic Monte Carlo (seed 82442).
>
> **Best Overall: Glasshouse A-Frame**, Sat Jan 16 → Sun Jan 17, **$282/person avg** (highest share $331)
> - Donner Lake Condo instead of Glasshouse A-Frame: -$39 per person, group satisfaction 47% instead of 76%.
>
> **Best Value: Incline Village Chalet**, **$250/person avg**
> - Saves $31 per person on average vs Best Overall ($250 vs $282); group satisfaction 72% vs 76%.

## Use it from your agent

```python
from uagents import Model
class AgentRequest(Model):          # same shape as jump_shared.envelope.AgentRequest
    request_id: str
    contract: str
    payload: dict
    experience_id: str | None = None
class AgentResponse(Model):
    request_id: str
    contract: str
    ok: bool
    payload: dict = {}
    error: str | None = None
    is_mock: bool = False

reply, status = await ctx.send_and_receive(
    "<ATLAS_AGENT_ADDRESS>", AgentRequest(request_id="r1", contract="AtlasInput", payload=my_atlas_input),
    response_type=AgentResponse, timeout=60)
plan = reply.payload   # AtlasPlan: recommendations[3], simulation{generated, rejected, feasible, scores[...]}
```

Contracts Atlas accepts (`AgentRequest.contract`), over the agent protocol or `POST http://127.0.0.1:8103/atlas/run`:

| contract | payload | returns |
|---|---|---|
| `AtlasInput` | `{brief, schedule?, weights?, options_catalog?}` | `AtlasPlan` |
| `AtlasDemo` | `{weights?}` | `AtlasPlan` on the labeled Tahoe sample |
| `EventProposal` | `{plan: AtlasPlan, label?}` | `EventProposal` (event card data) |
| `RSVP` | `{event_id, user_id, status: in/maybe/out}` (+ `proposal` if the event is new to this agent) | updated `EventProposal`, costs re-split |
| `ConfirmedEvent` | `{event_id}` | `ConfirmedEvent` with an `.ics` calendar invite |

Schemas: `shared/contracts/AtlasInput.schema.json` → `AtlasPlan.schema.json`. Examples: `shared/events/`.
Swap `options_catalog` to plan anything with lodging + transport (a city weekend, a retreat); the engine is
catalog-driven, and Tahoe is just the sample.

Good for: travel startups, corporate retreats, student orgs, family trips, event organizers, group expense
optimization.

## How it works

1. **Generate.** Stage 1 builds logistics skeletons (window × departure × return × lodging × transport);
   cheap hard limits prune here, and each pruned skeleton counts as one rejected configuration. Stage 2
   expands the survivors into resort × ski days × meals × day plan.
2. **Cost per person.** Lodging, gas and rentals are shared; lift tickets go only to the people who ski that
   day; activities only to people who do them. Each person picks activities in order of what they care about,
   skipping anything that would break their own cap.
3. **Filter, then score.** Hard limits first (every member's budget cap, seats, beds, availability window,
   travel time, blackout dates, accessibility, dietary needs). Then preference 25%, value 20%, fairness
   (least-happy member) 15%, logistics 15%, availability 10%, weather 5%, convenience 5%, resilience 5%. All
   adjustable with `weights`.
4. **Stress-test.** Seeded Monte Carlo on the top 50: storms per day, chain control (+45-120 min), traffic
   (+0-60 min), with storm backups applied (photo walk → sledding + cabin night).
5. **Pick and explain.** Three picks that differ in lodging and at least one other dimension. Explanations
   diff each pick against its neighbors that differ in exactly one choice.
6. **Commit.** Event card, one-tap RSVP, shared costs re-split among the people who are in, calendar invite.
   Atlas never books or pays: every reservation needs a person's approval.

## Status

| Capability | State |
|---|---|
| Simulation engine (11,848 configurations on the sample, ~2.5 s) | working, 33 tests |
| Chat protocol, structured protocol, REST | working locally (`chat_test.py atlas "hi"` verified) |
| Event card, RSVP re-split, `.ics` | working via REST and the `/atlas` page |
| Weather | Open-Meteo forecast when the trip is ≤ 15 days out; otherwise sample weather + Open-Meteo archive climatology (real observations) for storm odds |
| Ordinal revision loop | Atlas sends `AvailabilityRevisionRequest`; Ordinal doesn't accept it yet (see `CHANGES_NEEDED.md`), so Atlas explains the binding constraint instead |
| External marketplace agents | adapter built and tested offline; no live round-trip verified yet |
| Agentverse mailbox / ASI:One | **not yet verified** |

_Data honesty: every response says whether it used live data or sample data (`provenance.mode`)._

## Developer notes

- Owner: Skylar · port 8103 · master prompt `prompts/SKYLAR_ATLAS.md`
- Run: `bash scripts/run-agent.sh atlas` · Test: `bash scripts/test-all.sh atlas` · Chat: `python scripts/chat_test.py atlas "hi"`
- Code (`src/jump_atlas/`): `engine.py` (dimensions, costs, constraints, satisfaction), `search.py` (generation,
  scoring, Monte Carlo shortlist), `simulate.py`, `select.py`, `explain.py`, `itinerary.py`, `planner.py`
  (builds `AtlasPlan`), `commit.py` (proposal, RSVP, ICS), `chat.py`, `adapters/weather.py`,
  `adapters/external_agents.py`. `baseline.py` is the old day-one heuristic, kept for reference.
- UI: `frontend/src/app/atlas/` (page + `/atlas/api` bridge + `recorded-run.json`),
  `frontend/src/components/atlas/` (`EventCard.tsx` is reusable for the consumer flow).
- Tests run with `ATLAS_OFFLINE=1` (set in `tests/conftest.py`) so results are deterministic.

## Handoff notes

**What's real:** the engine and every number it produces; the per-member cost model and hard caps; the Monte
Carlo (seeded, reproducible); counterfactual explanations; RSVP re-split and the `.ics` invite; Open-Meteo
weather (archive climatology for storm odds on the Jan 2027 sample dates; the trip is beyond the forecast
horizon). Verified Dec 18-19 2026 in this session: 33 Atlas tests + 16 shared tests green,
`scripts/pipeline_offline.py` green, `scripts/run-demo.sh --once` green (Atlas hop ok in 6.6 s over uAgents),
REST plan → propose → RSVP ×3 → confirm round trip, chat protocol "hi" via `chat_test.py`, `/atlas` page
built (`next build`) and exercised with Playwright on desktop and mobile.

**What's sample/mocked:** the Tahoe catalog (listings, lift prices, rentals, restaurants) and the daily
weather summaries are illustrative fixtures; people are fictional. The UI labels both.

**Demo in 30 seconds:** `bash scripts/run-agent.sh atlas`, then `cd frontend && npm run dev`, open `/atlas`.
The scatter replays the real run (11,848 dots). Tap the three orange winners, show "Why Atlas picked it", press
"Send to the group chat", tap "I'm in" for a few friends, and watch the average share drop as shared costs
re-split. Without the agent running, the page shows a recorded real run, labeled as recorded.

**Known issues / next steps**
- Publishing is not done: needs the human (mailbox connect in Agent Inspector, then a live ASI:One round-trip).
  Use a seed generated on the machine that will host the agent: seeds created in a cloud sandbox vanish with it.
- With the sample's tight caps, all three picks land on the Sat-Sun 1-night window (cheaper, so more people
  stay under their caps). The Fri-Sun 2-night window is feasible but scores lower.
- Most Memorable can't reuse Best Overall's lodging (diversity rule). When Best Overall already has the most
  memorable lodging, the text says so instead of claiming a higher score.
- `AtlasPlan` with all scores is ~2.3 MB (under uAgents' 10 MB limit); the `/atlas/api` bridge compacts it for browsers.
- Agent state (event RSVPs) lives in uAgents storage (`agent1…_data.json`, gitignored); delete it to reset a demo.
- External agents: set `ATLAS_EXTERNAL_AGENTS="weather=<address>|<creator>"`. Candidates found on Agentverse
  are listed in `adapters/external_agents.py`; add a row to `docs/EXTERNAL_AGENTS.md` only after a verified call.
