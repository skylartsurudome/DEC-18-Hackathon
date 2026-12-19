# Synapse: what the group actually wants

**Turn messy group conversations and conflicting individual preferences into one actionable recommendation that
balances everyone's needs.**

Synapse is one of Jump's four engines (see the [root README](../../README.md)). It reads a group chat plus what
people say they like and produces an `ExperienceBrief`: the plan idea, ranked destinations, each person's
preferences and budget, and a consensus that explains how everyone is included.

## What it does

Paste a group chat (or send structured messages, shared TikTok/YouTube/Instagram links and profiles) and Synapse:

1. **Reads the chat like a friend would**: proposals, destinations, slang ("I'm down if it's not expensive",
   "lowkey I'd rather do a cabin than ski"), jokes vs. real plans, commitments vs. reactions (a 👍 is never a
   commitment), soft vs. hard budgets ("ideally under 200, 240 is my absolute max"), blockers ("midterm the 19th",
   "I work fridays till 2"), car offers ("outback fits 5").
2. **Builds a preference profile per person** with evidence for every signal. People can correct it; corrections win.
3. **Searches experience bundles** (core + optional parts, e.g. "cozy cabin + photo spots, optional skiing") and
   scores them for average happiness, the least-happy person, enthusiasm, dissent and turn-taking fairness.
   Nobody is ever forced into something they strongly dislike.
4. **Explains how each person is included**, flags forgotten plans ("Yosemite has come up 7 times since Sep 18"),
   asks the open questions (who drives the second car?) and hands a `SchedulingRequest` (public reasons only)
   to a scheduler.

## Entry points (`src/jump_synapse/core.py`)

- `run(SynapseInput) -> ExperienceBrief` and `run_payload(dict)`: the brief for Ordinal and Atlas.
- `run_analysis(SynapseInput) -> SynapseAnalysis` and `analyze_payload(dict)`: per-person signals with evidence
  (used by the demo UI).
- `parsing.parse_chat(text) -> (GroupProfile, messages)`: WhatsApp/iMessage-style pasted chats.
- `apply_feedback(profiles, ExperienceFeedback)`: approved post-trip feedback updates preferences.
- `demo_input()`, `summarize(brief)`, `handle_chat(text)`: the labeled Tahoe sample and a text interface.

Over HTTP, the backend serves this engine through `POST /v1/run` with the contracts `SynapseInput`, `SynapseAnalyze`, `ExperienceFeedback` (see
`docs/ARCHITECTURE.md`).

## Code map (`src/jump_synapse/`)

`lexicon.py` (slang, intent, budgets, blockers, gazetteer) · `extract.py` (signals, optional batched LLM pass) ·
`utility.py` (member x option matrix) · `consensus.py` (bundles, priorities, fairness) · `forgotten.py` ·
`brief.py` (assembles `ExperienceBrief` + UI analysis) · `parsing.py` (pasted chats) · `profiles.py` (corrections,
feedback) · `store.py` (approved feedback preferences) · `connectors/` (oEmbed for shared links) · `baseline.py`
(old heuristic, kept for reference only).

## Tests

`bash scripts/test-all.sh` from the repo root (or `cd agents/synapse && python -m pytest -q tests`). Everything is
deterministic with no API key; the optional LLM pass uses `jump_shared.llm.get_llm()` and falls back to rules.

_Data honesty: every output says whether it used live or sample data (`provenance.mode`)._
