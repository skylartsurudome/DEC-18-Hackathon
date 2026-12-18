## 4. Your mission: ATLAS (autonomous experience planning, simulation and optimization)

Atlas turns a group's collective interests (from Synapse) and real availability (from Ordinal) into a realistic,
bookable experience. It must be one of the most technically impressive parts of Jump. Atlas is **not** "ask an LLM
for an itinerary": it is a structured planning and simulation engine that generates and actually evaluates a large
number of configurations, filters hard constraints, scores the survivors with a configurable multi-objective model,
and returns three genuinely different recommendations with computed, explainable trade-offs. Then it turns the
chosen plan into a beautiful event card friends can join in one tap.

You own Atlas end to end: engine, agent, tests, simulation visualization, event card + RSVP, Agentverse listing.

- Owner: **Skylar** · Branch: **`skylar/atlas`** · Port: **8103**
- Input: `AtlasInput` (`brief: ExperienceBrief`, `schedule: SchedulingResult | None`, `weights`, `options_catalog`)
- Output: `AtlasPlan` (`recommendations: [RankedExperience x3]`, `simulation: SimulationResult`, `revision_request`)
- Also produce/accept: `EventProposal`, `RSVP`, `ConfirmedEvent`; send `AvailabilityRevisionRequest` to Ordinal;
  hand `ExperienceMemory`-ready data to Nostalgia after the trip.

Marketplace positioning: **"Evaluate hundreds of possible experience configurations and identify the three best
options for your group's preferences, schedule and budget."** For: travel startups, corporate retreats, group expense
optimization, event organizers, local activity platforms, personal travel assistants, student orgs, family trips.

## 5. Allowed directories

- `agents/atlas/**` (engine in `agents/atlas/src/jump_atlas/`)
- `frontend/src/app/atlas/**`, `frontend/src/components/atlas/**`
Everything else is read-only for you (see section 3). Note: the integrated consumer flow on `/` is integration-phase
work; build your event card as a reusable component in `frontend/src/components/atlas/` so integration can drop it in.

## 6. Required functionality

### A. Experience research
Support (via catalog + adapters): destinations, lodging, transport (owned cars, rentals, transit), driving routes and
times, weather, seasonal availability, opening hours, tickets/lift passes, equipment rentals, restaurants and
groceries, parking, accessibility, dietary needs, group discounts, expense splitting, contingency plans. Optimize for
**one excellent, complete Tahoe demo**, but keep the engine generic (catalog-driven) so a dinner or a city weekend
works by swapping the catalog (`AtlasInput.options_catalog`).

### B. The 100+ simulation engine (essential)
- Generate candidate configurations from the cross product of meaningful dimensions (section 13), prune obviously
  invalid combinations early, and **evaluate every generated candidate**. Report `generated`, `rejected` (with
  reasons), `feasible`, `shortlisted` honestly in `SimulationResult`. When fewer than 100 valid combinations exist,
  report the real number.
- Deterministic cost/constraint/scoring computations in code. Seeded stochastic weather/variance simulations for
  the top-N (resilience). No hundreds of LLM calls: LLM only for extracting preferences from free text, proposing
  candidate *ideas* (optional), and phrasing explanations from computed facts.
- `SimulationResult.scores` must contain every evaluated candidate (for the scatterplot); keep it compact.

### C. Experience scoring
- Hard constraints are filters, applied **before** scoring: each member's hard budget cap
  (`brief.budget.per_member_hard_max`, default `per_person_hard_max`), max travel time, min participants, required
  participants, accessibility, lodging capacity, opening hours, availability window. A high preference score never
  compensates for violating one.
- Default weights (user-adjustable via `AtlasInput.weights`): preference 0.25, value 0.20, fairness 0.15,
  logistics 0.15, availability 0.10, weather 0.05, convenience 0.05, resilience 0.05.

### D. Three final recommendations (genuinely different)
- **Best Overall:** strongest weighted score.
- **Best Value:** best satisfaction per dollar with only a small satisfaction drop; state the computed savings.
- **Most Memorable:** most distinctive (memorability features: unique lodging, signature activity, scenery) that
  still passes every hard constraint.
