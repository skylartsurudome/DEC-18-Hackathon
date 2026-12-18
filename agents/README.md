# agents/

One directory per Jump agent. Each is independently runnable, testable and publishable.

| Agent | Owner | Branch | Port | Entry point |
|---|---|---|---|---|
| Synapse | Skylar | `skylar/synapse` | 8101 | `agents/synapse/agent.py` |
| Ordinal | Jared | `jared/ordinal` | 8102 | `agents/ordinal/agent.py` |
| Atlas | Skylar | `skylar/atlas` | 8103 | `agents/atlas/agent.py` |
| Nostalgia | Jared | `jared/nostalgia` | 8104 | `agents/nostalgia/agent.py` |

Layout of every agent:

```
agent.py              uAgent entry point (chat protocol + structured protocol + REST)
src/jump_<agent>/     the engine: core.py (entry points), baseline.py (day-one heuristic), your modules
tests/                pytest; test_contract.py must stay green
fixtures/             agent-specific sample data (shared data lives in shared/fixtures/)
ui/                   standalone demo page for this agent
requirements.txt      agent-specific deps only
README.md             developer docs (also published to Agentverse as the agent README)
MARKETPLACE.md        Agentverse / ASI:One listing copy
CLAUDE.md             instructions for the Claude Code session that owns this agent
```
