# Atlas: thousands of trips simulated, three worth taking

**Evaluate thousands of possible trip configurations and get the three best options for your group's preferences,
schedule and budget.**

Atlas is a planning engine, not an LLM itinerary. It generates every combination of dates, departure and return
times, lodging, cars, ski days, meals and day plans. Then it filters each person's hard limits (budget caps, seats,
beds, availability, travel time), prices every option per person, and scores the survivors on eight adjustable
objectives. It stress-tests the top 50 against 200 simulated weather and traffic scenarios and returns up to three
genuinely different picks: **Best Overall, Best Value, Most Memorable**. Best Value must cost less than Best
Overall and Most Memorable must be more memorable, so a slot stays empty (with a note saying why) rather than
carry a label it didn't earn. Every number in its explanations comes
from a computed candidate ("Cooking every meal instead: -$10 per person, group satisfaction 70% instead of 76%").

Atlas is one of Jump's four engines (see the [root README](../../README.md)).

## How it works

1. **Generate.** Stage 1 builds logistics skeletons (window × departure × return × lodging × transport);
   cheap hard limits prune here, and each pruned skeleton counts as one rejected configuration. Stage 2
   expands the survivors into resort × ski days × meals × day plan.
2. **Cost per person.** Lodging, gas and rentals are shared; lift tickets go only to the people who ski that
   day; activities only to people who do them. Each person picks activities in order of what they care about,
   skipping anything that would break their own cap. Outdoor plans happen in daylight (by season), evening
   plans (`"time_of_day": "evening"`: dinners, shows) start at 6:30 PM and are shared by the group, and a day is
   only chosen for a plan if everything in it fits that day together. The group's own cars are combined
   (biggest first) before anyone rents.
3. **Filter, then score.** Hard limits first (every member's budget cap, seats, beds, availability window,
   travel time, blackout dates, accessibility, dietary needs). Then preference 25%, value 20%, fairness
   (least-happy member) 15%, logistics 15%, availability 10%, weather 5%, convenience 5%, resilience 5%. All
   adjustable with `weights`.
4. **Stress-test.** Seeded Monte Carlo on the top 50: storms per day, chain control (+45-120 min), traffic
   (+0-60 min), with storm backups applied (photo walk → sledding + cabin night).
5. **Pick and explain.** Up to three picks that differ in lodging and at least one other dimension.
   Explanations diff each pick against its neighbors that differ in exactly one choice (and skip neighbors that
   change nothing).
6. **Commit.** Event card, one-tap RSVP, shared costs re-split among the people who are in, calendar invite.
   Atlas never books or pays: every reservation needs a person's approval.

## Entry points (`src/jump_atlas/core.py`)

- `run(AtlasInput, catalog=None) -> AtlasPlan` and `run_payload(dict)`. Catalog precedence: explicit argument >
  `AtlasInput.options_catalog` > the shared Tahoe sample catalog (illustrative prices, labeled sample).
- `propose_payload(dict) -> EventProposal`, `rsvp_payload(dict, proposal) -> (EventProposal, change)`,
  `confirm_payload(dict, proposal) -> ConfirmedEvent` (with an `.ics` invite). The rules live in `commit.py`:
  shared costs re-split among people who are in, personal costs stay personal, nothing is booked or paid.
- `demo_input()`, `summarize(plan)`, `handle_chat(text)`: the labeled Tahoe sample and a text interface.

Over HTTP, the backend serves this engine through `POST /v1/run` with the contracts `AtlasInput`, `AtlasDemo`, `EventProposal`, `RSVP`, `ConfirmedEvent` (see
`docs/ARCHITECTURE.md`).

## Code map (`src/jump_atlas/`)

`engine.py` (dimensions, costs, constraints, satisfaction) · `search.py` (generation, scoring, Monte Carlo
shortlist) · `simulate.py` · `select.py` · `explain.py` · `itinerary.py` · `planner.py` (builds `AtlasPlan`) ·
`commit.py` (proposal, RSVP, ICS) · `compact.py` (scatterplot points for browsers) · `chat.py` ·
`adapters/weather.py` (Open-Meteo forecast or historical climatology, 3 s timeout, labeled fallback) ·
`baseline.py` (the old day-one heuristic, kept for reference).

The demo UI's offline recording is rebuilt with `python agents/atlas/scripts/export_frontend_sample.py`.

## Tests

`bash scripts/test-all.sh` from the repo root (or `cd agents/atlas && python -m pytest -q tests`). Tests run with
`ATLAS_OFFLINE=1` (set in `tests/conftest.py`) so results are deterministic.

_Data honesty: every response says whether it used live or sample data (`provenance.mode`)._
