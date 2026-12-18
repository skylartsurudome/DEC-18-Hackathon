# prompts/

The four master build prompts, one per parallel Claude Code session:

| File | Session | Branch |
|---|---|---|
| `SKYLAR_SYNAPSE.md` | Synapse | `skylar/synapse` |
| `SKYLAR_ATLAS.md` | Atlas | `skylar/atlas` |
| `JARED_ORDINAL.md` | Ordinal | `jared/ordinal` |
| `JARED_NOSTALGIA.md` | Nostalgia | `jared/nostalgia` |

You normally don't open these yourself: `bash scripts/launch-<agent>.sh` starts Claude Code in the agent's
worktree and tells it to read its prompt. Each file is self-contained (product context, rules, mission,
architecture, algorithms, tests, publishing, definition of done, demo, priorities, fallbacks, integration).

They are generated from `parts/` (shared context + per-agent body + shared tail). To change them, edit `parts/`
and run `python3 scripts/build_prompts.py`.
