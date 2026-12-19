"""Nostalgia core: the entry points used by agent.py, the REST API, the conductor and tests.

``run(inp: NostalgiaInput) -> ExperienceRecap`` (returns a ``NostalgiaRecap``, a subclass with optional extras).
"""

from __future__ import annotations

import os
import re
from typing import Optional

from jump_shared import fixtures as fx
from jump_shared.contracts import ExperienceRecap, NostalgiaInput, Provenance, SourceRef
from jump_shared.ids import stable_id

from . import VERSION
from . import approvals as approvals_mod
from . import art as art_mod
from .engine import Analysis, analyze
from .models import EngineReport, NostalgiaRecap, NostalgiaRequest, RecapMedia, RecapPerson
from .story import person_colors, plan


def _use_vision() -> bool:
    return os.getenv("NOSTALGIA_VISION", "auto").lower() not in {"0", "false", "no", "off"}


def build(inp: NostalgiaInput) -> tuple[NostalgiaRecap, Analysis]:
    approvals = getattr(inp, "approvals", None)
    a = analyze(inp.memory, viewer=inp.viewer_user_id, approvals=approvals, use_vision=_use_vision())
    slides, slide_report = plan(a, inp.max_slides)
    m = inp.memory
    assets = art_mod.load()
    winter = art_mod.is_winter(m)
    for s in slides:
        s.background_art = art_mod.background_for(s.kind, assets, winter)
    badges = art_mod.badges_for([w.award_id for s in slides for w in s.awards], assets)
    used_art = any(s.background_art for s in slides) or bool(badges)
    colors = person_colors(a)
    mom = a.moment_by_id
    media_out = []
    for x in a.media:
        info = a.infos.get(x.media_id)
        v = a.vision.get(x.media_id)
        media_out.append(RecapMedia(
            media_id=x.media_id, kind=x.kind, uri=x.uri, caption=x.caption, contributed_by=x.contributed_by,
            tagged_user_ids=x.tagged_user_ids, captured_at=x.captured_at.isoformat() if x.captured_at else None,
            duration_s=x.duration_s or (info.duration_s if info else None), is_demo_placeholder=x.is_demo_placeholder,
            is_favorite=x.is_favorite, moment_score=mom[x.media_id].score if x.media_id in mom else None,
            vision_caption=v.caption if v else None, colors=info.colors[:4] if info else []))
    placeholders = sum(1 for x in a.media if x.is_demo_placeholder)
    is_sample = m.provenance.mode != "live" or placeholders > 0
    mode = m.provenance.mode
    if mode == "live" and placeholders:
        mode = "mixed"
    sources = [SourceRef(name="experience memory input", kind="fixture" if m.provenance.mode == "mock" else "user",
                         is_mock=m.provenance.mode == "mock"),
               SourceRef(name="nostalgia engine (deterministic analysis)", kind="computed")]
    if a.vision:
        sources.append(SourceRef(name="Claude vision captions", kind="llm"))
    if used_art:
        sources.append(SourceRef(name="Runware generative art (AI-generated, stylized, cached; decoration only)",
                                 kind="api", url="https://runware.ai"))
    notes = []
    if m.provenance.mode != "live":
        notes.append("Sample experience: fictional people, illustrative prices, placeholder media.")
    elif placeholders:
        notes.append(f"{placeholders} placeholder media item(s) are labeled as samples.")
    notes += a.notes
    if used_art:
        notes.append(f"Backgrounds and award badges are {art_mod.LABEL}: stylized decoration with no people, "
                     "never a stand-in for a contributed photo.")
    notes.append("Every stat carries derived_from; awards and humor lines are generated only from approved evidence.")
    report = EngineReport(
        approved_media=len(a.media), excluded_media=a.excluded_media,
        analyzed_media=sum(1 for i in a.infos.values() if i.status in ("ok", "placeholder")),
        placeholder_media=placeholders,
        skipped_media=[f"{i.media_id}: {i.note or i.status}" for i in a.infos.values()
                       if i.status in ("missing", "error", "forbidden", "unsupported", "remote")],
        near_duplicate_clusters=a.clusters, cluster_method=a.cluster_method,
        running_jokes=[f"“{j.phrase}” x{j.occurrences} ({len(j.speakers)} people, {j.reactions} reactions)"
                       for j in a.jokes[:5]],
        reaction_outliers=[o.message_id for o in a.outliers],
        funniest_ranking=[f"{c.message.message_id}: {c.score:.2f} ({'; '.join(c.reasons)})" for c in a.funny[:4]],
        candidate_slides=slide_report, features=a.features)
    recap = NostalgiaRecap(
        recap_id=stable_id("recap", m.experience_id, inp.viewer_user_id or ""),
        experience_id=m.experience_id, group_id=m.group_id, title=m.title, slides=slides, visibility="private",
        provenance=Provenance(mode=mode, generated_by=f"nostalgia@{VERSION}", sources=sources, notes=notes),
        media=media_out,
        people=[RecapPerson(user_id=p.user_id, name=a.names[p.user_id], color=colors[p.user_id])
                for p in m.participants],
        viewer_user_id=inp.viewer_user_id, is_sample=is_sample, report=report, award_badges=badges)
    recap = approvals_mod.apply(recap, approvals)
    return recap, a


