# Integration guide

## Branch model

```
main  (shared foundation + merged agents)
 ├── skylar/synapse     Synapse session  (worktree ../<repo>-worktrees/synapse)
 ├── skylar/atlas       Atlas session    (worktree ../<repo>-worktrees/atlas)
 ├── jared/ordinal      Ordinal session  (worktree ../<repo>-worktrees/ordinal)
 └── jared/nostalgia    Nostalgia session(worktree ../<repo>-worktrees/nostalgia)
```

All four branches start at the same foundation commit. Each session touches only its own paths, so merges into
`main` are conflict-free by construction.

## Daily loop for each session

```bash
bash scripts/test-all.sh <agent>          # must be green
git add -A agents/<agent> frontend/src/app/<agent> frontend/src/components/<agent>
git commit -m "<agent>: <what changed>"
git push -u origin <branch>
```

Pull in foundation updates (after someone merges to `main`):

```bash
bash scripts/sync.sh      # refuses with uncommitted changes; merges origin/main; pushes
```

## Merging an agent into main

When the agent's contract tests pass and its demo works:

```bash
# from the MAIN checkout (not a worktree), on main
git checkout main && git pull
git merge --no-ff origin/<branch> -m "Merge <agent>"
bash scripts/test-all.sh
git push origin main
```
(or open a GitHub pull request from the branch into `main`). Then everybody runs `bash scripts/sync.sh`.

## Contract change protocol

1. Prefer additive optional fields: they never break peers (`extra="ignore"` everywhere).
2. If a breaking change is unavoidable: write it in `agents/<agent>/CHANGES_NEEDED.md` and tell the humans.
3. One person applies it on `main`: edit `shared/jump_shared/contracts.py`, bump `CONTRACT_VERSION`, run
   `python scripts/export_schemas.py` and `python scripts/pipeline_offline.py --write`, run
   `bash scripts/test-all.sh`, push, then everyone syncs.

## How the agents call each other

| From | To | Contract | When |
|---|---|---|---|
| Synapse | Ordinal | `SchedulingRequest` | after a brief is formed (optional: Synapse can call Ordinal itself) |
| Synapse | Atlas | `ExperienceBrief` (in `AtlasInput`) | with or without a schedule |
| Ordinal | Atlas | `SchedulingResult` (in `AtlasInput.schedule`) | |
| Atlas | Ordinal | `AvailabilityRevisionRequest` | when every window is infeasible |
| Atlas/Jump | Nostalgia | `ExperienceMemory` (in `NostalgiaInput`) | after the trip |
| Nostalgia | Synapse | `ExperienceFeedback` | with user approval |

The **Conductor** (`backend/conductor/conductor.py`) runs Synapse -> Ordinal -> Atlas -> Nostalgia over real
uAgent messages and returns a trace with every hop's agent address and latency. The frontend's `/api/demo` calls it.

Agents may also call each other directly from their handlers with `jump_shared.runtime.call_agent(ctx, "ordinal", req)`.
Always handle `ok=False` and timeouts with a fallback (e.g. Atlas plans without a schedule if Ordinal is down).

## Frontend integration

- Agent pages: `/synapse`, `/ordinal`, `/atlas`, `/nostalgia` (each owned by that session).
- Server proxies: `POST /api/agents/<agent>` `{contract, payload}` and `POST /api/demo`.
- Integration phase builds the consumer flow on `/` : group chat -> consensus -> schedule -> 3 options ->
  event card with RSVP -> (labeled sample) recap.

## Final integration checklist

- [ ] All four branches merged to `main`; `bash scripts/test-all.sh` green on `main`
- [ ] `bash scripts/run-demo.sh --once` succeeds; trace shows 4 hops with `ok: true`
- [ ] Frontend `npm run build` succeeds; home flow works against running agents
- [ ] Each agent answers over ASI:One via mailbox (see PUBLISHING.md)
- [ ] `docs/EXTERNAL_AGENTS.md` lists 3+ external agents from 3+ creators with real contributions
- [ ] Mock vs live clearly labeled in UI and payloads
- [ ] Demo rehearsed with a backup recording (docs/DEMO.md)
