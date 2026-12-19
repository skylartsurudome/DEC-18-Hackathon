# Nostalgia by Jump

![tag:jump](https://img.shields.io/badge/jump-FF5A36)
![tag:memories](https://img.shields.io/badge/memories-FF5A36)
![tag:recap](https://img.shields.io/badge/recap-FF5A36)
![tag:photos](https://img.shields.io/badge/photos-FF5A36)
![tag:storytelling](https://img.shields.io/badge/storytelling-FF5A36)
![tag:social](https://img.shields.io/badge/social-FF5A36)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

**Turn photos, videos, conversations and shared experiences into a personalized, emotionally engaging recap
people actually want to share.**

Give Nostalgia what a group chose to share about a trip, a hackathon, a season or a wedding weekend: photos and
clips, the group chat, approved quotes, the plan and what actually happened. It returns a story-style recap
(11 kinds of slides) where **every number, award and joke is backed by evidence from your data**:

- **How it started → You made it out of the group chat**: the original "are we ever actually going?" message
  and the days from first idea to the real thing (computed from timestamps).
- **The numbers**: days, miles, photos, activities, reactions, group spend; each with `derived_from`.
- **Funniest moment**: ranked by reactions, laughing emoji, linked photos and plan-vs-reality, with a
  documented tie-break. Example from the sample: *"Four weeks of planning. Six alarms. Zero people awake for
  sunrise."*, generated only because the itinerary and a 5-😂 message support every part of it.
- **Quote of the trip, group awards** (Designated Photographer, Head Chef, Most Optimistic Planner, Plan B
  Champion...; each with a threshold and receipts; never negative), **expectations vs reality** (planned vs
  actual itinerary: happened / changed / skipped / bonus), **highlight reel** (near-duplicates grouped, best
  shot kept: a blurry photo of everyone laughing beats a perfect landscape), **friendship**, and
  **"Where are we going next?"**.

Private by default: only media with `approved_for_recap` and quotes with `approved` are used, people are known
only by explicit tags (no face recognition), and slides start unapproved until a participant approves them.

## Try it in 30 seconds

Send any message (e.g. "hi") and Nostalgia runs on a **sample** friend group (fictional people, placeholder
photos) so you can see what it does. Then send your own data as a `NostalgiaInput` JSON object.

- "Make a recap of our trip" → the full story outline
- "What was the funniest moment?" → the winner plus the scored ranking and why
- "Give us group awards" → evidence-backed awards
- "Show expectations vs reality" · "What are our running jokes?" · "Top moments" · "Make a hackathon recap"
- "format" → a minimal JSON example to send your own memories

## Use it from your agent

```python
from uagents import Model

class AgentRequest(Model):            # same shape as jump_shared.envelope.AgentRequest
    request_id: str
    contract: str                     # "NostalgiaInput"
    payload: dict                     # {"memory": ExperienceMemory, "viewer_user_id": optional, "max_slides": 12}
    experience_id: str | None = None

class AgentResponse(Model):
    request_id: str
    contract: str
    ok: bool
    payload: dict                     # ExperienceRecap (+ media manifest, people, report)
    error: str | None = None
    is_mock: bool = False

reply, status = await ctx.send_and_receive(
    "<NOSTALGIA_AGENT_ADDRESS>",
    AgentRequest(request_id="r1", contract="NostalgiaInput", payload={"memory": my_memory}),
    response_type=AgentResponse, timeout=60)
```

HTTP (local or self-hosted): `POST http://127.0.0.1:8104/nostalgia/run` with the same JSON body;
`GET /health`. Schemas: `shared/contracts/NostalgiaInput.schema.json` → `ExperienceRecap.schema.json`.
Optional extras in the input: `approvals` (approve / remove / reorder slides, pin or remove media, reject
captions, remove awards). Optional extras in the output (ignored by strict `ExperienceRecap` consumers): `media`
manifest, `people`, `report` (near-duplicate clusters, running jokes, funniest ranking, dropped slides and why),
per-slide `kicker`, `caption`, `rows` (expectations vs reality).

Good for: travel apps, event platforms, weddings, sports teams, universities, festivals, family photo apps,
community platforms, hackathon organizers, creators, corporate retreats.

## Status

| Capability | State (verified 2026-12-18) |
|---|---|
| Engine (moments, humor, running jokes, expectations vs reality, stats, awards, story planner) | **working**, deterministic, ~0.3 s on the sample |
| Multimodal: EXIF time/GPS, dHash near-duplicates, dominant-color palettes (Pillow); ffprobe duration + keyframes (ffmpeg) | **working** (tested with generated images/clips; fixture media are SVG placeholders, so dedupe falls back to a labeled metadata grouping) |
| Claude vision captions/tags | implemented and guarded; **not verified live** (no Anthropic key on this machine); falls back to the group's captions |
| **Pasted group chat → recap** (chat protocol): `paste.py` parses `Name: message` lines, WhatsApp iOS/Android and timestamped exports, date headers, iMessage tapbacks, inline `(😂 x3)` counts and laughing replies; optional `Dates:`/`Trip:`/`Spent:`/`Miles:` notes | **working** (2 fixture chats in `fixtures/pasted/`, `tests/test_paste.py`); no dates/durations claimed without timestamps or trip dates; sample only when nothing is pasted, and labeled. Also as contract `NostalgiaChatPaste` (`{"text": ...}` → recap, structured protocol + REST) and in the web UI (`/nostalgia` → Experience: "Your group chat (paste)"; verified in the browser 2026-12-19) |
| Optional AI intro line for pasted chats via `get_llm()` (ASI:One) | working, verified live with `asi1` 2026-12-18; labeled "AI-written"; 20 s timeout (`NOSTALGIA_LLM_TIMEOUT`); skipped when no key (`NOSTALGIA_LLM=off` to disable) |
| Personalized cut (`viewer_user_id`) | working |
| Approvals (approve/remove/reorder/pin/reject caption/remove award) | working (engine + UI) |
| Exports: PNG 1080x1920 cards (Pillow + in-browser), recap JSON, vertical story video (ffmpeg), private link, embed route | working locally |
| Runware generative art (sponsor): 8 slide backgrounds + 6 award badges | **working**: generated once with the shared `integrations/runware` generator (14 images, $0.0168 total, 2026-12-18), cached in `frontend/public/generated/nostalgia/`; engine attaches `background_art` / `award_badges` (labeled "AI-generated art (Runware)", `provenance` source); UI shows an "AI art · Runware" chip; never replaces a real photo; no people in prompts |
| Second sample (fictional hackathon team) | working: `fixtures/hackathon.sample.json` |
| uAgent + chat protocol + structured protocol + REST | working; **local** chat round-trip verified (`scripts/chat_test.py`) |
| Agentverse mailbox | **connected and verified** 2026-12-18 14:17 PT: a chat message sent to `agent1q0htk3…kj7whp` over the Agentverse mailbox route (`https://agentverse.ai/v2/agents/mailbox/submit`, resolved via the Almanac, `JUMP_LOCAL=false`) got the full recap reply (Claude Code session, mailbox connected by Jared). 19:50 PT: a 10-line pasted chat sent through the mailbox came back as a recap built from those lines in ~13 s |
| ASI:One | **not yet verified** (ask a `MARKETPLACE.md` example prompt at asi1.ai) |
| Tests | 47 passing (Runware mocked, network blocked in `test_art.py`; LLM off in `test_paste.py`) (`bash scripts/test-all.sh nostalgia`) |

_Data honesty: every response says whether it used live or sample data (`provenance.mode`), the UI badges sample
media, and the chat labels sample results._

## Developer notes

- Owner: Jared · branch `jared/nostalgia` · port 8104 · master prompt `prompts/JARED_NOSTALGIA.md`
- Run: `bash scripts/run-agent.sh nostalgia` · Test: `bash scripts/test-all.sh nostalgia` · Chat:
  `PYTHONUNBUFFERED=1 python scripts/chat_test.py nostalgia "hi"`
- Exports: `python agents/nostalgia/scripts/export_recap.py [--sample hackathon] [--viewer usr_leo] [--approve-all]`
  → `agents/nostalgia/output/<recap_id>/` (gitignored)
- Code map (`src/jump_nostalgia/`): `core.py` entry points · `engine.py` pipeline · `ingest.py` media ·
  `dedupe.py` · `vision.py` · `moments.py` · `humor.py` · `reality.py` · `stats.py` · `awards.py` · `story.py`
  · `palette.py` · `approvals.py` · `chat.py` · `export/` · `models.py` (additive output/input extensions) ·
  `samples.py`. `baseline.py` is kept as the day-one reference.
- UI: `frontend/src/app/nostalgia/` (`/nostalgia`, `/nostalgia/embed`, `/nostalgia/assets/*`) and
  `frontend/src/components/nostalgia/`.
- Art: `art.py` reads `frontend/public/generated/manifest.json` (+ the snapshot `fixtures/runware_art.json`);
  `NOSTALGIA_ART=off` disables it, `NOSTALGIA_ART_MANIFEST=<path>` overrides (tests).
- Env knobs: `NOSTALGIA_VISION=false`, `NOSTALGIA_VISION_MAX=8`, `NOSTALGIA_FETCH_REMOTE=true` (download http(s)
  media for analysis), `NOSTALGIA_MEDIA_ROOTS=/path/a:/path/b` (extra local folders the agent may read).

## Handoff notes

**Time plan.** Deadline 6:00 PM PT, Fri Dec 18 2026. Done by ~14:30 PT: engine, UI, exports, Runware art.
Remaining: the Agentverse mailbox connection (human step) and live ASI:One verification; optional Sheep Music.

**What's real.** The whole deterministic engine, the 11 slide types and their eligibility rules, the approvals
flow, exports, the story UI against the running agent, Runware art (labeled), and the **Agentverse mailbox**:
connected 2026-12-18 by Jared via the Agent Inspector; live chat round-trips through
`agentverse.ai/v2/agents/mailbox/submit` verified at 14:17 PT ("hi" → full recap; "who won the awards?" → awards in
~6 s). The agent must keep running (`JUMP_MAILBOX=true bash scripts/run-agent.sh nostalgia`, laptop awake) to
stay reachable.

**What's sample / mocked.** All people are fictional; the Tahoe and hackathon media are labeled SVG placeholders
(the UI draws clean gradient art for them and badges "Sample media"); prices are illustrative sample receipts.
Vision captions are code-complete but unverified (no key). No external marketplace agents yet. Runware art is
real, AI-generated and labeled; it is decoration (no people), shown only where no real photo exists.

**Demo in 30 seconds.** Run the agent (`bash scripts/run-agent.sh nostalgia`) and the frontend, open
`/nostalgia`. Badge says "Live from the Nostalgia agent". Play: the "Bro are we ever actually going to Tahoe?"
bubble opens into the arrival photo → "153 days" → numbers → "Four weeks of planning. Six alarms. Zero people
awake for sunrise." → quote → flipping awards → plan vs reality with strike-throughs → reel → friendship →
"Where are we going next?" → `/synapse`. The side panel shows "how we know" (each stat's `derived_from`,
evidence). Switch "Whose cut?" to Leo for a personalized version; switch the experience to the hackathon to show
it works for anything. If the agent is down, the page falls back to a cached engine output and says so.

**Known issues / next.**
1. ASI:One verification (human step at asi1.ai; the mailbox round-trip is verified) and the Agentverse profile.
2. Real, consented demo photos: drop them in a gitignored folder, point `uri`s at them (allowed roots via
   `NOSTALGIA_MEDIA_ROOTS`), and the pixel dHash, EXIF and palette paths take over automatically.
3. `scripts/chat_test.py` loses the reply when stdout is not a TTY (prints then `os._exit`); run it with
   `PYTHONUNBUFFERED=1`. Proposed fix in `CHANGES_NEEDED.md`.
4. External agents (captioning/transcription): not built. Runware art: done (see Status). To regenerate or add
   art: `python integrations/runware/generate_assets.py --only nostalgia` (skips cached images), then copy the
   nostalgia entries into `agents/nostalgia/fixtures/runware_art.json` and rebuild the UI cache
   (`python agents/nostalgia/scripts/build_ui_cache.py`). Optional Sheep Music soundtrack: not started.
5. `bash scripts/run-demo.sh --once` not run from this worktree (it starts all agents on fixed ports that other
   sessions may be using); `python scripts/pipeline_offline.py` passes with this engine.

**Agent address (from `NOSTALGIA_SEED`):** `agent1q0htk3tj5mal2tqad447fste0fa5nan5tgu6pjnzvzqngrpxgwgxckj7whp`
(local; not yet reachable via mailbox).
