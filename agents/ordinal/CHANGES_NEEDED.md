# Ordinal: proposed shared changes (for the human to apply on main)

1. `scripts/chat_test.py`: the reply is printed and then `os._exit(0)` runs, so when stdout is a pipe the reply is
   never flushed and the script appears to receive nothing. One-line fix:
   `print("\n" + c.text + "\n", flush=True)`. Workaround today: `PYTHONUNBUFFERED=1 python scripts/chat_test.py ...`.
   Also consider a per-machine default for `CHAT_TESTER_SEED` (the default seed is public and shared).

No contract changes needed.
