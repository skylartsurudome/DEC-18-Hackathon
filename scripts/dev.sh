#!/usr/bin/env bash
# Run Jump locally: the backend (FastAPI, port 8000, auto-reload) and the website (Next.js dev server, port 3000).
#   bash scripts/dev.sh
# Ctrl-C stops both.
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
ROOT="$(script_root)"
activate_env "$ROOT"
cd "$ROOT"
[ -d frontend/node_modules ] || die "frontend dependencies missing. Run: bash scripts/setup.sh"

export JUMP_API_URL="${JUMP_API_URL:-http://127.0.0.1:8000}"
PIDS=""
# Stop a process and everything it started (npm and next spawn their own children).
kill_tree() {
  local pid="$1" child
  for child in $(pgrep -P "$pid" 2>/dev/null); do kill_tree "$child"; done
  kill "$pid" 2>/dev/null || true
}
cleanup() {
  trap - INT TERM EXIT
  for pid in $PIDS; do kill_tree "$pid"; done
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

say "backend  -> http://127.0.0.1:8000 (health: /health)"
uvicorn jump_api.main:app --reload --port 8000 --reload-dir backend --reload-dir agents --reload-dir shared &
PIDS="$PIDS $!"
say "website  -> http://localhost:3000 (engine demos: /demo)"
(cd frontend && npm run dev -- --port 3000) &
PIDS="$PIDS $!"
wait
