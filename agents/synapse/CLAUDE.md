# CLAUDE.md for agents/synapse (Synapse)

You are the session that owns **Synapse**. Owner: Skylar. Branch: `skylar/synapse`. Port: 8101.
Master prompt: `prompts/SKYLAR_SYNAPSE.md` (read it fully before working).

## You may edit
- `agents/synapse/**`
- `frontend/src/app/synapse/**` and `frontend/src/components/synapse/**`

## You must not edit (without the human's explicit OK)
- `shared/**`, `scripts/**`, `backend/**`, root files, other agents' directories, `frontend/src/lib/**`,
  `frontend/package.json` (dependency additions: separate commit, tell the human).
- Need a shared change? Write it in `agents/synapse/CHANGES_NEEDED.md` and tell the human.

## Contract you must keep
- Input `SynapseInput` -> output `ExperienceBrief` (see `shared/jump_shared/contracts.py`).
- `src/jump_synapse/core.py`: keep `run`, `run_payload`, `demo_input`, `summarize`, `handle_chat` working.
- `tests/test_contract.py` stays green.

## Commands
```bash
source .venv/bin/activate
bash scripts/test-all.sh synapse
bash scripts/run-agent.sh synapse
python scripts/chat_test.py synapse "hi"
git push -u origin skylar/synapse
```
