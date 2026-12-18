"""Live check: create a temporary BAND room, post a realistic group chat + '@Jump plan it', wait for the plan.

    BAND_USER_API_KEY=band_u_... uv run python check_jump.py
Adapted from band-ai/add-band scripts/verify_agent_reply.py (same SDK calls). Deletes the room afterwards
unless KEEP_ROOM=1 (handy for a demo screenshot).
"""

from __future__ import annotations

import os
import sys
import time

import httpx
import yaml
from band.client.rest import ChatMessageRequest, ChatMessageRequestMentionsItem, RestClient
from band_rest import ParticipantRequest
from band_rest.human_api_chats import CreateMyChatRoomRequestChat

OPTS = {"max_retries": 0}


def main() -> int:
    key = os.environ["BAND_USER_API_KEY"]
    base = os.environ.get("BAND_REST_URL", "https://app.band.ai").rstrip("/")
    agent = yaml.safe_load(open("agent_config.yaml"))["jump_agent"]
    client = RestClient(api_key=key, base_url=base)
    room_id = client.human_api_chats.create_my_chat_room(
        chat=CreateMyChatRoomRequestChat(title="Jump: Tahoe group chat"), request_options=OPTS).data.id
    try:
        client.human_api_participants.add_my_chat_participant(
            room_id, participant=ParticipantRequest(participant_id=agent["agent_id"]), request_options=OPTS)
        client.human_api_messages.send_my_chat_message(room_id, request_options=OPTS, message=ChatMessageRequest(
            content=("@Jump plan our tahoe ski trip\n"
                     "Maya: bro we actually need to go to tahoe before break ends, skiing + a cozy cabin\n"
                     "Sam: I'm down if it's not expensive, cabin + board games + we cook\n"
                     "Leo: bringing the camera for emerald bay photos\n"
                     "Theo: I can drive, lets plan it"),
            mentions=[ChatMessageRequestMentionsItem(id=agent["agent_id"], name="Jump")]))
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            time.sleep(2)
            for m in client.human_api_messages.list_my_chat_messages(room_id, limit=50).data:
                if m.sender_id == agent["agent_id"] and m.message_type == "text" and "Atlas evaluated" in m.content:
                    print("check: Jump replied with a plan:\n" + m.content)
                    return 0
        print("check: no plan reply within 90s", file=sys.stderr)
        return 1
    finally:
        if os.environ.get("KEEP_ROOM") != "1":
            w = client._client_wrapper
            httpx.delete(f"{w.get_base_url().rstrip('/')}/api/v1/me/chats/{room_id}", headers=w.get_headers(), timeout=30)
        else:
            print(f"room kept: {base}/chats/{room_id}")


if __name__ == "__main__":
    raise SystemExit(main())
