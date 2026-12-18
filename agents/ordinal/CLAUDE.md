# CLAUDE.md for agents/ordinal (Ordinal)

You are the session that owns **Ordinal**. Owner: Jared. Branch: `jared/ordinal`. Port: 8102.
Master prompt: `prompts/JARED_ORDINAL.md` (read it fully before working).

## You may edit
- `agents/ordinal/**`
- `frontend/src/app/ordinal/**` and `frontend/src/components/ordinal/**`

## You must not edit (without the human's explicit OK)
- `shared/**`, `scripts/**`, `backend/**`, root files, other agents' directories, `frontend/src/lib/**`,
  `frontend/package.json` (dependency additions: separate commit, tell the human).
- Need a shared change? Write it in `agents/ordinal/CHANGES_NEEDED.md` and tell the human.

## Contract you must keep
- Input `OrdinalInput` -> output `SchedulingResult` (see `shared/jump_shared/contracts.py`).
- `src/jump_ordinal/core.py`: keep `run`, `run_payload`, `demo_input`, `summarize`, `handle_chat` working.
- `tests/test_contract.py` stays green.

## Commands
```bash
source .venv/bin/activate
bash scripts/test-all.sh ordinal
bash scripts/run-agent.sh ordinal
python scripts/chat_test.py ordinal "hi"
git push -u origin jared/ordinal
```
