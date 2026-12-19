# Jump Plan 2: Real-Group Flow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Real friend groups can use Jump end to end at one link:
- start a plan
- friends join and answer in about 30 seconds
- the organizer adds places
- three options appear
- friends tap "I'm in" and costs re-split
- a calendar invite
- photos and messages become a recap

**Architecture:** Builds on Plan 1's FastAPI backend (`backend/jump_api`). The backend gains:
- a SQLAlchemy database (SQLite locally, Supabase Postgres in production)
- token-based identity with no accounts
- an orchestration layer that maps friends' answers into the four engines' existing contracts
- a media store for photos

Next.js gets a product landing page, `/new`, the plan page `/p/[id]` and a catch-all proxy `/api/v1/*` to the
backend. Existing components (`OptionPanel`, `EventCard`, `SimulationReplay`, Nostalgia's story player) are reused.

**Tech Stack:** FastAPI, SQLAlchemy ≥ 2.0.37, psycopg 3, python-multipart, Pillow; Next.js 16 / React 19; Supabase
(Postgres + Storage) and Vercel for hosting (deploy only with Skylar's go-ahead).

**Spec:** `docs/superpowers/specs/2026-12-19-jump-startup-design.md` (requires Plan 1 complete:
`docs/superpowers/plans/2026-12-19-jump-plan-1-consolidate.md`)

## Global Constraints

- Anti-goals:
  - never show a number Jump made up (prices come from the organizer or from computed math, and sample data
    stays labeled)
  - never expose a friend's budget, calendar details or chat lines to the group
  - no fake urgency or social proof
  - a plan link must not let anyone answer or RSVP as someone else
  - no unbounded costs from anonymous traffic
- Privacy:
  - budgets are visible only to their owner; others see only "fits everyone's budget"
  - pasted chat text is used to pre-fill answers and is not stored
  - photos are private to the plan
  - organizers can delete a plan and everything in it
- Identity without accounts:
  - joining gives a private token stored on the device; only that token can change your answers or RSVP
  - plan IDs are long and random (`secrets.token_urlsafe(16)`)
  - organizer powers come from the organizer participant's own token (one token per person; role on the row)
- Public-site basics:
  - rate limits and input size caps
  - upload type/size limits (JPEG/PNG/WebP, ≤ 10 MB)
  - privacy and terms pages
  - server-side keys only; the browser never sees `DATABASE_URL`, Supabase keys or `ANTHROPIC_API_KEY`
- No invented prices:
  - there are no built-in destination price packs in this version; the Tahoe catalog stays demo-only because
    its prices were invented for the demo
  - lodging, activities and rentals come from the organizer
  - gas is included only when the organizer sets a gas price
  - unknown weather shows as unknown, not as made-up storm odds
- Open-Meteo's free API is non-commercial: production runs with `ATLAS_OFFLINE=1` until a paid plan or another
  provider is chosen.
- Deploying publicly (creating the Supabase project, the Vercel project, setting secrets) is a separate step that
  needs Skylar's explicit go-ahead.

## Review Focus

- **Lost token / second device:** a friend opens the link on a new phone and joins again, so a duplicate
  appears. Expected: the organizer can remove the stale person. Pinned in Task 4
  (`test_organizer_removes_participant`).
- **Same names:** two friends named Sam. Expected: the second becomes "Sam 2" so explanations stay unambiguous.
  Pinned in Task 3 (`test_duplicate_names_are_numbered`).
- **Planning before everyone answers:** expected that the options say who isn't counted ("3 of 5 answered: Leo
  and Priya aren't in these numbers"). Pinned in Task 5 (`test_unanswered_people_are_named`).
- **No place sleeps everyone:** expected a plain reason ("No place on the list sleeps all 6 of you"), not an empty
  screen. Pinned in Task 5 (`test_capacity_blocker_is_explained`).
- **Timezones:** an organizer in New York picks Fri–Sun, and the windows must be New York times, not off by
  hours or a day. Pinned in Task 5 (`test_plan_timezone_is_used`).

---

### Task 1: Atlas for real plans (private budgets, generic activities, no invented numbers)

**Files:**
- Modify: `shared/jump_shared/contracts.py` (`AtlasInput` gains `hide_budgets: bool = False` and
  `names: dict[str, str] = {}`; `CONTRACT_VERSION = "1.1.0"`), `shared/contracts/*.schema.json` (via
  `python scripts/export_schemas.py`)
- Modify: `agents/atlas/src/jump_atlas/{engine,explain,planner,catalog,people}.py`, `adapters/weather.py`
- Test: `agents/atlas/tests/test_real_plans.py`

**Interfaces:**
- Produces:
  - `RunContext.names` uses `inp.names` when given, else falls back to `people.display_names`.
  - `catalog.load` no longer defaults `gas_price_per_gallon`. With `None`, there's no fuel expense item and the
    plan notes "Gas isn't included: no gas price was set."
  - `weather._prior_from_day(None)` returns `0.0`, and days without data say "No forecast available"
    (no storm odds).
- Day plans: when the catalog has activities that the photo/cozy patterns don't cover, `RunContext._day_plans`
  adds one `DayPlan` per remaining activity (id `act:<activity id>`, label = activity name), with at most 4 plans
  in total. A person's satisfaction counts an activity's `tags` (the interest key) through the existing generic
  preference matching.
- With `hide_budgets=True`, no text names a cap or a margin to a cap:
  - `budget_fact` → "Fits everyone's budget."
  - over-budget counterfactual → "{alt} instead of {cur} would put someone over their budget."
  - `binding_constraint` → "Every option is over at least one person's budget."
  - the planner's "within $X of their cap" risk is dropped.

- [ ] **Step 1: Write the failing tests** in `test_real_plans.py`

```python
def real_input(**over):  # builds an AtlasInput from a small catalog: 2 places, 1 rental, 2 activities with interest
    ...                   # tags ("hiking", "food"), no resorts/restaurants/weather, no gas price, names={"p_a": "Ana", ...}

def test_hidden_budgets_never_appear_in_text():
    plan = core.run(real_input(hide_budgets=True))           # caps 333.33 / 444.44 / 555.55
    text = json.dumps([r.model_dump(mode="json") for r in plan.recommendations]) + json.dumps(plan.provenance.notes)
    for cap in ("$333", "$444", "$555"):
        assert cap not in text
    assert not re.search(r"(?i)\bcap\b", text)

def test_names_come_from_input():   # risks/comparisons mention "Ana", never "P A"
def test_generic_activities_become_day_plans():  # some candidate key[7] starts with "act:"; hiking fan's satisfaction higher with it
def test_no_gas_price_means_no_fuel_item():      # no ExpenseItem.category == "fuel"; note present
def test_unknown_weather_has_no_storm_odds():    # every WeatherSummary.summary contains "No forecast" and no "%"
def test_tahoe_demo_unchanged():                 # core.run(core.demo_input()) still has 3 picks, generated >= 1000
```

- [ ] **Step 2: Run them to verify they fail**

Run: `cd agents/atlas && python -m pytest -q tests/test_real_plans.py`
Expected: FAIL (`AtlasInput` has no `hide_budgets`).

- [ ] **Step 3: Add the contract fields, bump the version and export the schemas**

Run: `python scripts/export_schemas.py`.

- [ ] **Step 4: Implement the engine changes per the Interfaces block**

- [ ] **Step 5: Run the Atlas suite and the shared suite**

Run: `(cd agents/atlas && python -m pytest -q tests) && python -m pytest -q shared/tests`
Expected: PASS.

- [ ] **Step 6: Commit** — `git commit -m "Atlas: private budgets, organizer activities, no invented gas or weather numbers"`

---

### Task 2: Database layer

**Files:**
- Create: `backend/jump_api/db.py`, `backend/jump_api/models.py`, `backend/tests/test_db.py`
- Modify: `pyproject.toml` (add `sqlalchemy>=2.0.37,<3`, `psycopg[binary]>=3.2,<4`, `python-multipart>=0.0.9`)

**Interfaces:**
- Produces: `db.make_engine(url: str | None = None) -> Engine`
  - URL comes from `$DATABASE_URL`, default `sqlite:///./.jump-data/jump.db`
  - SQLite gets `check_same_thread=False`; `sqlite://` (in-memory) uses `StaticPool`
  - Postgres uses `NullPool` and `connect_args={"prepare_threshold": None}` (Supabase transaction pooler)
- Also: `db.init_db(engine) -> None` (`create_all`) and `db.SessionFactory = sessionmaker(...)`. A FastAPI dependency
  `db.get_session() -> Iterator[Session]` commits on success and rolls back on error. The CLI
  `python -m jump_api.db init` runs `init_db(make_engine())`.
- Produces: SQLAlchemy models in `models.py` (all IDs `str(32)` primary keys from `security.new_id()`, all times UTC):
  - `Plan`:
    - `id`, `created_at`, `updated_at`
    - `title(120)`, `idea(500)`, `destination(120)?`, `origin(120)?`
    - `date_start: date`, `date_end: date`, `tz(64)` (default `"America/Los_Angeles"`)
    - `nights_min`, `nights_max`, `gas_price: float?`
    - `status(16)` default `"collecting"` (collecting|planned|proposed|confirmed|done)
    - JSON: `chat_suggestions` (default `{}`), `brief?`, `schedule?`, `results?`, `proposal?`, `recap?`
  - `Participant`:
    - `id`, `plan_id` FK cascade, `name(60)`, `role(12)` (organizer|member), `token_hash(64)` unique
    - `interests` JSON `{}`, `budget_max: float?`, `unavailable` JSON `[]`, `unavailable_text(500)?`
    - `car_seats: int?`, `answered_at?`, `created_at`
  - `Place`: `id`, `plan_id`, `name(120)`, `url(500)?`, `price_per_night`, `fees`, `sleeps`, `bedrooms?`,
    `drive_hours`, `distance_miles?`, `features` JSON `[]`, `created_at`
  - `Activity`: `id`, `plan_id`, `name(120)`, `price_per_person`, `interest(32)`, `hours`, `weather_sensitive`,
    `created_at`
  - `Rental`: `id`, `plan_id`, `name(120)`, `seats`, `price_per_day`, `mpg?`, `created_at`
  - `Memory`: `id`, `plan_id`, `participant_id` FK, `kind(8)` (photo|text), `text(500)?`, `media_key(200)?`,
    `content_type(40)?`, `created_at`
  - `RateEvent`: `id` int autoincrement, `bucket(32)`, `key(128)`, `at`, with an index on `(bucket, key, at)`
- Relationships from `Plan` to every child use `cascade="all, delete-orphan"`.

- [ ] **Step 1: Write the failing tests** — `test_roundtrip_plan_with_children` (create a plan + one of each child,
  reload, fields equal) and `test_deleting_plan_deletes_children` (`session.delete(plan)`, so the child counts are 0),
  both on `make_engine("sqlite://")`.
- [ ] **Step 2: Run them to verify they fail** — `python -m pytest -q backend/tests/test_db.py` → FAIL (no module).
- [ ] **Step 3: Implement `db.py` and `models.py`**, add the dependencies, run `pip install -e ".[dev,anthropic]"`.
- [ ] **Step 4: Run the tests** — PASS; also `python -m jump_api.db init` creates `.jump-data/jump.db`.
- [ ] **Step 5: Commit** — `git commit -m "Backend database models (SQLite locally, Postgres in production)"`

---

### Task 3: Plans, joining and privacy-safe views

**Files:**
- Create: `backend/jump_api/security.py`, `backend/jump_api/plans.py` (router), `backend/jump_api/views.py`,
  `backend/jump_api/schemas.py`, `backend/tests/test_plans.py`
- Modify: `backend/jump_api/app.py` (include the router; `create_app(store=None, engine=None)`)

**Interfaces:**
- Produces: `security.new_id() -> str` (`token_urlsafe(16)`), `security.new_token() -> str` (`token_urlsafe(32)`),
  `security.hash_token(t: str) -> str` (sha256 hex), and the dependency
  `security.current_participant(plan_id, x_jump_token: Header) -> Participant | None`.
- Also `security.require_participant(...) -> Participant` (401 without a token; 403 when the token belongs to
  another plan) and `security.require_organizer(...) -> Participant` (403 for members).
- HTTP (all JSON; request models in `schemas.py` with the caps below):
  - `GET /v1/interests` returns `[{"key", "label"}]` from `jump_synapse.lexicon.OPTIONS` where `component` is true.
  - `POST /v1/plans` takes:
    - `{organizer_name 1-60, idea 1-500, date_start, date_end}`
    - optional `chat_text ≤ 100_000` and `origin ≤ 120`
    - `nights_min 1-14` (default 1), `nights_max 1-14` (default 3)
    - `tz` (valid IANA, default `America/Los_Angeles`)

    It returns 201 `{plan_id, participant_id, token}`. Rules: `date_end ≥ date_start`, the span is ≤ 120 days,
    and `date_start` isn't before yesterday. When `chat_text` is given, call
    `jump_synapse.parsing.parse_chat(text) -> (GroupProfile, messages)`, then
    `jump_synapse.core.run(SynapseInput(group=..., messages=...))`. From the brief, keep only
    `member_preferences[*].weights` mapped to each member's display name in `plan.chat_suggestions`
    (`{lowercased first name: {"name", "interests"}}`), and never store the raw text.
  - `POST /v1/plans/{id}/join` takes `{name 1-60}` and returns 201 `{participant_id, token}`. A duplicate name
    gets a number suffix ("Sam 2"). The plan holds at most 30 participants (409 when full).
  - `PUT /v1/plans/{id}/me` takes:
    - `{interests: {key: 0..1} (≤ 20 known keys), budget_max 10..20000}`
    - optional `unavailable: [{start, end}] ≤ 20` and `unavailable_text ≤ 500`
    - `car_seats 2..9 | null`

    It sets `answered_at` and returns `MeView`.
  - `GET /v1/plans/{id}` returns `PlanView` (see `views.plan_view`); 404 for an unknown id.
- Produces: `views.plan_view(plan, viewer: Participant | None) -> dict`:
  - Without a viewer: `{id, title, idea, date_start, date_end, status, participants: [{id, name, role, answered}]}`.
  - With a viewer, it adds:
    - `me` (own answers incl. `budget_max` and `suggested_interests`) and `is_organizer`
    - `places`, `activities`, `rentals`
    - `options` (Task 5), `event` (Task 6), `recap_ready` (Task 7)
  - Never includes another participant's `budget_max`, `unavailable`, `unavailable_text` or `token_hash`.

- [ ] **Step 1: Write the failing tests**

```python
def test_create_plan_returns_token_and_never_stores_chat(client, session): ...
    # chat_text="Ana: we should do Tahoe\nBen: down if it's cheap"; plan.chat_suggestions has "ana";
    # no column anywhere contains "down if it's cheap"
def test_others_budgets_are_hidden(client): ...
    # organizer budget 333.33, member budget 444.44; GET as member: "333.33" not in response.text; "444.44" in it
def test_view_without_token_is_minimal(client): ...   # no "places", "me", "options" keys
def test_duplicate_names_are_numbered(client): ...    # second "Sam" -> "Sam 2"
def test_answers_validate(client): ...                # unknown interest key -> 422; budget 5 -> 422; name 61 chars -> 422
def test_token_from_another_plan_is_rejected(client): ...  # 403
def test_join_suggests_interests_from_chat(client): ...    # joining as "ana" -> me.suggested_interests non-empty
```

- [ ] **Step 2: Run them to verify they fail** — `python -m pytest -q backend/tests/test_plans.py` → FAIL.
- [ ] **Step 3: Implement `security.py`, `schemas.py`, `views.py`, `plans.py`** per the Interfaces block.
- [ ] **Step 4: Run the backend suite** — `python -m pytest -q backend/tests` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "Plans: create, join, answer, privacy-safe views"`

---

### Task 4: Organizer inputs

**Files:**
- Modify: `backend/jump_api/plans.py`, `schemas.py`, `views.py`
- Test: `backend/tests/test_organizer.py`

**Interfaces:**
- HTTP (organizer only):
  - `PATCH /v1/plans/{id}` takes any of `title`, `destination`, `origin`, `date_start`, `date_end`, `nights_min`,
    `nights_max`, `tz`, and `gas_price 1..15 | null` (same rules as create).
  - `POST /v1/plans/{id}/places` takes:
    - `{name 1-120, price_per_night 1..20000, sleeps 1..50, drive_hours 0.1..24}`
    - optional `url` (http/https only, ≤ 500), `fees 0..20000` (default 0), `bedrooms 1..30`,
      `distance_miles 1..3000`
    - `features ⊆ {"hot_tub","fireplace","lake_view","lakefront","full_kitchen","sauna","pool","pet_friendly",
      "accessible"}`

    At most 12 places.
  - `POST /v1/plans/{id}/activities` takes `{name 1-120, price_per_person 0..5000, interest (known key), hours 0.5..12
    default 2, weather_sensitive default false}`. At most 12.
  - `POST /v1/plans/{id}/rentals` takes `{name 1-120, seats 2..15, price_per_day 1..2000, mpg 10..80 | null}`.
    At most 4.
  - `DELETE /v1/plans/{id}/{places|activities|rentals}/{item_id}` returns 204.
  - `DELETE /v1/plans/{id}/participants/{pid}` returns 204. It's for removing a stale duplicate; the organizer
    can't remove themselves.
- Any change to places, activities, rentals, dates or participants clears `plan.results` and sets status back
  to `collecting` (options are stale).

- [ ] **Step 1: Write the failing tests** — `test_member_cannot_add_places` (403),
  `test_place_validation` (`url="javascript:alert(1)"` → 422; 13th place → 409), `test_changes_clear_stale_options`,
  `test_organizer_removes_participant` (204; the removed person's token now gets 403),
  `test_gas_price_optional` (PATCH null → 200).
- [ ] **Step 2: Run them to verify they fail** → FAIL.
- [ ] **Step 3: Implement the endpoints.**
- [ ] **Step 4: Run the backend suite** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "Organizer: places, activities, rentals, plan settings, remove a participant"`

---

### Task 5: From answers to three options

**Files:**
- Create: `backend/jump_api/orchestrate.py`, `backend/tests/test_orchestrate.py`
- Modify: `backend/jump_api/plans.py` (endpoint), `views.py` (options)

**Interfaces:**
- Consumes: `jump_synapse.core.run(SynapseInput) -> ExperienceBrief`;
  `jump_ordinal.core.run(OrdinalInput, tz=...) -> SchedulingResult`;
  `jump_ordinal.adapters.manual.parse_availability(text, user_id, first, last, tz)`;
  `jump_atlas.core.run(AtlasInput)`; `jump_atlas.compact.compact_plan(dict) -> dict`.
- Produces:
  - `build_synapse_input(plan, people) -> SynapseInput`:
    - group members come from participants (`user_id` = participant id, `display_name` = name)
    - each `UserProfile.preferences` comes from that person's interests (sentiment +1, strength = weight,
      `kind="explicit"`, `user_confirmed=True`), with `budget_hard_max_usd = budget_max`
    - messages are one `GroupChatMessage` from the organizer with `plan.idea`
  - `build_ordinal_input(plan, people, brief) -> OrdinalInput`:
    - `SchedulingRequest` participants = answered people, `search_range = plan dates`,
      `duration = {min_nights, max_nights}`
    - `constraints` = one hard `busy` `SchedulingConstraint` per unavailable range (`public_reason="busy"`) plus
      `parse_availability` results for `unavailable_text`
    - no calendars
  - `catalog_for_plan(plan, people, places, activities, rentals) -> dict`:
    - accommodations from places (`listing_id` = place id, `capacity` = sleeps, `area="main"`,
      `drive_minutes_from_origin = round(drive_hours*60)`, `one_way_miles` = distance_miles if set, else
      `round(drive_hours*48)` noted as an estimate in provenance)
    - `owned_vehicles` from people with `car_seats` (`"{name}'s car"`, mpg 28 noted as an estimate)
    - rentals with mpg default 28
    - activities with `tags=[interest]`
    - no resorts/restaurants/weather
    - `gas_price_per_gallon = plan.gas_price` (may be None)
    - no `_notice`, since this is the organizer's data
  - `build_atlas_input(...) -> AtlasInput`: `hide_budgets=True` and `names` = participant names. The brief's budget
    is replaced with `{per_member_hard_max: {id: budget_max}, per_person_hard_max: min(...)}`.
  - `run_planning(session, plan) -> dict` runs Synapse, Ordinal and Atlas, then stores `plan.brief`,
    `plan.schedule` and `plan.results = compact_plan(to_payload(atlas_plan))` plus
    `results["unanswered"] = [names]`. It sets status to `planned`.
- HTTP:
  - `POST /v1/plans/{id}/plan` (organizer) returns `PlanView` with `options`.
  - It answers 409 `{"error": "Need at least 2 people's answers and 1 place first."}` when there are fewer than 2
    answered or no places.
- `options` in `PlanView`:
  - `{recommendations (as stored), simulation summary, points, reasons, picks, unanswered, blocker}`
  - `blocker` is a plain sentence when there are no recommendations. When every place is rejected for capacity,
    use "No place on the list sleeps all {n} of you."; otherwise use the revision request's (budget-safe) reason.
  - Never include `brief` or `schedule`.

- [ ] **Step 1: Write the failing tests** (helper `seed_plan(client, answers=..., places=...)`)

```python
def test_options_respect_every_budget(client): ...         # each rec's per_member[id] <= that person's budget_max
def test_options_never_leak_budgets(client): ...            # GET as member: "333.33"/"444.44" (others) absent
def test_simulation_is_real(client): ...                    # options.simulation.generated >= 100 == len(points)
def test_unanswered_people_are_named(client): ...           # unanswered == ["Leo"]; Leo not in any per_member
def test_capacity_blocker_is_explained(client): ...         # place sleeps 2, group of 3 -> blocker contains "sleeps all 3"
def test_plan_timezone_is_used(client): ...                 # tz America/New_York -> candidate.start isoformat endswith "-05:00"
def test_needs_answers_and_a_place(client): ...             # 409 before
```

- [ ] **Step 2: Run them to verify they fail** → FAIL.
- [ ] **Step 3: Implement `orchestrate.py` and the endpoint.** Run the engines in the request thread (a plain
  `def` endpoint); the whole run must finish in < 10 s for 8 people, 6 places, 4 activities, 2 rentals.
- [ ] **Step 4: Run the backend suite plus a timing check** — PASS; `test_simulation_is_real` reports duration < 10 s.
- [ ] **Step 5: Commit** — `git commit -m "Answers to options: Synapse, Ordinal and Atlas on real group data"`

---

### Task 6: Event, RSVP and calendar invite

**Files:**
- Modify: `backend/jump_api/plans.py`, `views.py`
- Test: `backend/tests/test_event.py`

**Interfaces:**
- Consumes: `jump_atlas.commit.propose(plan, label, group_id)`, `apply_rsvp(proposal, RSVP)`, `going(p)`,
  `resplit(base, going)`, `ics(p, attendees, expenses)`. Participant ids are the engine `user_id`s.
- HTTP:
  - `POST /v1/plans/{id}/choose` (organizer) takes `{label: best_overall|best_value|most_memorable}`. It stores
    `plan.proposal`, sets status to `proposed` and returns `EventView`.
  - `POST /v1/plans/{id}/rsvp` (participant) takes `{status: in|maybe|out}` and returns
    `EventView + {"change": message}`.
    - 409 "Ask the organizer to re-run the plan to include you." when the person isn't in the chosen option.
    - Status becomes `confirmed` once `committed_count ≥ min_participants`; an "out" drops it back to `proposed`.
  - `GET /v1/plans/{id}/event.ics` (participant) returns `text/calendar` with
    `content-disposition: attachment; filename="jump-<id>.ics"`. It lists only "in" attendees and 404s before an
    event exists.
- Produces: `views.event_view(plan, viewer) -> dict`:
  - `{event_id, title, location, start, end, status, committed_count, min_participants}`
  - `price_per_person` (current, from `commit.current_price`)
  - `rsvps: [{participant_id, name, status}]`, `option` (the chosen recommendation), and `my_share` (the
    viewer's share among people who are in, or their full-group share when nobody is in yet)

- [ ] **Step 1: Write the failing tests** — `test_choose_requires_options` (409),
  `test_rsvp_resplits_shared_costs` (2 ins: the shared lodging per-person is half the total),
  `test_late_joiner_cannot_rsvp` (409 text), `test_ics_lists_only_people_in` (Ana in, Ben maybe: "Ana" in the ics,
  "Ben" not), `test_event_view_hides_budgets` (no budget numbers in JSON).
- [ ] **Step 2: Run them to verify they fail** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the backend suite** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "Event card data, RSVP with cost re-split, calendar invite"`

---

### Task 7: Memories and the recap

**Files:**
- Create: `backend/jump_api/media.py`, `backend/jump_api/recap.py`, `backend/tests/test_recap.py`
- Modify: `backend/jump_api/plans.py`, `app.py` (media route, `create_app(..., media=None)`)

**Interfaces:**
- Produces the media store:
  - Protocol `media.MediaStore` with `put(key: str, data: bytes, content_type: str) -> None`,
    `signed_url(key: str, expires_s: int = 3600) -> str` and `delete(key: str) -> None`.
  - `LocalMediaStore(root: Path, secret: bytes, base_url: str)` signs URLs as
    `{base_url}/v1/media/{key}?exp=…&sig=…`, where `sig = HMAC-SHA256(secret, f"{key}|{exp}")`.
  - `SupabaseMediaStore(project_url: str, service_key: str, bucket: str)` uses Supabase Storage's REST API via
    httpx. Verify the upload, sign and delete endpoints against current Supabase docs (Context7) before coding.
  - `media.from_env() -> MediaStore`: `JUMP_MEDIA_BACKEND=local|supabase`, default local
    (`$JUMP_DATA_DIR/media`, secret from `JUMP_MEDIA_SECRET` or a random per-process value).
- `POST /v1/plans/{id}/memories` (participant, multipart) takes either `file` or `text` (1-500):
  - images: JPEG/PNG/WebP checked by opening with Pillow, ≤ 10 MB
  - the GPS EXIF block is removed before storing (DateTime is kept)
  - at most 300 photos per plan
  - returns `{id, kind}`
- `GET /v1/media/{key}` (local store only): 403 on a bad or expired signature.
- Produces: `recap.build_memory(plan, people, memories, media) -> ExperienceMemory`:
  - title, destination, start, end and planned itinerary come from the proposal
  - `participants` are the people who were in
  - `chat_messages` come from text memories; `media` items are signed URLs
  - `provenance.mode="live"`, with a source naming the group's own contributions
- `POST /v1/plans/{id}/recap` (organizer; requires an event) runs `jump_nostalgia.core.run`, stores
  `plan.recap` and sets status to `done`. `GET /v1/plans/{id}/recap` (participant) returns 404 until it exists.

- [ ] **Step 1: Write the failing tests** — `test_photo_upload_strips_gps` (a JPEG made with Pillow carrying GPS EXIF
  → the stored bytes have no GPSInfo), `test_rejects_non_images` (a `.txt` renamed `.jpg` → 422; 11 MB → 413),
  `test_signed_media_urls` (good sig 200, tampered 403, expired 403), `test_recap_from_real_memories`
  (2 photos + 2 texts → `recap.slides` ≥ 3, last slide kind `next_adventure`, provenance mode not `mock`),
  `test_recap_requires_membership` (no token → 401).
- [ ] **Step 2: Run them to verify they fail** → FAIL.
- [ ] **Step 3: Implement `media.py`, `recap.py`, the endpoints.**
- [ ] **Step 4: Run the backend suite** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "Memories (private photos, GPS stripped) and the recap story"`

---

### Task 8: Abuse limits and deleting a plan

**Files:**
- Create: `backend/jump_api/ratelimit.py`, `backend/tests/test_limits.py`
- Modify: `backend/jump_api/app.py` (per-path body caps), `plans.py`

**Interfaces:**
- Produces: `ratelimit.check(session, bucket: str, key: str, limit: int, window_s: int) -> None`.
  - Raises `HTTPException(429, headers={"Retry-After": seconds})`.
  - Records a `RateEvent` and prunes events older than the window.
  - Client key: the first `X-Forwarded-For` hop when present, else `request.client.host`.
- Limits:

  | Action | Limit |
  |---|---|
  | create plan | 10/hour per IP |
  | join | 30/hour per IP |
  | `POST /plan` | 20/hour per plan |
  | memories | 120/hour per plan |
  | recap | 10/hour per plan |
  | any other write | 300/hour per IP |

- Body caps: `/v1/plans/*/memories` 11 MB, `/v1/run` 5 MB, everything else 1 MB (413 with a JSON `error`).
- `DELETE /v1/plans/{id}` (organizer) returns 204. It deletes the row (cascading to children) and every media
  object (`media.delete` for each `media_key`); afterwards the plan's GET returns 404.

- [ ] **Step 1: Write the failing tests** — `test_eleventh_plan_in_an_hour_is_429` (Retry-After present),
  `test_json_body_over_1mb_is_413`, `test_delete_plan_removes_everything` (media files gone, GET 404),
  `test_member_cannot_delete` (403).
- [ ] **Step 2: Run them to verify they fail** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the backend suite** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "Rate limits, body caps, delete a plan and its photos"`

---

### Task 9: Website: landing, start a plan, the plan page

**Files:**
- Create:
  - `frontend/src/app/api/v1/[...path]/route.ts` (proxy)
  - `frontend/src/lib/plan-client.ts`
  - `frontend/src/app/new/page.tsx`
  - `frontend/src/app/p/[id]/page.tsx`
  - `frontend/src/components/plan/{PlanPage,JoinCard,AnswerForm,OrganizerPanel,WaitingCard,OptionsView}.tsx`
- Modify: `frontend/src/app/page.tsx` (landing), `frontend/src/components/atlas/{EventCard,OptionPanel}.tsx`
  (non-sample mode: answer only as yourself; `canPropose` prop)

**Interfaces:**
- Consumes: Tasks 3–6 HTTP endpoints.
- Produces the proxy:
  - It forwards GET/POST/PUT/PATCH/DELETE from `/api/v1/<path>` to `${JUMP_API_URL}/v1/<path>`.
  - It passes `x-jump-token`, `content-type` and `content-length` through, sets `x-forwarded-for` from the
    incoming request, and streams request and response bodies.
  - It passes `content-type` and `content-disposition` back to the browser.
- Produces `plan-client.ts`:
  - Tokens live in `localStorage` under `jump:plan:<id>` as `{token, participantId}`.
  - Functions: `createPlan(input)`, `getPlan(id)`, `joinPlan(id, name)`, `saveAnswers(id, answers)`,
    `addPlace/addActivity/addRental/remove(id, kind, itemId)`, `runPlanning(id)`, `choose(id, label)`,
    `rsvp(id, status)`, `icsUrl(id)`.
- Pages:
  - `/` (landing): what Jump does in three steps, "Start a plan" leading to `/new`, and "See a sample plan" leading
    to `/demo`. No sponsor or hackathon wording.
  - `/new`: name, idea, dates, nights, optional chat paste with the note "We use your chat only to suggest
    everyone's interests. We don't keep the chat." On success it stores the token and goes to `/p/<id>`.
  - `/p/[id]` renders `PlanPage`. Its states, in order:
    1. not joined: `JoinCard`
    2. not answered: `AnswerForm` (interest chips pre-filled from `suggested_interests`; a budget field with the
       note "Only you can see this"; unavailable dates; car seats)
    3. waiting: who has answered, a copy-link button, and `OrganizerPanel` for the organizer (places,
       activities, rentals, gas price, "Find our options" disabled until 2 answers and 1 place)
    4. options: `SimulationReplay` + `OptionPanel` (with `canPropose` for the organizer) + unanswered and blocker
       lines
    5. event: `EventCard` in non-sample mode plus an "Add to calendar" link to `icsUrl`
- Copy follows the existing UX rules (sentence case, action-named buttons, errors say what to fix).

- [ ] **Step 1: Write the browser check** `scripts/e2e_plan_flow.mjs` (Playwright, two browser contexts):
  1. The organizer creates a plan, adds "Test Cabin" ($200/night, sleeps 6, 3.5 h), and answers with
     budget 444.44 and 5 seats.
  2. The friend opens the link, joins as "Sam", and answers with budget 333.33.
  3. The organizer clicks "Find our options", and three options appear.
  4. The organizer clicks "Send to the group chat"; the friend taps "I'm in"; the price changes and the `.ics`
     link returns 200 with `text/calendar`.
  5. The friend's network JSON never contains "444.44".
- [ ] **Step 2: Run it to verify it fails** — start the backend + `next start -p 3100`, run
  `node scripts/e2e_plan_flow.mjs --base=http://localhost:3100` → FAIL (`/new` 404).
- [ ] **Step 3: Implement the proxy, client and pages.**
- [ ] **Step 4: Verify** — `npx tsc --noEmit && npx eslint src && npx next build`, then the e2e script → exit 0;
  screenshots of `/p/<id>` at 390 px and 1280 px look right (no overlaps, focus visible).
- [ ] **Step 5: Commit** — `git commit -m "Website: landing, start a plan, join, answer, options, event card"`

---

### Task 10: Website: memories, recap, privacy and terms

**Files:**
- Create: `frontend/src/components/plan/{MemoriesCard,RecapView}.tsx`, `frontend/src/app/privacy/page.tsx`,
  `frontend/src/app/terms/page.tsx`
- Modify: `frontend/src/components/plan/PlanPage.tsx`, `frontend/src/app/layout.tsx` (footer links),
  `scripts/e2e_plan_flow.mjs`

**Interfaces:**
- `MemoriesCard` appears once the event's end date has passed (or once the organizer taps "Our trip happened").
  It uploads photos (JPEG/PNG/WebP, ≤ 10 MB, with the type/size error shown inline) and favorite messages.
- The organizer's "Make our recap" button calls `POST /recap`. `RecapView` plays the recap with Nostalgia's story
  player component, and its last slide's button goes to `/new`.
- The privacy page states exactly what Task 3–8 code does:
  - what's stored (names, answers, places, photos)
  - budgets are visible only to their owner
  - chat text is not kept
  - GPS is stripped from photos
  - organizers can delete a plan
  - chat text is processed by Anthropic only when `ANTHROPIC_API_KEY` is configured
  - no selling of data

  The terms page covers use at your own risk, no bookings/payments by Jump, and content ownership. Both are
  marked in the handoff as needing a lawyer's review before a real launch.

- [ ] **Step 1: Extend the e2e script** — after the RSVP, the organizer taps "Our trip happened", both upload one
  generated PNG and one message, the organizer taps "Make our recap", and the story shows at least 3 slides.
  Also assert `/privacy` and `/terms` return 200 and that the footer links to them.
- [ ] **Step 2: Run it to verify it fails** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Verify** — type check, lint, build, e2e → exit 0.
- [ ] **Step 5: Commit** — `git commit -m "Website: memories, recap story, privacy and terms pages"`

---

### Task 11: Hosting configuration (no deploy without Skylar's go-ahead)

**Files:**
- Create: `vercel.json`, `docs/DEPLOY.md`
- Modify: `.env.example` (add `DATABASE_URL`, `JUMP_DATA_DIR`, `JUMP_MEDIA_BACKEND`, `JUMP_MEDIA_SECRET`, `SUPABASE_URL`,
  `SUPABASE_SERVICE_ROLE_KEY`, `JUMP_MEDIA_BUCKET=memories`, `ATLAS_OFFLINE=1`)

**Interfaces:**
- `vercel.json` uses Vercel Services (beta):
  - service `web` (root `frontend`) carries a binding to service `api` that injects `JUMP_API_URL`
  - service `api` serves `jump_api.main:app` and is private, with no top-level rewrite, so it's reachable only
    through `web`'s `/api/v1/*` proxy
  - the top-level rewrite sends `/(.*)` to `web`
- If the Python service can't build the monorepo packages from its root, use the fallback: `runtime: "container"`
  with a root `Dockerfile` that installs `pip install .` and runs uvicorn. Record which one worked in
  `docs/DEPLOY.md`.
- `docs/DEPLOY.md` gives the exact steps Skylar runs or approves:
  1. Create the Supabase project.
  2. Copy the transaction pooler URL into `DATABASE_URL` (`postgresql+psycopg://…:6543/postgres`).
  3. `python -m jump_api.db init`.
  4. Create a private Storage bucket named `memories`.
  5. Link the Vercel project and set the env vars (server-only).
  6. Deploy a preview.
  7. Run `node scripts/e2e_plan_flow.mjs --base=<preview URL>`.
  8. Promote.

- [ ] **Step 1: Verify the config locally** — `npx vercel@latest dev --local` (or `vercel build` once a project is
  linked, which needs Skylar's approval) serves `/` and `/api/v1/interests`. If local mode can't run without an
  account, stop here and say so in the handoff.
- [ ] **Step 2: Run the full suite one last time** — `ATLAS_OFFLINE=1 bash scripts/test-all.sh` and the e2e script
  against `scripts/dev.sh` → all green.
- [ ] **Step 3: Commit and push** — `git commit -m "Hosting config (Vercel Services + Supabase) and deploy guide"`
