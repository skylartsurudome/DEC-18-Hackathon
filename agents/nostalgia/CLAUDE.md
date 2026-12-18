# CLAUDE.md for agents/nostalgia (Nostalgia)

You are the session that owns **Nostalgia**. Owner: Jared. Branch: `jared/nostalgia`. Port: 8104.
Master prompt: `prompts/JARED_NOSTALGIA.md` (read it fully before working).

## You may edit
- `agents/nostalgia/**`
- `frontend/src/app/nostalgia/**` and `frontend/src/components/nostalgia/**`

## You must not edit (without the human's explicit OK)
- `shared/**`, `scripts/**`, `backend/**`, root files, other agents' directories, `frontend/src/lib/**`,
  `frontend/package.json` (dependency additions: separate commit, tell the human).
- Need a shared change? Write it in `agents/nostalgia/CHANGES_NEEDED.md` and tell the human.

## Contract you must keep
- Input `NostalgiaInput` -> output `ExperienceRecap` (see `shared/jump_shared/contracts.py`).
- `src/jump_nostalgia/core.py`: keep `run`, `run_payload`, `demo_input`, `summarize`, `handle_chat` working.
- `tests/test_contract.py` stays green.

## Commands
```bash
source .venv/bin/activate
bash scripts/test-all.sh nostalgia
bash scripts/run-agent.sh nostalgia
python scripts/chat_test.py nostalgia "hi"
git push -u origin jared/nostalgia
```
