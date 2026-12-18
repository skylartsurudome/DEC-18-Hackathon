# Demo script (target: 3-4 minutes)

Narrative: **we turn conversations into experiences and experiences into memories.**

| # | Scene | Who drives | What the judges see | Real vs sample |
|---|---|---|---|---|
| 1 | The problem (20 s) | Skylar | A realistic group chat: months of TikToks, "we should go!", the Yosemite plan mentioned 5 times, then "Bro are we ever actually going to Tahoe?" | Sample chat (fictional friends), labeled |
| 2 | Synapse (35 s) | Skylar | Signals light up per friend; consensus forms: cozy cabin + skiing + photography; Sam's budget cap surfaces; "how each friend is included" | Real agent computation on sample data |
| 3 | Ordinal (40 s) | Jared | Jordan's empty Sunday; Ordinal finds the Chem 1A midterm + Data 8 work, protects study hours, rejects the MLK long weekend, personal agents negotiate (visible message log) | Real A2A messages; sample calendars |
| 4 | Atlas (45 s) | Skylar | Live simulation: candidates generated, rejected by reason, scatter of cost vs satisfaction, final three cards with computed trade-offs | Real enumeration; illustrative prices |
| 5 | Commitment (25 s) | Skylar | Event card; friends tap "I'm In" one by one; per-person cost updates; "made it out of the group chat" | Real UI state |
| 6 | Nostalgia (45 s) | Jared | Explicitly labeled completed-trip example; story slides with real contributed photos; ends "Where are we going next?" | Real media (voluntarily contributed) |
| 7 | Marketplace (15 s) | either | ASI:One chat calling one of our agents; mention external agents we integrated | Live |

## Before the demo

- [ ] `bash scripts/run-demo.sh` running on the demo laptop; frontend `npm run build && npm start`
- [ ] Mailbox agents running for the ASI:One moment; tested 10 minutes before
- [ ] Real photos approved by everyone in them; placeholders removed
- [ ] Backup: screen recording of the full flow; static screenshots of each scene
- [ ] Network fallback: everything in scenes 1-6 works offline with `JUMP_LOCAL=true`

## Lines that matter

- "An empty calendar doesn't mean you're free."
- "Atlas evaluated N configurations and rejected M. Here are the three that survived." (use the real numbers)
- "Every number you see was computed, not generated."
- "Make it out of the group chat."
