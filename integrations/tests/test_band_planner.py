"""Offline test: a BAND chat history becomes a Jump plan (no BAND, no network)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "band" / "jump_band"))

from planner import build_synapse_input, plan_from_chat  # noqa: E402


HISTORY = [
    {"sender_name": "Maya", "content": "bro we actually need to go to tahoe and ski", "sender_type": "user"},
    {"sender_name": "Sam", "content": "I'm down if it's cheap. cabin + board games", "sender_type": "user"},
    {"sender_name": "Tom", "content": "agent chatter", "sender_type": "agent"},
    {"sender_name": "Theo", "content": "I can drive, lets plan it", "sender_type": "user"},
]


def test_history_maps_to_contracts_and_skips_agents():
    inp = build_synapse_input(HISTORY, "room_1")
    assert len(inp.messages) == 3
    assert {m.display_name for m in inp.group.members} == {"Maya", "Sam", "Theo"}


def test_plan_reply_mentions_real_counts():
    reply = plan_from_chat(HISTORY, "room_1")
    assert "Atlas evaluated" in reply and "configurations" in reply
    assert "Sample catalog prices" in reply
