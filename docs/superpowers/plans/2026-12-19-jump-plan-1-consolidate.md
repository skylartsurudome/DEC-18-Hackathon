# Jump Plan 1: Consolidate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One codebase with all four engines merged, every sponsor and Fetch.ai piece removed, one FastAPI
backend serving the engines, and the existing demo screens working under `/demo` against it.

**Architecture:** The four engines (`jump_synapse`, `jump_ordinal`, `jump_atlas`, `jump_nostalgia`) become plain
Python packages installed from one root `pyproject.toml`. A FastAPI app (`backend/jump_api`) exposes them over
HTTP with the same `{contract, payload}` request shape the frontend already sends. The engines' own state
(Synapse feedback, Atlas events) moves from uAgents storage into a small key-value store. Next.js keeps its pages;
`frontend/src/lib/agents.ts` points at the backend.

**Tech Stack:** Python 3.12, pydantic v2, FastAPI + uvicorn, pytest; Next.js 16, React 19, Tailwind 4.

**Spec:** `docs/superpowers/specs/2026-12-19-jump-startup-design.md`

## Global Constraints

- Branch: all work on `claude/eloquent-euler-ps6jgu`. Merging into `main` and closing PRs #1, #2, #3 is Skylar's call.
- Remove entirely: `integrations/` (BAND, Runware, Shelled), `.claude/skills/finch-market/`, `docs/SPONSORS.md`,
  `docs/FETCH_NEXT_STEPS.md`, `docs/PUBLISHING.md`, `docs/EXTERNAL_AGENTS.md`, every `MARKETPLACE.md`, Nostalgia's
  Runware art and generated images, Atlas's external-marketplace-agent adapter, the ASI:One LLM provider, the
  Fetch.ai runtime (uAgents servers, seeds, addresses, chat protocol, envelope wire format, conductor, mailbox setup,
  related scripts), the hackathon build prompts and per-session branch-ownership rules.
- Keep: `shared/jump_shared/contracts.py`, fixtures, all four engines and their tests, the Next.js app and its demo
  screens (moved under `/demo`).
- Anthropic stays optional; every engine keeps working with no key (`get_llm()` falls back to mock).
- Ordinal's negotiation keeps running in-process (`LocalTransport`) without Fetch.ai.
- Every output keeps honest `provenance` (`live` / `mock` / `mixed`); sample data stays labeled in the UI.
- Next.js 16 has breaking changes: read `frontend/AGENTS.md` and `frontend/node_modules/next/dist/docs/` before
  writing framework code.
- Do not merge `origin/jared/fetch-next-steps`, `origin/jared/runware-assets`, or the `*-wip` branches.

## Review Focus

