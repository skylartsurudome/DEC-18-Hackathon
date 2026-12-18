#!/usr/bin/env bash
# Launch an isolated Claude Code development session for one Jump agent.
#
#   bash scripts/launch-agent.sh <synapse|atlas|ordinal|nostalgia>
#   (normally called through scripts/launch-<agent>.sh)
#
# What it does:
#   1. finds the main checkout of the repo (works when run from a worktree too)
#   2. fetches origin and prepares a dedicated git worktree for the agent's branch:
#        <parent-of-repo>/<repo-name>-worktrees/<agent>   (override: JUMP_WORKTREES_DIR)
#      reusing the branch if it exists locally or on origin, otherwise creating it from
#      the base ref (JUMP_BASE_REF, default origin/main, falling back to the current HEAD)
#   3. verifies the worktree is on the right branch
#   4. runs scripts/setup.sh <agent> inside the worktree if its .venv is missing
#   5. launches Claude Code (Opus) in the worktree with a kickoff prompt that loads
#      prompts/<OWNER>_<AGENT>.md, or prints manual instructions if claude is unavailable
#
# Env overrides: JUMP_WORKTREES_DIR, JUMP_BASE_REF, JUMP_CLAUDE_MODEL (default: opus),
#                JUMP_SKIP_SETUP=1, JUMP_NO_CLAUDE=1 (prepare only)

# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"

AGENT="${1:-}"
[ -n "$AGENT" ] || die "usage: bash scripts/launch-agent.sh <synapse|atlas|ordinal|nostalgia>"
agent_info "$AGENT"

HERE="$(script_root)"
MAIN="$(main_root "$HERE")"
REPO_NAME="$(basename "$MAIN")"
WT_PARENT="${JUMP_WORKTREES_DIR:-$(cd "$MAIN/.." && pwd -P)/${REPO_NAME}-worktrees}"
WT="$WT_PARENT/$AGENT"

say "$AGENT_TITLE · owner $OWNER · branch $BRANCH"
say "main checkout: $MAIN"

git -C "$MAIN" fetch --quiet origin 2>/dev/null || warn "could not fetch origin (offline?) - continuing with local refs"

# ---------------------------------------------------------------- worktree
existing="$(git -C "$MAIN" worktree list --porcelain | awk -v b="refs/heads/$BRANCH" '
  /^worktree /{p=substr($0,10)} $0=="branch " b {print p}')"

if [ -n "$existing" ]; then
  WT="$existing"
  say "reusing worktree already on $BRANCH: $WT"
elif [ -e "$WT" ]; then
  die "$WT exists but is not a worktree on $BRANCH. Move it aside or set JUMP_WORKTREES_DIR."
else
  mkdir -p "$WT_PARENT"
  if git -C "$MAIN" show-ref --verify --quiet "refs/heads/$BRANCH"; then
    git -C "$MAIN" worktree add "$WT" "$BRANCH"
  elif git -C "$MAIN" show-ref --verify --quiet "refs/remotes/origin/$BRANCH"; then
    git -C "$MAIN" worktree add --track -b "$BRANCH" "$WT" "origin/$BRANCH"
  else
    BASE="${JUMP_BASE_REF:-origin/main}"
    if ! git -C "$MAIN" rev-parse --verify --quiet "$BASE^{commit}" >/dev/null \
       || ! git -C "$MAIN" cat-file -e "$BASE:shared/jump_shared/contracts.py" 2>/dev/null; then
      warn "$BASE does not contain the shared foundation; branching from current HEAD instead"
      BASE="HEAD"
    fi
    git -C "$MAIN" worktree add -b "$BRANCH" "$WT" "$BASE"
  fi
  say "created worktree: $WT"
fi

actual="$(git -C "$WT" rev-parse --abbrev-ref HEAD)"
[ "$actual" = "$BRANCH" ] || die "worktree $WT is on '$actual', expected '$BRANCH'"
[ -f "$WT/$PROMPT_FILE" ] || die "missing $PROMPT_FILE in $WT (is the branch based on the shared foundation?)"

# ---------------------------------------------------------------- environment
if [ "${JUMP_SKIP_SETUP:-0}" != "1" ] && [ ! -x "$WT/.venv/bin/python" ]; then
  say "first launch: running setup for $AGENT"
  bash "$WT/scripts/setup.sh" "$AGENT"
fi
export JUMP_ENV_FILE="$MAIN/.env"

KICKOFF="You are the Claude Code session that owns the Jump agent ${AGENT_TITLE} (owner: ${OWNER}).
Your git branch is ${BRANCH} and your working directory is the isolated worktree ${WT}.
Three other Claude sessions are building the other Jump agents in parallel in their own worktrees.
1. Read ${PROMPT_FILE} completely. It is your master assignment.
2. Read CLAUDE.md, agents/${AGENT}/CLAUDE.md, README.md and docs/INTEGRATION.md.
3. Then execute the assignment: implement, test, run and publish ${AGENT_TITLE}. Do not stop at a plan.
Commit early and often on ${BRANCH} and push with: git push -u origin ${BRANCH}"

say "worktree ready: $WT"
say "agent port: $PORT   run it: bash scripts/run-agent.sh $AGENT"

if [ "${JUMP_NO_CLAUDE:-0}" = "1" ]; then
  say "JUMP_NO_CLAUDE=1: prepared only."
  exit 0
fi

if command -v claude >/dev/null 2>&1; then
  MODEL="${JUMP_CLAUDE_MODEL:-opus}"
  say "launching Claude Code ($MODEL) in $WT"
  cd "$WT"
  exec claude --model "$MODEL" "$KICKOFF"
fi

cat <<EOF

Claude Code CLI ('claude') was not found on your PATH.

Install it:   npm install -g @anthropic-ai/claude-code      (then run: claude, and log in)
Then run:     bash scripts/launch-$AGENT.sh

Or start manually:
  cd "$WT"
  claude --model opus
and paste this kickoff message:
--------------------------------------------------------------------------------
$KICKOFF
--------------------------------------------------------------------------------
EOF
