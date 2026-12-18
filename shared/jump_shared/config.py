"""Ports, names and environment loading shared by every Jump agent.

Environment lookup order (first wins):
  1. real environment variables
  2. ``$JUMP_ENV_FILE`` (the launch scripts point this at the main checkout's .env,
     so all git worktrees share one set of seeds and keys)
  3. the nearest ``.env`` walking up from the current directory
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED_DIR = REPO_ROOT / "shared"
FIXTURES_DIR = SHARED_DIR / "fixtures"

_loaded = False


def load_env() -> None:
    global _loaded
    if _loaded:
        return
    env_file = os.getenv("JUMP_ENV_FILE")
    if env_file and Path(env_file).is_file():
        load_dotenv(env_file, override=False)
    here = Path.cwd().resolve()
    for d in [here, *here.parents]:
        candidate = d / ".env"
        if candidate.is_file():
            load_dotenv(candidate, override=False)
            break
    _loaded = True


@dataclass(frozen=True)
class AgentSpec:
    key: str
    display_name: str
    port: int
    seed_env: str
    handle: str
    tagline: str


AGENTS: dict[str, AgentSpec] = {
    "conductor": AgentSpec("conductor", "Jump Conductor", 8100, "CONDUCTOR_SEED", "jump-conductor",
                           "Runs the Jump pipeline end to end."),
    "synapse": AgentSpec("synapse", "Synapse", 8101, "SYNAPSE_SEED", "jump-synapse",
                         "Turn messy group chats and conflicting preferences into one plan everyone actually wants."),
    "ordinal": AgentSpec("ordinal", "Ordinal", 8102, "ORDINAL_SEED", "jump-ordinal",
                         "Find genuine availability: calendars plus the invisible workload calendars miss."),
    "atlas": AgentSpec("atlas", "Atlas", 8103, "ATLAS_SEED", "jump-atlas",
                       "Simulate 100+ trip configurations and return the three best for your group."),
    "nostalgia": AgentSpec("nostalgia", "Nostalgia", 8104, "NOSTALGIA_SEED", "jump-nostalgia",
                           "Turn photos, videos and chats into a recap people actually want to share."),
}


def env_flag(name: str, default: bool = False) -> bool:
    load_env()
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def use_mailbox() -> bool:
    """JUMP_MAILBOX=true connects agents to Agentverse via mailbox (needed for ASI:One)."""
    return env_flag("JUMP_MAILBOX", False)


def local_mode() -> bool:
    """JUMP_LOCAL=true (default) lets Jump agents reach each other on localhost without the Almanac."""
    return env_flag("JUMP_LOCAL", True)
