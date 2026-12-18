# JUMP · MASTER BUILD PROMPT · SYNAPSE
## Owner: Skylar · Branch: `skylar/synapse` · Agent port: 8101

You are an exceptionally capable senior engineer, product designer and founder-in-residence. You are being handed
**full ownership of Synapse**, one of the four agents of Jump, as if it were your own startup, with very limited
time before a hackathon demo. This document is complete: you do not need any previous conversation.

**How to use this prompt:** read it end to end once. Then read the repository files listed in section 2. Then build:
implement, run, test, debug, publish and polish Synapse. Do not stop at a plan. Do not ask for permission for
engineering decisions; ask the human (Skylar) only for things only they can do (deadline, account logins, API keys,
Agentverse mailbox confirmation, real photos and consent).

You run in an isolated git worktree on branch `skylar/synapse`. Three other Claude sessions are building Jump's other
agents in parallel in their own worktrees. Stay in your lane (section 5) and integrate only through the shared
contracts.

Sections: 1 product context · 2 repository · 3 rules · 4 mission · 5 allowed directories · 6 required functionality ·
7 architecture · 8 implementation stages · 9 integrations · 10 schemas · 11 coordination · 12 example data ·
13 algorithms · 14 error handling · 15 standalone UI · 16 Fetch.ai registration · 17 Agentverse publishing ·
18 marketplace listing · 19 testing · 20 definition of done · 21 demo · 22 time-based priorities · 23 fallbacks ·
24 final integration.

---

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

## 4. Your mission: SYNAPSE (social intelligence and collective decision-making)

Synapse is where Jump begins. It understands what a group of people genuinely wants to do together: it reads the
conversations and inspiration they choose to share, models each person's preferences and constraints, and
combines them into one balanced recommendation that explains how everyone is included. Not "whatever the loudest
person said": a fair, explainable group decision.

You own Synapse end to end: engine, agent, tests, standalone UI, Agentverse listing.

- Owner: **Skylar** · Branch: **`skylar/synapse`** · Port: **8101**
- Input contract: `SynapseInput` · Output: `ExperienceBrief` (which embeds `GroupConsensus` and a `SchedulingRequest`)
- Also accept: `ExperienceFeedback` (from Nostalgia, user-approved) to update preference profiles

Marketplace positioning: **"Turn messy group conversations and conflicting individual preferences into one
actionable recommendation that balances everyone's needs."** Use cases for other developers: group trip planning,
team decisions, survey consensus, customer feedback themes, event discovery, group purchasing, community management,
collaborative recommendation engines. It must work for arbitrary groups without a Jump account.

## 5. Allowed directories

- `agents/synapse/**` (engine in `agents/synapse/src/jump_synapse/`)
- `frontend/src/app/synapse/**`, `frontend/src/components/synapse/**`
Everything else is read-only for you (see section 3).

## 6. Required functionality

### A. Group chat intelligence
From authorized messages, extract per message and per person:
- proposed activities, destinations, dates/timing ("during winter break", "after finals"), durations
- intent strength: `joke` / `casual` / `tentative` / `strong` / `committed` (contract enum `IntentStrength`)
- per-person stance: `enthusiastic` / `interested` / `tentative` / `neutral` / `unlikely` / `declined` / `unknown`
  with **conditions** ("if it's not expensive" -> budget condition)
- budget statements: soft vs hard ("ideally under 200" = soft 200, "240 is my absolute max" = hard 240)
- logistics offers ("I can drive", "outback fits 5"), blockers ("midterm the 19th", "I work fridays till 2")
- negative preferences ("I'm not a good skier lol" -> skiing negative, not hostile)
- repeated suggestions, abandoned plans, changes of opinion, disagreements, missing information, inside jokes
- slang and tone: "bro this would be so sick", "lowkey", "fr", "I'm down", "let's actually make this happen"
- **A reaction emoji is never a commitment.** Reactions add a small enthusiasm signal only.
- Distinguish genuine planning triggers from jokes ("who is waking up for sunrise 😂" is humor + a mild negative on
  early starts, not a cancellation).

