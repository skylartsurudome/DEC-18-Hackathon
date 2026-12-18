"""Free-text chat import: pasted logs -> GroupProfile + GroupChatMessage list.

Supported line formats (auto-detected per line; continuation lines are appended):
  * ``Name: message``
  * WhatsApp: ``12/18/26, 9:41 PM - Name: message`` and ``[12/18/26, 21:41:05] Name: message``
  * iMessage/Discord-ish: ``[9:41 PM] Name: message`` or ``Name (9:41 PM): message``
Reactions written as ``Liked "..."`` / ``Loved "..."`` (iMessage tapbacks) attach to the matching message.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from jump_shared.contracts import GroupChatMessage, GroupMember, GroupProfile, Reaction
from jump_shared.ids import stable_id

_WA = re.compile(r"^\[?(?P<d>\d{1,2}/\d{1,2}/\d{2,4}),?\s+(?P<t>\d{1,2}:\d{2}(?::\d{2})?\s?(?:[AaPp][Mm])?)\]?\s*(?:-\s*)?"
                 r"(?P<name>[^:]{1,40}):\s?(?P<text>.*)$")
_BRACKET_TIME = re.compile(r"^\[(?P<t>\d{1,2}:\d{2}\s?(?:[AaPp][Mm])?)\]\s*(?P<name>[^:]{1,40}):\s?(?P<text>.*)$")
_NAME_TIME = re.compile(r"^(?P<name>[^:()]{1,40})\s\((?P<t>\d{1,2}:\d{2}\s?(?:[AaPp][Mm])?)\):\s?(?P<text>.*)$")
_PLAIN = re.compile(r"^(?P<name>[A-Za-z][\w .'\-]{0,30}):\s?(?P<text>.+)$")
_TAPBACK = re.compile(r"^(?P<name>[^:]{1,40}):\s*(?P<verb>Liked|Loved|Laughed at|Emphasized|Disliked)\s+[\"“](?P<q>.+?)[\"”]\s*$")
_TAPBACK_EMOJI = {"Liked": "👍", "Loved": "❤️", "Laughed at": "😂", "Emphasized": "‼️", "Disliked": "👎"}
_SYSTEM = re.compile(r"(messages and calls are end-to-end encrypted|created group|added|left|changed the subject|"
                     r"<media omitted>|image omitted|this message was deleted)", re.I)


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return "usr_" + (s or "anon")


def _parse_dt(d: Optional[str], t: Optional[str], fallback: datetime) -> datetime:
    if not d and not t:
        return fallback
    for fmt in ("%m/%d/%y %I:%M %p", "%m/%d/%Y %I:%M %p", "%m/%d/%y %H:%M", "%m/%d/%Y %H:%M", "%m/%d/%y %H:%M:%S",
                "%m/%d/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%m/%d/%y %I:%M:%S %p"):
        try:
            return datetime.strptime(f"{d} {t.upper()}", fmt).replace(tzinfo=fallback.tzinfo or timezone.utc) if d else fallback
        except (ValueError, AttributeError):
            continue
    if t:
        for fmt in ("%I:%M %p", "%I:%M%p", "%H:%M"):
            try:
                tt = datetime.strptime(t.upper().strip(), fmt).time()
                return fallback.replace(hour=tt.hour, minute=tt.minute)
            except ValueError:
                continue
    return fallback


def looks_like_chat(text: str) -> bool:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    hits = sum(1 for ln in lines if _WA.match(ln) or _BRACKET_TIME.match(ln) or _NAME_TIME.match(ln) or _PLAIN.match(ln))
    return len(lines) >= 2 and hits >= max(2, int(0.5 * len(lines)))


def parse_chat(text: str, group_name: str = "pasted group chat", now: Optional[datetime] = None
               ) -> tuple[GroupProfile, list[GroupChatMessage]]:
    now = now or datetime.now(timezone.utc)
    group_id = stable_id("group", group_name, text[:200])
    raw: list[dict] = []
    tapbacks: list[tuple[str, str, str]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        line = line.rstrip()
        tb = _TAPBACK.match(line.strip())
        if tb:
            tapbacks.append((tb.group("name").strip(), _TAPBACK_EMOJI[tb.group("verb")], tb.group("q")))
            continue
        m = _WA.match(line) or _BRACKET_TIME.match(line) or _NAME_TIME.match(line) or _PLAIN.match(line)
        if m:
            gd = m.groupdict()
            if _SYSTEM.search(gd["text"] or ""):
                continue
            raw.append({"name": gd["name"].strip(), "text": gd["text"].strip(), "d": gd.get("d"), "t": gd.get("t")})
        elif raw:
            raw[-1]["text"] += "\n" + line.strip()
    n = len(raw)
    members: dict[str, GroupMember] = {}
    msgs: list[GroupChatMessage] = []
    for i, r in enumerate(raw):
        uid = _slug(r["name"])
        members.setdefault(uid, GroupMember(user_id=uid, display_name=r["name"],
                                            role="organizer" if not members else "member"))
        fallback = now - timedelta(minutes=2 * (n - i))
        sent = _parse_dt(r["d"], r["t"], fallback)
        msgs.append(GroupChatMessage(message_id=f"msg_{i + 1:04d}", group_id=group_id, sender_id=uid, sent_at=sent,
                                     text=r["text"][:2000]))
    for name, emoji, quote in tapbacks:
        uid = _slug(name)
        q = quote.lower().strip()
        target = next((m for m in reversed(msgs) if q[:40] in m.text.lower()), None)
        if target:
            target.reactions.append(Reaction(user_id=uid, emoji=emoji))
            members.setdefault(uid, GroupMember(user_id=uid, display_name=name))
    msgs.sort(key=lambda m: m.sent_at)
    return GroupProfile(group_id=group_id, name=group_name, members=list(members.values())), msgs
