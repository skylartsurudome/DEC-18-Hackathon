"""Memorable-moment ranking. Meaning over pixels: no penalty for blur or low resolution.

score = 0.30 reactions_norm + 0.20 favorite + 0.15 people_norm + 0.15 emotion + 0.10 uniqueness + 0.10 narrative
(+0.05 when the viewer is tagged in or contributed the item: personalization that never hides others).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Optional

from jump_shared.contracts import ExperienceMemory, MediaContribution

from .reality import RealityRow
from .util import content_tokens

WEIGHTS = {"reactions": 0.30, "favorite": 0.20, "people": 0.15, "emotion": 0.15, "uniqueness": 0.10,
           "narrative": 0.10}
VIEWER_BOOST = 0.05

EMOTIONS = {
    "laughing": re.compile(r"\b(laugh\w*|lol|haha\w*|funny|won|vs)\b|😂|🤣", re.I),
    "together": re.compile(r"\b(group|everyone|crew|together|all of us|squad|team)\b", re.I),
    "celebration": re.compile(r"\b(made it|cheers|finally|party|celebrat\w*|first chair|won)\b|🎉", re.I),
    "awe": re.compile(r"\b(sunrise|sunset|view|overlook|powder|stars?|bay|lake|summit|peak|bluebird)\b", re.I),
}
VISION_EMOTION = {"laughing": "laughing", "together": "together", "celebration": "celebration", "party": "celebration",
                  "awe": "awe", "landscape": "awe", "sunrise": "awe", "sunset": "awe"}


@dataclass
class Moment:
    media: MediaContribution
    score: float
    components: dict[str, float]
    emotions: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    cluster_id: Optional[int] = None
    best_of_cluster: bool = True


def emotions_of(text: str, vision_tags: list[str]) -> list[str]:
    found = {k for k, rx in EMOTIONS.items() if rx.search(text or "")}
    found |= {VISION_EMOTION[t] for t in vision_tags if t in VISION_EMOTION}
    return sorted(found)


def rank(memory: ExperienceMemory, media: list[MediaContribution], clusters: list[list[str]],
         reality_rows: list[RealityRow], quote_times: list, vision_tags: dict[str, list[str]],
         viewer: Optional[str] = None) -> list[Moment]:
    if not media:
        return []
    group = {p.user_id for p in memory.participants} or {u for m in media for u in m.tagged_user_ids}
    gsize = max(1, len(group))
    max_r = max(len(m.reactions) for m in media) or 1
    changed_windows = [(a.start - timedelta(minutes=30), a.end + timedelta(minutes=30))
                       for r in reality_rows if r.status in ("changed", "bonus") for a in r.actual]
    redemption_tokens = set()
    for r in reality_rows:
        if r.note and r.note.startswith("Made it to"):
            redemption_tokens |= content_tokens(r.note)
    cluster_of = {mid: i for i, c in enumerate(clusters) for mid in c}

    def narrative(m: MediaContribution) -> tuple[float, str]:
        if m.captured_at:
            for t in quote_times:
                if t and abs(m.captured_at - t) <= timedelta(minutes=15):
                    return 1.0, "captured right after an approved quote"
            if abs(m.captured_at - memory.start) <= timedelta(hours=6) and len(set(m.tagged_user_ids) & group) >= gsize:
                return 1.0, "the arrival moment"
            if abs(memory.end - m.captured_at) <= timedelta(hours=6) and len(set(m.tagged_user_ids) & group) >= gsize:
                return 1.0, "the last group moment"
            if any(lo <= m.captured_at <= hi for lo, hi in changed_windows):
                return 0.6, "from a change of plans"
        if m.caption and redemption_tokens and len(content_tokens(m.caption) & redemption_tokens) >= 2:
            return 1.0, "the plan that came back around"
        return 0.0, ""

    pre: list[Moment] = []
    for m in media:
        tags = vision_tags.get(m.media_id, [])
        emo = emotions_of(m.caption or "", tags)
        nar, why = narrative(m)
        comp = {
            "reactions": len(m.reactions) / max_r,
            "favorite": 1.0 if m.is_favorite else 0.0,
            "people": len(set(m.tagged_user_ids) & group) / gsize,
            "emotion": min(1.0, len(emo) / 2),
            "uniqueness": 1.0,
            "narrative": nar,
        }
        reasons = []
        if m.is_favorite:
            reasons.append("pinned as a favorite")
        if comp["people"] >= 0.99:
            reasons.append("everyone is in it")
        if emo:
            reasons.append(", ".join(emo))
        if why:
            reasons.append(why)
        pre.append(Moment(m, 0.0, comp, emo, reasons, cluster_of.get(m.media_id)))

    def total(mo: Moment) -> float:
        s = sum(WEIGHTS[k] * v for k, v in mo.components.items())
        if viewer and (viewer in mo.media.tagged_user_ids or viewer == mo.media.contributed_by):
            s += VIEWER_BOOST
        return round(s, 4)

    # Uniqueness: only the best item of each near-duplicate cluster keeps it.
    for mo in pre:
        mo.score = total(mo)
    for cid in {mo.cluster_id for mo in pre if mo.cluster_id is not None}:
        members = sorted([mo for mo in pre if mo.cluster_id == cid],
                         key=lambda mo: (-mo.score, -mo.components["emotion"], mo.media.media_id))
        for mo in members[1:]:
            mo.components["uniqueness"] = 0.0
            mo.best_of_cluster = False
            mo.score = total(mo)
    pre.sort(key=lambda mo: (-mo.score, mo.media.captured_at or memory.start, mo.media.media_id))
    return pre
