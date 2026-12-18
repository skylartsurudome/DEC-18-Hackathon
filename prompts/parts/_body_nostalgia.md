## 4. Your mission: NOSTALGIA (personalized memory intelligence)

Nostalgia is the emotional climax of Jump and its strongest driver of organic sharing and retention. It turns
voluntarily contributed photos, short videos, approved chat moments, quotes and trip data into a personalized,
story-style recap (think the *feeling* of Spotify Wrapped, with our own original visual identity) for a trip, an
event, a friend group, a semester, a season or a hackathon. People should finish it smiling, laughing, remembering
forgotten moments, and immediately want to share it. The last slide asks "Where are we going next?", which starts
the Jump loop again.

Nostalgia must be independently impressive enough to win a sponsor challenge even if the rest of Jump is
unavailable, and usable by other developers as a universal recap engine.

- Owner: **Jared** · Branch: **`jared/nostalgia`** · Port: **8104**
- Input: `NostalgiaInput` (`memory: ExperienceMemory`, `style`, `max_slides`, `viewer_user_id`)
- Output: `ExperienceRecap` (ordered `RecapSlide`s with media refs, stats with `derived_from`, quotes, awards,
  palettes, evidence; private by default)
- Optional output: `ExperienceFeedback` to Synapse (only with explicit user approval)

Marketplace positioning: **"Transform photos, videos, conversations and shared experiences into a personalized,
emotionally engaging recap people actually want to share."** Customers: travel apps, event platforms, weddings,
sports teams, universities, festivals, social networks, family photo apps, community platforms, hackathon
organizers, creators, corporate retreats.

## 5. Allowed directories

- `agents/nostalgia/**` (engine in `agents/nostalgia/src/jump_nostalgia/`, local outputs in
  `agents/nostalgia/output/` which is gitignored)
- `frontend/src/app/nostalgia/**`, `frontend/src/components/nostalgia/**`
Everything else is read-only for you (see section 3).

## 6. Required functionality

### A. Inputs (all voluntarily contributed)
Photos, short videos, group chat messages, voice-note transcripts, approved quotations, itineraries (planned and
actual), participants, activity history, locations, timestamps, reaction counts, favorites, shared expenses, funny
comments, captions, explicitly tagged participants, user-written memories. Works with **no other Jump agent**: a
trip from three years ago, a family vacation, a club semester, a team season, a hackathon.
Accept media as URIs (local paths under the repo, `http(s)` URLs, or `/fixtures/...` paths served by the frontend).

### B. Multimodal intelligence
Pipeline over approved media: EXIF timestamps/GPS (Pillow), chronological ordering and day segmentation,
**perceptual-hash duplicate and near-duplicate grouping**, video keyframe extraction (ffmpeg) and duration,
optional transcription (only if a provided transcript or an external agent is available), image captioning and
scene/activity tags (Claude vision when credentials exist, otherwise user captions), reaction analysis, quote
extraction from approved messages, semantic grouping of moments, **memorable-moment ranking**. Prioritize meaning
over pixels: a blurry photo of everyone laughing beats a perfect landscape. Use captions, reactions, favorites,
tags, context. **Never** infer sensitive characteristics or identify people via facial recognition: people are
known only through explicit tags.

### C. Humor and inside jokes
Find what was genuinely funny to the group: messages with many reactions, repeated phrases, running jokes,
frequently referenced incidents, unexpected events, approved funny quotes, pinned moments, and contrasts between
plan and reality. Example (supported by the fixture): planned "Emerald Bay sunrise photo walk 6:15 AM" vs actual
"everyone overslept" + Leo's "6 alarms. zero survivors. including me" ->
"Three weeks of planning. Six alarms. Zero people awake for sunrise." Only generate such lines when source data
supports **every** number and claim. Humor is affectionate, never humiliating. Everything is removable; captions
can be rejected before sharing.

### D. Recap slides (dynamic: include a slide only when evidence supports it)
1. **Opening:** "Your Tahoe trip, remembered." destination, dates, members, cover photo.
2. **How It Started:** the original group chat message, then the reveal of what it became.
3. **You Made It Out of the Group Chat:** time from first idea to trip (timestamps), original message beside the
   final group photo. Jump's signature moment.
4. **The Numbers:** days together, miles, photos, videos, activities, places, meals, messages, group spend (only
   if provided), savings (only if verifiable). Every `RecapStat.derived_from` filled.
5. **Funniest Moment:** approved photo/video + caption.
6. **Quote of the Trip:** exact approved quote, oversized typography.
7. **Group Awards:** playful, evidence-based (Designated Photographer, Unexpected MVP, Trip DJ, Professional
   Navigator, Chief Snack Officer, Human Alarm Clock, Most Optimistic Planner, The Person Who Made It Happen).
   Editable, removable, never harmful.
