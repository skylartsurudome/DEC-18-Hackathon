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
