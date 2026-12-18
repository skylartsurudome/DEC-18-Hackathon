#!/usr/bin/env bash
# Jump setup: Python env + shared package + agent deps + private seeds in .env.
#
#   bash scripts/setup.sh            # everything (all four agents)
#   bash scripts/setup.sh synapse    # just what the Synapse worktree needs
#
# Safe to re-run. Never overwrites existing seeds or keys.

# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"

ROOT="$(script_root)"
MAIN="$(main_root "$ROOT")"
TARGET="${1:-all}"
cd "$ROOT"

say "repo: $ROOT"
[ "$ROOT" != "$MAIN" ] && say "worktree of main checkout: $MAIN"

# ---------------------------------------------------------------- .env + seeds
ENV_FILE="$MAIN/.env"
if [ ! -f "$ENV_FILE" ]; then
  cp "$ROOT/.env.example" "$ENV_FILE"
  say "created $ENV_FILE from .env.example"
fi
gen_seed() {
  if command -v openssl >/dev/null 2>&1; then openssl rand -hex 32
  else python3 -c 'import secrets; print(secrets.token_hex(32))'; fi
}
for var in CONDUCTOR_SEED SYNAPSE_SEED ORDINAL_SEED ATLAS_SEED NOSTALGIA_SEED; do
  if ! grep -qE "^${var}=.+" "$ENV_FILE"; then
    # remove an empty placeholder line, then append a fresh private seed
    grep -vE "^${var}=[[:space:]]*$" "$ENV_FILE" > "$ENV_FILE.tmp" || true
    mv "$ENV_FILE.tmp" "$ENV_FILE"
    echo "${var}=$(gen_seed)" >> "$ENV_FILE"
    say "generated private $var (stored only in $ENV_FILE, which is gitignored)"
  fi
done
chmod 600 "$ENV_FILE" 2>/dev/null || true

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

pip_install() {
  if command -v uv >/dev/null 2>&1; then
    VIRTUAL_ENV="$ROOT/.venv" uv pip install --quiet --python "$ROOT/.venv/bin/python" "$@"
  else
    "$ROOT/.venv/bin/python" -m pip install --quiet --upgrade pip >/dev/null
    "$ROOT/.venv/bin/python" -m pip install --quiet "$@"
  fi
}

say "installing shared foundation (uagents, pydantic, anthropic, pytest)"
pip_install -e "$ROOT/shared[anthropic,dev]"

if [ "$TARGET" = "all" ]; then AGENTS="synapse ordinal atlas nostalgia"; else AGENTS="$TARGET"; fi
for a in $AGENTS; do
  agent_info "$a"
  req="$ROOT/agents/$a/requirements.txt"
  if [ -f "$req" ] && grep -qvE '^[[:space:]]*(#|$)' "$req"; then
    say "installing $a requirements"
    pip_install -r "$req"
  fi
done

# ---------------------------------------------------------------- verify
"$ROOT/.venv/bin/python" - <<'PY'
import uagents, pydantic, jump_shared.contracts as c
print(f"[jump] ok: uagents {uagents.__version__ if hasattr(uagents,'__version__') else ''} pydantic {pydantic.VERSION} contracts {c.CONTRACT_VERSION}")
PY
command -v ffmpeg >/dev/null 2>&1 || warn "ffmpeg not found (Nostalgia video features): brew install ffmpeg"
command -v node   >/dev/null 2>&1 || warn "node not found (frontend): brew install node"
say "setup complete. Secrets live in $ENV_FILE (never commit it)."
