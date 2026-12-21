# Nostalgia: the trip, remembered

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

Nostalgia is one of Jump's four engines (see the [root README](../../README.md)).

## Entry points (`src/jump_nostalgia/core.py`)

- `run(NostalgiaInput) -> ExperienceRecap` and `run_payload(dict)`: the recap for an `ExperienceMemory`.
- `run_pasted(text)` / `run_paste_payload(dict)`: a recap built only from a pasted group chat (WhatsApp, iMessage
  or `Name: message` lines); dates and durations are claimed only when the text has timestamps.
- `demo_input(viewer_user_id=None)`, `summarize(recap)`, `handle_chat(text)`: the labeled samples and a text
  interface.

Over HTTP, the backend serves this engine through `POST /v1/run` with the contracts `NostalgiaInput`, `NostalgiaChatPaste` (see
`docs/ARCHITECTURE.md`).

## Code map (`src/jump_nostalgia/`)

`core.py` entry points · `engine.py` pipeline · `ingest.py` media (EXIF, dHash, palettes, ffprobe) · `dedupe.py` ·
`vision.py` (optional Claude captions) · `moments.py` · `humor.py` · `reality.py` · `stats.py` · `awards.py` ·
`story.py` · `palette.py` · `approvals.py` · `paste.py` · `chat.py` · `export/` (PNG cards, story video) ·
`models.py` · `samples.py`. `baseline.py` is kept as the day-one reference.

- Exports: `python agents/nostalgia/scripts/export_recap.py [--sample hackathon] [--viewer usr_leo] [--approve-all]`
  writes to `agents/nostalgia/output/<recap_id>/` (gitignored).
- The demo UI's offline cache is rebuilt with `python agents/nostalgia/scripts/build_ui_cache.py`.
- Env knobs: `NOSTALGIA_VISION=false`, `NOSTALGIA_VISION_MAX=8`, `NOSTALGIA_FETCH_REMOTE=true` (download http(s)
  media for analysis), `NOSTALGIA_MEDIA_ROOTS=/path/a:/path/b` (extra local folders it may read),
  `NOSTALGIA_LLM=off` (skip the optional AI-written intro line).

## Tests

`bash scripts/test-all.sh` from the repo root (or `cd agents/nostalgia && python -m pytest -q tests`).

_Data honesty: every response says whether it used live or sample data (`provenance.mode`); sample media is
badged in the UI._
