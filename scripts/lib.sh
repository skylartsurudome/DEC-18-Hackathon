# shellcheck shell=bash
# Shared helpers for Jump scripts. Compatible with macOS bash 3.2 (no associative arrays).

set -euo pipefail

say()  { printf '\033[1;36m[jump]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[jump]\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m[jump]\033[0m %s\n' "$*" >&2; exit 1; }

# Root of the checkout this script lives in.
script_root() {
  local d
  d="$(cd "$(dirname "${BASH_SOURCE[1]:-$0}")/.." && pwd -P)"
  echo "$d"
}

python_ok() {
  "$1" -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)' 2>/dev/null
}

activate_env() {
  local root="$1"
  [ -x "$root/.venv/bin/python" ] || die "no virtualenv in $root. Run: bash scripts/setup.sh"
  # shellcheck disable=SC1091
  . "$root/.venv/bin/activate"
}