def run(inp: NostalgiaInput) -> ExperienceRecap:
    return build(inp)[0]


def run_payload(payload: dict) -> ExperienceRecap:
    inp = NostalgiaRequest.model_validate(payload)
    return run(inp)


def demo_input(viewer_user_id: Optional[str] = None) -> NostalgiaInput:
    """The shared Tahoe sample input (fictional people, illustrative prices, placeholder media)."""
    return NostalgiaInput(memory=fx.completed_trip(), viewer_user_id=viewer_user_id)


_DATE_STAT = ("start date", "experience.start")


def _scrub_times(recap: NostalgiaRecap, timeline_known: bool, trip_known: bool) -> None:
    """Remove every date/duration claim the pasted text can't support."""
    for s in recap.slides:
        if not trip_known:
            s.stats = [st for st in s.stats if not any(k in st.derived_from for k in _DATE_STAT)]
            if s.kind == "opening" and s.subtitle and " · " in s.subtitle:
                s.subtitle = s.subtitle.split(" · ", 1)[1]
        if not timeline_known and s.kind in ("how_it_started", "funniest_moment", "quote", "friendship") \
                and s.subtitle and " · " in s.subtitle:
            parts = s.subtitle.split(" · ")
            s.subtitle = " · ".join(p for p in parts if not any(ch.isdigit() for ch in p) or "😂" in p or "❤" in p)
        if not trip_known:
            for w in s.awards:
                w.reason = re.sub(r"\s*\d+ days? later, everyone was there\.", " And then everyone actually went.",
                                  w.reason)
    recap.slides = [s for s in recap.slides if s.kind != "numbers" or len(s.stats) >= 2]
    for i, s in enumerate(recap.slides):
        s.order = i


def run_pasted(text: str, viewer_user_id: Optional[str] = None, max_slides: int = 12, approvals=None):
    """A recap built from a pasted group chat (+ optional notes). Returns (recap, parsed)."""
    from . import paste

    parsed = paste.parse(text)
    viewer = viewer_user_id if viewer_user_id in {p.user_id for p in parsed.memory.participants} else None
    recap, _ = build(NostalgiaRequest(memory=parsed.memory, viewer_user_id=viewer, max_slides=max_slides,
                                      approvals=approvals))
    _scrub_times(recap, parsed.timeline_known, parsed.trip_known)
    recap.provenance.notes = parsed.notes + recap.provenance.notes
    return recap, parsed


def run_paste_payload(payload: dict) -> ExperienceRecap:
    """Structured/REST entry for contract ``NostalgiaChatPaste``."""
    from .models import PastedChatRequest

    req = PastedChatRequest.model_validate(payload)
    return run_pasted(req.text, req.viewer_user_id, req.max_slides, req.approvals)[0]


def summarize(result: ExperienceRecap) -> str:
    from .chat import render_recap

    return render_recap(result)


async def handle_chat(text: str) -> str:
    """ASI:One chat entry point (free text intents or a NostalgiaInput JSON object)."""
    from .chat import respond

    return respond(text)
