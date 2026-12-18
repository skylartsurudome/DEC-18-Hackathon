#!/usr/bin/env bash
# Run every test suite plus the offline end-to-end pipeline.
#   bash scripts/test-all.sh            # all
#   bash scripts/test-all.sh atlas      # shared + one agent
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
ROOT="$(script_root)"
activate_env "$ROOT"
cd "$ROOT"
TARGETS="${1:-synapse ordinal atlas nostalgia}"
FAILED=""
say "shared contracts"
python -m pytest -q shared/tests || FAILED="$FAILED shared"
for a in $TARGETS; do
  say "agent: $a"
  (cd "agents/$a" && python -m pytest -q tests) || FAILED="$FAILED $a"
done
say "integrations (offline)"
python -m pytest -q integrations/tests || FAILED="$FAILED integrations"
say "offline end-to-end pipeline"
python scripts/pipeline_offline.py || FAILED="$FAILED pipeline"
[ -z "$FAILED" ] || die "FAILED:$FAILED"
say "all green"