- Enforce diversity (different lodging AND a different second dimension; feature-set distance threshold).
- Each `RankedExperience`: destination, dates/times, total + per-person + per-member cost, itemized
  `ExpenseBreakdown`, transport, accommodation, day-by-day activity schedule, weather, reservation requirements,
  participant compatibility, trade-offs, risks, backup plans, `why_selected`, `computed_comparisons`, sources +
  freshness (`SourceRef.retrieved_at`, `is_mock`).

### E. Explainable optimization
Every sentence with a number must come from computed candidate data, e.g. "Leaving at 2 PM instead of 6 PM adds no
night and cuts arrival from 9:45 PM to 5:30 PM", "This cabin saves $41 per person but adds 25 minutes of driving",
"+$31 per person, but all 6 friends fit instead of 4". Build explanations by diffing the selected candidate against
its nearest neighbors that differ in one dimension (counterfactuals).

### F. Commitment and bandwagon mechanics
- `EventProposal` from the selected recommendation: title, cover image (catalog image or original artwork), dates,
  location, price per person, attendees with initials/avatars, transport summary, committed count, status.
- RSVP: "I'm In" / "Maybe" / "Can't Make It" / "Suggest Changes" / "View Breakdown" / "Add to Calendar" / "Invite".
  One tap to join. Recalculate shared costs as people commit (shared lodging/rental/fuel split among `in`), and show
  the real per-person change ("Leo joined: everyone saves $14").
- Show who truly confirmed. **No fake urgency, no fabricated participation, no false social proof.**
- REST: add `POST /atlas/rsvp` (body `AgentRequest` with an `RSVP` payload + `EventProposal`) or handle a
  `contract="RSVP"` entry in `HANDLERS`; keep state in `ctx.storage` keyed by `event_id`.
- Add to Calendar: generate an `.ics` string (`ConfirmedEvent.calendar_ics`).

### G. Execution and contingency
Shared itinerary, optional responsibilities (driver, groceries, playlist), individual expense split, replanning on
cancellation (re-run with updated participants), weather backup activities (storm day -> sledding + cabin night),
reservation links. **Real purchases, payments and binding reservations require explicit human approval: never
automate them.**

## 7. Recommended architecture

```
agents/atlas/src/jump_atlas/
  core.py           entry points (keep run/run_payload/demo_input/summarize/handle_chat)
  baseline.py       keep as reference; core should call the new engine
  catalog.py        load + validate catalog (fixture or AtlasInput.options_catalog); adapters merge live data
  adapters/         weather.py (Open-Meteo, no key, live forecast w/ fixture fallback), routing.py, places.py,
                    external_agents.py (marketplace agents via uAgents, timeouts, fallbacks)
  dimensions.py     windows x depart/return variants x lodging x transport x activity plans x meal strategy
  generate.py       lazy candidate generator with early pruning + counters
  cost.py           itemized costs, per-member shares (who does which activity), fuel, rentals, parking
  itinerary.py      deterministic day-by-day schedule builder (respects hours, travel, weather, sleep)
  constraints.py    hard filters with reasons
  score.py          normalized components + weights
  simulate.py       seeded Monte Carlo (weather/chain control/traffic) for top-N -> resilience
  select.py         best overall / value / memorable + diversity
  explain.py        counterfactual diffs -> facts -> sentences (LLM optional phrasing)
  commit.py         EventProposal, RSVP state machine, cost recalculation, ICS
```

## 8. Implementation stages

1. **Orient (30-45 min):** read the repo, run tests, run the agent, `python scripts/pipeline_offline.py`, read
   `shared/fixtures/tahoe/catalog.json`, the baseline and `shared/events/03_*` and `05_*`.
2. **Engine v1:** dimensions + generator + cost + constraints + score + select with diversity. Target: 1,000-10,000
   evaluated candidates in < 2 s for Tahoe. Replace the baseline in `core.run`. Contract tests green.
