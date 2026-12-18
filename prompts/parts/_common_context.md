## 1. Complete product context (read all of it, it changes your decisions)

**Jump** is a social coordination platform powered by four autonomous Fetch.ai agents. It solves a universal
problem with a cultural name: plans that never **make it out of the group chat**. Friends send TikToks of cabins,
say "we should go skiing", react with fire emojis, and nothing happens, because nobody wants to own the
logistics: who's free, what everyone can afford, where to stay, how to get there, what to do, who pays.

Jump removes that friction. Our agents understand the group's interests, find when everyone is genuinely free,
research and simulate possible experiences, optimize them around everyone's preferences and budgets, and present
a finished plan people can join with one tap. After the experience, Jump creates an emotional, personalized recap,
and the last slide asks "Where are we going next?", restarting the loop.

Lifecycle Jump owns: inspiration -> interest -> coordination -> planning -> commitment -> experience -> memories -> inspiration.
Slogan: **MAKE IT OUT OF THE GROUP CHAT.** Mission: more meaningful human connection by removing the friction of
spending time together.

The four agents (each also an independent marketplace product):

| Agent | Job | Owner | Branch | Port |
|---|---|---|---|---|
| **Synapse** | Social intelligence: what does the group actually want? Chat + inspiration + preferences -> balanced consensus -> `ExperienceBrief` | Skylar | `skylar/synapse` | 8101 |
| **Ordinal** | Time intelligence: when is everyone *genuinely* free (calendars + invisible workload), personal agents negotiate -> `SchedulingResult` | Jared | `jared/ordinal` | 8102 |
| **Atlas** | Planning engine: generate and evaluate 100+ real configurations -> Best Overall / Best Value / Most Memorable -> event card + RSVP | Skylar | `skylar/atlas` | 8103 |
| **Nostalgia** | Memory intelligence: photos, videos, chat moments -> Spotify-Wrapped-style recap people want to share | Jared | `jared/nostalgia` | 8104 |

