#!/usr/bin/env bash
# Jump setup: Python virtualenv + the engines and backend (editable) + frontend dependencies + a local .env.
#
#   bash scripts/setup.sh
#
# Safe to re-run. Never overwrites an existing .env.

# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"

ROOT="$(script_root)"
cd "$ROOT"
say "repo: $ROOT"

# ---------------------------------------------------------------- .env
if [ ! -f "$ROOT/.env" ]; then
  cp "$ROOT/.env.example" "$ROOT/.env"
  chmod 600 "$ROOT/.env" 2>/dev/null || true
  say "created .env from .env.example (gitignored: put keys there, never commit it)"
fi

# ---------------------------------------------------------------- python env
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  if command -v uv >/dev/null 2>&1; then
    say "creating .venv with uv (Python 3.12)"
    uv venv --quiet --python 3.12 "$ROOT/.venv"
  else
    PY=""
    for cand in python3.12 python3.13 python3.11 python3.10 python3; do
      if command -v "$cand" >/dev/null 2>&1 && python_ok "$cand"; then PY="$cand"; break; fi
    done
    [ -n "$PY" ] || die "need Python 3.10-3.13 (or install uv: curl -LsSf https://astral.sh/uv/install.sh | sh)"
    say "creating .venv with $PY"
    "$PY" -m venv "$ROOT/.venv"
  fi
fi

say "installing the engines and backend (editable) with dev + anthropic extras"
if command -v uv >/dev/null 2>&1; then
  VIRTUAL_ENV="$ROOT/.venv" uv pip install --quiet --python "$ROOT/.venv/bin/python" -e "$ROOT[dev,anthropic]"
else
  "$ROOT/.venv/bin/python" -m pip install --quiet --upgrade pip >/dev/null
  "$ROOT/.venv/bin/python" -m pip install --quiet -e "$ROOT[dev,anthropic]"
fi

"$ROOT/.venv/bin/python" - <<'PY'
import pydantic, jump_shared.contracts as c
import jump_synapse, jump_ordinal, jump_atlas, jump_nostalgia  # noqa: F401
print(f"[jump] ok: pydantic {pydantic.VERSION}, contracts {c.CONTRACT_VERSION}, four engines importable")
PY

# ---------------------------------------------------------------- frontend
if command -v npm >/dev/null 2>&1; then
  say "installing frontend dependencies"
  (cd "$ROOT/frontend" && npm ci --no-audit --no-fund --silent)
else
  warn "npm not found: install Node 20+ to run the website"
fi

command -v ffmpeg >/dev/null 2>&1 || warn "ffmpeg not found (recap video export is optional): brew install ffmpeg"
say "setup complete"
