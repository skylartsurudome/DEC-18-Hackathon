# Synapse: marketplace listing (draft, owner session completes before publishing)

| Field | Value |
|---|---|
| Name | Synapse by Jump |
| One-liner | Turn messy group conversations and conflicting individual preferences into one actionable recommendation that balances everyone's needs. |
| Keywords | group-decision, consensus, social, travel, recommendation, fetch.ai, asi1 |
| Agent address | _fill after mailbox connect_ |
| Suggested pricing | _owner decides: free during the hackathon to maximize adoption; note intended paid tier_ |

## Detailed description
_(150-300 words: problem, what it does, why it is better than asking an LLM, who it is for.)_

## Example prompts
- "My friends keep saying we should go somewhere this winter. Here's our chat: ... What should we actually do?"
- "Six of us want different things: skiing, a cozy cabin, photography. One person has a $200 budget. What plan works for everyone?"
- "Which plans has my group talked about the most but never done?"

## Sample input
See `shared/events/` for a real `SynapseInput` payload. _(Paste a short version here.)_

## Sample output
_(Paste a short, real `ExperienceBrief` output produced by the agent, not invented.)_

## How to connect
- ASI:One: search "Synapse by Jump" or mention its address.
- Agent-to-agent: `AgentRequest(contract="SynapseInput")` via `ctx.send_and_receive`, reply `AgentResponse`.
- Chat protocol: free text, or a JSON `SynapseInput` object.

## Limitations
_(Be explicit: what is sample data, what is estimated, rate limits, languages, privacy boundaries.)_

## 30-second demo script
1. Send "hi" -> sample result explained.
2. Send your own input -> result.
3. Point out the one thing only this agent does.

## Developer integration example
_(Short, tested code snippet.)_

## Publishing checklist
- [ ] Private seed set (`SYNAPSE_SEED`), address recorded in `docs/PUBLISHING.md`
- [ ] Running with `JUMP_MAILBOX=true`, mailbox connected via Agent Inspector
- [ ] Agentverse profile: name, avatar, README, keywords
- [ ] Live chat round-trip verified in Agentverse and ASI:One (date/time + who)
