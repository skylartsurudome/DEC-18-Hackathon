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

## tom-jerry/: BAND onboarding pair (status: verified)
Followed https://github.com/band-ai/add-band/blob/main/claude/bootstrap-prompt.md with the Claude Agent SDK adapter.
"Tom" was already taken on the account, so the pair is **Tom (Jump)** / **Jerry (Jump)** (prompts get those names).
Tom passed BAND's `verify_agent_reply.py` check. `claude-agent-sdk==0.2.195` is pinned (band-sdk 9.3.1 imports an
internal that newer releases removed). Run: `cd integrations/band/tom-jerry && uv sync && uv run python tom_agent.py`
(and `jerry_agent.py` in a second terminal). Needs `agent_config.yaml` (gitignored) and Claude Code logged in.
Then on app.band.ai: Chats -> new chat -> add **Tom (Jump)** -> `@Tom (Jump) catch jerry`.
