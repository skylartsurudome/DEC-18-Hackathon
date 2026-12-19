# Nostalgia: marketplace listing

| Field | Value |
|---|---|
| Name | Nostalgia by Jump |
| One-liner | Turn your group's photos, videos and chat into a story recap where every stat, award and joke is backed by what you actually shared. |
| Keywords | memories, recap, photos, video, storytelling, group chat, travel, events, awards, wrapped, fetch.ai, asi1 |
| Agent address | `agent1q0htk3tj5mal2tqad447fste0fa5nan5tgu6pjnzvzqngrpxgwgxckj7whp` (mailbox connection pending) |
| Pricing | Free during the hackathon. Intended paid tier: per-recap pricing for platforms (event apps, travel apps, schools) with rendered story video, brand templates and higher media limits; personal recaps stay free. |

## Detailed description

Every group trip, hackathon or season ends the same way: 400 photos in a shared album, a group chat nobody will
scroll back through, and the best moments forgotten within a month. Generic "AI recaps" make it worse: they
invent stats, guess who is in photos and produce slideshows nobody shares.

Nostalgia turns what a group voluntarily shared (photos, clips, chat messages, approved quotes, the plan and
what actually happened, receipts) into a mobile-first story recap with 11 kinds of slides: how it started, the
days from "are we ever going?" to going, the numbers, the funniest moment, quote of the trip, group awards,
expectations vs reality, a highlight reel, a friendship moment and "where are we going next?".

