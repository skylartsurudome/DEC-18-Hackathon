# Nostalgia: marketplace listing (draft, owner session completes before publishing)

| Field | Value |
|---|---|
| Name | Nostalgia by Jump |
| One-liner | Transform photos, videos, conversations and shared experiences into a personalized, emotionally engaging recap people actually want to share. |
| Keywords | memories, recap, photos, storytelling, social, fetch.ai, asi1 |
| Agent address | _fill after mailbox connect_ |
| Suggested pricing | _owner decides: free during the hackathon to maximize adoption; note intended paid tier_ |

## Detailed description
_(150-300 words: problem, what it does, why it is better than asking an LLM, who it is for.)_

## Example prompts
- "Make a recap of our Tahoe trip from these photos and our group chat."
- "What was the funniest moment of our trip, based on the chat reactions?"
- "Create group awards for our hackathon team from our messages and photos."

## Sample input
See `shared/events/` for a real `NostalgiaInput` payload. _(Paste a short version here.)_

## Sample output
_(Paste a short, real `ExperienceRecap` output produced by the agent, not invented.)_

## How to connect
- ASI:One: search "Nostalgia by Jump" or mention its address.
- Agent-to-agent: `AgentRequest(contract="NostalgiaInput")` via `ctx.send_and_receive`, reply `AgentResponse`.
- Chat protocol: free text, or a JSON `NostalgiaInput` object.

## Limitations
_(Be explicit: what is sample data, what is estimated, rate limits, languages, privacy boundaries.)_

## 30-second demo script
1. Send "hi" -> sample result explained.
2. Send your own input -> result.
3. Point out the one thing only this agent does.

## Developer integration example
_(Short, tested code snippet.)_

## Publishing checklist
- [ ] Private seed set (`NOSTALGIA_SEED`), address recorded in `docs/PUBLISHING.md`
- [ ] Running with `JUMP_MAILBOX=true`, mailbox connected via Agent Inspector
- [ ] Agentverse profile: name, avatar, README, keywords
- [ ] Live chat round-trip verified in Agentverse and ASI:One (date/time + who)
