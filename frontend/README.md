# Jump frontend (Next.js 16 · React 19 · Tailwind 4 · motion)

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
```

Run the agents first (`bash scripts/run-demo.sh` from the repo root). The browser never calls agents directly:
`/api/agents/<agent>` and `/api/demo` proxy to them server-side (`src/lib/agents.ts`).

> Next.js 16 has breaking changes vs older versions. Read `frontend/AGENTS.md` and the docs in
> `node_modules/next/dist/docs/` before writing framework code (e.g. route `params` is a Promise).

## Ownership (avoids merge conflicts between the four parallel sessions)

| Path | Owner session |
|---|---|
| `src/app/synapse/**`, `src/components/synapse/**` | Synapse (Skylar) |
| `src/app/atlas/**`, `src/components/atlas/**` | Atlas (Skylar) |
| `src/app/ordinal/**`, `src/components/ordinal/**` | Ordinal (Jared) |
| `src/app/nostalgia/**`, `src/components/nostalgia/**` | Nostalgia (Jared) |
| `src/app/page.tsx`, `src/app/layout.tsx`, `src/app/globals.css`, `src/lib/**`, `src/components/shared/**`, `src/app/api/**`, `package.json` | Integration phase only |

Need a new npm package? Add it in your own commit that touches only `package.json` + `package-lock.json`
and mention it in your PR. Prefer what is already installed: `motion`, `lucide-react`, Tailwind.

`public/fixtures` is a symlink to `shared/fixtures` so sample media (e.g. `/fixtures/tahoe/media/med_01.svg`) is served.