8. **Expectations vs Reality:** planned itinerary vs what actually happened (from `planned_itinerary` vs
   `actual_itinerary`).
9. **Highlight Reel:** best approved clips and photos with captions and transitions.
10. **Friendship Moment:** group photo, meaningful quote, or a user-pinned favorite.
11. **The Next Adventure:** "Where are we going next?" (CTA that can start a new Synapse planning flow).

### E. Visual design
Full-screen, mobile-first vertical stories (9:16), bold editorial typography, dynamic palettes (derived from the
cover photo's dominant colors), original shapes/illustration, smooth transitions, playable video highlights,
distinct compositions per slide, beautiful photo treatment, big number reveals, tap/swipe navigation, progress
bars, optional licensed music (only if properly licensed; otherwise none), shareable exports. One idea per slide.
No generic slideshow templates, no dashboards, no clutter. Original visual identity: do not copy Spotify's
designs, fonts, or assets.

### F. Export and sharing
Private preview by default. Participants can approve, remove, reorder and pin memories before export. Modular
exporters: private recap link (frontend route with recap id), individual image cards (PNG 1080x1920 rendered with
Pillow from the slide data, or client-side from the DOM), vertical story video (ffmpeg concat of cards + clips,
when feasible), downloadable recap JSON, embeddable recap (iframe-able route), brand-customizable templates.
**Never automatically publish private messages or personal media.**

## 7. Recommended architecture

```
agents/nostalgia/src/jump_nostalgia/
  core.py           entry points (keep run/run_payload/demo_input/summarize/handle_chat)
  baseline.py       keep as reference
  ingest.py         media manifest, URI resolution, EXIF (Pillow), video probe/keyframes (ffmpeg via subprocess)
  dedupe.py         dHash/pHash (Pillow), near-duplicate clusters (Hamming <= 6), best-of-cluster
  vision.py         optional Claude vision captions/tags on downscaled images (anthropic SDK, guarded), fallback captions
  moments.py        moment construction + ranking
  humor.py          reaction outliers, running jokes (n-gram recurrence across days), plan-vs-reality contrasts
  stats.py          evidence-backed statistics (each with derived_from)
  awards.py         rule-based awards with evidence + thresholds
  story.py          slide planner: eligibility, ordering, pacing, palettes, copy (templates; LLM polish optional)
  palette.py        dominant colors -> accessible palettes (contrast-checked)
  export/           cards.py (Pillow PNG), video.py (ffmpeg), data.py (JSON)
  approvals.py      approve/remove/reorder/pin/reject-caption state (ctx.storage), applied before export
adapters/           external marketplace agents (captioning, transcription, Runware imagery) with fallbacks
```
Shared `get_llm()` is text-only; for vision, call the Anthropic SDK in `vision.py` (model from
`JUMP_ANTHROPIC_MODEL`, default `claude-opus-5-5`), downscale images first, cap the number of images, timeout, and
fall back to captions. Read the current Anthropic vision docs before coding (base64 image content blocks).

## 8. Implementation stages

1. **Orient (30-45 min):** read the repo, run tests, run the agent, read `shared/fixtures/tahoe/completed_trip.json`
   and the baseline, open the placeholder media in `shared/fixtures/tahoe/media/`.
2. **Engine v1 (deterministic):** moments, humor (incl. the sunrise contrast), stats, awards, expectations vs
   reality, story planner with eligibility. Replace the baseline in `core.run`. Contract tests green.
3. **Publish MVP:** chat handler ("Make a recap of our trip", "What was the funniest moment?", "Give us group
   awards"), mailbox, live verification, MARKETPLACE v1.
4. **Story UI** (section 15): this is your highest-impact work; start it early.
5. **Multimodal:** EXIF, dedupe, keyframes, Claude vision captions (guarded), palettes.
6. **Approvals + exports:** approve/remove/reorder/pin, PNG cards, JSON, video if time.
7. **Second sample** for marketplace users: a fictional hackathon-team recap in `agents/nostalgia/fixtures/`
   (proves "works for any experience").
8. **Real demo media:** ask Jared/Skylar for real, voluntarily contributed photos (with consent from everyone in
   them) for the completed-trip example; keep them out of git unless they explicitly approve committing them.
9. **Polish + handoff.**

## 9. Required integrations

- **Must:** `NostalgiaInput`/`ExperienceMemory` (from Atlas/Jump or any developer), Agent Chat Protocol, REST,
  frontend route `/nostalgia` rendering an `ExperienceRecap`.
- **Should:** Claude vision captions (fallback: user captions), ffmpeg keyframes.
- **Hackathon/sponsors:** external marketplace agents for image captioning or video transcription (different
  creators) and **Runware** for original generative art (backgrounds, stylized covers, award badges; never fake
  photos of real events; label AI-generated art). Log creator + listing + contribution in your handoff notes for
  `docs/EXTERNAL_AGENTS.md`.
- **Could:** send `ExperienceFeedback` to Synapse (`call_agent(ctx, "synapse", ...)`) when a participant approves.

## 10. Input and output schemas

Source of truth `shared/jump_shared/contracts.py`; schemas `shared/contracts/NostalgiaInput.schema.json`,
`ExperienceMemory.schema.json`, `ExperienceRecap.schema.json`, `RecapSlide.schema.json`,
`MediaContribution.schema.json`. Examples `shared/events/08_*`, `09_*`, `10_*`.

Rules baked into the contract: only `media[].approved_for_recap == True` and `quotes[].approved == True` are used;
`RecapStat.derived_from` is required; `RecapSlide.approved` starts False (user approves); `visibility` defaults to
`private`; `MediaContribution.tagged_user_ids` are explicit tags only; `is_demo_placeholder` marks fixture media
(show a "Sample" badge).

## 11. Coordination with other agents

- **Atlas (Skylar):** after a trip, the confirmed plan becomes `ExperienceMemory.planned_itinerary` (expectations).
  If you need more fields (e.g. activity categories), read defensively and tell the human.
- **Synapse (Skylar):** optional `ExperienceFeedback` (approved) to improve future recommendations.
- **Conductor:** calls you with `NostalgiaInput(memory=fx.completed_trip())`; keep latency < 15 s without vision,
  cache vision results by media hash.

## 12. Example data (completed Tahoe trip, explicitly SAMPLE)

`shared/fixtures/tahoe/completed_trip.json`: title "Tahoe, finally.", Jan 15-17 2027, 6 fictional friends, origin
message `msg_025` ("Bro are we ever actually going to Tahoe?", Dec 18 2026), planning started Aug 14 2026 (first
TikTok), confirmed Dec 18 2026. Planned itinerary (6 slots incl. Emerald Bay sunrise 6:15 and Heavenly ski day)
vs actual (drive took 5 h with chain control; everyone overslept sunrise; storm day -> sledding + Sam's chili +
4-hour board games; bluebird powder morning for 3; snowshoe to Emerald Bay overlook for 3). 11 trip messages with
reactions ("ETA 3 hours trust", "6 alarms. zero survivors. including me", "WE MADE IT OUT OF THE GROUP CHAT",
"chili is served. michelin who?", "catan has ended friendships tonight"...), 4 approved quotes, 14 placeholder media
(SVG cards: replace with real photos for the demo) with captions/tags/favorites/reactions, expenses $2,014 total,
380 miles, two user memories.
Expected (with real logic, no special-casing): sunrise contrast slide, "153 days from first TikTok to trip"
(computed), Leo as Designated Photographer (4 of 14 media, the strict maximum), a funniest moment chosen by a documented tie-break (four trip messages tie at 5
reactions: use humor markers, linked media and narrative weight, not list order), a group-photo friendship slide, expectations vs reality from the two itineraries.

## 13. Specific algorithms

**Moment score:** `0.30 x reactions_norm + 0.20 x favorite + 0.15 x people_norm (tagged count / group size) +
0.15 x emotion (caption/vision tags: laughing, together, celebration, awe) + 0.10 x uniqueness (1 if best of its
near-duplicate cluster) + 0.10 x narrative (linked to a quote, an itinerary change, or the origin/finale)`. No
penalty for blur or low resolution.

**Near-duplicates:** 64-bit dHash on grayscale 9x8 thumbnails; cluster with Hamming <= 6 (union-find); keep the
highest-scoring item per cluster for the reel; report cluster counts honestly.

**Running jokes:** normalized n-grams (1-4) that recur on >= 2 distinct days or from >= 2 speakers with total
reactions >= 3; plus messages whose reactions exceed mean + 1.5 sd.

**Expectations vs reality:** align planned and actual `ActivitySlot`s by time overlap and category; classify each
planned slot as `happened` / `changed` (same slot, different activity) / `skipped` / `bonus`; generate copy only
from those classifications plus supporting messages (e.g. the "6 alarms" message within 3 hours after a skipped
6:15 slot).

**Awards (each needs evidence and a threshold, else omitted):** Designated Photographer = strict maximum of
contributed media (and >= 25% share); Human Alarm Clock = first message on early mornings; Chief Snack/Chef = expense or message
evidence about food they made; Professional Navigator = driver (from itinerary/expense notes); The Person Who Made It
Happen = sender of the origin/commit messages; Most Optimistic Planner = an approved quote with a plan-vs-reality
delta ("ETA 3 hours trust" vs 5 h actual). Never award negative traits.

**Story planner:** candidate slides with eligibility + strength; keep order Opening -> How it started -> Made it out
-> Numbers -> Funniest -> Quote -> Awards -> Expectations vs Reality -> Highlight reel -> Friendship -> Next
adventure; drop ineligible ones; pacing 4-7 s per slide (video slides = clip length up to 12 s); max slides from
input. Palette per slide from the slide's main image (k-means or Pillow quantize, contrast ratio >= 4.5).

**Personalization:** with `viewer_user_id`, add "your" stats (your photos, your award) and order moments featuring
the viewer slightly higher, without hiding others.

## 14. Error handling

- Missing/broken media URIs: skip the item, note it; recap still renders.
- No media at all: text-and-typography recap from messages/quotes/itinerary.
- ffmpeg missing: skip video processing (note it); Pillow missing: skip image analysis.
- Vision/LLM failures: fall back to captions; never block.
- Personal data: never log message bodies or media paths in full; outputs only from approved items.

## 15. Standalone user interface (`frontend/src/app/nostalgia`)

The most beautiful screen in Jump:
- Full-screen vertical story player (9:16 centered on desktop, edge-to-edge on phones), segmented progress bars,
  tap left/right, swipe, hold to pause, keyboard arrows.
- Distinct compositions: Opening (cover photo, giant title), How It Started (chat bubble that grows into the trip
  photo), Made It Out (split: original message vs group photo, counting "153 days"), Numbers (big animated
  count-ups), Funniest (photo/video with caption), Quote (oversized type), Awards (cards that flip), Expectations
  vs Reality (two columns, playful strike-throughs), Highlight Reel (autoplay muted clips), Friendship (warm group
  photo), Next Adventure (CTA button "Plan the next one" linking to `/synapse`).
- Edit mode: approve/remove/reorder/pin slides and media, reject captions, before "Share".
- Share: export current slide as PNG, download recap JSON, copy private link.
- "Sample media" badge while placeholders are used.
Use `motion` for transitions, Tailwind for layout, original typography/colors (Jump identity: dark base, #FF5A36,
plus per-slide palettes). Read `frontend/AGENTS.md` (Next.js 16) first. Load the recap via
`POST /api/agents/nostalgia` with `{contract: "NostalgiaInput", payload}`; media paths like
`/fixtures/tahoe/media/med_01.svg` are served by `frontend/public/fixtures` (a symlink to `shared/fixtures`).

## 19. Testing and validation

- Keep `tests/test_contract.py` green (stats need `derived_from`; opening first; next adventure last).
- Add `test_moments.py`, `test_dedupe.py` (generate near-identical images with Pillow), `test_humor.py` (sunrise
  contrast detected from fixture data; not generated when the supporting message is removed),
  `test_stats.py` (every number recomputable), `test_awards.py` (thresholds; removable), `test_privacy.py`
  (unapproved media/quotes never appear), `test_story.py` (eligibility/ordering/max_slides), `test_exports.py`.
- `python scripts/pipeline_offline.py` and `bash scripts/run-demo.sh --once` still succeed.

## 20. Definition of done

- [ ] New engine in `core.run`; section 12 expectations met from real logic; no fabricated stats.
- [ ] Story UI at `/nostalgia` with all eligible slide types, edit/approve mode and PNG/JSON export.
- [ ] Multimodal: dedupe + EXIF + keyframes (if ffmpeg) + captions (vision when keys exist).
- [ ] Works standalone on a second (non-Tahoe) sample.
- [ ] Published: mailbox connected, live round-trip verified, address recorded; MARKETPLACE.md complete.
- [ ] Real, consented demo media prepared (not committed unless approved).

## 21. Hackathon demonstration (your scene: ~45 s)

"Three weeks later." Clearly label it as the completed-trip example. Play the story: the original "Bro are we ever
actually going to Tahoe?" bubble grows into the group photo; "153 days from first TikTok to trip"; "Three weeks of
planning. Six alarms. Zero people awake for sunrise."; quote of the trip; awards; expectations vs reality; the
highlight reel; the friendship photo; "Where are we going next?" -> tap -> back to Synapse. "Every number was
computed from what the group chose to share."

## 23. Fallback strategies

- No real photos in time: polished placeholder art (labeled sample), the story still lands through text and motion.
- No vision key: captions only. No ffmpeg: photos only.
- UI time crunch: 6 strongest slides (Opening, How it started, Made it out, Funniest/Quote, Awards, Next adventure).
