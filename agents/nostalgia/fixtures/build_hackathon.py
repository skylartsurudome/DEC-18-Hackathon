#!/usr/bin/env python3
"""Build the second Nostalgia sample: a FICTIONAL four-person hackathon team (no real people, no real event).

Proves the engine works for any experience, not just the Tahoe trip. Writes:
  agents/nostalgia/fixtures/hackathon.sample.json
  agents/nostalgia/fixtures/media/hack_XX.svg   (labeled placeholders)

    python agents/nostalgia/fixtures/build_hackathon.py
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEDIA = HERE / "media"
EXP = "exp_hackathon_fog_2026"
GRP = "grp_team_semicolon"
TZ = "-08:00"

people = [("u_ines", "Ines Okafor", "organizer"), ("u_rafa", "Rafa Lindqvist", "member"),
          ("u_mei", "Mei Tanaka", "member"), ("u_dev", "Dev Arora", "member")]
ALL = [p[0] for p in people]


def t(day: int, hm: str) -> str:
    return f"2026-11-{day:02d}T{hm}:00{TZ}"


def r(emoji: str, *users: str) -> list[dict]:
    return [{"user_id": u, "emoji": emoji} for u in users]


messages = [
    ("hm_01", "u_dev", t(14, "10:05"), "ok the idea is an app that tells you which dining hall has the shortest line",
     r("🔥", "u_ines", "u_mei")),
    ("hm_02", "u_rafa", t(14, "16:40"), "the API is down. the API was never up", r("💀", "u_ines", "u_mei", "u_dev")),
    ("hm_03", "u_mei", t(14, "21:15"), "dinner was 40 slices of pizza for 300 people. we got crusts",
     r("😂", "u_ines", "u_rafa")),
    ("hm_04", "u_ines", t(15, "02:55"), "PIVOT. we're doing study rooms instead. same code, different noun",
     r("😂", "u_rafa", "u_mei", "u_dev") + r("🔥", "u_rafa")),
    ("hm_05", "u_dev", t(15, "06:10"), "the sleep schedule was a lie. 0 hours. 4 people",
     r("😂", "u_ines", "u_rafa", "u_mei") + r("💀", "u_mei")),
    ("hm_06", "u_rafa", t(15, "11:50"), "demo works on my machine. that's the whole pitch",
     r("😂", "u_ines", "u_dev")),
    ("hm_07", "u_mei", t(15, "14:20"), "WE DEMOED. it worked. nobody touch anything",
     r("🎉", "u_ines", "u_rafa", "u_dev")),
    ("hm_08", "u_ines", t(15, "17:30"), "best 30 hours ever. same team next year?", r("❤️", "u_rafa", "u_mei", "u_dev")),
]

planned = [
    ("hp_1", "Opening + team formation", "event", t(14, "09:00"), t(14, "10:00")),
    ("hp_2", "Build sprint", "build", t(14, "10:00"), t(14, "22:00")),
    ("hp_3", "Sleep (seriously)", "rest", t(15, "02:00"), t(15, "08:00")),
    ("hp_4", "Polish + rehearse demo", "build", t(15, "08:00"), t(15, "12:00")),
    ("hp_5", "Demo to judges", "demo", t(15, "14:00"), t(15, "14:10")),
]
actual = [
    ("ha_1", "Opening + team formation", "event", t(14, "09:00"), t(14, "10:00"), []),
    ("ha_2", "Build sprint (API never worked)", "build", t(14, "10:00"), t(14, "23:30"), []),
    ("ha_3", "Sleep (nobody slept)", "rest", t(15, "02:00"), t(15, "02:00"), []),
    ("ha_4", "3 AM pivot to study rooms", "pivot", t(15, "02:50"), t(15, "07:30"), []),
    ("ha_5", "Rehearsed the demo 9 times", "build", t(15, "08:00"), t(15, "13:30"), []),
    ("ha_6", "Demo to judges (it worked)", "demo", t(15, "14:15"), t(15, "14:25"), []),
]

media = [
    ("hack_01", "u_mei", "photo", t(14, "09:40"), "team formed at table 12", ALL, 3, True, "#7C3AED", "#22D3EE"),
    ("hack_02", "u_dev", "photo", t(14, "16:45"), "the API is down", ["u_rafa"], 3, False, "#111827", "#EF4444"),
    ("hack_03", "u_mei", "photo", t(14, "21:20"), "our share of the pizza (crusts)", [], 2, False, "#F59E0B", "#7C2D12"),
    ("hack_04", "u_mei", "photo", t(15, "02:58"), "the 3 AM pivot whiteboard", ["u_ines", "u_dev"], 4, True, "#0EA5E9",
     "#1E3A8A"),
    ("hack_05", "u_rafa", "video", t(15, "06:15"), "sunrise from the hacker lounge, 0 hours of sleep", ALL, 3, False,
     "#FB923C", "#831843"),
    ("hack_06", "u_mei", "photo", t(15, "14:22"), "demo done, everyone laughing", ALL, 4, True, "#10B981", "#064E3B"),
    ("hack_07", "u_mei", "photo", t(15, "14:23"), "demo done (one more)", ALL, 3, False, "#10B981", "#065F46"),
    ("hack_08", "u_ines", "photo", t(15, "17:00"), "the four of us, finally outside", ALL, 4, True, "#F472B6", "#4C1D95"),
]


def svg(mid: str, caption: str, c1: str, c2: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350" viewBox="0 0 1080 1350">
  <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>
  <rect width="1080" height="1350" fill="url(#g)"/>
  <text x="60" y="1200" font-family="Helvetica, Arial, sans-serif" font-size="52" font-weight="700" fill="#fff">{caption}</text>
  <text x="60" y="1270" font-family="Helvetica, Arial, sans-serif" font-size="30" fill="#ffffffcc">SAMPLE PLACEHOLDER · {mid}</text>
</svg>
"""