3. **Publish MVP:** chat handler explains the three picks and the simulation counts; mailbox; live verification;
   MARKETPLACE v1.
4. **Itinerary + explanations:** day-by-day schedules, counterfactual comparisons, risks, backups.
5. **Live data:** Open-Meteo weather adapter (real forecast for the trip dates when in range; otherwise
   climatology/fixture, labeled), external marketplace agents (restaurants/transport/weather) with fallbacks.
6. **Simulation + resilience:** seeded Monte Carlo for top 50; Ordinal revision loop when nothing is feasible.
7. **Commitment:** EventProposal + RSVP + recalculation + ICS.
8. **UI:** simulation visualization + three option cards + event card (section 15).
9. **Polish + handoff.**

## 9. Required integrations

- **Must:** consume `ExperienceBrief` and `SchedulingResult`; send `AvailabilityRevisionRequest` to Ordinal with
  `jump_shared.runtime.call_agent(ctx, "ordinal", pack_request("AvailabilityRevisionRequest", ...))` when no window
  is feasible (and handle Ordinal being down); produce the event card data.
- **Should:** live weather (Open-Meteo `https://api.open-meteo.com/v1/forecast`, verify params; 3 s timeout).
- **Hackathon requirement:** Atlas is the natural home for **2+ external marketplace agents from different
  creators** (weather, restaurants, transport pricing, lodging, location intelligence). Find them on Agentverse,
  call them over uAgents with timeouts, let their output genuinely change candidates or scores, label them as
  sources, and record creator + listing + contribution in your handoff notes for `docs/EXTERNAL_AGENTS.md`.
- Never let an external integration block the demo: fixture fallback, `is_mock=True`.

## 10. Input and output schemas

Source of truth: `shared/jump_shared/contracts.py`. Schemas: `shared/contracts/AtlasInput.schema.json`,
`AtlasPlan.schema.json`, `EventProposal.schema.json`, `RSVP.schema.json`. Example output:
`shared/events/06_atlas_output.AtlasPlan.json` (scores truncated in that example file only).

What you read from the brief: `participants`, `member_preferences[*].weights` (canonical keys `skiing`,
`cozy_cabin`, `photography`, `food`, `sledding`, ...), `budget.per_member_hard_max`/`per_person_hard_max`,
`duration`, `hard_constraints`, `destination_candidates`, `preferred_dates`. From the schedule: `windows`
(start/end/participants_available/feasibility_score/travel buffers). Without a schedule: derive windows from
`preferred_dates` + `duration` and say so in `provenance.notes`.

`ExperienceCandidate.features` holds raw computed features (used for diversity and explanations).
`CandidateScore.components` holds normalized components; `cost_per_person` = the **maximum** member share (the binding
budget number); `ExpenseBreakdown.per_person` = average. Be explicit in the UI about which one you show.

## 11. Coordination with other agents

