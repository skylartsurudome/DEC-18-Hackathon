"""The recap story, built by Nostalgia from the group's own photos and favorite messages.

Photos are copied into a private temporary folder only while Nostalgia analyzes them, then deleted. They're not
sent to any AI service unless the operator turns on ``JUMP_RECAP_VISION`` (and has an Anthropic key). The stored
recap refers to photos by storage key; every read signs fresh short-lived links.
"""

from __future__ import annotations

import copy
import os
import re
import shutil
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from jump_shared.contracts import (
    ApprovedQuote, ExperienceMemory, GroupChatMessage, GroupMember, MediaContribution, NostalgiaInput,
    Provenance, SourceRef, to_payload,
)

from . import __version__
from .media import MediaStore
from .models import Memory, Plan

RECAP_TMP = Path(tempfile.gettempdir()) / "jump-recap-media"
LINK_SECONDS = 3600
SPEAKER = re.compile(r"^\s*([^:\n]{1,60}):\s*(\S.*)$", re.S)   # "Ben: I'm never driving again"


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def vision_enabled() -> bool:
    return os.getenv("JUMP_RECAP_VISION", "false").strip().lower() in {"1", "true", "yes", "on"}


def _allow_tmp_root() -> None:
    """Nostalgia only reads media inside allowed roots; our temp folder is one of them."""
    parts = [r for r in os.getenv("NOSTALGIA_MEDIA_ROOTS", "").split(os.pathsep) if r]
    if str(RECAP_TMP) not in parts:
        os.environ["NOSTALGIA_MEDIA_ROOTS"] = os.pathsep.join([*parts, str(RECAP_TMP)])


def names_index(plan: Plan) -> dict[str, str]:
    """Full name and first name (lowercased) -> participant id."""
    by_name: dict[str, str] = {}
    for x in plan.participants:
        by_name.setdefault(x.name.lower(), x.id)
        by_name.setdefault(x.name.split()[0].lower(), x.id)
    return by_name


def credited_to(plan: Plan, text: Optional[str]) -> Optional[str]:
    """The person a favorite message written as "Name: what they said" is credited to, if any."""
    if not text:
        return None
    who, _ = _speaker(text, names_index(plan), None)
    return who


def forget_recap(plan: Plan) -> None:
    """Drop the recap (someone's memories or membership changed); the organizer makes it again from what's left."""
    from .events import current
    if plan.recap is None:
        return
    plan.recap = None
    if plan.status == "done":
        plan.status = current(plan).status if plan.proposal else "collecting"


def _speaker(text: str, by_name: dict[str, str], default_id: Optional[str]) -> tuple[Optional[str], str]:
    """A favorite message written as "Name: what they said" is credited to that person; otherwise to whoever
    added it."""
    m = SPEAKER.match(text)
    if m:
        who = m.group(1).strip().lower()
        pid = by_name.get(who) or by_name.get(who.split()[0] if who.split() else "")
        if pid:
            return pid, m.group(2).strip()
    return default_id, text.strip()


