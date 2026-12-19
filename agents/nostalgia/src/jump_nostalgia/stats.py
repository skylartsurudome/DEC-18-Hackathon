"""Evidence-backed statistics. Every number is recomputable from the input; ``derived_from`` says how.

Stats are only emitted when their inputs exist (no spend without expenses, no miles without miles_traveled,
no "savings" unless a baseline is provided, which ExperienceMemory does not carry today).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from jump_shared.contracts import ExperienceMemory, GroupChatMessage, MediaContribution, RecapStat

from .util import local


@dataclass
class Stat:
    key: str
    stat: RecapStat
    strength: float  # how much this number says about *this* group (used for the numbers slide)


def _money(x: float) -> str:
    return f"${x:,.0f}"


def compute(memory: ExperienceMemory, media: list[MediaContribution], messages: list[GroupChatMessage],
            tz=None, viewer: Optional[str] = None) -> list[Stat]:
    out: list[Stat] = []

    def add(key, label, value, derived, strength, unit=None):
        out.append(Stat(key, RecapStat(label=label, value=str(value), unit=unit, derived_from=derived), strength))

    start_l, end_l = local(memory.start, tz), local(memory.end, tz)
    if memory.planning_started_at and memory.planning_started_at < memory.start:
        d = (memory.start - memory.planning_started_at).days
        add("idea_to_trip", "days from the first idea to the real thing", d,
            "floor((experience.start - planning_started_at) / 1 day)", 0.95)
    if memory.origin_message and memory.origin_message.sent_at < memory.start and (
            not memory.planning_started_at
            or abs((memory.origin_message.sent_at - memory.planning_started_at).total_seconds()) > 86400):
        d = (memory.start - memory.origin_message.sent_at).days
        add("ask_to_trip", "days from the message that started it", d,
            f"floor((experience.start - origin_message[{memory.origin_message.message_id}].sent_at) / 1 day)", 0.7)
    days = (end_l.date() - start_l.date()).days + 1
    nights = days - 1
    add("days", "days together", days, "local end date - local start date + 1", 0.8)
    if nights > 0:
        add("nights", "nights", nights, "local end date - local start date", 0.3)
    if memory.miles_traveled:
        add("miles", "miles traveled", f"{memory.miles_traveled:,.0f}", "miles_traveled (input)", 0.75)
    photos = sum(1 for m in media if m.kind in ("photo", "screenshot"))
    videos = [m for m in media if m.kind == "video"]
    if photos:
        add("photos", "photo shared" if photos == 1 else "photos shared", photos, "count(approved media where kind in {photo, screenshot})", 0.7)
    if videos:
        add("videos", "video" if len(videos) == 1 else "videos", len(videos), "count(approved media where kind = video)", 0.45)
        secs = sum(v.duration_s or 0 for v in videos)
        if secs:
            add("video_seconds", "seconds of video", f"{secs:.0f}", "sum(approved video duration_s)", 0.2)
    contributors = {m.contributed_by for m in media}
    if contributors and memory.participants:
        add("contributors", "people shared memories", f"{len(contributors)} of {len(memory.participants)}",
            "count(distinct contributed_by) of count(participants)", 0.35)
    acts = [a for a in memory.actual_itinerary if a.category != "travel" and a.end > a.start]
    if acts:
        add("activities", "things you actually did", len(acts),
            "count(actual_itinerary where category != travel and end > start)", 0.6)
    places = {m.location.name for m in media if m.location} | {a.location.name for a in memory.actual_itinerary
                                                               if a.location}
    if len(places) >= 2:
        add("places", "places", len(places), "count(distinct media/itinerary location names)", 0.5)
    if messages:
        add("messages", "trip message" if len(messages) == 1 else "trip messages", len(messages), "count(approved trip chat messages)", 0.4)
        reacts = sum(len(m.reactions) for m in messages) + sum(len(m.reactions) for m in media)
        if reacts:
            add("reactions", "reactions", reacts, "sum(reactions on approved messages and media)", 0.5)
    if memory.expenses and memory.expenses.total > 0:
        e = memory.expenses
        est = any(i.estimated for i in e.items)
        add("spend", "group spend" + (" (estimated)" if est else ""), _money(e.total),
            f"expenses.total ({e.currency}), {len(e.items)} line items", 0.55, unit=e.currency)
        if e.per_person:
            add("per_person", "per person, on average", _money(e.per_person),
                "expenses.per_person (input; members paid different amounts for optional items)", 0.3, unit=e.currency)
    if viewer:
        mine = sum(1 for m in media if m.contributed_by == viewer)
        if mine:
            add("your_media", "photos & videos you shared", mine, f"count(approved media contributed_by = viewer)", 0.9)
        in_it = sum(1 for m in media if viewer in m.tagged_user_ids)
        if in_it:
            add("you_in", "memories you're tagged in", in_it, "count(approved media tagging the viewer)", 0.85)
    return out


def by_key(stats: list[Stat]) -> dict[str, Stat]:
    return {s.key: s for s in stats}
