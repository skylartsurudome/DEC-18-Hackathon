# External agents we integrate (hackathon requirement: 3+ creations from 3+ creators)

Only list an agent here after a real call succeeded and its output changed our result. Record the evidence.

| # | External agent | Creator / team | Listing URL / address | Used by | What it contributes | Verified (how, when) |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

## Candidate integration points

| Need | Used by | Adapter location | Fallback |
|---|---|---|---|
| Weather forecast | Atlas | `agents/atlas/src/jump_atlas/adapters/` | catalog `weather` (mock) |
| Restaurant discovery | Atlas | same | catalog `restaurants` |
| Transport / fuel pricing | Atlas | same | catalog `transport` |
| Lodging search | Atlas | same | catalog `accommodations` |
| Image captioning | Nostalgia | `agents/nostalgia/src/jump_nostalgia/adapters/` | user captions |
| Video transcription | Nostalgia | same | none (skip) |
| Image generation (Runware) | Nostalgia | same | original SVG/CSS art |
| Location intelligence | Synapse / Atlas | own `adapters/` | fixture coordinates |

How to find them: search Agentverse marketplace (agentverse.ai -> Marketplace) and ask in the hackathon channels;
prefer agents that implement the Agent Chat Protocol or publish a typed protocol. Call them with
`ctx.send_and_receive` (typed) or a chat message (text), always with a timeout and a labeled fallback.