def build_memory(plan: Plan, memories: list[Memory], files: dict[str, Path]) -> ExperienceMemory:
    """Everything the group contributed about the trip, in Nostalgia's input shape."""
    from jump_atlas import commit

    from .events import current
    p = current(plan)
    c = p.selected.candidate
    gid = f"grp_{plan.id}"
    by_name = names_index(plan)
    msgs, quotes, media, there = [], [], [], set(commit.going(p))
    for m in memories:
        if m.kind == "text" and m.text:
            speaker, text = _speaker(m.text, by_name, m.participant_id)
            msgs.append(GroupChatMessage(message_id=f"msg_{m.id}", group_id=gid, sender_id=speaker,
                                         sent_at=_aware(m.created_at), text=text))
            quotes.append(ApprovedQuote(quote_id=f"q_{m.id}", speaker_id=speaker, text=text,
                                        source_message_id=f"msg_{m.id}", approved=True))
            there |= {speaker, m.participant_id}
        elif m.kind == "photo" and m.id in files:
            media.append(MediaContribution(media_id=m.id, experience_id=p.experience_id,
                                           contributed_by=m.participant_id, kind="photo", uri=str(files[m.id]),
                                           approved_for_recap=True))
            there.add(m.participant_id)
    # who was there: people who said they're in, plus anyone who added (or is quoted in) a memory
    people = [x for x in plan.participants if x.id in there] or \
        [x for x in plan.participants if x.id in c.participants] or list(plan.participants)
    organizer = next((x for x in plan.participants if x.role == "organizer"), people[0])
    going = commit.going(p)
    ins = [r.responded_at for r in p.rsvps if r.status == "in" and r.responded_at]
    return ExperienceMemory(
        experience_id=p.experience_id, group_id=gid, title=p.title, destination=p.location, start=c.start,
        end=c.end, participants=[GroupMember(user_id=x.id, display_name=x.name, role=x.role) for x in people],
        origin_message=GroupChatMessage(message_id=f"msg_idea_{plan.id}", group_id=gid, sender_id=organizer.id,
                                        sent_at=_aware(plan.created_at), text=plan.idea),
        planning_started_at=_aware(plan.created_at),
        confirmed_at=max(ins) if p.status == "confirmed" and ins else None,
        planned_itinerary=c.activities, chat_messages=msgs, media=media, quotes=quotes,
        expenses=commit.resplit(c.expenses, going) if going else c.expenses,
        provenance=Provenance(mode="live", generated_by=f"jump-api@{__version__}",
                              sources=[SourceRef(name="the group's own photos and messages", kind="user")]))


DOWNLOADS = 8   # photos fetched at once from storage


def download_photos(store: MediaStore, photos: dict[str, str], work: Path) -> dict[str, Path]:
    """Fetch the photos (memory id -> storage key) into ``work``, several at a time. A photo that can't be read is
    skipped, not fatal."""
    from concurrent.futures import ThreadPoolExecutor

    def fetch(item: tuple[str, str]) -> Optional[tuple[str, Path]]:
        mid, key = item
        try:
            data = store.get(key)
        except Exception:
            return None
        path = work / key.rsplit("/", 1)[-1]
        path.write_bytes(data)
        return mid, path

    with ThreadPoolExecutor(max_workers=DOWNLOADS) as pool:
        return dict(x for x in pool.map(fetch, photos.items()) if x is not None)


def make_recap(plan: Plan, store: MediaStore) -> dict[str, Any]:
    """Run Nostalgia on the plan's memories; returns the recap to store (photos referenced by storage key)."""
    from jump_nostalgia import core as nostalgia
    photos = {m.id: m.media_key for m in plan.memories if m.kind == "photo" and m.media_key}
    _allow_tmp_root()
    work = RECAP_TMP / uuid.uuid4().hex
    work.mkdir(parents=True)
    try:
        files = download_photos(store, photos, work)
        memory = build_memory(plan, list(plan.memories), files)
        recap = nostalgia.run(NostalgiaInput(memory=memory, max_slides=12), use_vision=vision_enabled())
    finally:
        shutil.rmtree(work, ignore_errors=True)
    out = to_payload(recap)
    for item in out.get("media", []):
        item["uri"] = photos.get(item.get("media_id"), "")   # storage keys, never server paths
    report = out.get("report") or {}
    report["skipped_media"] = [s.split(":", 1)[0] for s in report.get("skipped_media", [])]
    return out


def recap_view(recap: dict[str, Any], store: MediaStore) -> dict[str, Any]:
    """The stored recap with fresh signed links for its photos."""
    out = copy.deepcopy(recap)
    keys = [m["uri"] for m in out.get("media", []) if m.get("uri")]
    links = store.signed_urls(keys, LINK_SECONDS) if keys else {}
    out["media"] = [{**m, "uri": links[m["uri"]]} for m in out.get("media", []) if m.get("uri") in links]
    return out

