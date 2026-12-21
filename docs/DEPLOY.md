# Deploying Jump

Jump deploys as one Vercel project with two services (Vercel Services, currently in Beta): the Next.js website
(`web`, public) and the Python API (`api`, private: no public route, reachable only from the website through a
service binding). The database is Supabase Postgres and photos live in a private Supabase Storage bucket.

**Nothing here has been deployed.** Creating the Supabase project, the Vercel project and the secrets needs
Skylar's accounts and explicit go-ahead.

## What's verified and what isn't

| | Status |
|---|---|
| `vercel.json` services, the private binding (`JUMP_API_URL`), the rewrite to `web` | Verified locally with `vercel dev --local` (Vercel CLI 69.6.1): both services start and `scripts/e2e_plan_flow.mjs` passes end to end against it |
| The API entry point (`api_entry.py`) | Verified locally (same run) and by `backend/tests/test_api.py` |
| A real Vercel build and deploy | Not verified: needs a linked project |
| Postgres on Supabase | Not verified against a live database (tests run on SQLite; the Postgres engine settings follow Supabase's transaction-pooler guidance) |
| Supabase Storage (`JUMP_MEDIA_BACKEND=supabase`) | Not verified against a live bucket (endpoints checked against the Supabase Storage source) |

## One-time setup (Skylar)

1. **Supabase project.** Create a project in the region closest to your users. Save the database password.
2. **Database URL.** In the project's Connect panel, copy the **Transaction pooler** connection string (port 6543).
   That is `DATABASE_URL`. The API turns `postgres://` / `postgresql://` into the psycopg driver itself and is
   already configured for the pooler (no client-side pool, no prepared statements).
3. **Create the tables** from a machine with this repo and the virtualenv:

   ```bash
   DATABASE_URL='<the pooler URL>' python -m jump_api.db init
   ```

   It prints the URL with the password hidden. Running it again is safe.
4. **Photo bucket.** In Storage, create a bucket named `memories` and leave it **private** (not public). From the
   project's API keys, copy a **secret key** (`sb_secret_...`): that is `SUPABASE_SECRET_KEY`. The project URL
   (`https://<ref>.supabase.co`) is `SUPABASE_URL`.
5. **Vercel project.** From the repo root:

   ```bash
   npx vercel@latest link
   ```

   (`.vercel/` is gitignored.) Then add these environment variables for Production and Preview. All of them are
   server-only: never prefix them with `NEXT_PUBLIC_`.

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | the pooler URL from step 2 |
   | `JUMP_MEDIA_BACKEND` | `supabase` |
   | `SUPABASE_URL` | from step 4 |
   | `SUPABASE_SECRET_KEY` | from step 4 |
   | `JUMP_MEDIA_BUCKET` | `memories` |
   | `JUMP_DATA_DIR` | `/tmp/jump-data` (the only writable folder; holds the demos' scratch state) |
   | `ATLAS_OFFLINE` | `1` (the free Open-Meteo API is non-commercial) |
   | `ANTHROPIC_API_KEY` | optional, see below |

   Don't set `JUMP_API_URL` (the binding injects it), `JUMP_RATE_LIMITS` (local development only) or
   `JUMP_RECAP_VISION` (it would send photos to an AI service, which the privacy page says never happens).

   **The language model is off by default.** Pasted chats are always read by Jump's keyword reader; an Anthropic
   key adds a language model that also catches slang and context. The deployment doesn't install the `anthropic`
   package, so the key alone does nothing (Jump logs that it fell back and carries on). To turn it on, add
   `"anthropic>=2.0"` to `dependencies` in `pyproject.toml`, set `ANTHROPIC_API_KEY`, and redeploy. The model reads
   at most the latest 300 messages of each paste, in batches of 40, so one paste costs at most 8 model calls; set a
   spending limit on the Anthropic account as well. The privacy page already describes what is sent.

## Each release

1. **Preview:** `npx vercel@latest deploy` prints a preview URL. `.vercelignore` keeps `.env`, local data and
   photos, caches and installed dependencies out of the upload; deploying from a fresh clone is safer still.
2. **Check it.** Previews are protected by Vercel Authentication. Create a *Protection Bypass for Automation*
   secret in the project's Deployment Protection settings, then:

   ```bash
   export VERCEL_AUTOMATION_BYPASS_SECRET='<the secret>'
   ```

   ```bash
   node scripts/e2e_plan_flow.mjs --base=<preview URL>
   ```

   ```bash
   node scripts/smoke_demo.mjs --base=<preview URL> --expect=live
   ```

3. **Check the rate limits see each visitor** (first deploy, and after changing the proxy). From one network,
   start 11 plans in a row on the preview: the 11th should say "Too many requests". Then start one from a
   different network (a phone on cellular): it should work. If the second network is refused too, every visitor
   is being counted as one; the website passes the visitor's address to the API in an `X-Jump-Client-IP` header,
   so check that the API receives it.
4. **Promote** the checked preview: `npx vercel@latest promote <preview URL>`.

## If the Python service doesn't build on Vercel

The API is a regular Python service whose entry point puts the source folders on the import path. If Vercel's
Python build can't handle it (for example, the bundle is too large because the service root is the repo root),
switch the `api` service to a container: set `"runtime": "container"` and `"entrypoint": "Dockerfile"` and add a
Dockerfile at the repo root that copies `pyproject.toml`, `api_entry.py`, `backend/`, `shared/` and `agents/`,
runs `pip install -e .`, and starts `uvicorn jump_api.main:app --host 0.0.0.0 --port ${PORT:-80}`. This fallback
has not been tested (no Docker daemon was available).

## Before a public launch

- **Legal:** a lawyer reviews `/privacy` and `/terms`; add a contact address to both (there is none yet).
- **Domain:** attach the domain in Vercel.
- **Abuse:** the API rate-limits every write per visitor IP, the expensive ones per IP and per plan (a plan's own
  limits count only its members). It takes the visitor's IP from the website's `X-Jump-Client-IP` header, which
  is safe because the API is private: only the website reaches it. Consider Vercel Firewall rate limits too.
- **Long requests:** finding options takes a few seconds; making a recap reads every photo (up to 300, eight at a
  time) and can take a minute or more. The website waits up to 90 seconds and 3 minutes respectively; Vercel's
  default function limit is 300 seconds. If big recaps time out, raise the API's maximum duration.
- **Uploads:** Vercel caps a request body at about 4.5 MB; the site shrinks photos over 4 MB in the browser before
  uploading (the server still checks each one and removes its location data).
- **Weather:** keep `ATLAS_OFFLINE=1` until a commercial weather source is chosen; options then say there's no
  forecast instead of guessing.
- **Backups:** check what your Supabase plan backs up, and how often.
- **Changing tables later:** `python -m jump_api.db init` only creates missing tables; it never changes existing
  ones. Before the first change to a table after launch, add a migration tool (Alembic works with SQLAlchemy)
  instead of editing the database by hand.
- **Keeping data:** a plan stays until its organizer deletes it. If Jump should delete old plans on its own (say, a
  year after the trip), build that and say so on `/privacy` first.
