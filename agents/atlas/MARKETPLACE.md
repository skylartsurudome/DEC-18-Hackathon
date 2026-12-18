# Atlas: marketplace listing (draft, owner session completes before publishing)

| Field | Value |
|---|---|
| Name | Atlas by Jump |
| One-liner | Evaluate hundreds of possible experience configurations and identify the three best options for your group's preferences, schedule and budget. |
| Keywords | travel, trip-planning, optimization, simulation, group-travel, fetch.ai, asi1 |
| Agent address | _fill after mailbox connect_ |
| Suggested pricing | _owner decides: free during the hackathon to maximize adoption; note intended paid tier_ |

## Detailed description
_(150-300 words: problem, what it does, why it is better than asking an LLM, who it is for.)_

## Example prompts
- "Plan a 2-night Tahoe ski trip for 6 people leaving from Berkeley, max $240 per person for one of us."
- "Give me the best overall, best value and most memorable version of this weekend trip."
- "How much do we save if we cook instead of eating out, and what do we lose?"

## Sample input
See `shared/events/` for a real `AtlasInput` payload. _(Paste a short version here.)_

## Sample output
_(Paste a short, real `AtlasPlan` output produced by the agent, not invented.)_

## How to connect
- ASI:One: search "Atlas by Jump" or mention its address.
- Agent-to-agent: `AgentRequest(contract="AtlasInput")` via `ctx.send_and_receive`, reply `AgentResponse`.
- Chat protocol: free text, or a JSON `AtlasInput` object.

## Limitations
_(Be explicit: what is sample data, what is estimated, rate limits, languages, privacy boundaries.)_

## 30-second demo script
1. Send "hi" -> sample result explained.
2. Send your own input -> result.
3. Point out the one thing only this agent does.

## Developer integration example
_(Short, tested code snippet.)_

## Publishing checklist
- [ ] Private seed set (`ATLAS_SEED`), address recorded in `docs/PUBLISHING.md`
- [ ] Running with `JUMP_MAILBOX=true`, mailbox connected via Agent Inspector
- [ ] Agentverse profile: name, avatar, README, keywords
- [ ] Live chat round-trip verified in Agentverse and ASI:One (date/time + who)
