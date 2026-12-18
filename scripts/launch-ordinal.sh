#!/usr/bin/env bash
# Open a Terminal window and run:  bash scripts/launch-ordinal.sh
# Prepares the isolated worktree for ordinal and starts its Claude Code (Opus) session.
exec bash "$(dirname "$0")/launch-agent.sh" ordinal "$@"
