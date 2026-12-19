# Jump as a startup: design

Date: 2026-12-19 · Status: approved by Skylar in conversation ("run with it, but kill all the stupid sponsor
integrations ... we are building for actual public publishing")

## Intent and why

Jump started as a hackathon entry: four Fetch.ai agents (Synapse, Ordinal, Atlas, Nostalgia), each with its own
demo page, running on six fictional friends. Skylar and Jared are now building it as a real startup, published
publicly. The goal is to get from "impressive demo" to "something real friend groups actually use", because that
is the only way to learn whether people want it.

The product promise stays the same: **make it out of the group chat.** A group turns "we should go to Tahoe" into
a plan everyone can afford and attend, commits with one tap, and gets a recap afterwards that starts the next plan.

## Goals

1. **One app at one link**, phone-first, no install, for real groups:
   - The organizer taps **Start a plan**, then pastes the group chat or types the idea ("Tahoe ski trip in
     January, 6 of us").
   - Jump creates a plan page and a link to drop into the group chat.
   - Each friend opens the link, enters a name, and answers in about 30 seconds: what they're into (pre-filled
     from the chat when one was pasted), their real max budget, and the days they can't do.
   - The organizer adds the places they're considering: a link, nightly price, fees, how many it sleeps.
   - When enough people have answered, Jump runs the engines and shows three options (Best Overall, Best Value,
     Most Memorable) with per-person costs and plain explanations.
   - Friends tap **I'm in**. Shared costs re-split live, and everyone can add a calendar invite.
   - After the trip, anyone adds photos and favorite messages. Jump makes the recap story, and its last slide
     starts the next plan.
2. **All four existing engines combined** in one codebase, keeping their tests.
3. **Every sponsor and hackathon integration removed** (list under Constraints).
4. **Fetch.ai removed**: the four engines run inside one ordinary backend instead of four Fetch.ai agent servers.
5. **Publicly hostable**: deployable, with the privacy, abuse and cost protections a public site needs.
6. **A sample-data demo kept at its own link** (`/demo`), clearly labeled, for showing people the product.

## Non-goals (for this version)

- Booking or paying for anything. Jump never books or pays; it links out and lists what to reserve.
- Reading group chats automatically (iMessage can't be read by apps; bots come later if ever). Pasting is the input.
- Native mobile apps. Full user accounts with passwords or email login (a later step).
- Live lodging inventory or prices. No free API offers real Airbnb/hotel prices, so the organizer enters them.
- Agent marketplaces, Agentverse, ASI:One, or any sponsor platform.

## Anti-goals (failure even if it technically works)

- Showing any number Jump made up. Prices come from the organizer, built-in destination data labeled as
  estimates, or computed math. Sample data is always labeled sample.
- Exposing a friend's private budget, calendar details or chat lines to the rest of the group.
- Fake urgency or fake social proof ("5 people are looking at this").
- A plan link that lets anyone answer or RSVP as someone else.
- Running up unbounded costs (LLM calls, compute) from anonymous traffic.

## Constraints

**Remove entirely:**
- `integrations/` (BAND, Runware, Shelled) and `.claude/skills/finch-market/`
- `docs/SPONSORS.md`, `docs/FETCH_NEXT_STEPS.md`, `docs/PUBLISHING.md`, `docs/EXTERNAL_AGENTS.md`
- every `MARKETPLACE.md`, and the Agentverse/ASI:One publishing steps
- Nostalgia's Runware art and the generated images
- Atlas's external-marketplace-agent adapter
- The ASI:One LLM provider. Anthropic stays optional, and every engine keeps working with no key.
- The Fetch.ai runtime: uAgents servers, agent seeds and addresses, the chat protocol, the envelope wire
  format, the conductor, mailbox setup, and the related scripts.
- Ordinal's personal-agent negotiation keeps running, in-process, without Fetch.ai (it already has that path).
- The hackathon build prompts and per-session branch-ownership rules. They're replaced by one product-level
  `CLAUDE.md` and README.

**Keep:** the shared pydantic contracts (`shared/jump_shared/contracts.py`), the fixtures, all four engines and
their tests, the Next.js app and the existing demo screens (moved under `/demo`).

**Privacy:**
- Budgets are visible only to their owner. Others see only "fits everyone's budget".
- Calendar details never leave the owner's own answer.
- Pasted chat text is used to pre-fill answers and is not shown back to other members beyond what they wrote.
- Photos are private to the plan.
- Organizers can delete a plan and everything in it.

**Identity without accounts:**
- Joining a plan gives the person a private token stored on their device.
- Only that token can change their answers or RSVP.
- The organizer gets a separate organizer token.
- Plan links use long random IDs.

**Public-site basics:** rate limits on plan creation and engine runs, input size caps, upload type/size limits,
a privacy policy and terms page, no secrets in the browser, and server-side keys only.

**Things only Skylar/Jared can provide:** hosting accounts (Vercel and Supabase are already connected to this
Claude session), an Anthropic API key (optional), and any paid data service. Deploying publicly is a separate,
explicitly approved step.

**Free data limits to respect:** Open-Meteo's free API is for non-commercial use, so a commercial launch needs
their paid plan or another provider. Free routing/geocoding demo servers aren't for production traffic. Jump
labels drive times as estimates and lets the organizer correct them.

## Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| A. Keep the Fetch.ai agents, just strip the sponsor extras | Four always-on servers, agent seeds/addresses, message size caps, setup no user ever sees | Rejected |
| **B. One Python backend that imports all four engines + the Next.js site + a Postgres database** | Keeps every tested engine as-is; one service to host; plain HTTP/JSON | **Picked** |
| C. Rewrite the engines in TypeScript inside Next.js | Throws away ~250 passing Python tests and weeks of tuning; high risk | Rejected |

Input surface: reading group chats through a bot was considered and set aside (no iMessage access; per-platform
bots are a later bet). **Picked:** a plan link with 30-second answers per friend, plus an optional pasted chat to
pre-fill.

## Decided

- Order: **Project 1, consolidate** (merge the four engine branches, remove sponsors and Fetch.ai, one backend,
  one app shell) **before Project 2, the real-group flow** above.
- Work happens on branch `claude/eloquent-euler-ps6jgu`. Merging into `main` and closing Jared's open pull
  requests (#1, #2, #3) is Skylar's call.
- Keep the Python engines and the Next.js site. Add a Postgres database (Supabase). Host on Vercel if its Python
  support fits the engines; otherwise put the backend on a small container host.

## Builder's calls (Claude's, stated so they can be corrected)

- Folder names stay (`agents/<engine>/src/jump_<engine>/`) to avoid churn; the word "agent" now means engine.
- The backend is a FastAPI app. It owns persistence and orchestration (mapping friend answers into engine inputs);
  Next.js is UI plus a thin server-side proxy.
- Data model, roughly:
  - plans (public random id, idea, status, settings)
  - participants (name, private token hash, role, interests, budget, unavailable days, RSVP)
  - places (organizer-entered lodging)
  - engine runs (inputs/outputs kept for explanations)
  - memories (photos/messages)
  - recaps
- Destination data: built-in "destination packs" (starting with the existing Tahoe data, labeled estimates)
  supply resorts, activities and typical costs. Anywhere else uses organizer-entered places plus computed travel
  and gas, with no invented prices.
- Video export of recaps is off in the hosted version if the host can't run ffmpeg; the story and image cards
  stay on.
- Exact hosting setup, migrations tooling and rate-limit mechanism are chosen during planning against current docs.
