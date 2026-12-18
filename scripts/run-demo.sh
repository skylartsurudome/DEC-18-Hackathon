#!/usr/bin/env bash
# Start all four agents + the conductor locally, run the Tahoe pipeline over real
# uAgent messages, print the result, and keep the agents running until Ctrl+C.
#   bash scripts/run-demo.sh            # keep running for the frontend
#   bash scripts/run-demo.sh --once     # run once and stop everything
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
ROOT="$(script_root)"
activate_env "$ROOT"
cd "$ROOT"
LOGS="$ROOT/.logs"; mkdir -p "$LOGS"
PIDS=""
cleanup() { [ -n "$PIDS" ] && kill $PIDS 2>/dev/null || true; }
trap cleanup EXIT INT TERM

for a in synapse ordinal atlas nostalgia; do
  python "agents/$a/agent.py" > "$LOGS/$a.log" 2>&1 &
  PIDS="$PIDS $!"
done
python backend/conductor/conductor.py > "$LOGS/conductor.log" 2>&1 &
PIDS="$PIDS $!"

say "waiting for agents (logs in .logs/)"
for port in 8101 8102 8103 8104; do
  for _ in $(seq 1 60); do
    curl -fsS "http://127.0.0.1:$port/health" >/dev/null 2>&1 && break
    sleep 0.5
  done
  curl -fsS "http://127.0.0.1:$port/health" || die "agent on port $port did not start (see .logs/)"
  echo
done
sleep 1
say "running pipeline through the conductor"
curl -fsS -X POST http://127.0.0.1:8100/conductor/run -H 'content-type: application/json' -d '{"scenario":"tahoe"}' \
  | python -c '
import json, sys
d = json.load(sys.stdin)
if not d["ok"]:
    sys.exit("pipeline failed: %s" % d["error"])
for t in d["trace"]:
    print("  %-10s %-18s -> %-16s %4dms mock=%s  %s..." % (t["to"], t["contract"], t["reply"], t["ms"], t["is_mock"], t["address"][:24]))
p = d["outputs"]["plan"]; s = p["simulation"]
print("  atlas: generated=%d rejected=%d feasible=%d shortlisted=%d" % (s["generated"], s["rejected"], s["feasible"], s["shortlisted"]))
for r in p["recommendations"]:
    print("    %-15s %s  $%.0f/person avg" % (r["label"], (r["candidate"].get("accommodation") or {}).get("name"), r["candidate"]["expenses"]["per_person"]))
print("  nostalgia: %d slides" % len(d["outputs"]["recap"]["slides"]))
'
if [ "${1:-}" = "--once" ]; then exit 0; fi
say "agents running on 8100-8104. Ctrl+C to stop."
wait
