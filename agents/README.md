# agents/

One directory per Jump engine. Each is a plain Python package installed by the root `pyproject.toml`
(`bash scripts/setup.sh`) and tested on its own.

| Engine | Job | Package | Main entry point |
|---|---|---|---|
| Synapse | What does the group actually want? | `jump_synapse` | `core.run(SynapseInput) -> ExperienceBrief` |
| Ordinal | When is everyone genuinely free? | `jump_ordinal` | `core.run(OrdinalInput) -> SchedulingResult` |
| Atlas | Thousands of trips simulated, three worth taking | `jump_atlas` | `core.run(AtlasInput) -> AtlasPlan` |
| Nostalgia | The trip, remembered | `jump_nostalgia` | `core.run(NostalgiaInput) -> ExperienceRecap` |

Layout of every engine:

```
src/jump_<engine>/    the engine: core.py (entry points), baseline.py (day-one heuristic, reference only), modules
tests/                pytest; test_contract.py guarantees the shared contracts still hold
fixtures/             engine-specific sample data (shared data lives in shared/fixtures/)
scripts/              helpers (offline recordings for the demo UI, exports)
README.md             what the engine does, its entry points and how to test it
```

Contracts between engines live in `shared/jump_shared/contracts.py`.
