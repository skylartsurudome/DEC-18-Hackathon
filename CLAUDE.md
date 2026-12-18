# CLAUDE.md: persistent instructions for every Claude Code session in this repo

You are working on **Jump** ("Make it out of the group chat"), a Fetch.ai hackathon product built by Skylar
and Jared with four parallel Claude sessions, one per agent. Read `README.md` for the full vision.

## Deadline and sponsors (read first)

**Submissions are due 6:00 PM PT on Fri Dec 18, 2026** (shelled.ai/winterhack). Plan backwards from that.
Read `docs/SPONSORS.md`: Shelled Simulations MCP (`integrations/shelled/simulations.py`, keyless, tested live),
Runware art (`integrations/runware/`), Jump on BAND (`integrations/band/jump_band/`), Finch skill
(`.claude/skills/finch-market/`, wallet setup only on a persistent Mac). Use them only where they do real work,
and label sources honestly.

## Which session are you?

Check your branch: `git rev-parse --abbrev-ref HEAD`.

| Branch | You own | Your master prompt |
|---|---|---|
| `skylar/synapse` | Synapse | `prompts/SKYLAR_SYNAPSE.md` |
| `skylar/atlas` | Atlas | `prompts/SKYLAR_ATLAS.md` |
| `jared/ordinal` | Ordinal | `prompts/JARED_ORDINAL.md` |
| `jared/nostalgia` | Nostalgia | `prompts/JARED_NOSTALGIA.md` |
| anything else | ask the human what you own before editing | |

Then read `agents/<your-agent>/CLAUDE.md`.

## Boundaries (parallel sessions depend on this)

- Edit only your agent's paths: `agents/<agent>/**`, `frontend/src/app/<agent>/**`, `frontend/src/components/<agent>/**`.
- Shared paths (`shared/**`, `scripts/**`, `backend/**`, `docs/**` except your agent's rows/sections, root files,
  `frontend/src/lib/**`, `frontend/package.json`) are read-only unless the human explicitly asks. If you truly
  need a contract change, prefer an **optional** field; write the proposal in your agent's `CHANGES_NEEDED.md`
  and tell the human.
- You run in your own git worktree. Never `cd` into another agent's worktree and never switch branches.
- Never force-push, never rebase shared history, never push to `main` or someone else's branch.
- Commit small and often on your branch; push with `git push -u origin <your-branch>`.

## Engineering rules

- Contracts: `shared/jump_shared/contracts.py` (pydantic v2). uAgents messages are pydantic **v1**: send contracts
  only via `jump_shared.envelope` (`AgentRequest`/`AgentResponse`), never nest v2 models in a uAgents `Model`.
- Keep `agents/<agent>/tests/test_contract.py` green. Run `bash scripts/test-all.sh <agent>` before every push.
- Keep `core.run(...)` signature and `core.handle_chat(text)` working: other agents, the conductor and the
  frontend call them.
- LLM calls go through `jump_shared.llm.get_llm()`. Default model `claude-opus-5-5`. Always keep a deterministic
  fallback (the mock provider returns `None`). Use code, not LLMs, for numbers, constraints and optimization.
- Every output sets `provenance` honestly (`live` / `mock` / `mixed`). UI must label sample data.
- Verify library APIs against current docs (uAgents 0.27, Next.js 16 has breaking changes: read
  `frontend/AGENTS.md`). Don't trust memory for SDK syntax.
- Secrets live only in the main checkout's `.env` (shared to worktrees via `JUMP_ENV_FILE`). Never print,
  log or commit them. `jump_shared.runtime.redact` scrubs log lines.
- Python 3.10-3.13, venv at `<worktree>/.venv` (`source .venv/bin/activate`). Ports: conductor 8100,
  synapse 8101, ordinal 8102, atlas 8103, nostalgia 8104, frontend 3000.

## Honesty rules (judges and users must be able to trust us)

- Never claim a deployment, registration, integration, test pass or simulation count you did not verify.
- "Published" = live chat round-trip verified through Agentverse/ASI:One.
- No fabricated stats, quotes, reviews, prices presented as live, or fake social proof.
- Fixture people are fictional. Real media/messages only when voluntarily contributed and approved.

## Done means

Working code on your branch, tests green, agent runs (`bash scripts/run-agent.sh <agent>`), chat protocol answers
(`python scripts/chat_test.py <agent> "hi"`), `agents/<agent>/README.md` (including its **Status** section) and `MARKETPLACE.md` updated, and a short handoff
note at the end of that README. (The root README §2 table is updated during integration, not on agent branches,
to avoid merge conflicts.)