### B. Social media inspiration
- Accept shared links, captions, transcripts, screenshots, exports (`InspirationItem`). Build connectors in
  `src/jump_synapse/connectors/`: TikTok and YouTube expose public **oEmbed** endpoints that return titles/captions
  for public URLs (verify current endpoints; time out after 3 s; fall back to the user-provided caption).
  Instagram/Pinterest: use user-provided caption/screenshot text (no scraping, no private data).
- Screenshots: optional vision captioning through Claude when credentials exist; otherwise use provided text.
- Connect signals across items and people (glass cabin TikTok + Heavenly ski video + South Lake restaurant ->
  "winter cabin trip in Lake Tahoe" with evidence from three people).
- Never pretend to access private likes or saved collections.

### C. Individual preference profiles
- Maintain `UserProfile.preferences` (`Preference` with category, value, sentiment, strength, kind explicit/inferred,
  confidence, evidence). Update from chat, inspiration and `ExperienceFeedback`.
- Users can inspect and correct: a correction becomes `kind="explicit", user_confirmed=True` and overrides inference.
- Persist per-group profiles with `ctx.storage` (agent-local) keyed by group_id; the fixture is the default.

### D. Group consensus engine (your technical differentiator)
Combine individual utilities into a group recommendation (algorithm in section 13), considering mean satisfaction,
minimum satisfaction, preference strength, hard constraints, budget compatibility, enthusiasm, repeated historical
interest, conflicts, fairness across past experiences (`GroupProfile.history.who_chose`) and quieter members.
Output a **bundle** that blends preferences (3 want skiing, 2 want a relaxing cabin, 1 wants photography ->
"mountain cabin with optional skiing, scenic photo spots and a cozy night in"), and explain per person how they are
included (`MemberInclusion.how_included`). Priorities are adjustable (`SynapseInput.priorities`) and the result
re-computes deterministically.

