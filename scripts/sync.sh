#!/usr/bin/env bash
# Safely bring the latest shared foundation (origin/main) into your agent branch.
#   bash scripts/sync.sh            # merge origin/main into the current branch
# Refuses to run with uncommitted changes. Never force-pushes, never rebases.
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
ROOT="$(script_root)"
cd "$ROOT"
BR="$(git rev-parse --abbrev-ref HEAD)"
[ -z "$(git status --porcelain)" ] || die "commit or stash your changes first (git status)"
git fetch origin
git merge --no-edit origin/main || die "merge conflict: resolve, commit, then push"
git push -u origin "$BR"
say "$BR is up to date with origin/main and pushed"
