# CLAUDE.md for agents/atlas (Atlas)

You are the session that owns **Atlas**. Owner: Skylar. Branch: `skylar/atlas`. Port: 8103.
Master prompt: `prompts/SKYLAR_ATLAS.md` (read it fully before working).

## You may edit
- `agents/atlas/**`
- `frontend/src/app/atlas/**` and `frontend/src/components/atlas/**`

## You must not edit (without the human's explicit OK)
- `shared/**`, `scripts/**`, `backend/**`, root files, other agents' directories, `frontend/src/lib/**`,
  `frontend/package.json` (dependency additions: separate commit, tell the human).
- Need a shared change? Write it in `agents/atlas/CHANGES_NEEDED.md` and tell the human.

## Contract you must keep
- Input `AtlasInput` -> output `AtlasPlan` (see `shared/jump_shared/contracts.py`).
- `src/jump_atlas/core.py`: keep `run`, `run_payload`, `demo_input`, `summarize`, `handle_chat` working.
- `tests/test_contract.py` stays green.

## Commands
```bash
source .venv/bin/activate
bash scripts/test-all.sh atlas
bash scripts/run-agent.sh atlas
python scripts/chat_test.py atlas "hi"
git push -u origin skylar/atlas
```
