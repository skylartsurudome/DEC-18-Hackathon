## Fetch.ai registration (do this as soon as the agent answers "hi" well, not at the end)

The runtime already gives {TITLE} an identity, the Agent Chat Protocol (manifest published), a structured
protocol and REST. Your job is to make registration real and verified:

1. Confirm a private seed exists: `grep -c '^{UPPER}_SEED=.' "$JUMP_ENV_FILE"` should print 1 (do not print the
   value). If missing, run `bash scripts/setup.sh {AGENT}`.
2. Pass the agent README to Agentverse: `build_agent(..., readme_path=HERE / "README.md")` already does. Make
   `agents/{AGENT}/README.md` excellent: it is what ASI:One reads to decide whether to route a user to you.
3. Run with the mailbox: `JUMP_MAILBOX=true bash scripts/run-agent.sh {AGENT}`. The log prints
   `Agent inspector available at https://agentverse.ai/inspect/?...`. **Ask the human** ({OWNER}) to open it while
   logged into agentverse.ai, click **Connect -> Mailbox -> Finish**, then set the agent's name ("{TITLE} by Jump"),
   avatar and keywords in Agentverse.
4. Verify a live round-trip: the human chats with the agent in Agentverse and in ASI:One (asi1.ai) using an
   example prompt from `MARKETPLACE.md`; you also run `JUMP_LOCAL=false python scripts/chat_test.py <address> "hi"`
   from a separate process. Record address, time and result in `agents/{AGENT}/README.md` (Status) and tell the
   human to add the row in `docs/PUBLISHING.md` during integration.
5. Never claim "published" before step 4 succeeds. If something in this flow differs from what you observe,
   check the current docs (innovationlab.fetch.ai/resources/docs, uagents.fetch.ai/docs) and adapt.

Keep the agent process alive during judging (`caffeinate -dimsu` on macOS, or deploy to an always-on host; the
human decides about hosting).

## Agentverse publishing and marketplace listing

Complete `agents/{AGENT}/MARKETPLACE.md` with real content (no invented numbers):
- Compelling name and one-sentence description (draft provided; improve it).
- Detailed description (150-300 words): problem, what it does, why it beats a generic LLM prompt, who it's for.
- Three example prompts that produce impressive answers **on the sample data in under 30 seconds**.
- Sample input (short real JSON) and sample output (pasted from an actual run).
- Connection instructions: ASI:One, chat protocol (free text or JSON), structured `AgentRequest`, REST.
- Recommended initial pricing (free during the hackathon to maximize adoption; describe the intended paid tier).
- Clear limitations (what is sample data, what is estimated, privacy boundaries).
- 30-second demo script and a tested developer integration snippet.
- Publishing + verification checklist (ticked only when true).

Chat UX for marketplace users: "hi" or any free text must produce a useful, labeled sample result plus one line
explaining how to send their own data. JSON input matching your input contract must work. Malformed input gets a
helpful message, never a stack trace. Replies must fit comfortably in a chat window (markdown, under ~3,500 characters).

## Time-based priorities

First, ask the human for the exact submission deadline (one short question), compute the hours remaining, and
write the phase plan with clock times at the top of `agents/{AGENT}/README.md` (Handoff notes). Then follow it:

| Share of remaining time | Phase | Exit criterion |
|---|---|---|
| first 10% | Orient + minimum viable engine | You read the repo, the agent runs, tests green, chat "hi" returns something better than the baseline |
| next 10% | **Publish the MVP** | Mailbox connected, live ASI:One/Agentverse round-trip verified, MARKETPLACE.md first version |
| next 35% | Core engine (the Priority 1 features below) | Deterministic path complete and tested; LLM path optional on top |
| next 20% | Standalone UI on `frontend/src/app/{AGENT}` | Demo-able scene for the final presentation, works against the running agent |
| next 10% | External agents + polish | At least one external marketplace agent genuinely used (if relevant), logged in docs/EXTERNAL_AGENTS.md row for the integration session |
| last 15% | Freeze, integrate, rehearse | No new features. Merge readiness, demo rehearsal, handoff notes |

If you fall behind, cut Priority 2 first, then UI polish, never the published agent or the contract tests.

## Final integration procedure

1. `bash scripts/test-all.sh {AGENT}` green; `python scripts/pipeline_offline.py` still runs end to end with your
   engine (it imports `jump_{AGENT}.core`).
2. `bash scripts/run-demo.sh --once` succeeds with your agent (the conductor trace shows your hop `ok: true`).
3. Your outputs still validate against the shared contracts; if you added optional fields, regenerate nothing
   shared yourself: describe them in your handoff notes.
4. Commit, `git push -u origin {BRANCH}`, and tell the human the branch is ready to merge into `main`
   (`docs/INTEGRATION.md` has the merge commands). Do not merge it yourself unless the human asks.
5. After the human merges other agents into `main`, run `bash scripts/sync.sh` and re-run the tests.
6. Update the handoff notes at the end of `agents/{AGENT}/README.md`: what's real, what's mocked, how to demo
   it in 30 seconds, known issues, the agent address.

## Final reminder

You own {TITLE} as if it were your own startup with a demo tomorrow. Ship a working, published, honest,
beautiful agent. Start now: read the files listed in section 2, run the tests, then build.
