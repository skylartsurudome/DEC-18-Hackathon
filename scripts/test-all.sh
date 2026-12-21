#!/usr/bin/env bash
# Run every test suite plus the offline end-to-end pipeline.
#   bash scripts/test-all.sh
# One pytest run per directory: the engines share test file names, so a single run would collide.
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
ROOT="$(script_root)"
activate_env "$ROOT"
cd "$ROOT"
FAILED=""
say "shared"
python -m pytest -q shared/tests || FAILED="$FAILED shared"
for a in synapse ordinal atlas nostalgia; do
  say "engine: $a"
  (cd "agents/$a" && python -m pytest -q tests) || FAILED="$FAILED $a"
done
if [ -d backend/tests ]; then
  say "backend"
  python -m pytest -q backend/tests || FAILED="$FAILED backend"
fi
say "offline end-to-end pipeline"
python scripts/pipeline_offline.py || FAILED="$FAILED pipeline"
[ -z "$FAILED" ] || die "FAILED:$FAILED"
say "all green"
