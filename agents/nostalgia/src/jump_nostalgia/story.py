"""Story planner: candidate slides with eligibility + strength, fixed narrative order, pacing, palettes, copy.

Order: Opening -> How it started -> Made it out -> Numbers -> Funniest -> Quote -> Awards -> Expectations vs Reality
-> Highlight reel -> Friendship -> Next adventure. Slides without evidence are dropped (and reported). When
``max_slides`` is smaller than the eligible set, the weakest middle slides go first; Opening and Next adventure stay.
All copy is templated from the analysis; no number appears that is not in a stat or the input.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from jump_shared.contracts import ApprovedQuote, Evidence, Palette, RecapStat
from jump_shared.ids import stable_id

from . import awards as awards_mod
from . import palette as pal
from .engine import Analysis
from .models import NostalgiaSlide, RealityRowOut
from .reality import row_text
from .util import fmt_day, fmt_time, join_names, local, short

ORDER = ["opening", "how_it_started", "made_it_out", "numbers", "funniest_moment", "quote", "awards",
         "expectations_vs_reality", "highlight_reel", "friendship", "next_adventure"]
EVENT_NOUNS = ["hackathon", "wedding", "season", "semester", "festival", "retreat", "reunion", "tour", "camp",
               "weekend", "summer", "road trip", "concert"]
POSITIVE = re.compile(r"\b(best|love|favorite|miss|again|next|forever|grateful|thank)\b", re.I)
PERSON_COLORS = ["#FF5A36", "#FFB020", "#5EF2B5", "#7CC4FF", "#B8A9FF", "#FF8FC7", "#F4E04D", "#9BE15D"]
REACTION_EMOJI_ORDER = ["😂", "🔥", "❤️", "💀", "🎉", "😭", "😍"]


@dataclass
class Candidate:
    kind: str
    strength: float
    slide: Optional[NostalgiaSlide] = None
    reason: str = ""
    main_media: Optional[str] = None
    extra: dict = field(default_factory=dict)


def _emoji_summary(reactions) -> str:
    counts: dict[str, int] = {}
    for r in reactions:
        counts[r.emoji] = counts.get(r.emoji, 0) + 1
    if not counts:
        return ""
    top = max(counts.items(), key=lambda kv: (kv[1], -REACTION_EMOJI_ORDER.index(kv[0]) if kv[0] in
                                              REACTION_EMOJI_ORDER else -99))
    return f"{top[1]} {top[0]}"


def experience_noun(a: Analysis) -> str:
    t = (a.memory.title + " " + (a.memory.destination.name or "")).lower()
    for n in EVENT_NOUNS:
        if n in t:
            return n
    nights = (local(a.memory.end, a.tz).date() - local(a.memory.start, a.tz).date()).days
    return "trip" if nights >= 1 else "day"


def date_span(a: Analysis) -> str:
    s, e = local(a.memory.start, a.tz), local(a.memory.end, a.tz)
    if s.date() == e.date():
        return f"{s:%b} {s.day}, {s.year}"
    if (s.year, s.month) == (e.year, e.month):
        return f"{s:%b} {s.day}–{e.day}, {e.year}"
    if s.year == e.year:
        return f"{s:%b} {s.day} – {e:%b} {e.day}, {e.year}"
    return f"{s:%b} {s.day}, {s.year} – {e:%b} {e.day}, {e.year}"


def _duration(kind: str, text_len: int, a: Analysis, media_ids: list[str], n_items: int = 0) -> int:
    base = 4200 + min(2800, text_len * 30)
    if kind == "numbers":
        base = 4500 + 700 * n_items
    if kind in ("awards", "expectations_vs_reality"):
        base = 4000 + 1500 * n_items
        return int(min(10_000, base))
    if kind == "highlight_reel":
        total = 0.0
        for mid in media_ids:
            m = a.media_by_id.get(mid)
            total += min(12.0, (m.duration_s or 4.0)) if m and m.kind == "video" else 2.2
        return int(min(12_000, max(5_000, total * 1000)))
    vids = [a.media_by_id[mid] for mid in media_ids[:1] if mid in a.media_by_id and a.media_by_id[mid].kind == "video"]
    if vids and vids[0].duration_s:
        return int(min(12_000, max(base, vids[0].duration_s * 1000)))
    return int(min(7_000, max(4_000, base)))


def _group_photos(a: Analysis, ratio: float = 0.8) -> list[str]:
    group = {p.user_id for p in a.memory.participants}
    if not group:
        return []
    return [m.media.media_id for m in a.moments
            if m.media.kind in ("photo", "video") and len(set(m.media.tagged_user_ids) & group) >= ratio * len(group)]


def plan(a: Analysis, max_slides: int = 12) -> tuple[list[NostalgiaSlide], list[str]]:
    mem, names = a.memory, a.names
    mom = a.moment_by_id
    cands: list[Candidate] = []
    dropped: list[str] = []
    used_main: set[str] = set()
    stat_by_key = {s.key: s for s in a.stats}
    best_moments = [m for m in a.moments if m.best_of_cluster]

    def ev_msg(m, weight=1.0) -> Evidence:
        return Evidence(source_type="chat_message", source_id=m.message_id, quote=m.text, timestamp=m.sent_at,
                        weight=weight)

    def ev_media(mid: str) -> Evidence:
        return Evidence(source_type="media", source_id=mid)

    def mk(kind: str, title: str, **kw) -> NostalgiaSlide:
        return NostalgiaSlide(slide_id=stable_id("slide", mem.experience_id, kind), order=0, kind=kind, title=title,
                              **kw)

    group_photos = [mid for mid in _group_photos(a) if a.media_by_id[mid].kind == "photo"]
    # How it started reveals the arrival (earliest group photo); Made it out shows the final group photo;
    # Friendship gets a pinned favorite, else the warmest remaining shot with at least half the group.
    by_time = sorted(group_photos, key=lambda mid: a.media_by_id[mid].captured_at or mem.start)
    arrival = by_time[0] if by_time else None
    finale = next((mid for mid in reversed(by_time) if mom[mid].best_of_cluster and mid != arrival), None) or arrival
    taken = {arrival, finale}
    friendship_pick = next((p for p in a.pinned if a.media_by_id[p].kind == "photo"), None) or next(
        (mid for mid in _group_photos(a, 0.5) if mid not in taken and mom[mid].best_of_cluster
         and a.media_by_id[mid].kind == "photo"), None) or finale

    # Funniest: computed early so the opening/cover does not steal its media.
    funny = a.funny[0] if a.funny else None
    # Small groups can't pile up reactions: 2 is enough with 4 or fewer people.
    min_reacts = 3 if len(mem.participants) >= 5 else 2
    funny_ok = funny is not None and len(funny.message.reactions) >= min_reacts and funny.score >= 0.4
    funny_media = [mid for mid in (funny.linked_media if funny_ok else []) if mid in mom]
    funny_media.sort(key=lambda mid: -mom[mid].score)
    reserved = {x for x in [arrival, finale, friendship_pick] if x} | set(funny_media[:1])

    # 1. Opening
    cover = next((m.media.media_id for m in best_moments if m.media.media_id not in reserved
                  and m.media.kind == "photo"), None) or (best_moments[0].media.media_id if best_moments else None)
    dn = mem.destination.name.strip()
    place = dn if (len(dn.split()) <= 3 and not re.search(r"[,()]", dn)) or not mem.destination.region \
        else mem.destination.region
    noun = experience_noun(a)
    people = [names[p.user_id] for p in mem.participants if p.user_id in names]
    title = f"Your {place} {noun}, remembered." if noun not in ("day",) else f"Your day at {place}, remembered."
    if a.viewer and a.viewer in names:
        title = f"{names[a.viewer]}, your {place} {noun}, remembered."
    opening = mk("opening", title, kicker=mem.title, subtitle=f"{date_span(a)} · {join_names(people)}",
                 media_ids=[cover] if cover else [], layout="cover",
                 evidence=[ev_media(cover)] if cover else [])
    cands.append(Candidate("opening", 1.0, opening, main_media=cover))
    if cover:
        used_main.add(cover)

    # 2. How it started
    om = mem.origin_message
    if om:
        reveal = arrival or cover
        sl = mk("how_it_started", f"“{om.text}”", kicker="How it started",
                subtitle=f"{names.get(om.sender_id, 'Someone')} · {fmt_day(local(om.sent_at, a.tz), mem.start.year)}, "
                         f"{fmt_time(local(om.sent_at, a.tz))}",
                caption=f"How it's going: {mem.title}", media_ids=[reveal] if reveal else [], layout="chat-reveal",
                evidence=[ev_msg(om)])
        cands.append(Candidate("how_it_started", 0.95, sl, main_media=reveal))
        if reveal:
            used_main.add(reveal)
    else:
        dropped.append("how_it_started: dropped (no origin message)")

    # 3. Made it out of the group chat
    lead = stat_by_key.get("idea_to_trip") or stat_by_key.get("ask_to_trip")
    if lead:
        stats_here = [s.stat for s in [stat_by_key.get("idea_to_trip"), stat_by_key.get("ask_to_trip")] if s]
        first_what = "the first idea" if lead.key == "idea_to_trip" else "the first message"
        sl = mk("made_it_out", "You made it out of the group chat.", kicker="Made it out",
                subtitle=f"{lead.stat.value} days from {first_what} to the {noun}.",
                body=f"“{om.text}”" if om else None,
                caption=a.media_by_id[finale].caption if finale else None,
                media_ids=[finale] if finale else [], stats=stats_here, layout="split",
                evidence=([ev_msg(om)] if om else []) + ([ev_media(finale)] if finale else []))
        cands.append(Candidate("made_it_out", 0.97, sl, main_media=finale))
        if finale:
            used_main.add(finale)
    else:
        dropped.append("made_it_out: dropped (no planning start or origin timestamp)")

    # 4. Numbers
    skip = {"idea_to_trip", "ask_to_trip", "nights", "per_person", "video_seconds"}
    pool = sorted([s for s in a.stats if s.key not in skip], key=lambda s: -s.strength)
    nums = pool[:6]
    if len(nums) >= 3:
        sl = mk("numbers", "By the numbers", kicker="The numbers", stats=[s.stat for s in nums], layout="big-numbers",
                evidence=[Evidence(source_type="computed", source_id=s.key, quote=s.stat.derived_from) for s in nums])
        cands.append(Candidate("numbers", 0.8, sl, extra={"n": len(nums)}))
    else:
        dropped.append("numbers: dropped (fewer than 3 supported stats)")

    # 5. Funniest moment
    if funny_ok:
        msg = funny.message
        contrast = next((c for c in a.contrasts if c.message and c.message.message_id == msg.message_id), None)
        title = contrast.line if contrast else f"“{msg.text}”"
        main = funny_media[0] if funny_media else None
        ev = [ev_msg(msg)] + ([ev_media(main)] if main else [])
        if contrast:
            ev.append(Evidence(source_type="itinerary", source_id=contrast.row.planned.activity_id,
                               quote=f"planned: {contrast.row.planned.name} {fmt_time(local(contrast.row.planned.start, a.tz))}"))
            ev += [Evidence(source_type="computed", source_id=k, quote=v) for k, v in contrast.facts.items()]
        sl = mk("funniest_moment", title, kicker="Funniest moment",
                subtitle=f"{names.get(msg.sender_id, 'Someone')} · {fmt_day(local(msg.sent_at, a.tz))}, "
                         f"{fmt_time(local(msg.sent_at, a.tz))} · {_emoji_summary(msg.reactions)}",
                body=f"“{msg.text}”" if contrast else None,
                caption=a.media_by_id[main].caption if main else None,
                media_ids=[main] if main else [], layout="media-caption", evidence=ev)
        cands.append(Candidate("funniest_moment", 0.9, sl, main_media=main))
        if main:
            used_main.add(main)
    else:
        dropped.append(f"funniest_moment: dropped (no message with >= {min_reacts} reactions and humor signals)")

    # 6. Quote of the trip (distinct from the funniest message)
    msg_by_id = {m.message_id: m for m in a.messages}
    funny_id = funny.message.message_id if funny_ok else None

    def qscore(q: ApprovedQuote) -> tuple:
        src = msg_by_id.get(q.source_message_id or "")
        n = len(src.reactions) if src else 0
        return (n, -abs(len(q.text) - 40), q.quote_id)

    qpool = [q for q in a.quotes if q.source_message_id != funny_id or len(a.quotes) == 1]
    if qpool:
        q = max(qpool, key=qscore)
        src = msg_by_id.get(q.source_message_id or "")
        sub = names.get(q.speaker_id, "")
        if q.said_at:
            sub += f" · {fmt_day(local(q.said_at, a.tz))}"
        sl = mk("quote", "Quote of the trip" if noun == "trip" else f"Quote of the {noun}", kicker="Quote of the trip",
                quote=q, subtitle=sub, caption=q.context, layout="oversized-quote",
                evidence=[ev_msg(src)] if src else [Evidence(source_type="chat_message", source_id=q.quote_id, quote=q.text)])
        cands.append(Candidate("quote", 0.75 + 0.02 * qscore(q)[0], sl))
    else:
        dropped.append("quote: dropped (no approved quotes)")

    # 7. Awards
    chosen = awards_mod.select(a.awards)
    if chosen:
        sub = f"{len(chosen)} award{'s' * (len(chosen) != 1)}, all backed by receipts."
        if a.viewer:
            mine = [w.title for w in chosen if w.recipient_id == a.viewer]
            if mine:
                sub = f"Yours: {join_names(mine)}."
        sl = mk("awards", "The awards", kicker="Group awards", subtitle=sub, awards=chosen, layout="flip-cards",
                evidence=[e for w in chosen for e in w.evidence[:2]])
        cands.append(Candidate("awards", 0.85, sl, extra={"n": len(chosen)}))
    else:
        dropped.append("awards: dropped (no award met its evidence threshold)")

    # 8. Expectations vs reality
    interesting = [r for r in a.rows if r.status != "happened" or r.note]
    if mem.planned_itinerary and mem.actual_itinerary and interesting:
        out_rows = []
        for r in a.rows:
            p, act = row_text(r, names)
            out_rows.append(RealityRowOut(
                status=r.status, planned=p if r.planned else None,
                planned_time=f"{fmt_day(local(r.planned.start, a.tz))}, {fmt_time(local(r.planned.start, a.tz))}" if r.planned else None,
                actual=act, actual_time=(f"{fmt_day(local(r.actual[0].start, a.tz))}, "
                                         f"{fmt_time(local(r.actual[0].start, a.tz))}") if r.actual else None,
                note=r.note))
        counts = {k: sum(1 for r in a.rows if r.status == k) for k in ("happened", "changed", "skipped", "bonus")}
        planned_n = len(mem.planned_itinerary)
        parts = [f"{planned_n} plans"]
        if counts["happened"]:
            parts.append(f"{counts['happened']} happened")
        if counts["changed"]:
            parts.append(f"{counts['changed']} changed")
        if counts["skipped"]:
            parts.append(f"{counts['skipped']} slept through" if any(r.nobody for r in a.rows if r.status == "skipped")
                         else f"{counts['skipped']} skipped")
        if counts["bonus"]:
            parts.append(f"{counts['bonus']} unplanned bonus")
        sl = mk("expectations_vs_reality", "Expectations vs reality", kicker="The plan vs what happened",
                subtitle=". ".join(parts) + ".", rows=out_rows, layout="two-columns",
                evidence=[Evidence(source_type="itinerary", source_id=r.planned.activity_id) for r in interesting
                          if r.planned][:6])
        cands.append(Candidate("expectations_vs_reality", 0.7 + 0.05 * len(interesting), sl,
                               extra={"n": min(len(out_rows), 6)}))
    else:
        dropped.append("expectations_vs_reality: dropped (needs planned + actual itineraries with a difference)")

    # 9. Highlight reel
    reel_pool = [m for m in best_moments if m.media.media_id not in used_main and m.media.media_id != friendship_pick]
    pinned_first = [mom[p] for p in a.pinned if p in mom and mom[p] in reel_pool]
    reel = pinned_first + [m for m in reel_pool if m not in pinned_first]
    if len(reel) < 3:  # small sets: reuse featured moments (never the cover) rather than drop the reel
        reel += [m for m in best_moments if m not in reel and m.media.media_id != cover][: 3 - len(reel)]
    reel = sorted(reel[:6], key=lambda m: (m.media.kind != "video", -m.score))
    if len(reel) >= 3:
        ids = [m.media.media_id for m in reel]
        sl = mk("highlight_reel", "The highlight reel", kicker="Highlights",
                subtitle=f"The {len(ids)} moments the group loved most.", media_ids=ids, layout="reel",
                evidence=[ev_media(i) for i in ids])
        cands.append(Candidate("highlight_reel", 0.78, sl, main_media=ids[0]))
    else:
        dropped.append("highlight_reel: dropped (fewer than 3 distinct approved moments)")

    # 10. Friendship
    trip_msgs = sorted([m for m in a.messages if m.sent_at >= mem.start], key=lambda m: m.sent_at)
    closer = next((m for m in reversed(trip_msgs) if len(m.reactions) >= min_reacts and POSITIVE.search(m.text)), None)
    if friendship_pick or closer:
        title = f"“{closer.text}”" if closer else "Same group chat. Brand new memories."
        body = None
        if mem.user_memories:
            body = "Also remembered: " + "; ".join(short(u, 70) for u in mem.user_memories[:2]) + "."
        sl = mk("friendship", title, kicker="The friendship", media_ids=[friendship_pick] if friendship_pick else [],
                subtitle=(f"{names.get(closer.sender_id, 'Someone')} · {_emoji_summary(closer.reactions)}"
                          if closer else None),
                body=body, caption=a.media_by_id[friendship_pick].caption if friendship_pick else None,
                layout="warm-photo", pinned=bool(friendship_pick and friendship_pick in a.pinned),
                evidence=([ev_msg(closer)] if closer else []) + ([ev_media(friendship_pick)] if friendship_pick else []))
        cands.append(Candidate("friendship", 0.88, sl, main_media=friendship_pick))
    else:
        dropped.append("friendship: dropped (no group photo or closing message)")

    # 11. Next adventure
    nxt_msg = next((m for m in a.messages if re.search(
        r"where are we going next|next trip|do this again|(where|what)( to|'s)? next|next (year|summer|time)|"
        r"\b\w+ next\?+", m.text, re.I)), None)
    sl = mk("next_adventure", "Where are we going next?", kicker="The next adventure",
            subtitle=(f"{names.get(nxt_msg.sender_id, 'Someone')} already asked: “{short(nxt_msg.text, 50)}”" if nxt_msg else
                      "Same group. New plan."),
            body="Plan the next one", layout="cta", evidence=[ev_msg(nxt_msg)] if nxt_msg else [])
    cands.append(Candidate("next_adventure", 1.0, sl))

    # Fit max_slides: drop the weakest middle slides first.
    limit = max(2, max_slides)
    middle = [c for c in cands if c.kind not in ("opening", "next_adventure")]
    while len(middle) + 2 > limit:
        weakest = min(middle, key=lambda c: c.strength)
        middle.remove(weakest)
        dropped.append(f"{weakest.kind}: dropped (max_slides={max_slides})")
    keep = {id(c) for c in middle} | {id(cands[0]), id(cands[-1])}
    final = sorted([c for c in cands if id(c) in keep], key=lambda c: ORDER.index(c.kind))

    slides: list[NostalgiaSlide] = []
    for i, c in enumerate(final):
        s = c.slide
        colors = a.infos[c.main_media].colors if c.main_media and c.main_media in a.infos else []
        p = pal.best_palette(colors, i) if colors else _brand_palette(c.kind, i)
        text_len = len(s.title) + len(s.subtitle or "") + len(s.body or "")
        s = s.model_copy(update={"order": i, "palette": p,
                                 "duration_ms": _duration(c.kind, text_len, a, s.media_ids, c.extra.get("n", 0))})
        slides.append(s)
    report = [f"{c.kind}: kept (strength {c.strength:.2f})" for c in final] + dropped
    return slides, report


def _brand_palette(kind: str, i: int) -> Palette:
    m = {"numbers": 1, "quote": 0, "awards": 2, "expectations_vs_reality": 4, "next_adventure": 1, "made_it_out": 0}
    return pal.FALLBACKS[m.get(kind, i % len(pal.FALLBACKS))]


def person_colors(a: Analysis) -> dict[str, str]:
    return {p.user_id: PERSON_COLORS[i % len(PERSON_COLORS)] for i, p in enumerate(a.memory.participants)}


def stat_for(a: Analysis, key: str) -> Optional[RecapStat]:
    s = next((s for s in a.stats if s.key == key), None)
    return s.stat if s else None
