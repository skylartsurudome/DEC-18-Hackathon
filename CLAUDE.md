# CLAUDE.md: instructions for every Claude Code session in this repo

You are working on **Jump** ("Make it out of the group chat"), a startup product by Skylar and Jared that turns
plans friends throw around in a group chat into real, affordable trips, and the trips into recaps people share.
Read `README.md` first. The current design is `docs/superpowers/specs/2026-12-19-jump-startup-design.md`.

## Layout

- `agents/<engine>/src/jump_<engine>/`: the four engines (Synapse, Ordinal, Atlas, Nostalgia), plain Python
  packages installed by the root `pyproject.toml`. Entry points live in each `core.py`.
- `shared/jump_shared/`: contracts (`contracts.py`, pydantic v2, the source of truth), LLM provider, fixtures, ids.
- `backend/jump_api/`: the FastAPI app. The plan API for real groups (`plans.py`, `orchestrate.py` maps answers into
  the engines, `events.py`, `memories.py`, `recap.py`; SQLAlchemy models in `models.py`; photos in `media.py`;
  `ratelimit.py`), and `POST /v1/run {contract, payload}` through `registry.HANDLERS` for the demos. Tests in
  `backend/tests/`.
- `frontend/`: the Next.js 16 website. Product pages in `src/app/(product)` (`/`, `/new`, `/p/[id]`) use
  `src/lib/plan-client.ts` (device tokens in localStorage) through the proxy `src/app/api/v1/[...path]`; the demos
  under `/demo` call `src/lib/agents.ts` (`runContract`). The browser never calls the backend directly.
- `scripts/`: setup, dev servers, tests, browser smoke check, offline pipeline, fixture and schema builders.

## Engineering rules

- Contracts: change `shared/jump_shared/contracts.py` only additively (optional fields) unless you bump
  `CONTRACT_VERSION`; re-export schemas with `python scripts/export_schemas.py`.
- Keep `core.run(...)` signatures and every engine's `tests/test_contract.py` green.
- LLM calls go through `jump_shared.llm.get_llm()` (Anthropic, default `claude-opus-5-5`). Always keep a
  deterministic fallback: with no key the mock provider returns `None`. Use code, not LLMs, for numbers,
  constraints and optimization.
- Every output sets `provenance` honestly (`live` / `mock` / `mixed`). The UI labels sample data.
- Verify library APIs against current docs before writing code (Next.js 16 has breaking changes: read
  `frontend/AGENTS.md`). Don't trust memory for SDK syntax.
- Secrets live only in `.env` (gitignored). Never print, log or commit them.
- Python 3.10-3.13, venv at `.venv` (`source .venv/bin/activate`).
- The hackathon-era platform integrations are gone for good: `shared/tests/test_repo_hygiene.py` fails if they
  come back.

## Honesty and privacy rules (users must be able to trust us)

- Never claim a deployment, integration, test pass or simulation count you did not verify.
- No fabricated stats, quotes, reviews, prices presented as live, or fake social proof. No fake urgency.
- A friend's budget, calendar details and chat lines are private to them.
- Fixture people are fictional. Real media and messages only when voluntarily contributed.
- Nothing is booked or paid without a person's explicit approval.

## Commands

```bash
bash scripts/setup.sh                 # venv + engines and backend (editable) + frontend deps + .env
bash scripts/dev.sh                   # backend :8000 + website :3000
bash scripts/test-all.sh              # every test suite + the offline pipeline
python scripts/pipeline_offline.py    # Synapse -> Ordinal -> Atlas -> Nostalgia on the sample, in-process
node scripts/smoke_demo.mjs --base=http://localhost:3100 --expect=live   # demos in a real browser
node scripts/e2e_plan_flow.mjs --base=http://localhost:3100             # a real plan, two browsers
```

## Done means

Working code, tests green (`bash scripts/test-all.sh`), docs updated where behavior changed, committed and pushed
on the working branch. Never push to `main` without the human's say-so.