- **Synapse (Skylar's other session):** your upstream. If you need a new preference key, read it defensively
  (`weights.get(key, 0)`) and tell the human so Synapse emits it.
- **Ordinal (Jared):** your upstream for windows; you call it back with `AvailabilityRevisionRequest`.
- **Nostalgia (Jared):** downstream after the trip; your `ConfirmedEvent`/plan becomes `ExperienceMemory.planned_itinerary`
  (the "expectations" in Expectations vs Reality). Keep itinerary `ActivitySlot`s well named.
- **Conductor:** calls you with `AtlasInput(brief, schedule)`; keep latency < 10 s.

## 12. Example data (Tahoe catalog, illustrative)

Origin Berkeley. 8 lodgings (Meyers Budget Cabin $189/night, Pinecrest 3BR $249, Glasshouse A-Frame $395 (the
August TikTok, memorability 0.95), Zephyr Cove Lakefront $610, hostel $168, ...), 6 resorts with advance lift
prices ($79-$179) + rentals, 10 activities (Emerald Bay sunrise, snowshoe, sledding, gondola, snowmobile $189, cabin
night...), restaurants, groceries $14/person/day, Theo's Outback (5 seats, 28 mpg), rentals (compact $89/day,
minivan $129, 7-seat SUV $142), gas $4.89/gal, 190 miles one way south / 185 north, chain-control risk on Jan 16,
mock weather (storm Sat Jan 16, bluebird Sun Jan 17).
Budgets: Sam hard cap $240 (strictest), Priya $260, Leo $280, Maya $350, Jordan $350, Theo $375.
The baseline today: 864 generated, 740 rejected (432 resort-area mismatch, 308 over budget), 124 feasible. Your
engine should do better: richer dimensions (depart/return times, ski days, per-person activity choice, meals),
per-member activity participation (non-skiers don't pay lift tickets), and a resilience simulation.

## 13. Specific algorithms

**Dimensions (Tahoe):** window (Ordinal top 3) x departure time {14:00, 16:00, 18:00} x return time {13:00, 15:00,
18:00} x lodging (8) x transport plan {own car + compact, own car + minivan, 7-seat SUV, own car + transit for 1}
x resort (same area as lodging, or none) x activity plan {ski day 1, ski day 2, ski both, no ski} x non-skier plan
{snowshoe+photo, sledding+cabin, gondola} x meals {groceries, mixed, restaurants}. Prune early: capacity, seats,
resort-area mismatch, departure before a participant's availability start (e.g. Leo works until 2 PM Fridays ->
14:00 departure is infeasible for him unless he drives separately). Count everything you generate, including
pruned ones, under explicit `rejection_reasons`.

**Costs:** lodging = nightly x nights + fees (split among participants); fuel = Σ cars (round-trip miles / mpg x
gas price) split among riders; rentals per day; lift + rental only for members who ski on that day; activities per
participant; meals by strategy; parking per day per car. Per-member share -> hard cap check.

**Satisfaction:** for member i, `s_i = σ(Σ_k w_ik · f_k(candidate, i))` where w = Synapse weights and f_k are feature
matches (does i get skiing? cozy cabin features? photo spots near sunrise/sunset? preferred food?), with
diminishing returns, then normalize to [0,1]. Fairness = min_i s_i (or 10th percentile for big groups).

**Value:** `mean_i s_i / normalized max share` (min-max over feasible set). Logistics: drive time, arrival hour,
number of cars, chain-control risk. Availability: share of participants available. Weather: expected suitability of
weather-sensitive activities on their days. Convenience: arrival before 9 PM, fewer handoffs. Resilience: from the
Monte Carlo.

**Monte Carlo (top 50 only, seeded):** 200 draws per candidate of {snowfall/storm on each day, chain control
(+45-120 min), traffic variance (+0-60 min)}. Apply the backup plan when a weather-sensitive activity fails (storm
-> sledding + cabin night). Resilience = mean satisfaction under draws / baseline satisfaction. Report the seed.

**Selection with diversity:** Best Overall = argmax score. Best Value = argmax value among candidates with
satisfaction >= 0.85 x best's satisfaction and distance(best) >= 0.35. Most Memorable = argmax memorability
(lodging memorability, signature activities, scenery) among feasible candidates with satisfaction >= 0.75 x best's
and distance to both >= 0.35. Distance = Jaccard distance over {lodging, transport plan, window, resort, activity plan,
meal strategy}. If no candidate satisfies a slot, say so honestly and relax the threshold step by step (record it).

**Counterfactual explanations:** for the selected candidate c, find neighbors c' that differ in exactly one
dimension; compute deltas (cost per person, drive minutes, arrival time, nights, satisfaction, participants);
keep the 3 most informative (largest |delta| normalized). Render as facts -> sentences.

**RSVP recalculation:** shared costs re-split among `status="in"`; personal costs unchanged; emit the per-person delta
for each new commitment; never show a number that isn't recomputed from the breakdown.

## 14. Error handling

