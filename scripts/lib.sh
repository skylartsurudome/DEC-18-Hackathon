# shellcheck shell=bash
# Shared helpers for Jump scripts. Compatible with macOS bash 3.2 (no associative arrays).

set -euo pipefail

say()  { printf '\033[1;36m[jump]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[jump]\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m[jump]\033[0m %s\n' "$*" >&2; exit 1; }

# Root of the checkout/worktree this script lives in.
script_root() {
  local d
  d="$(cd "$(dirname "${BASH_SOURCE[1]:-$0}")/.." && pwd -P)"
  echo "$d"
}

# Root of the MAIN checkout (the one that owns .git), even when called from a worktree.
main_root() {
  local here="$1" common
  common="$(git -C "$here" rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
  if [ -z "$common" ]; then
    common="$(cd "$here" && cd "$(git rev-parse --git-common-dir)" && pwd -P)"
  fi
  (cd "$common/.." && pwd -P)
}

# agent_info <agent> -> sets AGENT_TITLE BRANCH OWNER PROMPT_FILE PORT
agent_info() {
  case "$1" in
    synapse)   AGENT_TITLE="Synapse";   BRANCH="skylar/synapse";   OWNER="Skylar"; PROMPT_FILE="prompts/SKYLAR_SYNAPSE.md";   PORT=8101 ;;
    atlas)     AGENT_TITLE="Atlas";     BRANCH="skylar/atlas";     OWNER="Skylar"; PROMPT_FILE="prompts/SKYLAR_ATLAS.md";     PORT=8103 ;;
    ordinal)   AGENT_TITLE="Ordinal";   BRANCH="jared/ordinal";    OWNER="Jared";  PROMPT_FILE="prompts/JARED_ORDINAL.md";    PORT=8102 ;;
    nostalgia) AGENT_TITLE="Nostalgia"; BRANCH="jared/nostalgia";  OWNER="Jared";  PROMPT_FILE="prompts/JARED_NOSTALGIA.md";  PORT=8104 ;;
    *) die "unknown agent '$1' (expected synapse | atlas | ordinal | nostalgia)" ;;
  esac
}

python_ok() {
  "$1" -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)' 2>/dev/null
}

venv_python() { echo "$1/.venv/bin/python"; }

activate_env() {
  local root="$1" main
  [ -x "$root/.venv/bin/python" ] || die "no virtualenv in $root. Run: bash scripts/setup.sh"
  # shellcheck disable=SC1091
  . "$root/.venv/bin/activate"
  main="$(main_root "$root")"
  export JUMP_ENV_FILE="${JUMP_ENV_FILE:-$main/.env}"
}
