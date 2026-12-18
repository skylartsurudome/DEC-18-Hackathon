"""BASELINE Nostalgia engine: evidence-backed recap slides from an ExperienceMemory.

Created by the lead session so the pipeline works on day one. The Nostalgia
owner session replaces/extends it (multimodal pipeline, humor detection,
expectations-vs-reality, highlight reel, polished story UI and exports).
Keep the signature ``run(inp: NostalgiaInput) -> ExperienceRecap``.

Rule: every stat carries ``derived_from``; nothing is invented.
"""

from __future__ import annotations

from collections import Counter

from jump_shared.contracts import (
    Evidence, ExperienceRecap, NostalgiaInput, Palette, Provenance, RecapAward, RecapSlide, RecapStat, SourceRef,
)
from jump_shared.ids import stable_id

from . import VERSION

PALETTES = [Palette(background="#0B0B10", foreground="#FFFFFF", accent="#FF5A36"),
            Palette(background="#FF5A36", foreground="#0B0B10", accent="#FFFFFF"),
            Palette(background="#1E1B4B", foreground="#FFFFFF", accent="#A78BFA")]


def run(inp: NostalgiaInput) -> ExperienceRecap:
    m = inp.memory
    names = {p.user_id: p.display_name.split()[0] for p in m.participants}
    media = [x for x in m.media if x.approved_for_recap]
    slides: list[RecapSlide] = []

    def add(kind, title, **kw):
        slides.append(RecapSlide(slide_id=stable_id("slide", m.experience_id, kind, len(slides)), order=len(slides),
                                 kind=kind, title=title, palette=PALETTES[len(slides) % len(PALETTES)], **kw))

    cover = max(media, key=lambda x: (x.is_favorite, len(x.tagged_user_ids), len(x.reactions)), default=None)
    add("opening", f"Your {m.destination.region or m.destination.name} trip, remembered.",
        subtitle=f"{m.start:%b %-d}–{m.end:%-d} · {len(m.participants)} friends",
        media_ids=[cover.media_id] if cover else [])
    if m.origin_message:
        add("how_it_started", f"\u201c{m.origin_message.text}\u201d",
            subtitle=f"{names.get(m.origin_message.sender_id, 'Someone')}, {m.origin_message.sent_at:%b %-d}",
            evidence=[Evidence(source_type="chat_message", source_id=m.origin_message.message_id)])
    if m.planning_started_at:
        days = (m.start - m.planning_started_at).days
        add("made_it_out", "You made it out of the group chat.",
            subtitle=f"{days} days from the first TikTok to the trip.",
            stats=[RecapStat(label="days from idea to trip", value=str(days),
                             derived_from="experience.start - planning_started_at")])
    nights = (m.end.date() - m.start.date()).days
    stats = [RecapStat(label="nights together", value=str(nights), derived_from="end.date - start.date"),
             RecapStat(label="photos & videos", value=str(len(media)), derived_from="count(approved media)"),
             RecapStat(label="group messages", value=str(len(m.chat_messages)), derived_from="count(approved trip messages)")]
    if m.miles_traveled:
        stats.append(RecapStat(label="miles", value=f"{m.miles_traveled:.0f}", derived_from="miles_traveled input"))
    add("numbers", "By the numbers", stats=stats)
    if m.chat_messages:
        top = max(m.chat_messages, key=lambda x: len(x.reactions))
        add("funniest_moment", top.text, subtitle=f"{len(top.reactions)} reactions",
            evidence=[Evidence(source_type="chat_message", source_id=top.message_id)])
    quote = max((q for q in m.quotes if q.approved), key=lambda q: len(q.text), default=None)
    if quote:
        add("quote", "Quote of the trip", quote=quote, subtitle=names.get(quote.speaker_id))
    contrib = Counter(x.contributed_by for x in media)
    if contrib:
        uid, n = contrib.most_common(1)[0]
        add("awards", "The awards", awards=[RecapAward(award_id="award_photographer", title="The Designated Photographer",
                                                        recipient_id=uid, reason=f"Contributed {n} of {len(media)} photos and videos.")])
    group_shot = [x for x in media if len(x.tagged_user_ids) == len(m.participants)]
    if group_shot:
        add("friendship", "Same time next year?", media_ids=[group_shot[-1].media_id])
    add("next_adventure", "Where are we going next?")
    return ExperienceRecap(
        recap_id=stable_id("recap", m.experience_id), experience_id=m.experience_id, group_id=m.group_id,
        title=m.title, slides=slides[: inp.max_slides], visibility="private",
        provenance=Provenance(mode=m.provenance.mode, generated_by=f"nostalgia-baseline@{VERSION}",
                              sources=[SourceRef(name="experience memory input", kind="user")],
                              notes=["Baseline recap engine; replace with the full Nostalgia engine."]),
    )
