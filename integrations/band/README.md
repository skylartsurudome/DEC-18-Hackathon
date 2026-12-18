# BAND integrations

## jump_band/: Jump as a BAND agent
See `docs/SPONSORS.md` (BAND section). Files: `planner.py` (pure, testable: chat history -> Synapse -> Ordinal ->
Atlas -> reply), `jump_agent.py` (BAND `SimpleAdapter`, no LLM key needed), `register_jump.sh` (one-time
registration, writes gitignored `agent_config.yaml`).

Test offline without BAND:
```bash
source .venv/bin/activate
python -c "import sys; sys.path.insert(0,'integrations/band/jump_band'); from planner import plan_from_chat; \
print(plan_from_chat([{'sender_name':'Maya','content':'we need to go to tahoe and ski'},{'sender_name':'Sam','content':'down if cheap'}]))"
```

## tom-jerry/: BAND onboarding pair (status: blocked by a name conflict)
The official bootstrap (https://github.com/band-ai/add-band/blob/main/claude/bootstrap-prompt.md) was followed
with the Claude Agent SDK adapter. Registering "Tom" returned HTTP 422 "name has already been taken", so the account
already has a Tom. No new agents were created, deleted or renamed.

To finish on a Mac (Claude Code installed and logged in):
1. Open app.band.ai -> Agents. If Tom and Jerry exist and you still have their keys from the earlier run, use that project.
2. Otherwise paste the bootstrap instructions into Claude Code with your BAND user key and ask it to use the names
   "Tom (Jump)" and "Jerry (Jump)" (the bootstrap's register step reads `BAND_AGENT_NAME`).