def main() -> None:
    MEDIA.mkdir(exist_ok=True)
    reacts_pool = ALL
    mem = {
        "experience_id": EXP, "group_id": GRP, "title": "Hack the Fog, survived.",
        "destination": {"name": "Hack the Fog hackathon (fictional)", "region": "San Francisco"},
        "start": t(14, "09:00"), "end": t(15, "18:00"),
        "participants": [{"user_id": u, "display_name": n, "role": role} for u, n, role in people],
        "origin_message": {"message_id": "hm_00", "group_id": GRP, "sender_id": "u_ines",
                           "sent_at": "2026-10-20T22:14:00-07:00",
                           "text": "should we actually do a hackathon this time or just talk about it again",
                           "reactions": r("😭", "u_dev", "u_mei")},
        "planning_started_at": "2026-10-20T22:14:00-07:00",
        "confirmed_at": "2026-10-24T12:00:00-07:00",
        "planned_itinerary": [{"activity_id": a, "name": n, "category": c, "start": s, "end": e} for a, n, c, s, e in planned],
        "actual_itinerary": [{"activity_id": a, "name": n, "category": c, "start": s, "end": e, "participants": p}
                             for a, n, c, s, e, p in actual],
        "chat_messages": [{"message_id": i, "group_id": GRP, "sender_id": s, "sent_at": at, "text": x, "reactions": rx}
                          for i, s, at, x, rx in messages],
        "media": [],
        "quotes": [
            {"quote_id": "hq_1", "speaker_id": "u_ines", "text": "same code, different noun", "said_at": t(15, "02:55"),
             "context": "The 3 AM pivot.", "source_message_id": "hm_04", "approved": True},
            {"quote_id": "hq_2", "speaker_id": "u_rafa", "text": "demo works on my machine. that's the whole pitch",
             "said_at": t(15, "11:50"), "source_message_id": "hm_06", "approved": True},
            {"quote_id": "hq_3", "speaker_id": "u_mei", "text": "dinner was 40 slices of pizza for 300 people",
             "said_at": t(14, "21:15"), "source_message_id": "hm_03", "approved": False},
        ],
        "user_memories": ["Dev explained the pivot to a judge using only hand gestures"],
        "provenance": {"mode": "mock", "generated_by": "nostalgia-sample-builder",
                       "sources": [{"name": "nostalgia hackathon sample", "kind": "fixture", "is_mock": True}],
                       "notes": ["FICTIONAL hackathon team and event. Media are labeled placeholders."]},
    }
    for i, (mid, by, kind, at, cap, tags, n, fav, c1, c2) in enumerate(media):
        (MEDIA / f"{mid}.svg").write_text(svg(mid, cap, c1, c2))
        mem["media"].append({
            "media_id": mid, "experience_id": EXP, "contributed_by": by, "kind": kind,
            "uri": f"agents/nostalgia/fixtures/media/{mid}.svg", "captured_at": at, "caption": cap,
            "duration_s": 9.0 if kind == "video" else None, "tagged_user_ids": tags,
            "reactions": [{"user_id": reacts_pool[(i + k) % 4], "emoji": "❤️"} for k in range(n)],
            "is_favorite": fav, "approved_for_recap": True, "is_demo_placeholder": True,
        })
    # One media item the team did NOT approve: must never appear in a recap.
    mem["media"].append({"media_id": "hack_99", "experience_id": EXP, "contributed_by": "u_dev", "kind": "photo",
                         "uri": "agents/nostalgia/fixtures/media/hack_99_not_approved.svg", "caption": "NOT APPROVED",
                         "tagged_user_ids": ["u_dev"], "approved_for_recap": False, "is_demo_placeholder": True})
    out = HERE / "hackathon.sample.json"
    out.write_text(json.dumps(mem, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {out.relative_to(HERE.parents[2])} and {len(media)} placeholder SVGs")


if __name__ == "__main__":
    main()