- No feasible candidates: return `AtlasPlan` with empty recommendations, full `SimulationResult`, a
  `revision_request`, and a chat reply explaining the binding constraint ("Every option exceeds Sam's $240 cap by at
  least $18 because..."). Try the Ordinal revision loop once.
- Missing schedule: derive windows, note it. Missing weights: neutral 0. Catalog validation errors: helpful message.
- External calls: 3 s timeout, fallback, `SourceRef(is_mock=True)`.
- Engine runs in `asyncio.to_thread` (already wired) and must finish under the 120 s structured timeout; target < 5 s.
- Never invent prices: catalog/adapter values only, labeled illustrative when from the fixture.

## 15. Standalone user interface (`frontend/src/app/atlas`)

This is the "technical wow" scene. Build:
1. **Simulation view:** a live-feeling but honest replay of the real `SimulationResult`: candidate dots streaming
   into a cost-per-person (x) vs satisfaction (y) scatterplot, rejected ones fading out by reason (color legend with
   real counts), the feasible frontier, the three winners popping out. Label: "Evaluated N configurations in X ms.
   Visualization replays the actual results." Counters show the real generated/rejected/feasible/shortlisted.
2. **Three option cards:** Best Overall / Best Value / Most Memorable with big price, dates, lodging photo/art,
   who's in, computed comparisons, "View Breakdown" (itemized table) and trade-offs.
3. **Event card** (reusable component in `frontend/src/components/atlas/EventCard.tsx`): cover, title, dates,
   location, price, avatars, committed count, transport line, buttons; tapping "I'm In" for sample friends animates
   commitment and the recomputed price.
4. Weight sliders (optional): re-run Atlas via `POST /api/agents/atlas` and show ranking changes.
Mobile-first, Jump identity (dark base, #FF5A36 accent, bold type, `motion`). "Sample data" badges where relevant.
Read `frontend/AGENTS.md` first (Next.js 16).

## 19. Testing and validation

- Keep `tests/test_contract.py` green (it checks counts consistency, distinct labels, per-member hard caps).
- Add: `test_costs.py` (hand-computed cost for one candidate), `test_constraints.py` (each hard constraint rejects
  with the right reason; preference can't override), `test_select.py` (three distinct picks; diversity; honest
  thresholds), `test_explain.py` (every number in explanations appears in candidate data), `test_rsvp.py` (cost
  re-split as people join/leave), `test_determinism.py` (same seed -> same result), performance test (< 5 s).
- `python scripts/pipeline_offline.py` and `bash scripts/run-demo.sh --once` still succeed.

## 20. Definition of done

- [ ] New engine in `core.run`: >= 1,000 real evaluated candidates for Tahoe, honest counters, < 5 s.
- [ ] Hard constraints enforced per member; three genuinely different recommendations with computed comparisons.
- [ ] Itineraries, risks, backups, reservation requirements, sources with freshness.
- [ ] Ordinal revision loop works (or degrades gracefully).
- [ ] EventProposal + RSVP + recalculation + ICS working via REST.
- [ ] At least one live data source (weather) and external marketplace agent(s) integrated with fallbacks and logged.
- [ ] Published: mailbox connected, live round-trip verified, address recorded; MARKETPLACE.md complete.
- [ ] `/atlas` simulation view + option cards + event card demo-ready.

## 21. Hackathon demonstration (your scene: ~45 s + commitment 25 s)

"Atlas doesn't write an itinerary. It runs the trip hundreds of ways." Show the real counters and scatter, then the
three cards, quoting only the real computed comparisons (e.g. "Best Value saves $<computed> per person by
<computed reason>; Most Memorable is <lodging> from <the inspiration it came from>, still under every cap"). Then the event card: friends tap "I'm In", the
per-person price drops as real costs re-split. "It made it out of the group chat."

## 23. Fallback strategies

- No schedule from Ordinal: derive windows; say so.
- External agents/APIs down: fixture data, labeled.
- UI time crunch: static scatter of the real data + three cards + event card without sliders.
- Performance issues: cap dimensions, keep honest counts.
