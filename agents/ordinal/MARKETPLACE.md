# Ordinal: marketplace listing (draft, owner session completes before publishing)

| Field | Value |
|---|---|
| Name | Ordinal by Jump |
| One-liner | Discover genuine availability by accounting for calendars, invisible workloads, personal preferences and competing obligations. |
| Keywords | scheduling, calendar, availability, students, productivity, fetch.ai, asi1 |
| Agent address | _fill after mailbox connect_ |
| Suggested pricing | _owner decides: free during the hackathon to maximize adoption; note intended paid tier_ |

## Detailed description
_(150-300 words: problem, what it does, why it is better than asking an LLM, who it is for.)_

## Example prompts
- "When can my 6 friends do a 2-night trip in January? Jordan has a midterm on the 19th."
- "I have an empty Sunday but two assignments and an exam Monday. How much time do I really have?"
- "Find the best 3 windows for a study group of 5 next week without touching anyone's protected study time."

## Sample input
See `shared/events/` for a real `OrdinalInput` payload. _(Paste a short version here.)_

## Sample output
_(Paste a short, real `SchedulingResult` output produced by the agent, not invented.)_

## How to connect
- ASI:One: search "Ordinal by Jump" or mention its address.
- Agent-to-agent: `AgentRequest(contract="OrdinalInput")` via `ctx.send_and_receive`, reply `AgentResponse`.
- Chat protocol: free text, or a JSON `OrdinalInput` object.

## Limitations
_(Be explicit: what is sample data, what is estimated, rate limits, languages, privacy boundaries.)_

## 30-second demo script
1. Send "hi" -> sample result explained.
2. Send your own input -> result.
3. Point out the one thing only this agent does.

## Developer integration example
_(Short, tested code snippet.)_

## Publishing checklist
- [ ] Private seed set (`ORDINAL_SEED`), address recorded in `docs/PUBLISHING.md`
- [ ] Running with `JUMP_MAILBOX=true`, mailbox connected via Agent Inspector
- [ ] Agentverse profile: name, avatar, README, keywords
- [ ] Live chat round-trip verified in Agentverse and ASI:One (date/time + who)
