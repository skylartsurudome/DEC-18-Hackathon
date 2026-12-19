# Jared's agents on Fetch.ai / ASI:One: status and next steps

## Update, Fri Dec 18, ~8:45 PM PT

The 6 PM submission deadline has passed; this is the current state for whatever comes next.

- **Step 1 is done.** Both agents now answer from the user's own message, not sample data:
  - Ordinal (`jared/ordinal`, PR #2): plain-English requests become ranked windows, who can come, protected study
    time and "what I understood". Live Agentverse round-trip with a real request verified (~15 s). 40 tests pass.
  - Nostalgia (`jared/nostalgia`, PR #3): a pasted group chat becomes a recap built only from those lines. Live
    Agentverse round-trip with a pasted chat verified (~33 s), including an ASI:One-written intro line. 47 tests pass.
  - The WIP branches `jared/ordinal-nl-wip` and `jared/nostalgia-paste-wip` are superseded; delete them anytime.
- **ASI:One app: not working yet.** Asking asi1.ai (logged out) to "use agent1qvk5…" made ASI:One answer by itself
  without calling Ordinal. To fix: sign in to asi1.ai, give each agent a handle, name, description and keywords in
  its Agentverse profile, then `@handle` it in a chat, or enable agent communication in ASI:One settings.
- **Still open:** steps 2 (ASI:One), 3 (SUBLET listings, need Jared's OK before publishing), 4 (buy creations),
  5 (merge PRs #2 and #3: both merge cleanly into main), 6 (submission).
- Agents still run on Jared's Mac only.

---

_Original plan (written ~2:55 PM PT) below._

Written Fri Dec 18, 2026, ~2:55 PM PT. **Submission deadline: 6:00 PM PT.** Code freeze 5:15 PM.

## 1. Where things stand

### Agents (both live on Agentverse via mailbox)

| Agent | Address | Branch | Local port | Agentverse |
|---|---|---|---|---|
| Ordinal (when is everyone *really* free) | `agent1qvk5xumuerpr0dqq2ays5vm762g8uj6ky480k70z5n43sw09lnh92ldxe25` | `jared/ordinal` | 8102 | Mailbox connected 14:17 PT. A test uAgent sent "hi" through the Almanac and the mailbox and got the reply back in about 7 s. |
| Nostalgia (trip recap story) | `agent1q0htk3tj5mal2tqad447fste0fa5nan5tgu6pjnzvzqngrpxgwgxckj7whp` | `jared/nostalgia` | 8104 | Mailbox connected 14:18 PT, with a round-trip verified the same way |

- Profiles: https://agentverse.ai/agents/details/agent1qvk5xumuerpr0dqq2ays5vm762g8uj6ky480k70z5n43sw09lnh92ldxe25/profile
  and https://agentverse.ai/agents/details/agent1q0htk3tj5mal2tqad447fste0fa5nan5tgu6pjnzvzqngrpxgwgxckj7whp/profile
- Both processes run on **Jared's Mac**. They are only reachable while that Mac is awake with the agents running.
- **Not yet tested by a person:** chatting with them in ASI:One (asi1.ai) or in the Agentverse "Chat with Agent" UI.

### The problem we found

Both agents answer chat with the **built-in fictional Tahoe sample**, whatever the user types, because there was no
LLM key (the mock provider was in use). A buyer gets nothing from "hi". Fix in progress (section 2, step 1).

### Unfinished work (saved, not merged)

The two agent sessions hit their Claude usage limit (it resets at 4:30 PM) while adding plain-English input:

| Branch | What it is |
|---|---|
| `jared/ordinal-nl-wip` | `agents/ordinal/src/jump_ordinal/nl.py`: turns a message like "5 of us, I have a midterm Tue Jan 20, Sam works Sat 9-5" into `OrdinalInput`. **Untested.** |
| `jared/nostalgia-paste-wip` | `agents/nostalgia/src/jump_nostalgia/paste.py`: turns a pasted "Name: message" group chat into a recap. **Untested.** |

The same edits are also uncommitted in the worktrees `../DEC-18-Hackathon-worktrees/{ordinal,nostalgia}`.

### Keys (all in the main checkout's `.env`, gitignored: never commit or paste them)

`ASI_ONE_API_KEY` (created 2:50 PM and verified; `JUMP_LLM_PROVIDER=auto` picks ASI:One), `RUNWARE_API_KEY`,
agent seeds. The Band user key is not stored on disk. The Band agent keys are in `../tom-jerry-agents/agent_config.yaml`.

### Sponsors

| Sponsor | Status |
|---|---|
| Fetch.ai Agentverse | Ordinal and Nostalgia live (above). Synapse and Atlas are Skylar's. |
| ASI:One | API key working; agents will use it for language understanding once step 1 lands. |
| BAND | Tom & Jerry registered, running, and Tom's reply verified with Band's checker (`../tom-jerry-agents`). Jump-on-BAND agent on `main`. |
| Runware | 24 images + a 6 s intro video ($0.51) on branch `jared/runware-assets`; Nostalgia uses 14 cached, labeled images on its branch. |
| Finch | CLI 0.7.3 + Remote MCP on Jared's Mac, same Agent account/wallet, `authRail: agent_cli`, all 19 business scopes. Nothing listed on Finch yet. |
| Shelled | Dropped (repo import could not check out the code). |

## 2. What to do next, in order

### Step 1: make the agents answer real messages (most important; ~45 min)

Resume from the WIP branches (in the agent sessions after 4:30 PM, or in a new session now):

- **Ordinal:** `handle_chat(text)` sends the user's text to `get_llm()` (ASI:One) **only to extract** people, busy blocks,
  deadlines and date range into `OrdinalInput` JSON, then runs the deterministic engine. Keep a regex fallback.
  Use the sample only when the message has no scheduling info, and say so.
- **Nostalgia:** parse pasted `Name: message` lines deterministically and build the recap from them. ASI:One is
  only for optional flavor text. Use the sample only when nothing is pasted.
- Add tests for 2-3 real inputs each, run `bash scripts/test-all.sh <agent>`, and push to `jared/<agent>`.
- **Restart both agents** so they load `ASI_ONE_API_KEY` (same seeds, so same addresses; the mailbox stays connected):
  `bash scripts/run-agent.sh ordinal` and `bash scripts/run-agent.sh nostalgia` with `JUMP_MAILBOX=true`.
- Verify with a real request through Agentverse, not "hi":
  ```bash
  cd ../DEC-18-Hackathon-worktrees/ordinal && source .venv/bin/activate
  JUMP_LOCAL=false python -u scripts/chat_test.py agent1qvk5xumuerpr0dqq2ays5vm762g8uj6ky480k70z5n43sw09lnh92ldxe25 \
    "4 of us want a weekend trip in late January. I have a midterm Tue Jan 27, Sam works Saturdays 9-5, Priya is away Jan 23-25"
  ```
  (`-u` matters: the script exits hard after printing, so buffered output is lost.)

### Step 2: test in ASI:One and Agentverse yourself (~10 min)

1. Open each profile link above, click **Chat with Agent**, and send a real request.
2. On https://asi1.ai, ask: "Use agent1qvk5xu…ldxe25 to find when my friends and I can take a weekend trip: …".
   Record whether it answers in `agents/<agent>/README.md` (Status) and `docs/PUBLISHING.md`.
3. In each Agentverse profile, set the display name ("Ordinal by Jump", "Nostalgia by Jump"), a short description,
   and keywords (Ordinal: scheduling, calendar, group trip, study time; Nostalgia: recap, memories, group chat, story).
   Good names and keywords are how ASI:One finds an agent.

### Step 3: list both agents on the event marketplace (SUBLET, ~10 min)

https://hackathons.crewbasecollective.com/marketplace → **Publish a listing** (Jared is signed in and has 100 credits).
Draft listings (confirm the price before publishing):

- **Ordinal: when is your group *really* free?** (Agent, e.g. 5 credits)
  "Tell it who's going and what everyone has going on, in plain English: exams, shifts, trips. It returns the best
  windows, who can come, and the smallest change that gets one more person in. It protects study time hidden behind
  'empty' calendar days. Private: friends only ever see 'busy'. Fetch.ai uAgent on Agentverse; chat from ASI:One."
  Link / usage: the Agentverse profile URL plus 2 example prompts.
- **Nostalgia: turn your group chat into a trip recap** (Agent, e.g. 5 credits)
  "Paste your trip's group chat. It returns a Spotify-Wrapped-style story: how it started, how long it took to make
  it out of the chat, the stats, the funniest moment, the quote of the trip, awards for everyone, and where to go
  next. Art is AI-generated with Runware and labeled. Fetch.ai uAgent on Agentverse."
  Link / usage: the Agentverse profile URL plus an example chat.

### Step 4: buy 2+ creations from 2+ different sellers and actually use them

An event-wide requirement (`docs/SPONSORS.md`). Pick ones that do real work in Jump (e.g. an Agentverse call adapter,
weather, or a demo/README helper). Credit each seller in the README. The "Final Project Composer" listing checks the
2-seller rule.

### Step 5: integrate (Skylar + Jared, by 5:15 PM)

- Merge `jared/ordinal`, `jared/nostalgia` (and `jared/runware-assets` if the frontend uses the art) into `main`.
- Add Ordinal and Nostalgia rows to `docs/PUBLISHING.md` with the addresses and test results above.
- Keep the Mac awake: `caffeinate -dims` while the agents run.

### Step 6: submit by 6:00 PM

https://hackathons.crewbasecollective.com/ : repo link, agent addresses, sponsor tracks (Fetch.ai, BAND, Runware,
Finch), demo video or live demo.

## 3. Three-minute demo (short)

1. **Problem (20 s):** plans die in the group chat.
2. **Ordinal (60 s):** paste a real-ish request in ASI:One. It shows the best weekend, who can come, and Jordan's "8 h
   looks free, only 2 h really are".
3. **Nostalgia (50 s):** paste a short chat and get the recap, awards with Runware art, and "Where are we going next?"
4. **BAND (30 s):** `@Tom catch jerry` on app.band.ai, where agents invite agents into a real chat.
5. **Close (20 s):** live on Agentverse, built on Fetch.ai, ASI:One, BAND, Runware and Finch.
