"""Nostalgia analysis pipeline: approved inputs -> media analysis -> moments, humor, reality, stats, awards."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

from jump_shared.contracts import ApprovedQuote, ExperienceMemory, GroupChatMessage, MediaContribution

from . import awards as awards_mod
from . import humor, ingest, moments, reality, stats, vision
from .dedupe import cluster_hashes, metadata_bursts
from .models import Approvals
from .util import first_names, trip_tz

log = logging.getLogger("jump.nostalgia")


@dataclass
class Analysis:
    memory: ExperienceMemory
    names: dict[str, str]
    tz: object
    media: list[MediaContribution]
    excluded_media: int
    quotes: list[ApprovedQuote]
    messages: list[GroupChatMessage]
    infos: dict[str, ingest.MediaInfo]
    clusters: list[list[str]]
    cluster_method: Optional[str]
    vision: dict[str, vision.VisionResult]
    moments: list[moments.Moment]
    rows: list[reality.RealityRow]
    funny: list[humor.FunnyCandidate]
    jokes: list[humor.RunningJoke]
    outliers: list[GroupChatMessage]
    contrasts: list[humor.Contrast]
    stats: list[stats.Stat]
    awards: list[awards_mod.AwardCandidate]
    viewer: Optional[str]
    pinned: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    features: list[str] = field(default_factory=list)

    @property
    def media_by_id(self) -> dict[str, MediaContribution]:
        return {m.media_id: m for m in self.media}

    @property
    def moment_by_id(self) -> dict[str, moments.Moment]:
        return {m.media.media_id: m for m in self.moments}


def analyze(memory: ExperienceMemory, viewer: Optional[str] = None, approvals: Optional[Approvals] = None,
            use_vision: bool = True) -> Analysis:
    approvals = approvals or Approvals()
    removed = set(approvals.removed_media_ids)
    names = first_names(memory)
    tz = trip_tz(memory)
    notes: list[str] = []
    features: list[str] = []

    # Privacy gate: only approved media / quotes; vetoed quotes also veto their source message.
    media = [m for m in memory.media if m.approved_for_recap and m.media_id not in removed]
    excluded = len(memory.media) - len(media)
    quotes = [q for q in memory.quotes if q.approved]
    vetoed = {q.source_message_id for q in memory.quotes if not q.approved and q.source_message_id}
    messages = [m for m in memory.chat_messages if m.message_id not in vetoed]
    if excluded:
        notes.append(f"{excluded} media item(s) not approved for the recap were excluded.")

    # Multimodal analysis (EXIF, dHash, colors, ffprobe/keyframes).
    infos = ingest.analyze_media(media)
    features.append("media ingest (EXIF, dHash, dominant colors)")
    if any(m.kind == "video" for m in media):
        features.append("video probe + keyframes (ffmpeg)" if ingest.ffmpeg_available() else "video: ffmpeg missing")
    # EXIF timestamps fill gaps (never override what the group entered).
    for m in media:
        info = infos.get(m.media_id)
        if info and info.exif_time and m.captured_at is None:
            t = info.exif_time
            if t.tzinfo is None and tz is not None:
                t = t.replace(tzinfo=tz)
            media = [x if x.media_id != m.media_id else x.model_copy(update={"captured_at": t}) for x in media]
    bad = [f"{i.media_id}: {i.note or i.status}" for i in infos.values() if i.status in ("missing", "error",
                                                                                         "forbidden", "unsupported")]
    if bad:
        notes.append(f"{len(bad)} media item(s) could not be read and were skipped.")

    # Near-duplicates: pixel hashes first, metadata bursts for the rest.
    hashes = {mid: i.dhash for mid, i in infos.items() if i.dhash is not None}
    clusters = cluster_hashes(hashes)
    method_parts = []
    if hashes:
        method_parts.append(f"dHash Hamming<=6 on {len(hashes)} image(s)")
    no_pixels = {m.media_id for m in media if m.media_id not in hashes}
    bursts = metadata_bursts([m for m in media if m.media_id in no_pixels])
    if bursts:
        clusters += bursts
        method_parts.append(f"metadata (same moment within 5 min, same tagged people) on {len(no_pixels)} item(s)")
    cluster_method = "; ".join(method_parts) or None

    # Optional vision captions (prioritize favorites and most-reacted).
    order = [m.media_id for m in sorted(media, key=lambda m: (-m.is_favorite, -len(m.reactions)))]
    vis: dict[str, vision.VisionResult] = {}
    if use_vision:
        vis, vnotes = vision.describe(infos, order)
        notes.extend(vnotes)
        if vis:
            features.append("Claude vision captions")

    rows = reality.align(memory.planned_itinerary, memory.actual_itinerary, messages, tz)
    quote_msg_ids = {q.source_message_id for q in quotes if q.source_message_id}
    moms = moments.rank(memory, media, clusters, rows, [q.said_at for q in quotes],
                        {k: v.tags for k, v in vis.items()}, viewer)
    excl = {memory.origin_message.message_id} if memory.origin_message else set()
    contrasts = humor.contrast_lines(memory, rows, tz)
    funny = humor.funniest(messages, media, quote_msg_ids, rows, excl,
                           {c.message.message_id for c in contrasts if c.message})
    jokes = humor.running_jokes(memory, messages, media,
                                [(q.quote_id, q.speaker_id, q.said_at, q.text, q.source_message_id) for q in quotes], tz)
    outliers, _thr = humor.reaction_outliers(messages)
    st = stats.compute(memory, media, messages, tz, viewer)
    aw = awards_mod.compute(memory, media, messages, quotes, rows, names, tz)
    removed_awards = set(approvals.removed_award_ids)
    aw = [a for a in aw if a.award.award_id not in removed_awards]
    features += ["moment ranking", "humor + running jokes", "expectations vs reality", "evidence-backed stats",
                 "rule-based awards"]
    return Analysis(memory=memory, names=names, tz=tz, media=media, excluded_media=excluded, quotes=quotes,
                    messages=messages, infos=infos, clusters=clusters, cluster_method=cluster_method, vision=vis,
                    moments=moms, rows=rows, funny=funny, jokes=jokes, outliers=outliers, contrasts=contrasts,
                    stats=st, awards=aw, viewer=viewer, pinned=[p for p in approvals.pinned_media_ids
                                                                 if p in {m.media_id for m in media}],
                    notes=notes, features=features)
