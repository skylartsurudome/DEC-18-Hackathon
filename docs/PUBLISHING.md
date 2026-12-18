# Publishing Jump agents to Agentverse and ASI:One

Verified against uAgents 0.27.0 / uagents-core 0.4.13 (Dec 2026). Fetch.ai changes fast: if a step below does
not match what you see, check https://innovationlab.fetch.ai/resources/docs and https://uagents.fetch.ai/docs
and update this file.

## What makes an agent ASI:One-discoverable

1. It implements the **Agent Chat Protocol** with its manifest published
   (`agent.include(chat_proto, publish_manifest=True)`): done by `attach_chat()`.
2. It is **reachable** by Agentverse: mailbox mode (`mailbox=True`) or a public HTTPS endpoint.
3. It is **registered** (Almanac API registration happens automatically at startup; the mailbox connection
   registers it on Agentverse).
4. It has a **good profile**: clear name, description, README (the agent's `README.md` is passed as
   `readme_path` and published), keywords/tags. ASI:One matches user requests against this text.

## Step by step (per agent)

```bash
bash scripts/setup.sh                          # once: private seeds in .env
JUMP_MAILBOX=true bash scripts/run-agent.sh synapse
```

1. In the log, find `Agent inspector available at https://agentverse.ai/inspect/?uri=...&address=agent1...`.
2. Open it (logged into agentverse.ai), click **Connect**, choose **Mailbox**, click **Finish**.
3. In Agentverse -> *Agents* -> your agent: set the name ("Synapse by Jump"), avatar, short description, and
   check the README rendered. Add keywords from the agent's `MARKETPLACE.md`.
4. Test in Agentverse chat and in ASI:One (asi1.ai): ask a question from `MARKETPLACE.md` "Example prompts".
5. Test from another machine/process: `python scripts/chat_test.py <agent1...address> "hi"` (with
   `JUMP_LOCAL=false` if the address isn't local).
6. Record the result below. Only then call it published.

Keep the process running (laptop awake, `caffeinate -dimsu` on macOS) or deploy it to an always-on host. For a
hosted deployment, uagents-core provides `uagents_core.utils.registration.register_chat_agent` to register an
agent that runs behind your own HTTPS endpoint; read its docstring before using it.

## Registration verification checklist (fill in when true)

| Agent | Address | Mailbox connected | Profile + README | Agentverse chat OK | ASI:One found & answered | Verified by / time |
|---|---|---|---|---|---|---|
| Synapse | | | | | | |
| Ordinal | | | | | | |
| Atlas | | | | | | |
| Nostalgia | | | | | | |
| Conductor (optional) | | | | | | |

## Troubleshooting

- **"I do not have enough funds to register on Almanac contract"**: expected; Almanac **API** registration
  still succeeds and is sufficient for discovery via Agentverse.
- **Address changed:** the seed changed. Seeds live in the main checkout's `.env`; restore it from backup.
- **ASI:One doesn't pick the agent:** improve README/description keywords, make sure the chat manifest was
  published (log line `Manifest published successfully: AgentChatProtocol`), and that the agent replies within ~60 s.
- **Two machines, same agent:** never run the same seed on two machines at once.