The canonical demo: six college friends (fictional: Maya, Theo, Priya, Jordan, Sam, Leo) have months of Tahoe
TikToks in their chat. Theo sends "Bro are we ever actually going to Tahoe?". Synapse forms a consensus (cozy cabin
+ skiing + photography; Sam's hard budget cap is $240), Ordinal notices Jordan's "free" Sunday hides a Chem 1A
midterm and two Data 8 assignments and protects study time, Atlas evaluates hundreds of trip configurations and
returns three distinct options, friends tap "I'm In" on an event card, and Nostalgia later turns the (explicitly
labeled sample) completed trip into a story recap.

Judges see six scenes: the problem -> Synapse -> Ordinal -> Atlas -> commitment -> Nostalgia. We compete on product
quality **and** on marketplace adoption: other hackathon teams should be able to discover our agents on Agentverse /
ASI:One and use them in their own products. The hackathon also requires us to integrate creations from at least
three other creators. Sponsor tracks worth considering: Best Use of Fetch.ai, Most Popular Agent, BAND agent-to-agent
communication, Finch Skills, AdaL, Runware (verify each track's current rules before investing time).

## 2. The repository you are in (already built for you; do not rebuild it)

The lead session set up a monorepo with a working end-to-end pipeline. Before you write code, read:
`README.md`, `CLAUDE.md`, `docs/ARCHITECTURE.md`, `docs/INTEGRATION.md`, `docs/PUBLISHING.md`,
`shared/jump_shared/contracts.py`, `shared/jump_shared/runtime.py`, `shared/jump_shared/llm.py`, and everything in
your agent directory.

What already works (verified by the lead session, Dec 18 2026):
- `shared/jump_shared/`: pydantic v2 contracts (34 models), envelope wire format, agent runtime (identity from
  seed, Agent Chat Protocol with manifest, structured protocol `jump-<agent>`, REST `GET /health` +
  `POST /<agent>/run`, local-first resolver, timeouts, redacted logging), LLM provider layer (Anthropic default
  `claude-opus-5-5` / ASI:One / mock), fixture loader, stable IDs.
- `shared/fixtures/tahoe/`: group, 6 profiles, 35 chat messages (Aug-Dec 2026), 7 inspirations, calendars and
  workloads for Jan 8-24 2027, an Atlas option catalog (8 lodgings, 6 resorts, 10 activities, restaurants,
  transport, mock weather), and a completed-trip `ExperienceMemory` with 14 placeholder media items. Rebuilt by
  `scripts/build_fixtures.py`. **All fictional, all prices illustrative.**
- `shared/events/`: a real example payload for every handoff (produced by the baselines).
- Each agent: `agent.py` (runs today), `src/jump_<agent>/core.py` (entry points), `baseline.py` (a simple heuristic
  engine you will replace or extend), `tests/test_contract.py` (keep green).
- `backend/conductor/conductor.py`: runs Synapse -> Ordinal -> Atlas -> Nostalgia over real uAgent messages.
- `frontend/`: Next.js 16 + React 19 + Tailwind 4 + `motion` + `lucide-react`, with a route per agent and server
  proxies `/api/agents/<agent>` and `/api/demo`. **Next.js 16 has breaking changes: read `frontend/AGENTS.md` and
  `frontend/node_modules/next/dist/docs/` before writing framework code** (e.g. route `params` is a Promise).
- Scripts: `setup.sh`, `run-agent.sh`, `run-demo.sh`, `test-all.sh`, `sync.sh`, `chat_test.py`,
  `pipeline_offline.py`, `export_schemas.py`, `build_fixtures.py`.

Critical technical facts:
- uAgents is **0.27.x** and its `Model` is **pydantic v1**. Never put a pydantic v2 contract inside a uAgents
  `Model`. Use `jump_shared.envelope` (`AgentRequest`/`AgentResponse` with JSON `payload`). Your own
  agent-to-agent message types, if any, must subclass `uagents.Model` with only primitive/dict/list fields.
- Seeds come from `<AGENT>_SEED` in the main checkout's `.env` (shared to your worktree via `JUMP_ENV_FILE`).
  Without one, a **public** dev seed is used: never register that on Agentverse.
- `JUMP_LOCAL=true` (default): Jump agents on one machine reach each other on 127.0.0.1. `JUMP_MAILBOX=true`:
  Agentverse mailbox (needed for ASI:One).
- `get_llm()` returns a mock that yields `None` from `structured()` when no key is configured, so **every LLM
  path needs a deterministic fallback**. The demo must work with no API keys at all.
- Verify SDK syntax against current docs (uAgents docs at uagents.fetch.ai/docs and
  innovationlab.fetch.ai/resources/docs; Anthropic SDK; Next.js 16 local docs). Do not rely on memory.

### Deadline and sponsor integrations (added by the lead session)

- **Submissions are due 6:00 PM PT, Friday Dec 18, 2026.** Confirm with the human, then compress the phase plan in
  section 22 to the real hours left. Publishing on Agentverse comes before polish.
- Read `docs/SPONSORS.md`. Ready-to-use shared helpers (import, don't copy):
  `integrations/shelled/simulations.py` (Shelled's free Simulations MCP: `monte_carlo`, `optimization`,
  `trip_cost_risk`, verified live), `integrations/runware/runware_client.py` + `generate_assets.py` (AI art; needs
  `RUNWARE_API_KEY`; label it AI-generated), `integrations/band/jump_band/` (Jump as a BAND agent that turns a real
  BAND group chat into a plan). Judges (Shelled challenge): "Live link, real agents behind it, no fake data"; agents
  in the loop including at least one bought marketplace creation.

## 3. Your development rules

- You are one of four parallel Claude sessions, each in its own git worktree on its own branch. **Edit only your
  owned paths** (listed below). Shared paths are read-only unless the human explicitly asks. If you need a shared
  change, prefer an optional field and write the proposal in `agents/<you>/CHANGES_NEEDED.md`, then tell the human.
- Never switch branches, never touch other worktrees, never force-push, never push to `main`.
- Commit early and often with clear messages; push with `git push -u origin <your-branch>` after every green test run.
- Make engineering decisions yourself. Ask the human only for things only they can do: account logins,
  API keys, Agentverse mailbox confirmation, real photos/consent, the submission deadline.
- Build working software, not plans. Implement, run, test, fix, repeat. When something fails, debug it.
- No fabricated integrations, deployments, marketplace activity, simulation results, stats or test outcomes.
  Distinguish live / mock / mixed in payloads (`provenance`) and in the UI ("Sample data" badges).
- Never commit secrets, seeds, OAuth tokens, `.env`, personal data or unapproved media.
- Avoid unnecessary dependencies. Add Python deps to your agent's `requirements.txt` with version ranges, and
  justify each. Prefer the standard library, pydantic, numpy-free pure Python unless a library is clearly worth it.
