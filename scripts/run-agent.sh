#!/usr/bin/env bash
# Run one Jump uAgent (or the conductor) in the foreground.
#   bash scripts/run-agent.sh synapse            # local mode (agents reach each other on localhost)
#   JUMP_MAILBOX=true bash scripts/run-agent.sh synapse   # Agentverse mailbox (ASI:One reachable)
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
ROOT="$(script_root)"
activate_env "$ROOT"
case "${1:-}" in
  conductor) exec python "$ROOT/backend/conductor/conductor.py" ;;
  synapse|ordinal|atlas|nostalgia) exec python "$ROOT/agents/$1/agent.py" ;;
  *) die "usage: bash scripts/run-agent.sh <synapse|ordinal|atlas|nostalgia|conductor>" ;;
esac
