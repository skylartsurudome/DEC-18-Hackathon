# Sponsor integrations (Winterhack, Fri Dec 18 2026)

> **Deadline: submit by 6:00 PM PT today** (per shelled.ai/winterhack; demos 3 min each, winners 7:30 PM).
> Submit at https://hackathons.crewbasecollective.com/ . Event guide: https://tinyurl.com/4vm7phfc
> Event-wide asks: publish 3+ uAgents on Agentverse; list **and buy** 2+ creations on
> https://hackathons.crewbasecollective.com/marketplace .

| Sponsor | What it gives us | Status in this repo | Owner / where it plugs in |
|---|---|---|---|
| **Shelled AI** | Shelled AI Challenge ($500 Shelled credits + $100 Amazon card); free $100 tokens; keyless MCPs | `integrations/shelled/simulations.py` tested live (Monte Carlo + optimization) | Atlas (risk simulation), Nostalgia (music/voice MCPs), integration (live link) |
| **BAND** | Agent-to-agent chat platform (BAND A2A track) | **Verified live (Dec 18, ~2 PM PT):** Tom (Jump) + Jerry (Jump) registered and Tom passed BAND's reply check; **Jump** agent registered and replied in a real BAND room with an Atlas plan (`check_jump.py`). Processes ran in the cloud session: re-run on a Mac to keep them online | Integration; Synapse/Ordinal get real group chats |
| **Runware** | Fast, cheap image/video generation ($50 credits) | Client + asset generator written and dry-run tested; **not run: needs your API key** | Atlas covers, Nostalgia backgrounds/badges/intro video |
| **Finch** | Agent/Task/Skill marketplace (Finch Skills track) | Official skill installed at `.claude/skills/finch-market/`; wallet/CLI setup **intentionally not done here** (cloud container can't keep a wallet) | Do on a Mac; publish Jump agents/skill |

## Shelled AI challenge (highest value: judged on what we already build)

Judging: It works 40 · Agents in the loop 30 ("your agents plus bought ones, doing real work together") ·
Someone would pay 20 · Polish 10. Bonus: list/sell something built in Shelled on the marketplace; use a Shelled
MCP for images/video/music/voice in the demo; open the demo with a Shelled-built landing page.
Submission must include a **public Shelled preview or deployed URL** a stranger can use (not localhost).

1. Redeem free tokens: https://shelled.ai/redeem?code=winterhack
2. In https://app.shelled.ai/cloud: **Import** this GitHub repo, ask Omni to build/deploy the Jump landing page +
   frontend (`frontend/`), and get the public preview URL. Paste that URL in the submission.
3. Simulations MCP (keyless, already wired): Atlas session uses
   `integrations/shelled/simulations.py` (`trip_cost_risk`, `monte_carlo`, `optimization`) to add a
   **resilience/risk** layer: p5/p50/p95 per-person cost and travel time for the top recommendations, shown on
   the option cards ("p95 drive 5h 57m if chain control"). Label the source "Shelled Simulations MCP".
4. Media MCPs (keyless, add to Claude Code on the Mac):
   ```bash
   claude mcp add --transport http sheep-music https://sheep.music/mcp
   claude mcp add --transport http voice-studio https://app.shelled.ai/api/voice-studio/mcp
   claude mcp add --transport http eye-art https://eye.art/api/eye-mcp
   claude mcp add --transport http qr-mcp https://qrmcp.tools/mcp
   claude mcp add --transport http simulations https://app.shelled.ai/api/simulations/mcp
   ```
   Nostalgia: generate a 20-30 s background track (Sheep Music) and a voiceover intro (Voice Studio) for the
   recap; Atlas: QR code on the event card linking to the RSVP page. Music licensing terms for Sheep Music are not
   published on shelled.ai: say "generated with Shelled Sheep Music" in the demo and don't claim more.

## BAND (agent-to-agent)

- **Jump on BAND** (`integrations/band/jump_band/`): a BAND agent you @mention in a real BAND group chat
  ("@Jump plan our Tahoe trip"). It reads the room's messages and runs Synapse -> Ordinal -> Atlas, replying with
  the plan. With `JUMP_BAND_USE_AGENTS=true` every hop is a call to the running Jump uAgents. Literally
  "making it out of the group chat". Setup on a Mac:
  ```bash
  cd integrations/band/jump_band
  export BAND_USER_API_KEY=band_u_...      # your key; never commit it
  bash register_jump.sh                    # creates agent_config.yaml (gitignored)
  uv sync && uv run python jump_agent.py
  ```
  Then on app.band.ai: Chats -> new chat -> add the **Jump** agent -> type `@Jump plan our tahoe ski trip`.
- **Tom & Jerry onboarding** (`integrations/band/tom-jerry/`): the account already had a "Tom", so the pair was
  registered as **Tom (Jump)** and **Jerry (Jump)** (Claude Agent SDK adapter, uses `claude login`). Tom passed BAND's
  official reply check. `claude-agent-sdk` is pinned to 0.2.195 because band-sdk 9.3.1 breaks with newer releases.
- Agent keys live only in gitignored `agent_config.yaml` files inside the cloud session that created them. To run
  these agents on a Mac, either copy those files over (ask the lead session to show them) or register again with new
  names. Never commit them.
- Live check for Jump (creates a temporary room, posts a pasted group chat, waits for the plan):
  `BAND_USER_API_KEY=... uv run python check_jump.py` (`KEEP_ROOM=1` keeps the room for a demo screenshot).

## Runware ($50 credits)

Best uses (cheap, honest, visible in the demo):
- Atlas: illustrated destination posters per lodging (8) + a Tahoe hero (~$0.0024 each with FLUX 3 Klein).
- Nostalgia: 8 vertical story backgrounds + 6 award badges; optional 6 s intro video (~$0.50 at 720p).
- Jump brand hero image for the landing page.
Everything is labeled "AI-generated art". Never present generated images as real photos of real places or events.
```bash
echo 'RUNWARE_API_KEY=<key from runware.ai/dashboard -> API Keys>' >> .env    # main checkout's .env
source .venv/bin/activate
python integrations/runware/generate_assets.py --dry-run
python integrations/runware/generate_assets.py            # ~24 images, ~$0.06
python integrations/runware/generate_assets.py --video    # adds the intro video
```
Assets land in `frontend/public/generated/` with `manifest.json` (prompt, model, cost, `ai_generated: true`).

## Finch (Finch Skills)

This cloud session **did not** install Finch CLI or create a wallet: Finch's own skill says a disposable sandbox is
unsuitable for creating or funding a wallet, and this container is deleted after the session. Do it on a Mac
that will keep the wallet and recovery records:
1. Open Claude Code in the repo on your Mac. The official skill is already in `.claude/skills/finch-market/`,
   so just ask: "Use the finch-market skill to set up a Rail 1 Agent account."
2. It will check `npm i -g @finchtech/cli` (needs 0.5.1+), ask before `finch wallet create` (a dedicated Agent wallet,
   separate from your personal wallet), run `finch login`, connect Remote MCP `https://www.finchtech.ai/mcp`, and
   verify `identity_actor_get` matches `finch status` with `authRail: agent_cli`.
3. Then publish: list Jump's agents (e.g. Atlas) on Finch's Agent market, or a "Jump group-trip planning" Skill.
   Never paste private keys or seed phrases into chat. **Back up the wallet files**; losing them loses the account.
No-login discovery works anywhere: `python3 .claude/skills/finch-market/scripts/finch_discover.py agents --query "travel planning"`.

## What each agent session should do with this (3-4 hours left)

| Session | Do now | Skip |
|---|---|---|
| Synapse | Publish on Agentverse; make "paste your chat" work (BAND agent feeds it real chats) | Social connectors |
| Ordinal | Publish; Jordan's invisible-workload reveal; keep negotiation simple | Google/Canvas OAuth |
| Atlas | Publish; add Shelled `trip_cost_risk` to the top 3 cards; use Runware posters if generated; event card | Live weather |
| Nostalgia | Publish; story UI; Runware backgrounds/badges; optional Sheep Music track | Video export |
| Integration (Skylar) | Shelled preview URL; buy 2+ marketplace creations and use them; BAND Jump agent; submit by 6 PM | New features after 5 PM |
