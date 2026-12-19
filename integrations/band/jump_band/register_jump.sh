#!/usr/bin/env bash
# Register the "Jump" agent on BAND once (needs your BAND user key in the environment, never as an argument):
#   export BAND_USER_API_KEY=band_u_...   (then)   bash register_jump.sh
# Writes agent_config.yaml (gitignored). The user key is not written to disk.
set -euo pipefail
cd "$(dirname "$0")"
[ -f agent_config.yaml ] && grep -q '^jump_agent:' agent_config.yaml && { echo "jump_agent already registered"; exit 0; }
F=$(mktemp); trap 'rm -f "$F"' EXIT
curl -fsSL https://raw.githubusercontent.com/band-ai/add-band/main/scripts/register-agent.sh -o "$F"
OUT=$(BAND_BASE_URL="${BAND_REST_URL:-https://app.band.ai}" BAND_AGENT_NAME="${BAND_AGENT_NAME:-Jump}" \
  BAND_AGENT_DESCRIPTION="Make it out of the group chat. Mention @Jump in a group chat and it turns the conversation into a real plan: what the group wants (Synapse), when everyone is genuinely free (Ordinal), and three optimized options (Atlas)." \
  bash "$F" </dev/null)
ID=$(printf '%s\n' "$OUT" | sed -n 's/^BAND_AGENT_ID=//p'); KEY=$(printf '%s\n' "$OUT" | sed -n 's/^BAND_AGENT_API_KEY=//p')
[ -n "$ID" ] && [ -n "$KEY" ] || { echo "registration returned no credentials" >&2; exit 1; }
umask 077
printf 'jump_agent:\n  agent_id: "%s"\n  api_key: "%s"\n' "$ID" "$KEY" >> agent_config.yaml
grep -q '^BAND_REST_URL=' .env 2>/dev/null || printf 'BAND_REST_URL=%s\nBAND_WS_URL=%s\n' "${BAND_REST_URL:-https://app.band.ai}" "${BAND_WS_URL:-wss://app.band.ai/api/v1/socket/websocket}" >> .env
echo "Jump registered on BAND (id ${ID:0:8}...). Credentials saved to agent_config.yaml"