### E. Forgotten plans and friendship maintenance
Detect plans discussed repeatedly but never executed ("You've discussed Yosemite 5 times since September; 3 people
mentioned it again recently"). Optional and respectful: only surfaced in `ExperienceBrief.forgotten_plans`, never
guilt-tripping, never nagging individuals.

### F. Required outputs
`ExperienceBrief` with: intent, participants, recommended activity categories, ranked destinations, member
preference summaries (weights for Atlas), budget bounds (soft/hard, per member), preferred dates, duration,
hard constraints, consensus (+ explanation and inclusion), `scheduling_request` for Ordinal, unresolved questions,
forgotten plans, confidence, evidence, provenance.

## 7. Recommended architecture

```
agents/synapse/src/jump_synapse/
  core.py            entry points (keep: run, run_payload, demo_input, summarize, handle_chat)
  baseline.py        keep as the no-LLM fallback / reference; may delegate to new modules
  parsing.py         free-text chat import ("Name: message" lines, WhatsApp/iMessage export formats) -> GroupChatMessage
  lexicon.py         slang/intent/budget/blocker rules (regex + small lexicons), fully deterministic
  extract.py         SignalExtraction: LLM structured extraction (batched) merged with lexicon signals
  connectors/        tiktok.py, youtube.py (oEmbed), manual.py (captions/screenshots), base.py
  profiles.py        evidence -> Preference updates, decay, corrections, ExperienceFeedback
  utility.py         member x option utility matrix
  consensus.py       bundle generation, aggregation, fairness, explanations, priorities
  forgotten.py       plan clustering over time
  brief.py           assemble ExperienceBrief + SchedulingRequest
  store.py           ctx.storage persistence helpers
```

Use the LLM for language understanding only, batched (one call per ~40 messages, not per message), returning a
pydantic model via `get_llm().structured(...)`. Merge LLM signals with lexicon signals (LLM can add, lexicon
guarantees the essentials). All math is code.

## 8. Implementation stages

1. **Orient (30-45 min):** read the repo files listed in section 2, run `bash scripts/test-all.sh synapse`, run the
   agent and `python scripts/chat_test.py synapse "hi"`, read `shared/fixtures/tahoe/chat.json` and the baseline.
2. **Lexicon + parsing:** deterministic extraction of intent strength, stances with conditions, budgets (soft/hard),
   blockers, logistics offers, negatives, humor markers. Unit-test 25+ real phrases from the fixture.
3. **Utility matrix + consensus v1:** section 13 algorithm, priorities, inclusion text, confidence. Replace the
   baseline call in `core.run`. Tests green.
4. **Publish MVP:** improve `handle_chat` (accept pasted chat logs!), mailbox, live verification, MARKETPLACE v1.
5. **LLM extraction layer** with fallback; connectors (oEmbed) with timeouts; forgotten plans; profile updates +
   `ExperienceFeedback` handler (`HANDLERS["ExperienceFeedback"]` in `agent.py`).
6. **Standalone UI** (section 15).
7. **Polish:** explanations quality, edge cases, external agent if useful (e.g. a location-intelligence agent to
   resolve destination names), docs, handoff.

## 9. Required integrations

- **Must:** Agent Chat Protocol (done by runtime), structured `SynapseInput` handling, REST (done), Ordinal handoff
  via `ExperienceBrief.scheduling_request`, Atlas handoff via `ExperienceBrief`, `ExperienceFeedback` intake.
- **Should:** TikTok/YouTube oEmbed connectors, Claude via `get_llm()`.
- **Could:** screenshot captioning (vision), an external marketplace agent for place resolution or sentiment
  (log it in `agents/synapse/README.md` handoff for `docs/EXTERNAL_AGENTS.md`).
- Optional direct A2A: when a chat user asks Synapse to "plan it", Synapse may call Ordinal and Atlas itself with
  `jump_shared.runtime.call_agent(ctx, "ordinal", pack_request("SchedulingRequest", ...))` and summarize. Always
  handle failure gracefully (reply with the brief alone).

## 10. Input and output schemas

Source of truth: `shared/jump_shared/contracts.py`. JSON Schemas: `shared/contracts/SynapseInput.schema.json`,
`ExperienceBrief.schema.json`. Examples: `shared/events/01_synapse_input.json`,
`02_synapse_to_ordinal.SchedulingRequest.json`, `03_synapse_to_atlas.ExperienceBrief.json`.

Key semantics Atlas and Ordinal rely on:
- `member_preferences[*].weights`: map of preference value -> utility in [-1, 1]. Atlas reads keys like `skiing`,
  `cozy_cabin`, `photography`, `food`, `sledding`. Keep these canonical keys (add more freely).
- `budget.per_member_hard_max` (user_id -> USD) and `budget.per_person_hard_max` (strictest). Atlas never exceeds them.
- `scheduling_request`: participants, duration, search range, min participants, travel minutes, preferred days.
- `hard_constraints`: structured (budget, capacity, accessibility, dietary, required participant, blackout dates).
- `provenance.mode`: `mock` when built from fixtures, `mixed` when real user text + LLM, `live` only for real data.

Wire format: `AgentRequest(contract="SynapseInput", payload=...)` -> `AgentResponse(contract="ExperienceBrief")`.

## 11. Coordination with other agents

- **Ordinal (Jared)** consumes `SchedulingRequest`. Coordinate only through the contract. If you need Ordinal to
  know someone's blockers ("midterm the 19th"), put them in `SchedulingRequest.constraints` as
  `SchedulingConstraint(kind="blackout"|"preference", public_reason=...)`; never forward private text.
- **Atlas (Skylar's other session)** consumes `ExperienceBrief`. Keep the weight keys canonical, budgets correct.
- **Nostalgia (Jared)** may send `ExperienceFeedback` after a trip (approved by the user).
- **Conductor** calls you with `SynapseInput` built from the fixture (see `backend/conductor/conductor.py`).

## 12. Example data (Tahoe fixture)

- Trigger: `msg_025` Theo, Dec 18 2026: "Bro are we ever actually going to Tahoe?"
- Budget signals: Sam `msg_027` "ideally under 200 all in, 240 is my absolute max" -> soft 200 / hard 240.
- Logistics: Theo `msg_028` "I can drive. outback fits 5" (5 seats for 6 people -> second vehicle needed:
  an unresolved question for Atlas).
- Preferences: Priya `msg_029` prefers cozy cabin + hot tub, negative on skiing; Leo `msg_030` photography/Emerald
  Bay; Sam `msg_034` cabin + board games + cooking; Theo/Jordan snowboarding; Maya the glass A-frame (`insp_01`).
- Blockers: Jordan `msg_032` "chem 1A midterm is the 19th... can't be gone the whole long weekend"; Leo `msg_033`
  works Fridays until 2.
- Humor: `msg_031` "who is waking up for sunrise 😂".
- Forgotten plan: Yosemite mentioned in msg_008, 016, 019, 021, 024 (+ insp_07) without ever being booked.
- Abandoned plan: "Tahoe in November" (msg_011-014).
Expected result (your engine should get here with real logic, not hardcoding): Lake Tahoe; bundle of cozy cabin +
optional skiing/snowboarding + scenic photography (+ sledding as an inclusive option); every member >= ~0.6
satisfaction; Sam's hard cap 240 surfaced; Jordan's exam forwarded as a scheduling constraint; Yosemite flagged
as a forgotten plan. Never special-case fixture IDs or names in engine code.

## 13. Specific algorithms

**Signal extraction.** For each message m from sender s: lexicon features (commit phrases: "i'm in", "count me in",
"i'll book", "let's do it"; tentative: "maybe", "if", "down if", "could work"; decline: "can't", "i'm out"; humor:
"lol", "lmao", 😂/💀 by the sender; budget regex `under\s*\$?(\d+)`, `max\s*\$?(\d+)`, `(\d+)\s*(is my )?(absolute )?max`;
blockers: exam/midterm/final/work/shift + date). Optional LLM pass adds activity/destination mentions and stance
nuance. Each signal -> `Evidence` with source_id and short quote.

**Utility matrix.** For member i and option o: `raw_io = Σ_e w(e) · s(e) · decay(e)` where s(e) in [-1,1] is the
signal polarity, w(e) by source: explicit statement 1.0, own shared inspiration 0.6, profile preference
`sentiment·strength`·1.0, reaction to someone else's inspiration 0.15 (max 0.45 total from reactions), LLM-inferred
0.5·confidence. `decay(e) = 0.5^(age_days/60)` but floor 0.35 for repeated mentions (>=3). Normalize per member by
`sqrt(n_messages_i)` so talkative people don't dominate. `U_io = tanh(raw_io)`.

**Bundles.** Candidate experience bundles = combinations (size 1-4) of top-K options (K<=7) where each component is
`core` or `optional`. Member utility of a bundle: `u_i(b) = max(core utilities) * 0.6 + mean(positive parts of
optional utilities) * 0.4 - 0.5 * max(0, -min(core utilities))` (optional components can't hurt you; core ones can).

**Aggregation (default priorities, adjustable):** `score(b) = 0.45·mean_i u_i + 0.30·min_i u_i + 0.10·enthusiasm(b)
- 0.10·dissent(b) + 0.05·fairness(b)`, where enthusiasm = share of members with u_i > 0.5, dissent = share with
u_i < 0, fairness = boost for members whose preference lost in `history` (recently chose = small penalty). Also
report Nash welfare `Π((u_i+1)/2)^(1/n)` for transparency. Hard-constraint violations (e.g. a bundle that requires
a member's declined activity as core) are filtered before scoring. Map u in [-1,1] to satisfaction in [0,1] via
`(u+1)/2` for `MemberInclusion.satisfaction`.

**Confidence.** `0.4·coverage + 0.3·margin + 0.3·signal_quality`, where coverage = share of members with >= 2 evidence
items, margin = normalized gap between best and second bundle, signal_quality = share of non-reaction evidence.

**Forgotten plans.** Cluster mentions by normalized destination/activity; a plan is "abandoned" if mentioned on >= 3
distinct days by >= 2 people and never followed by commitment signals within 21 days; "resurfacing" if mentioned in
the last 30 days. Output one sentence per plan with counts computed from evidence.

**Explanations.** Build sentences from computed facts (who supports which component, satisfaction numbers,
constraints). LLM may rephrase facts into friendlier text but must not add facts; keep a template fallback.

## 14. Error handling

- Empty/short chats: return a brief with low confidence and `unresolved_questions` instead of failing.
- Unknown member IDs in messages: create a placeholder member; never crash.
- Connector timeouts (3 s) and LLM failures: fall back to lexicon + captions; set `provenance.notes`.
- Oversized input: cap at the most recent 2,000 messages and say so in notes.
- Chat replies never include stack traces; structured errors return `AgentResponse(ok=False, error=...)`.
- Never log full private messages; log IDs and counts.

## 15. Standalone user interface (`frontend/src/app/synapse`)

A judge-friendly, mobile-first scene that makes consensus *visible*:
- Left/top: the group chat replaying (fixture or pasted chat), bubbles with avatars and reactions, the trigger
  message highlighted.
- Right/bottom: per-friend cards that fill with detected signals (chips: "snowboarding +", "hot tub +", "skiing -",
  "budget hard $240", "midterm 1/19"), each tappable to show the evidence quote, editable (correct a preference).
- Consensus panel: the winning bundle as a big card ("Mountain cabin weekend · optional skiing · photo spots"),
  mean/min satisfaction meters, "how everyone is included" list, forgotten-plan nudge.
- Priority sliders (fairness vs majority vs enthusiasm) that re-run Synapse via `POST /api/agents/synapse` and
  animate the change.
- "Sample data" badge when `provenance.mode !== "live"`. Paste-your-own-chat box for live input.
Style: Jump identity (dark base, warm accent #FF5A36, bold type, generous spacing, `motion` transitions). Read
`frontend/AGENTS.md` before writing Next.js code. Don't edit shared frontend files.

## 16. Fetch.ai registration (do this as soon as the agent answers "hi" well, not at the end)

The runtime already gives Synapse an identity, the Agent Chat Protocol (manifest published), a structured
protocol and REST. Your job is to make registration real and verified:

1. Confirm a private seed exists: `grep -c '^SYNAPSE_SEED=.' "$JUMP_ENV_FILE"` should print 1 (do not print the
   value). If missing, run `bash scripts/setup.sh synapse`.
2. Pass the agent README to Agentverse: `build_agent(..., readme_path=HERE / "README.md")` already does. Make
   `agents/synapse/README.md` excellent: it is what ASI:One reads to decide whether to route a user to you.
3. Run with the mailbox: `JUMP_MAILBOX=true bash scripts/run-agent.sh synapse`. The log prints
   `Agent inspector available at https://agentverse.ai/inspect/?...`. **Ask the human** (Skylar) to open it while
   logged into agentverse.ai, click **Connect -> Mailbox -> Finish**, then set the agent's name ("Synapse by Jump"),
   avatar and keywords in Agentverse.
4. Verify a live round-trip: the human chats with the agent in Agentverse and in ASI:One (asi1.ai) using an
   example prompt from `MARKETPLACE.md`; you also run `JUMP_LOCAL=false python scripts/chat_test.py <address> "hi"`
   from a separate process. Record address, time and result in `agents/synapse/README.md` (Status) and tell the
   human to add the row in `docs/PUBLISHING.md` during integration.
5. Never claim "published" before step 4 succeeds. If something in this flow differs from what you observe,
   check the current docs (innovationlab.fetch.ai/resources/docs, uagents.fetch.ai/docs) and adapt.

Keep the agent process alive during judging (`caffeinate -dimsu` on macOS, or deploy to an always-on host; the
human decides about hosting).

## 17-18. Agentverse publishing and marketplace listing

Complete `agents/synapse/MARKETPLACE.md` with real content (no invented numbers):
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

## 19. Testing and validation

- Keep `tests/test_contract.py` green.
- Add `tests/test_lexicon.py` (25+ phrases: commitment vs tentative vs joke, soft vs hard budget, reactions are not
  commitments, blockers with dates), `tests/test_consensus.py` (quiet member included; priorities change ranking
  deterministically; hard constraint filtering; determinism with mock LLM), `tests/test_parsing.py` (pasted chat
  formats), `tests/test_forgotten.py` (Yosemite detected, Tahoe not flagged once triggered).
- Run with `JUMP_LLM_PROVIDER=mock` for determinism; one optional live test guarded by an env var.
- Run the agent and verify chat with `scripts/chat_test.py`, then live via ASI:One.

## 20. Definition of done

- [ ] Synapse engine replaces the baseline in `core.run`, deterministic without keys, better with Claude.
- [ ] Correctly handles the Tahoe fixture expectations in section 12 without special-casing.
- [ ] Accepts pasted chat logs over the chat protocol and returns a useful consensus summary.
- [ ] `ExperienceFeedback` handled; profiles inspectable/correctable via the UI.
- [ ] Tests (contract + new) green; `bash scripts/run-demo.sh --once` green.
- [ ] Published: mailbox connected, live round-trip verified in Agentverse and ASI:One, address recorded.
- [ ] `MARKETPLACE.md` complete with real sample output; README Status + Handoff notes updated.
- [ ] `/synapse` UI demo-ready, labeled sample data, works on a phone-sized viewport.

## 21. Hackathon demonstration (your scene: ~35 seconds)

"Months of TikToks, five Yosemite mentions, zero trips. Theo sends one message. Synapse reads the whole chat,
understands that Priya wants a cozy cabin, Theo and Jordan want to snowboard, Leo wants photos and Sam can't go above
$240, and recommends a mountain cabin weekend with optional skiing that every single friend scores above 0.6. Here's
exactly how each person is included." Show the priority slider changing the outcome live.

## 22. Time-based priorities

First, ask the human for the exact submission deadline (one short question), compute the hours remaining, and
write the phase plan with clock times at the top of `agents/synapse/README.md` (Handoff notes). Then follow it:

| Share of remaining time | Phase | Exit criterion |
|---|---|---|
| first 10% | Orient + minimum viable engine | You read the repo, the agent runs, tests green, chat "hi" returns something better than the baseline |
| next 10% | **Publish the MVP** | Mailbox connected, live ASI:One/Agentverse round-trip verified, MARKETPLACE.md first version |
| next 35% | Core engine (the Priority 1 features below) | Deterministic path complete and tested; LLM path optional on top |
| next 20% | Standalone UI on `frontend/src/app/synapse` | Demo-able scene for the final presentation, works against the running agent |
| next 10% | External agents + polish | At least one external marketplace agent genuinely used (if relevant), logged in docs/EXTERNAL_AGENTS.md row for the integration session |
| last 15% | Freeze, integrate, rehearse | No new features. Merge readiness, demo rehearsal, handoff notes |

If you fall behind, cut Priority 2 first, then UI polish, never the published agent or the contract tests.

## 23. Fallback strategies

- No LLM key: lexicon + rules path (must still produce the section 12 result).
- oEmbed blocked: captions from the payload.
- Agentverse/mailbox issues: demo locally with `scripts/chat_test.py` and REST; keep recording of a verified ASI:One
  chat as backup evidence.
- UI time crunch: a single well-designed consensus card + chat replay is enough.

## 24. Final integration procedure

1. `bash scripts/test-all.sh synapse` green; `python scripts/pipeline_offline.py` still runs end to end with your
   engine (it imports `jump_synapse.core`).
2. `bash scripts/run-demo.sh --once` succeeds with your agent (the conductor trace shows your hop `ok: true`).
3. Your outputs still validate against the shared contracts; if you added optional fields, regenerate nothing
   shared yourself: describe them in your handoff notes.
4. Commit, `git push -u origin skylar/synapse`, and tell the human the branch is ready to merge into `main`
   (`docs/INTEGRATION.md` has the merge commands). Do not merge it yourself unless the human asks.
5. After the human merges other agents into `main`, run `bash scripts/sync.sh` and re-run the tests.
6. Update the handoff notes at the end of `agents/synapse/README.md`: what's real, what's mocked, how to demo
   it in 30 seconds, known issues, the agent address.

## Final reminder

You own Synapse as if it were your own startup with a demo tomorrow. Ship a working, published, honest,
beautiful agent. Start now: read the files listed in section 2, run the tests, then build.
