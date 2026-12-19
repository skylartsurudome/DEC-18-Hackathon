"""Call Nostalgia over HTTP with your own memories (tested against a local agent on port 8104).

    python agents/nostalgia/examples/call_over_http.py
"""

import json
import uuid

import httpx

memory = {
    "experience_id": "exp_my_trip", "group_id": "grp_friends", "title": "Big Sur, at last",
    "destination": {"name": "Big Sur", "region": "California"},
    "start": "2027-03-05T10:00:00-08:00", "end": "2027-03-07T17:00:00-08:00",
    "participants": [{"user_id": "u1", "display_name": "Ana"}, {"user_id": "u2", "display_name": "Ben"},
                     {"user_id": "u3", "display_name": "Cy"}],
    "planning_started_at": "2027-01-10T20:00:00-08:00",
    "chat_messages": [{"message_id": "m1", "group_id": "grp_friends", "sender_id": "u2",
                       "sent_at": "2027-03-06T08:10:00-08:00", "text": "who ate all the pancakes",
                       "reactions": [{"user_id": "u1", "emoji": "😂"}, {"user_id": "u3", "emoji": "😂"},
                                     {"user_id": "u1", "emoji": "💀"}]}],
    "media": [{"media_id": "p1", "experience_id": "exp_my_trip", "contributed_by": "u1", "kind": "photo",
               "uri": "https://example.com/p1.jpg", "caption": "everyone at the bridge",
               "tagged_user_ids": ["u1", "u2", "u3"], "is_favorite": True}],
    "provenance": {"mode": "live", "generated_by": "my-app"},
}

resp = httpx.post("http://127.0.0.1:8104/nostalgia/run", timeout=60, json={
    "request_id": str(uuid.uuid4()), "contract": "NostalgiaInput", "payload": {"memory": memory}})
data = resp.json()
assert data["ok"], data["error"]
recap = data["payload"]
for s in recap["slides"]:
    print(f'{s["order"] + 1:>2}. [{s["kind"]}] {s["title"]}')
print(json.dumps(recap["slides"][2]["stats"][0], ensure_ascii=False))
