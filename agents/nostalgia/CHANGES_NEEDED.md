# Nostalgia: proposed shared changes (not applied; shared paths are read-only for this session)

## 1. `scripts/chat_test.py` drops the reply when stdout is not a terminal (bug)
`reply()` does `print(...)` then `os._exit(0)`. `os._exit` skips flushing stdout, so when the output is piped or
redirected (CI, logs, other sessions) the agent's answer never appears even though the round-trip worked.
Fix: `print("\n" + c.text + "\n", flush=True)`. Workaround today: run with `PYTHONUNBUFFERED=1`.

## 2. Optional contract fields Nostalgia already emits/accepts (additive, no change required)
Nostalgia returns `NostalgiaRecap`, a subclass of `ExperienceRecap`, with optional extras (`media`, `people`,
`report`, `viewer_user_id`, `is_sample`, per-slide `kicker`/`caption`/`rows`/`pinned`), and accepts
`NostalgiaInput` plus optional `approvals`. Peers validating with the shared contract ignore them
(`extra="ignore"`). If the team wants them first-class, move `RecapMedia`, `RealityRowOut` and `Approvals` from
`agents/nostalgia/src/jump_nostalgia/models.py` into `contracts.py` as optional fields and re-export schemas.

## 3. Optional: `ExperienceMemory.planned_itinerary` from Atlas
Nostalgia reads `ActivitySlot.category` and times to compare plan vs reality. Atlas's confirmed plan should keep
stable categories (e.g. `skiing`, `travel`, `cozy`) so the comparison aligns. No change needed if it already does.

## 4. `docs/EXTERNAL_AGENTS.md`: add a Runware row (integration session)
| Service | Used by | How | Verified |
|---|---|---|---|
| Runware (sponsor), model `bfl:flux@3-image-klein` via `integrations/runware/runware_client.py` | Nostalgia | 8 slide backgrounds + 6 award badges, generated once by `integrations/runware/generate_assets.py --only nostalgia`, cached in `frontend/public/generated/nostalgia/`; labeled "AI-generated art (Runware)"; no people | 14 images generated live 2026-12-18, $0.0168 total; agent reads the cache only |

## 5. `frontend/public/generated/` on merge
This branch commits only `frontend/public/generated/nostalgia/*.webp` (our group's folder) and NOT the shared
`frontend/public/generated/manifest.json`, to avoid JSON merge conflicts with other sessions that also run the
generator. Nostalgia reads its own snapshot `agents/nostalgia/fixtures/runware_art.json` when the shared manifest
lacks our entries, so nothing breaks. At integration, merge the snapshot's 14 entries into the shared manifest.
Do not just re-run `generate_assets.py` first: it decides what is missing from `manifest.json` (not from the files on
disk), so it would regenerate (and pay for) images that already exist.

## 6. `docs/PUBLISHING.md` checklist row for Nostalgia (integration session)
| Nostalgia | agent1q0htk3tj5mal2tqad447fste0fa5nan5tgu6pjnzvzqngrpxgwgxckj7whp | yes (2026-12-18) | README published via readme_path; profile not edited yet | mailbox round-trip OK 2026-12-18 14:17 PT (chat_test, JUMP_LOCAL=false) | not yet | Jared + Claude Code session |