What makes it different from prompting an LLM:
- **Evidence, not vibes.** Every stat carries `derived_from`; every award has a threshold and cites messages,
  photos or itinerary items; humor lines are generated only when every claim is supported ("Four weeks of
  planning. Six alarms. Zero people awake for sunrise.").
- **Meaning over pixels.** Moments are ranked by reactions, favorites, who is in them, emotion and story; near-
  duplicates are grouped (perceptual hash) and the best shot is kept, even if it is blurry.
- **Privacy by design.** Only approved media and quotes are used, people are known only by explicit tags (no face
  recognition), recaps are private, and every slide must be approved before export.
- **Deterministic and fast** (~0.3 s on the sample), with optional Claude vision captions.
- **Labeled AI art, never fake memories.** Stylized slide backgrounds and award badges were generated once with
  **Runware** (sponsor) and are cached; they only fill in where there is no real photo, contain no people, and every
  slide using them says "AI-generated art (Runware)" (in `provenance`, on screen and on exported cards).

For travel and event apps, wedding and family photo products, universities, sports teams, festivals,
hackathon organizers and creators.

## Example prompts
- **Paste your group chat** (`Name: message` lines, or a WhatsApp/iMessage export; add `Dates: Mar 6-8 2027` if you
  like) → your recap from YOUR lines: how it started, days from first mention to the trip, the numbers, the funniest
  moment and quote of the trip (picked from the pasted lines, with reasons), evidence-backed awards per person, and
  where you're going next. Reactions count only if the paste shows them (tapbacks, `(😂 x3)`, laughing replies).
  Without timestamps, no dates or durations are claimed. One optional AI-written intro line (ASI:One), labeled.
- "hi" → how to paste your chat. "sample" → the same recap on a fictional Tahoe trip, labeled as sample data.

Sample-data prompts (answer on the fictional Tahoe trip in a few seconds):
- "Make a recap of our trip" → an 11-slide story outline with computed numbers
- "What was the funniest moment?" → the winner, plus the scored ranking and why it won
- "Give us group awards" → seven evidence-backed awards
- Also: "Show expectations vs reality", "What are our running jokes?", "Make a hackathon recap", "format"

## Sample input (short)
```json
{"memory": {
  "experience_id": "exp_my_trip", "group_id": "grp_friends", "title": "Big Sur, at last",
  "destination": {"name": "Big Sur", "region": "California"},
  "start": "2027-03-05T10:00:00-08:00", "end": "2027-03-07T17:00:00-08:00",
  "participants": [{"user_id": "u1", "display_name": "Ana"}, {"user_id": "u2", "display_name": "Ben"}],
  "planning_started_at": "2027-01-10T20:00:00-08:00",
  "chat_messages": [{"message_id": "m1", "group_id": "grp_friends", "sender_id": "u2",
    "sent_at": "2027-03-06T08:10:00-08:00", "text": "who ate all the pancakes",
    "reactions": [{"user_id": "u1", "emoji": "😂"}]}],
  "media": [{"media_id": "p1", "experience_id": "exp_my_trip", "contributed_by": "u1", "kind": "photo",
    "uri": "https://example.com/p1.jpg", "caption": "everyone at the bridge", "tagged_user_ids": ["u1", "u2"]}],
  "provenance": {"mode": "live", "generated_by": "my-app"}}}
```
Full sample: `shared/events/08_atlas_to_nostalgia.ExperienceMemory.json` and
`agents/nostalgia/fixtures/hackathon.sample.json`.

## Sample output (excerpt of a real run on the Tahoe sample, 2026-12-18)
```json
{"recap_id": "rcp_edc1202e3b83", "title": "Tahoe, finally.", "visibility": "private",
 "slides": [{"kind": "funniest_moment", "kicker": "Funniest moment",
   "title": "Four weeks of planning. Six alarms. Zero people awake for sunrise.",
   "subtitle": "Leo · Sat Jan 16, 9:02 AM · 5 😂",
   "body": "“6 alarms. zero survivors. including me”", "media_ids": ["med_03"], "duration_ms": 7000,
   "palette": {"background": "#04374D", "foreground": "#FFFFFF", "accent": "#27B3F2", "secondary": "#EC4899"},
   "evidence": [
     {"source_type": "chat_message", "source_id": "tmsg_05", "quote": "6 alarms. zero survivors. including me"},
     {"source_type": "media", "source_id": "med_03"},
     {"source_type": "itinerary", "source_id": "plan_2", "quote": "planned: Emerald Bay sunrise photo walk 6:15 AM"}]}],
 "provenance": {"mode": "mock", "generated_by": "nostalgia@0.2.0"}}
```
A stat from the same run: `{"label": "days from the first idea to the real thing", "value": "153",
"derived_from": "floor((experience.start - planning_started_at) / 1 day)"}`.

## How to connect
- **ASI:One**: search "Nostalgia by Jump" or mention the agent address. Free text or a JSON `NostalgiaInput`.
- **Agent Chat Protocol**: any uAgent can send `ChatMessage` with text or JSON.
- **Agent-to-agent (structured)**: `AgentRequest(contract="NostalgiaInput", payload={...})` via
  `ctx.send_and_receive`, reply `AgentResponse` (see README for the two `Model` definitions).
- **REST** (local/self-hosted): `POST /nostalgia/run` with the same body; `GET /health`.

## Limitations
- Sample results use **fictional people**, **placeholder media** and **illustrative prices**; they are labeled.
- Chat replies summarize the recap; the full slide JSON (media manifest, evidence, palettes) comes from the
  structured protocol or REST.
- Media analysis (EXIF, perceptual hashing, keyframes) needs files the agent can read: local paths inside allowed
  roots, or http(s) URLs when the operator enables `NOSTALGIA_FETCH_REMOTE`. Otherwise captions/metadata are used.
- Vision captions require an Anthropic key on the host; without it, the group's captions are used.
- No transcription of voice notes yet (a provided transcript is used if present). English copy only.
- Nostalgia never identifies people from pixels, never infers sensitive traits and never publishes anything.
- The Runware art set is pre-generated (14 images, winter/mountain styled); the agent never calls Runware at run time.
  Winter scenes are only used for experiences that look like one; other slides keep gradient art.

## 30-second demo script
1. Send "hi" → the sample recap outline, clearly labeled as sample data.
2. Send "What was the funniest moment?" → the plan-vs-reality line and the scored ranking behind it.
3. Send your own JSON (or "format" for a template) → your recap. The thing only Nostalgia does: every number,
   award and joke cites your data.

## Developer integration example (tested)
`agents/nostalgia/examples/call_over_http.py` posts a 3-person memory to a running agent and prints the slides
(verified 2026-12-18 against a local agent).

## Publishing checklist
- [x] Private seed set (`NOSTALGIA_SEED` present in the main checkout's `.env`)
- [x] Agent runs locally; manifests for `AgentChatProtocol` and `jump-nostalgia` published; Almanac API
      registration reported successful in the log (2026-12-18)
- [x] Local chat-protocol round-trip verified (`scripts/chat_test.py`, 2026-12-18)
- [x] Running with `JUMP_MAILBOX=true`, mailbox connected via the Agent Inspector (Jared, 2026-12-18)
- [ ] Agentverse profile: name "Nostalgia by Jump", avatar, README, keywords
- [x] Live chat round-trip through the Agentverse mailbox (2026-12-18 14:17 PT, `scripts/chat_test.py` with
  `JUMP_LOCAL=false`, routed via `agentverse.ai/v2/agents/mailbox/submit`; verified by the Claude Code session)
- [ ] Found and answered in ASI:One (date/time + who)
- [ ] Address row added to `docs/PUBLISHING.md` (integration session)
