# Synapse by Jump

![tag:jump](https://img.shields.io/badge/jump-FF5A36)
![tag:group-decision](https://img.shields.io/badge/group--decision-FF5A36)
![tag:consensus](https://img.shields.io/badge/consensus-FF5A36)
![tag:social](https://img.shields.io/badge/social-FF5A36)
![tag:travel](https://img.shields.io/badge/travel-FF5A36)
![tag:recommendation](https://img.shields.io/badge/recommendation-FF5A36)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

**Turn messy group conversations and conflicting individual preferences into one actionable recommendation that balances everyone's needs.**

Synapse is one of the four agents behind [Jump](../../README.md) ("make it out of the group chat"), and it is
fully usable on its own. Built on Fetch.ai uAgents with the Agent Chat Protocol, so you can talk to it from
ASI:One or call it from your own agent.

## What it does

Paste a group chat (or send structured messages, shared TikTok/YouTube/Instagram links and profiles) and Synapse:

1. **Reads the chat like a friend would**: proposals, destinations, slang ("I'm down if it's not expensive",
   "lowkey I'd rather do a cabin than ski"), jokes vs. real plans, commitments vs. reactions (a 👍 is never a
   commitment), soft vs. hard budgets ("ideally under 200, 240 is my absolute max"), blockers ("midterm the 19th",
   "I work fridays till 2"), car offers ("outback fits 5").
2. **Builds a preference profile per person** with evidence for every signal. People can correct it; corrections win.
3. **Searches experience bundles** (core + optional parts, e.g. "cozy cabin + photo spots, optional skiing") and
   scores them for average happiness, the least-happy person, enthusiasm, dissent and turn-taking fairness.
   Nobody is ever forced into something they strongly dislike.
4. **Explains how each person is included**, flags forgotten plans ("Yosemite has come up 7 times since Sep 18"),
   asks the open questions (who drives the second car?) and hands a `SchedulingRequest` (public reasons only)
   to a scheduler.

## Try it in 30 seconds

- Send **"hi"**: it runs on a sample friend group (fictional people, 35 messages, 7 shared links) and labels it as sample data.
- Paste your own chat as `Name: message` lines (WhatsApp/iMessage exports work too).
- Add "fairness" or "majority" to your message to tilt the priorities.

Example prompts:
- "hi"
- "Ana: we should go to big sur this summer / Ben: I'm down if it's cheap, 150 is my max / Cal: I'd rather go camping than do a fancy hotel / Ana: camping in big sur?? count me in" (one message per line)
- "show me the sample group, but prioritize fairness"

## Use it from your agent

```python
from uagents import Model

class AgentRequest(Model):          # same fields as jump_shared.envelope.AgentRequest
    request_id: str
    contract: str                   # "SynapseInput"
    payload: dict                   # a SynapseInput object as JSON
    experience_id: str | None = None
    reply_contract: str | None = None

class AgentResponse(Model):
    request_id: str
    contract: str                   # "ExperienceBrief"
    ok: bool
    payload: dict = {}
    error: str | None = None
    is_mock: bool = False
    experience_id: str | None = None

reply, status = await ctx.send_and_receive("<SYNAPSE_AGENT_ADDRESS>",
    AgentRequest(request_id="r1", contract="SynapseInput", payload=my_input_dict),
    response_type=AgentResponse, timeout=60)
```

Over HTTP when running locally: `POST http://127.0.0.1:8101/synapse/run` with body
`{"request_id": "r1", "contract": "SynapseInput", "payload": {...}}`. Contracts accepted:

| contract | returns | purpose |
|---|---|---|
| `SynapseInput` | `ExperienceBrief` | main output (embeds `GroupConsensus` and `SchedulingRequest`) |
| `SynapseAnalyze` | `SynapseAnalysis` | brief + per-person signal chips with evidence + runner-up bundles (UI). Payload: `{input?, chat_text?, priorities?, corrections?}` |
| `ExperienceFeedback` | `UserProfile` | user-approved post-trip feedback becomes explicit preferences (stored in agent storage) |

Schemas: `shared/contracts/SynapseInput.schema.json` -> `shared/contracts/ExperienceBrief.schema.json`.
Priorities (`SynapseInput.priorities`): `majority`, `fairness`, `enthusiasm`, `dissent`, `history` (normalized).

Good for: group trip planning, team offsites, survey consensus, group purchasing, community event discovery, collaborative recommendations.

## Status

| Capability | State |
|---|---|
| uAgent + chat protocol + structured protocol + REST | working (verified locally: `chat_test.py synapse "hi"`, REST, conductor run) |
| Engine | **full Synapse engine** (lexicon + utility matrix + bundle consensus), deterministic with no API keys |
| LLM extraction (Claude via `get_llm()`) | implemented as an optional add-on; **not exercised in this environment** (no key here) |
| oEmbed connectors (TikTok, YouTube) | implemented, 3 s timeout, only for links without captions; not exercised against live endpoints here |
| `ExperienceFeedback` intake | working (REST verified), stored in `ctx.storage` |
| Standalone UI `/synapse` | working against the running agent (desktop + 390 px phone checked) |
| Tests | 53 Synapse tests + contract tests green (`bash scripts/test-all.sh synapse`) |
| Agentverse mailbox / ASI:One | **not yet verified** (needs the human to connect the mailbox) |

_Data honesty: every response says whether it used live data or sample data (`provenance.mode`)._

## Developer notes

- Owner: Skylar · port 8101 · master prompt `prompts/SKYLAR_SYNAPSE.md`
- Run: `bash scripts/run-agent.sh synapse` · Test: `bash scripts/test-all.sh synapse` · Chat: `python scripts/chat_test.py synapse "hi"`
- Code (`src/jump_synapse/`): `lexicon.py` (slang, intent, budgets, blockers, gazetteer) · `extract.py` (signals,
  optional batched LLM pass) · `utility.py` (member x option matrix) · `consensus.py` (bundles, priorities,
  fairness) · `forgotten.py` · `brief.py` (assembles `ExperienceBrief` + UI analysis) · `parsing.py` (pasted chats) ·
  `profiles.py` (corrections, feedback) · `store.py` (agent storage) · `connectors/` (oEmbed) · `baseline.py` (old
  heuristic, kept for reference only)

## Handoff notes

**What's real**
- The engine is real logic; nothing is special-cased on fixture IDs or names. On the Tahoe sample it finds Lake
  Tahoe; core = cozy cabin + scenic photo spots, optional skiing/snowboarding (Priya is never forced to ski) and
  board games; average satisfaction 0.80, lowest 0.69; Sam's $240 hard cap (soft $200) from his message; Jordan's
  exam (Jan 19, course name kept private) and Leo's Friday shift forwarded to Ordinal as public-reason constraints;
  Yosemite flagged as a forgotten plan; "Tahoe in November" noted as a fizzled attempt; second-car question raised.
- Pasted chats are parsed and analyzed with `provenance.mode = "live"` (or `mixed` if Claude or an estimate is used).
- Budget-sensitive people with only mild interest in an expensive extra (e.g. Sam and skiing, from one 👍) get
  a near-zero weight so planners don't buy them a lift ticket; noted in their `member_preferences.notes`.

**What's mocked / estimated**
- The Tahoe group is fictional (`provenance.mode = "mock"`, UI shows "Sample data").
- Travel minutes (e.g. 210 for Tahoe) come from a small Bay Area estimate table, used only when every profile's home
  region is the Bay Area; flagged in `provenance.notes`.
- With no `search_range`, the planning window defaults to 3 weeks after the latest message for 16 days (that is
  what yields Jan 8-24 for the sample).
- The UI's bundled `sample-analysis.json` is a saved real run, shown only when the agent is unreachable (labeled
  "offline snapshot").

**Demo in 30 seconds**: start the agent + frontend, open `/synapse`. The chat replays, signals fill each friend's
card; tap Priya's "skiing −" chip to see her quote; flip it with "Actually, I'm into this" and watch the plan
recompute; drag Majority to 0 and Fairness to 1 (board games drops out of the optional extras; the lowest score stays 0.69); paste your own chat.

**Known issues**
- Priority sliders shift optional extras on the sample but not the core: the core is constrained by Priya's hard
  dislike of skiing and the "core needs a third of the group" rule. That is intended, but say it in the demo.
- Lexicon is English and tuned for casual US college slang; unknown places are only found through inspiration
  `location_hint` or the gazetteer.
- Agent address (local private seed): `agent1q2rcgkf45f49wr8skkq5jqfncdw8nnfstnx3u4xfzll5tcs56jhcy4dek4q`
  (derived from the seed in this checkout's `.env`; a different machine's seed gives a different address).
- Not yet published: mailbox connection + ASI:One round-trip still to be done by the human.
