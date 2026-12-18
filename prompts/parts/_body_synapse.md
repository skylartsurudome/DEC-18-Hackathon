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

## 23. Fallback strategies

- No LLM key: lexicon + rules path (must still produce the section 12 result).
- oEmbed blocked: captions from the payload.
- Agentverse/mailbox issues: demo locally with `scripts/chat_test.py` and REST; keep recording of a verified ASI:One
  chat as backup evidence.
- UI time crunch: a single well-designed consensus card + chat replay is enough.
