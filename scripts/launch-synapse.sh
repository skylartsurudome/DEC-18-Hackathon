#!/usr/bin/env bash
# Open a Terminal window and run:  bash scripts/launch-synapse.sh
# Prepares the isolated worktree for synapse and starts its Claude Code (Opus) session.
exec bash "$(dirname "$0")/launch-agent.sh" synapse "$@"
