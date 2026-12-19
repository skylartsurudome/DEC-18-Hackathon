# Synapse by Jump: marketplace listing

| Field | Value |
|---|---|
| Name | Synapse by Jump |
| One-liner | Paste a messy group chat; get one plan that everyone can say yes to, and see exactly how each person is included. |
| Keywords | group-decision, consensus, group-chat, social, travel, recommendation, fairness, fetch.ai, asi1 |
| Agent address | _fill after mailbox connect_ (local dev address in README handoff notes) |
| Pricing | Free during the hackathon. Intended paid tier: per-analysis pricing for apps that run it on large communities (bigger chats, saved group profiles, webhooks). |

## Detailed description

Group plans die in the group chat. Everyone says "we should totally do this", people drop TikToks and fire emojis,
and nobody can tell who actually wants what, who can afford it, or who is quietly not into it.

Synapse reads the conversation the way a thoughtful friend would. It separates jokes from real plans, commitments
from reactions (a 👍 is never a yes), soft budgets from hard limits ("ideally under 200, 240 is my absolute max"),
and spots blockers ("midterm the 19th", "I work fridays till 2"). Each signal is kept with the exact quote that
produced it, so every person's profile is inspectable and correctable.

It then searches hundreds of experience bundles (core activities plus optional ones) and scores them on average
happiness, the least happy person, enthusiasm, dissent and turn-taking fairness across past plans. Nobody is forced
into something they said they dislike: it becomes optional instead. The answer comes with a sentence per person on
how they are included, budget bounds, a scheduling request with privacy-safe reasons, open questions, and gentle
"you keep talking about Yosemite" reminders.

Why not just ask an LLM? Synapse's numbers come from code, not vibes: the same input always gives the same answer,
every claim has evidence, priorities are adjustable, and it works with no API key (Claude optionally improves
language understanding). Use it for friend trips, team offsites, club events, survey consensus or group purchases.

## Example prompts (each answers in well under 30 seconds on the sample data; measured ~2.7 s for "hi" locally)

1. `hi` (sample friend group, labeled as sample data)
2. A pasted chat, one message per line:
   ```
   Ana: we should go to big sur this summer
   Ben: I'm down if it's cheap, 150 is my max
   Cal: I'd rather go camping than do a fancy hotel
   Ana: camping in big sur?? 🔥 count me in
   ```
3. `show me the sample group but prioritize fairness`

## Sample input

```json
{"group": {"group_id": "grp_demo", "name": "roommates", "members": [
   {"user_id": "ana", "display_name": "Ana"}, {"user_id": "ben", "display_name": "Ben"}, {"user_id": "cal", "display_name": "Cal"}]},
 "messages": [
   {"message_id": "m1", "group_id": "grp_demo", "sender_id": "ana", "sent_at": "2026-12-18T18:00:00-08:00", "text": "we should go to big sur this summer"},
   {"message_id": "m2", "group_id": "grp_demo", "sender_id": "ben", "sent_at": "2026-12-18T18:02:00-08:00", "text": "I'm down if it's cheap, 150 is my max"},
   {"message_id": "m3", "group_id": "grp_demo", "sender_id": "cal", "sent_at": "2026-12-18T18:03:00-08:00", "text": "I'd rather go camping than do a fancy hotel"},
   {"message_id": "m4", "group_id": "grp_demo", "sender_id": "ana", "sent_at": "2026-12-18T18:05:00-08:00", "text": "camping in big sur?? 🔥 count me in"}]}
```

Real output (excerpt, from a local run of this agent): title `Big Sur: camping weekend`, average satisfaction 0.63,
lowest 0.50, hard cap $150 (Ben), `provenance.mode = "live"`, and per person:
- "Ana: gets camping as the core of the trip (satisfaction 0.66)."
- "Ben: everything is planned under their $150 hard cap (satisfaction 0.50)."
- "Cal: gets camping as the core of the trip (satisfaction 0.73)."

## Sample output (Tahoe sample, excerpt of a real `ExperienceBrief`)