- **Old links after the move:** someone opening `/atlas` (or a link inside a demo, like Nostalgia's "next
  adventure" link to `/synapse`) expects the demo, not a 404. Pinned in Task 6: redirects plus a smoke check of
  every old path.
- **Backend down:** a demo page should show its labeled recorded run, not crash. Pinned in Task 6's smoke check
  with the backend stopped.
- **Bad input to the API:** huge or malformed JSON gets a JSON error (413/422), never a stack trace. Pinned in
  Task 5's tests.
- **State across requests:** an RSVP sent in one request must be visible to the next request (Atlas event state)
  and survive a backend restart in dev. Pinned in Task 5's tests (file-backed store).
- **Leftover sponsor or Fetch.ai wording** in a README, UI string or engine reply. Pinned by the hygiene test
  (Tasks 3 and 4).

---

### Task 1: Merge the four engine branches

**Files:** merge commits only.

**Interfaces:**
- Produces: a branch containing `agents/{synapse,ordinal,nostalgia,atlas}` at their latest pushed state.

- [ ] **Step 1: Merge in this order, each with a merge commit**

```bash
git fetch origin
git merge --no-ff origin/main -m "Merge main (shared foundation + sponsor commits, removed in Task 3)"
git merge --no-ff origin/claude/stoic-volta-0mjyh0 -m "Merge Synapse engine"
git merge --no-ff origin/jared/ordinal -m "Merge Ordinal engine"
git merge --no-ff origin/jared/nostalgia -m "Merge Nostalgia engine"
```
Expected: each merge completes with no conflicts (verified by a dry run on 2026-12-19).

- [ ] **Step 2: Install the engines' extra dependencies into the existing venv**

Run: `source .venv/bin/activate && pip install "pillow>=10.0" "python-dateutil>=2.8"`
Expected: installs without error (Nostalgia needs Pillow; it is missing from the venv today).

- [ ] **Step 3: Run every suite**

Run: `ATLAS_OFFLINE=1 bash scripts/test-all.sh`
Expected: shared, synapse, ordinal, atlas, nostalgia suites and `integrations/tests` pass; the offline pipeline
prints SYNAPSE/ORDINAL/ATLAS/NOSTALGIA lines and "all green".

- [ ] **Step 4: Push**

Run: `git push -u origin claude/eloquent-euler-ps6jgu`

---

### Task 2: One installable Python project

**Files:**
- Create: `pyproject.toml` (repo root)
- Create: `shared/tests/test_packaging.py`
- Delete: `shared/pyproject.toml`, `agents/*/requirements.txt`
- Modify: `scripts/setup.sh`, `scripts/test-all.sh`, `scripts/lib.sh` (only what these two scripts need)

**Interfaces:**
- Produces: `pip install -e ".[dev,anthropic]"` installs packages `jump_shared`, `jump_synapse`, `jump_ordinal`,
  `jump_atlas`, `jump_nostalgia` (and, from Task 5, `jump_api`), all importable from any directory.

- [ ] **Step 1: Write the failing test** in `shared/tests/test_packaging.py`

```python
import os, subprocess, sys

def test_engines_import_from_any_directory(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    code = "import jump_shared, jump_synapse, jump_ordinal, jump_atlas, jump_nostalgia; print('ok')"
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "ok"
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python -m pytest -q shared/tests/test_packaging.py`
Expected: FAIL (`ModuleNotFoundError: jump_synapse`).

- [ ] **Step 3: Create the root `pyproject.toml`**

Project name `jump`, `requires-python = ">=3.10,<3.14"`. Dependencies are the union of today's
`shared/pyproject.toml` (minus `uagents`, `uagents-core`) and the engines' requirements:
`pydantic>=2.6,<3`, `python-dotenv>=1.0`, `httpx>=0.27`, `pillow>=10.0`, `python-dateutil>=2.8`.
Extras: `anthropic = ["anthropic>=2.0"]`, `dev = ["pytest>=8", "pytest-asyncio>=0.23"]`.
Map packages with `[tool.setuptools.package-dir]` (`jump_shared = "shared/jump_shared"`,
`jump_<engine> = "agents/<engine>/src/jump_<engine>"`) and list every package and subpackage explicitly under
`[tool.setuptools] packages` (include `jump_atlas.adapters`, `jump_ordinal.adapters`, `jump_ordinal.negotiation`,
`jump_nostalgia.export`, `jump_synapse.connectors`). Package data: `jump_shared = ["py.typed"]`.
Keep `uagents` installable until Task 4 by leaving it out of `pyproject.toml` but not uninstalling it.

- [ ] **Step 4: Rewrite `scripts/setup.sh`**

Create `.venv` (uv if present, else `python3 -m venv`), run `pip install -e ".[dev,anthropic]"`, copy
`.env.example` to `.env` when `.env` is missing, and install frontend deps with `npm ci` in `frontend/`.
Remove seed generation and the per-agent argument.

- [ ] **Step 5: Rewrite `scripts/test-all.sh`**

Run `python -m pytest -q shared/tests`, then for each engine `(cd agents/<engine> && python -m pytest -q tests)`,
then `python -m pytest -q backend/tests` when that directory exists, then `python scripts/pipeline_offline.py`.
Keep one pytest invocation per directory (the engines share test file names, so one run would collide).
Drop the `integrations/tests` line.

- [ ] **Step 6: Reinstall and run everything**

Run: `bash scripts/setup.sh && ATLAS_OFFLINE=1 bash scripts/test-all.sh`
Expected: `test_packaging` passes and every suite stays green.

- [ ] **Step 7: Commit**

```bash
git add -A pyproject.toml shared agents scripts
git commit -m "One installable Python project for the four engines"
```

---

### Task 3: Remove every sponsor integration

**Files:**
- Create: `shared/tests/test_repo_hygiene.py`
- Delete: `integrations/`, `.claude/skills/finch-market/`, `docs/SPONSORS.md`, `docs/PUBLISHING.md`,
  `docs/EXTERNAL_AGENTS.md`, `agents/*/MARKETPLACE.md`, `agents/atlas/src/jump_atlas/adapters/external_agents.py`,
  `agents/nostalgia/src/jump_nostalgia/art.py`, `agents/nostalgia/fixtures/runware_art.json`,
  `agents/nostalgia/tests/test_art.py`, `frontend/public/generated/`
- Modify: `agents/atlas/agent.py`, `agents/atlas/src/jump_atlas/{core,planner,engine,search}.py`,
  `agents/atlas/tests/test_engine.py`, `agents/nostalgia/src/jump_nostalgia/{core,chat,models}.py`,
  `frontend/src/components/nostalgia/{slides.tsx,media.ts,RecapStudio.tsx,StoryPlayer.tsx}` (wherever art or the
  "AI art · Runware" chip appears), `CLAUDE.md`, and any README line the hygiene test flags.

**Interfaces:**
- Produces: `SPONSOR_PATTERNS: list[re.Pattern]` and `scan(patterns) -> list[str]` (returns `"path:line: text"`
  hits) in `shared/tests/test_repo_hygiene.py`; Task 4 adds `FETCH_PATTERNS` to the same file.
- Changes: `jump_atlas.core.run(inp, catalog=None) -> AtlasPlan` (the `external` parameter is removed, along with
  `RunContext.external` and the planner's external `sources` line).

- [ ] **Step 1: Write the failing hygiene test**

Scan `git ls-files` output for text files (`.py .ts .tsx .js .mjs .md .json .toml .sh .yaml .yml .txt .css
.example`), skipping `docs/superpowers/**`, `frontend/package-lock.json` and the test file itself.

```python
SPONSOR_PATTERNS = [re.compile(p) for p in [
    r"(?i)runware", r"(?i)shelled", r"(?i)\bfinch\b", r"\bBAND\b", r"(?i)band[_-]sdk", r"(?i)band\.ai",
    r"(?i)winterhack", r"(?i)sponsor", r"(?i)marketplace",
]]

def test_no_sponsor_references():
    hits = scan(SPONSOR_PATTERNS)
    assert hits == [], "\n".join(hits[:40])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python -m pytest -q shared/tests/test_repo_hygiene.py`
Expected: FAIL listing hits in `integrations/`, `docs/SPONSORS.md`, the MARKETPLACE files, Nostalgia art code.

- [ ] **Step 3: Delete the sponsor files listed above**

- [ ] **Step 4: Remove the code paths that used them**

- Atlas: drop `external` from `core.run`, `planner.run`, `run_search` and `RunContext`, plus the
  `external_agents` import and `consult` call in `agents/atlas/agent.py`. Delete
  `test_external_weather_agent_changes_storm_odds`.
- Nostalgia: slides no longer get `background_art`, recaps no longer get `award_badges`. Remove the Runware
  `SourceRef`, the "AI-generated art" chat line and the UI chip. Slides fall back to their existing palette
  backgrounds.
- Remove sponsor lines from `CLAUDE.md` and `scripts/test-all.sh`. Reword any README sentence the test still
  flags; for example, "marketplace listing" goes away.

- [ ] **Step 5: Run hygiene and all suites**

Run: `python -m pytest -q shared/tests/test_repo_hygiene.py && ATLAS_OFFLINE=1 bash scripts/test-all.sh`
Expected: hygiene PASS; every suite green; `cd frontend && npx tsc --noEmit` reports only the pre-existing
`LayoutProps` error (or none after a build).

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "Remove sponsor integrations (BAND, Runware, Shelled, Finch, marketplace listings, external agents)"
```

---

### Task 4: Remove the Fetch.ai runtime

**Files:**
- Modify: `shared/tests/test_repo_hygiene.py` (add `FETCH_PATTERNS`), `shared/jump_shared/{config,llm,__init__}.py`,
  `shared/tests/test_contracts.py`, `agents/*/tests/test_contract.py`,
  `agents/ordinal/src/jump_ordinal/negotiation/{personal_agent,coordinator}.py`, `agents/ordinal/tests/test_negotiation.py`,
  `.env.example`, engine READMEs and any text the hygiene test flags
- Create: `shared/tests/test_llm.py`
- Delete: `agents/*/agent.py`, `agents/*/CLAUDE.md`, `agents/*/CHANGES_NEEDED.md`, `agents/*/ui/`,
  `shared/jump_shared/{runtime,envelope}.py`, `backend/conductor/`,
  `agents/ordinal/src/jump_ordinal/negotiation/{bureau,protocol}.py`, `prompts/`, `scripts/{chat_test.py,
  run-agent.sh, run-demo.sh, launch-agent.sh, launch-synapse.sh, launch-atlas.sh, launch-ordinal.sh,
  launch-nostalgia.sh, sync.sh, build_prompts.py}`, `docs/INTEGRATION.md`, `frontend/src/app/api/demo/route.ts`,
  `agents/nostalgia/examples/` (it calls the old agent server on port 8104)

**Interfaces:**
- Produces: `jump_shared.contracts.to_payload(obj: Contract) -> dict` (moved from the deleted `envelope.py`: JSON-mode
  dump). `get_llm(force=None) -> LLM` returns `AnthropicLLM` or `MockLLM` only.
- Produces: `jump_ordinal.negotiation.coordinator.fixture_evaluators(user_ids: list[str] | None = None)
  -> dict[str, PersonalEvaluator]` (moved from `bureau.py`, same behavior).
- Keeps: each engine's `core.run`, `core.run_payload`, `core.demo_input` and `core.handle_chat` (text interface,
  reworded where it mentions ASI:One or Agentverse).

- [ ] **Step 1: Write the failing tests**

```python
# shared/tests/test_repo_hygiene.py (append)
FETCH_PATTERNS = [re.compile(p) for p in [
    r"(?i)uagents", r"(?i)agentverse", r"(?i)\balmanac\b", r"(?i)asi:?one", r"(?i)\basi1\b", r"(?i)asi_one",
    r"(?i)fetch\.ai", r"(?i)innovationlab", r"\bagent1q[a-z0-9]{20,}",
]]

def test_no_fetch_runtime_references():
    hits = scan(FETCH_PATTERNS)
    assert hits == [], "\n".join(hits[:40])
```

```python
# shared/tests/test_llm.py
from jump_shared import llm

def test_unknown_or_removed_provider_falls_back_to_mock(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert llm.get_llm(force="asi1").name == "mock"
    assert llm.get_llm(force="mock").structured("s", "u", llm.BaseModel) is None

def test_no_asi_provider_class():
    assert not hasattr(llm, "ASI1LLM")
```

- [ ] **Step 2: Run them to verify they fail**

Run: `python -m pytest -q shared/tests/test_repo_hygiene.py shared/tests/test_llm.py`
Expected: FAIL (runtime/envelope/agent.py hits; `ASI1LLM` exists).

- [ ] **Step 3: Delete the Fetch.ai files listed above**

- [ ] **Step 4: Rewire what depended on them**

- `config.py` keeps only `REPO_ROOT`, `SHARED_DIR`, `FIXTURES_DIR`, `load_env` and `env_flag`.
- `llm.py` drops `ASI1LLM` and the `asi1` branch of `auto`; the mock text says "set ANTHROPIC_API_KEY".
- Add `to_payload` to `contracts.py`. Point every former `envelope.to_payload` import at it (Atlas export
  script, tests).
- Each engine's `test_envelope_round_trip` becomes `test_json_round_trip`:
  `core.run_payload(json.loads(inp.model_dump_json()))` returns the same contract type.
- `shared/tests/test_contracts.py` drops `test_envelope_round_trip` and `test_error_response_raises`.
- Ordinal: `personal_agent.py` keeps `PersonalEvaluator`, `spec_to_dict` and `spec_from_dict`, and drops seeds,
  addresses and `make_personal_agent`. Move `fixture_evaluators` into `coordinator.py`. In
  `test_negotiation.py`, delete the Bureau, `PrivateRegistration` and `AgentTransport` tests and keep the
  `LocalTransport` ones.
- `.env.example` keeps `JUMP_LLM_PROVIDER` (auto|anthropic|mock), `ANTHROPIC_API_KEY`, `JUMP_ANTHROPIC_MODEL`,
  `JUMP_API_URL=http://127.0.0.1:8000`, `ATLAS_OFFLINE`, `ORDINAL_STORE`, `CANVAS_BASE_URL` and
  `CANVAS_API_TOKEN`; everything else goes.
- `pip uninstall -y uagents uagents-core`.

- [ ] **Step 5: Run hygiene, the new tests and all suites**

Run: `python -m pytest -q shared/tests && ATLAS_OFFLINE=1 bash scripts/test-all.sh`
Expected: PASS everywhere; `python -c "import uagents"` fails (not installed) and nothing imports it.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "Remove the Fetch.ai runtime: engines are plain Python; negotiation runs in-process"
```

---

### Task 5: FastAPI backend serving the engines

**Files:**
- Create: `backend/jump_api/{__init__.py,app.py,main.py,registry.py,kv.py}`, `backend/tests/test_api.py`,
  `backend/tests/conftest.py`
- Modify: `pyproject.toml` (add `fastapi>=0.115,<1`, `uvicorn[standard]>=0.30`; dev extra adds `httpx>=0.27`;
  package `jump_api = "backend/jump_api"`)

**Interfaces:**
- Produces: `jump_api.app.create_app(store: KeyValueStore | None = None) -> FastAPI`; `jump_api.main.app`
  (`create_app()` with a `JsonFileStore` at `$JUMP_DATA_DIR/kv.json`, default `./.jump-data/kv.json`).
- Produces: `jump_api.kv.KeyValueStore` (protocol: `get(key: str) -> Any | None`, `set(key: str, value: Any) -> None`),
  `MemoryStore()`, `JsonFileStore(path: Path)` (atomic write via temp file + rename, thread lock).
- Produces: `jump_api.registry.HANDLERS: dict[str, Callable[[dict, KeyValueStore], Contract]]` with keys exactly:
  `SynapseInput`, `SynapseAnalyze`, `ExperienceFeedback`, `OrdinalInput`, `SchedulingRequest`,
  `AvailabilityRevisionRequest`, `OrdinalInsightsRequest`, `OrdinalFeedback`, `AtlasInput`, `AtlasDemo`,
  `EventProposal`, `RSVP`, `ConfirmedEvent`, `NostalgiaInput`, `NostalgiaChatPaste`. Each handler is a port
  of the matching deleted `agent.py` handler; `store` replaces `ctx.storage`. Atlas event state uses keys
  `event:<event_id>`, and Synapse feedback uses `synapse.store` with the store.
- HTTP: `GET /health -> {"status": "ok", "version": str}`. `POST /v1/run` takes
  `{"contract": str, "payload": object, "request_id"?: str}` and returns `{"request_id", "contract", "ok", "payload",
  "error", "is_mock"}` (the JSON the frontend already reads). Status codes:
  - 200 on success
  - 404 for an unknown contract, with `error` listing the accepted names
  - 422 when the payload fails validation or the handler raises `ValueError`, with `error` truncated to 500 chars
  - 413 when `Content-Length` exceeds `JUMP_API_MAX_BODY` (default 5_000_000)
  - 500 with a generic `error` for anything else; details are logged, never returned
- `is_mock` is `true` when the result's `provenance.mode != "live"`. The endpoint is a plain `def`, so engine
  work runs in FastAPI's threadpool.

- [ ] **Step 1: Write the failing tests** in `backend/tests/test_api.py`

```python
def test_health(client): ...  # 200, {"status": "ok", ...}
@pytest.mark.parametrize("contract,example", [
    ("SynapseInput", "01_synapse_input.json"), ("OrdinalInput", "04_ordinal_input.json"),
    ("SchedulingRequest", "02_synapse_to_ordinal.SchedulingRequest.json"),
    ("AtlasInput", None),  # payload = jump_atlas.core.demo_input() as JSON
    ("NostalgiaInput", None),  # payload = jump_nostalgia.core.demo_input() as JSON
])
def test_each_engine_runs(client, contract, example): ...  # 200, ok is True, payload validates as the output contract
def test_scheduling_request_negotiates_in_process(client): ...  # payload["negotiation_log"] is non-empty
def test_unknown_contract_404(client): ...      # body["ok"] is False and "AtlasInput" in body["error"]
def test_bad_payload_422(client): ...           # {"contract": "AtlasInput", "payload": {"nope": 1}} -> 422, ok False
def test_body_too_large_413(client): ...        # 6 MB payload -> 413
def test_rsvp_state_survives_restart(tmp_path):
    # app1 = create_app(JsonFileStore(tmp_path/"kv.json")): AtlasDemo -> EventProposal -> RSVP(usr_theo, in)
    # app2 = create_app(JsonFileStore(tmp_path/"kv.json")): RSVP(usr_maya, in) -> committed_count == 2
def test_synapse_feedback_is_remembered(client): ...  # ExperienceFeedback then SynapseInput includes the approved preference
```
`conftest.py`: `ATLAS_OFFLINE=1`, a `client` fixture = `TestClient(create_app(MemoryStore()))`.

- [ ] **Step 2: Run them to verify they fail**

Run: `python -m pytest -q backend/tests`
Expected: FAIL (`ModuleNotFoundError: jump_api`).

- [ ] **Step 3: Implement `kv.py`, `registry.py`, `app.py`, `main.py` per the Interfaces block**

The body-size check is a small HTTP middleware that reads `Content-Length` (reject when absent and the body
is chunked over the limit).

- [ ] **Step 4: Reinstall and run the backend tests**

Run: `pip install -e ".[dev,anthropic]" && python -m pytest -q backend/tests`
Expected: PASS.

- [ ] **Step 5: Run the server by hand**

Run: `uvicorn jump_api.main:app --port 8000` then `curl -s localhost:8000/health`
Expected: `{"status":"ok",...}`.

- [ ] **Step 6: Commit**

```bash
git add -A backend pyproject.toml
git commit -m "FastAPI backend: one /v1/run endpoint for all four engines, file-backed state"
```

---

### Task 6: One website: demos under /demo, backend client

**Files:**
- Move: `frontend/src/app/{synapse,ordinal,atlas,nostalgia}` → `frontend/src/app/demo/{synapse,ordinal,atlas,nostalgia}`
  (includes `demo/atlas/api/route.ts`, `demo/nostalgia/{embed,assets}`)
- Create: `frontend/src/app/demo/page.tsx`, `scripts/smoke_demo.mjs`
- Modify: `frontend/src/lib/agents.ts`, `frontend/src/app/api/agents/[agent]/route.ts`,
  `frontend/src/components/atlas/AtlasExperience.tsx` (`/atlas/api` → `/demo/atlas/api`),
  `frontend/src/components/nostalgia/{media.ts,RecapStudio.tsx,slides.tsx}` (`/nostalgia/...` → `/demo/nostalgia/...`,
  `/synapse` → `/demo/synapse`), `frontend/src/app/page.tsx`, `frontend/next.config.ts` (redirects),
  `agents/atlas/scripts/export_frontend_sample.py` (writes to `frontend/src/app/demo/atlas/recorded-run.json`)

**Interfaces:**
- Consumes: `POST {JUMP_API_URL}/v1/run` from Task 5.
- Produces: `runContract<T>(contract: string, payload: unknown, timeoutMs = 120_000): Promise<AgentResponse<T>>` in
  `frontend/src/lib/agents.ts`, replacing `callAgent` and `agentBaseUrl`. `apiBaseUrl()` reads
  `process.env.JUMP_API_URL` (default `http://127.0.0.1:8000`). A 4xx response is returned as JSON, not thrown;
  network errors throw.
- Routes: `/demo` lists the four demos with a "Sample data" label. Permanent redirects go from `/synapse`,
  `/ordinal`, `/atlas`, `/nostalgia` (and subpaths) to `/demo/...`. `/` links to `/demo` and carries no Fetch.ai,
  hackathon or sponsor wording.

- [ ] **Step 1: Write the smoke check** `scripts/smoke_demo.mjs` (uses the preinstalled `playwright` package)

For each of `/demo/synapse`, `/demo/ordinal`, `/demo/atlas` and `/demo/nostalgia`:
- assert HTTP 200 and no console errors
- when `--expect=live`, assert the page does not show its offline/recorded label
- when `--expect=offline`, assert it does show that label

Also assert that `/atlas` redirects to `/demo/atlas` and that `/demo/nostalgia/assets/hackathon.sample.json`
returns 200. Exit code 1 on any failure.

- [ ] **Step 2: Run it to verify it fails**

Run: `cd frontend && npx next build && (npx next start -p 3100 &) && sleep 5 && node ../scripts/smoke_demo.mjs --base=http://localhost:3100 --expect=offline`
Expected: FAIL (`/demo/synapse` is 404).

- [ ] **Step 3: Move the routes, update the paths, add redirects and `/demo`, replace `callAgent` with `runContract`**

- [ ] **Step 4: Verify with the backend stopped, then running**

Run: `npx tsc --noEmit && npx eslint src && npx next build`, start `next start -p 3100`, run the smoke check with
`--expect=offline`; then start `uvicorn jump_api.main:app --port 8000` and run it with `--expect=live`.
Expected: both smoke runs exit 0.

- [ ] **Step 5: Commit**

```bash
git add -A frontend scripts/smoke_demo.mjs
git commit -m "One website: demos under /demo, frontend talks to the FastAPI backend"
```

---

### Task 7: Product docs and dev tooling

**Files:**
- Create: `scripts/dev.sh`
- Modify (rewrite): `README.md`, `CLAUDE.md`, `docs/ARCHITECTURE.md`, `agents/*/README.md` (engine docs only)
- Delete: `docs/DEMO.md`

**Interfaces:**
- Produces: `bash scripts/dev.sh` starts `uvicorn jump_api.main:app --reload --port 8000` and `npm run dev` (port
  3000) with `JUMP_API_URL=http://127.0.0.1:8000`, and stops both on Ctrl-C.

- [ ] **Step 1: Write `scripts/dev.sh`** and check it

Run: `bash scripts/dev.sh & sleep 15; curl -s -o /dev/null -w "%{http_code}" localhost:3000/demo/atlas; curl -s localhost:8000/health; kill %1`
Expected: `200` and `{"status":"ok",...}`.

- [ ] **Step 2: Rewrite the docs**

- `README.md` describes Jump the product (promise, what works today, how to run, test and contribute) and the
  architecture (Next.js → FastAPI → four engines, shared contracts).
- `CLAUDE.md` carries the product-level rules from the spec: honesty, privacy, contracts, deterministic
  fallbacks, tests before claims, and commands. There's no per-session ownership any more.
- `docs/ARCHITECTURE.md` gets one diagram plus the contract handoff table.
- Each engine README explains what the engine does, its entry points and its tests. All marketplace,
  Agentverse and hackathon sections go.

- [ ] **Step 3: Run hygiene and everything**

Run: `python -m pytest -q shared/tests && ATLAS_OFFLINE=1 bash scripts/test-all.sh && (cd frontend && npx next build)`
Expected: all green.

- [ ] **Step 4: Commit and push**

```bash
git add -A
git commit -m "Product README, CLAUDE.md and architecture doc; scripts/dev.sh"
git push
```
