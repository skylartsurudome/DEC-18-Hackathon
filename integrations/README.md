# integrations/

Cross-agent adapters for external services and other teams' marketplace agents live **inside the agent that
uses them** (`agents/<agent>/src/jump_<agent>/adapters/`) so each session owns its own code.

This directory holds only shared, agent-agnostic helpers that more than one agent needs (added during
integration), and `external_agents/` notes. Log every real external integration in `docs/EXTERNAL_AGENTS.md`.

Adapter rules:
- One class per source with a `fetch(...)` method returning our contract types, plus `is_live: bool`.
- Timeout every call; on failure return the fixture fallback with `SourceRef(is_mock=True)`.
- Credentials only from environment variables; never log them.