```json
{
  "title": "Lake Tahoe: cozy cabin + scenic photo spots weekend",
  "activity_categories": [
    {
      "label": "cozy_cabin",
      "score": 0.755,
      "supporters": [
        "usr_maya",
        "usr_priya",
        "usr_sam"
      ],
      "detractors": [],
      "why": "core in the recommended bundle; 3 supporter(s), 0 against"
    },
    {
      "label": "photography",
      "score": 0.612,
      "supporters": [
        "usr_maya",
        "usr_leo"
      ],
      "detractors": [],
      "why": "core in the recommended bundle; 2 supporter(s), 0 against"
    },
    {
      "label": "skiing",
      "score": 0.653,
      "supporters": [
        "usr_maya",
        "usr_theo",
        "usr_jordan"
      ],
      "detractors": [
        "usr_priya"
      ],
      "why": "optional in the recommended bundle; 3 supporter(s), 1 against"
    },
    {
      "label": "board_games",
      "score": 0.608,
      "supporters": [
        "usr_priya",
        "usr_sam"
      ],
      "detractors": [],
      "why": "optional in the recommended bundle; 2 supporter(s), 0 against"
    }
  ],
  "destination_candidates": [
    {
      "name": "Lake Tahoe",
      "score": 1.0,
      "why": "13 mentions from 6 people (6 shared posts), 5 in the last 30 days; named in the message that restarted planning"
    },
    {
      "name": "Yosemite",
      "score": 0.474,
      "why": "7 mentions from 4 people (1 shared posts), 2 in the last 30 days"
    }
  ],
  "budget": {
    "currency": "USD",
    "per_person_soft_max": 200.0,
    "per_person_hard_max": 240.0,
    "per_member_hard_max": {
      "usr_maya": 350.0,
      "usr_theo": 375.0,
      "usr_priya": 260.0,
      "usr_jordan": 350.0,
      "usr_sam": 240.0,
      "usr_leo": 280.0
    }
  },
  "consensus": {
    "mean_satisfaction": 0.797,
    "min_satisfaction": 0.69,
    "priorities": {
      "majority": 0.45,
      "fairness": 0.3,
      "enthusiasm": 0.1,
      "dissent": 0.1,
      "history": 0.05
    },
    "confidence": 0.642
  },
  "inclusion_sample": {
    "user_id": "usr_priya",
    "satisfaction": 0.869,
    "how_included": "Priya: gets cozy cabin as the core of the trip; board games is built in as an option for them; skiing / snowboarding stays optional so they can skip it (satisfaction 0.87)."
  },
  "scheduling_constraints_sample": [
    {
      "constraint_id": "sc_8763f9bb6810",
      "user_id": "usr_jordan",
      "kind": "deadline",
      "start": "2027-01-19T08:00:00-08:00",
      "end": "2027-01-19T18:00:00-08:00",
      "hard": true,
      "public_reason": "exam"
    },
    {
      "constraint_id": "sc_759768b59cfa",
      "user_id": "usr_jordan",
      "kind": "protected",
      "start": "2027-01-18T09:00:00-08:00",
      "end": "2027-01-18T23:00:00-08:00",
      "hard": false,
      "public_reason": "study time before an exam"
    }
  ],
  "forgotten_plans": [
    "Yosemite has come up 7 times on 5 different days since Sep 18 (4 people brought it up) but never turned into a plan. It came up again recently (Dec 14), so it could be a great next trip."
  ],
  "unresolved_questions": [
    "Theo's car fits 5, but 6 people are going: who can drive a second car, or should we price a rental?"
  ],
  "provenance": {
    "mode": "mock",
    "generated_by": "synapse@0.2.0"
  }
}
```

## How to connect

- **ASI:One**: search "Synapse by Jump" or mention its address; send free text, a pasted chat, or `SynapseInput` JSON.
- **Agent-to-agent**: `AgentRequest(contract="SynapseInput", payload=...)` via `ctx.send_and_receive`; reply is
  `AgentResponse(contract="ExperienceBrief")`. Model definitions in `README.md`.
- **REST** (when running it yourself): `POST /synapse/run` with the same body; `GET /health`.
- Other contracts: `SynapseAnalyze` (UI analysis with per-person evidence), `ExperienceFeedback` (approved feedback).

## Limitations

- English, casual chat style; the slang lexicon is tuned on US college group chats.
- Destinations are recognized from a built-in list of popular places plus link location hints; anything else may be missed.
- Travel times are rough Bay Area estimates and are labeled as estimates. Prices are never quoted by Synapse.
- Only reads what you send it. It never accesses private likes, saves or accounts; TikTok/YouTube links without a
  caption are looked up only through their public oEmbed endpoints (3 s timeout).
- The sample group is fictional and always labeled as sample data. Messages are not stored; only user-approved
  feedback preferences are kept in the agent's storage.
- Up to 2,000 most recent messages per request.

## 30-second demo script

1. Send "hi": Synapse reads 35 messages and 7 links from a fictional friend group and recommends a Lake Tahoe cozy
   cabin + photo spots weekend with optional skiing; every friend scores at least 0.69, and it explains how each one
   is included.
2. Paste your own chat: same analysis on your words, labeled live.
3. The unique part: one plan that balances everyone, with the evidence for each person and a fairness knob.

## Developer integration example (tested locally against the running agent)

```python
import httpx
r = httpx.post("http://127.0.0.1:8101/synapse/run", timeout=60,
               json={"request_id": "r1", "contract": "SynapseInput", "payload": payload})  # payload = Sample input above
brief = r.json()["payload"]
print(brief["title"], brief["consensus"]["mean_satisfaction"], brief["consensus"]["min_satisfaction"])
for person in brief["consensus"]["inclusion"]:
    print("-", person["how_included"])
```

## Publishing checklist

- [x] Private seed set (`SYNAPSE_SEED` in the main checkout's `.env`, generated by `scripts/setup.sh`)
- [ ] Running with `JUMP_MAILBOX=true`, mailbox connected via Agent Inspector
- [ ] Agentverse profile: name "Synapse by Jump", avatar, README, keywords
- [ ] Live chat round-trip verified in Agentverse and ASI:One (date/time + who)
- [ ] Address recorded in `docs/PUBLISHING.md` (integration session)
