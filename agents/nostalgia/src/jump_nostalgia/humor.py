"""Humor and inside jokes, from evidence only.

* Reaction outliers: messages whose reaction count exceeds mean + 1.5 sd.
* Running jokes: normalized 1-4-grams recurring on >= 2 distinct days or from >= 2 speakers, total reactions >= 3,
  across approved messages, media captions and approved quotes.
* Funniest moment: documented score with a deterministic tie-break (see ``FUNNY_WEIGHTS``), never list order.
* Plan-vs-reality contrast lines: built only from a skipped/changed itinerary row plus a supporting message, and
  every number in the line comes from the data.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from jump_shared.contracts import ExperienceMemory, GroupChatMessage, MediaContribution

from .reality import RealityRow
from .util import (HUMOR_MARKERS, LAUGH_EMOJI, STOPWORDS, content_tokens, ngrams, num_word, parse_count, words)

# Funniest-moment score = weighted sum of these components (each in [0, 1]). Ties broken by
# (laugh reactions, linked media count, earlier timestamp, message_id).
# Words too generic to be a running joke on their own.
JOKE_STOP = {"group", "photo", "pic", "made", "day", "time", "trip", "everyone", "first", "one", "more", "done",
             "today", "tonight", "weekend", "chat", "back", "still", "people", "thing"}
FUNNY_WEIGHTS = {"reactions": 0.35, "laugh_share": 0.25, "markers": 0.10, "linked_media": 0.15, "narrative": 0.15}


@dataclass
class FunnyCandidate:
    message: GroupChatMessage
    score: float
    components: dict[str, float]
    linked_media: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


@dataclass
class RunningJoke:
    phrase: str
    occurrences: int
    speakers: list[str]
    days: int
    reactions: int
    source_ids: list[str]


@dataclass
class Contrast:
    line: str
    row: RealityRow
    message: Optional[GroupChatMessage]
    facts: dict[str, str]


def reaction_outliers(messages: list[GroupChatMessage]) -> tuple[list[GroupChatMessage], float]:
    counts = [len(m.reactions) for m in messages]
    if len(counts) < 3:
        return [], float("inf")
    thr = statistics.mean(counts) + 1.5 * statistics.pstdev(counts)
    return [m for m in messages if len(m.reactions) > thr], thr


def linked_media(msg: GroupChatMessage, media: list[MediaContribution], window_min: int = 15) -> list[str]:
    """Approved media captured within ``window_min`` of a message, or sharing a content word with it."""
    mt = content_tokens(msg.text)
    out = []
    for m in media:
        near = m.captured_at is not None and abs(m.captured_at - msg.sent_at) <= timedelta(minutes=window_min)
        overlap = bool(m.caption and mt & content_tokens(m.caption))
        same_day = m.captured_at is not None and abs(m.captured_at - msg.sent_at) <= timedelta(hours=6)
        if near or (overlap and same_day):
            out.append(m.media_id)
    return out


def funniest(messages: list[GroupChatMessage], media: list[MediaContribution], quote_msg_ids: set[str],
             reality_rows: list[RealityRow], exclude_ids: set[str],
             contrast_ids: Optional[set[str]] = None) -> list[FunnyCandidate]:
    pool = [m for m in messages if m.message_id not in exclude_ids]
    if not pool:
        return []
    max_r = max(len(m.reactions) for m in pool) or 1
    contrast_msgs = set(contrast_ids or set())
    out = []
    for m in pool:
        n = len(m.reactions)
        laughs = sum(1 for r in m.reactions if r.emoji in LAUGH_EMOJI)
        lm = linked_media(m, media)
        comp = {
            "reactions": n / max_r,
            "laugh_share": (laughs / n) if n else 0.0,
            "markers": 1.0 if HUMOR_MARKERS.search(m.text) else 0.0,
            "linked_media": 1.0 if lm else 0.0,
            "narrative": min(1.0, 0.5 * (m.message_id in quote_msg_ids) + 0.5 * (m.message_id in contrast_msgs)),
        }
        score = sum(FUNNY_WEIGHTS[k] * v for k, v in comp.items())
        reasons = [f"{n} reactions ({laughs} laughing)"]
        if lm:
            reasons.append(f"linked to {len(lm)} photo/video")
        if m.message_id in quote_msg_ids:
            reasons.append("approved as a quote")
        if m.message_id in contrast_msgs:
            reasons.append("tied to a plan-vs-reality moment")
        out.append(FunnyCandidate(m, round(score, 4), comp, lm, reasons))
    out.sort(key=lambda c: (-c.score, -c.components["laugh_share"], -len(c.linked_media), c.message.sent_at,
                            c.message.message_id))
    return out


def running_jokes(memory: ExperienceMemory, messages: list[GroupChatMessage], media: list[MediaContribution],
                  quote_texts: list[tuple[str, str, Optional[datetime], str, Optional[str]]], tz=None) -> list[RunningJoke]:
    # (source_id, speaker, day, reactions, text)
    docs: list[tuple[str, str, Optional[str], int, str]] = []
    for m in messages:
        docs.append((m.message_id, m.sender_id, m.sent_at.astimezone(tz).date().isoformat() if tz else
                     m.sent_at.date().isoformat(), len(m.reactions), m.text))
    for x in media:
        if x.caption:
            day = x.captured_at.astimezone(tz).date().isoformat() if (x.captured_at and tz) else (
                x.captured_at.date().isoformat() if x.captured_at else None)
            docs.append((x.media_id, x.contributed_by, day, len(x.reactions), x.caption))
    # Approved quotes are covered by their source messages; standalone quotes (no message) count once.
    msg_ids = {m.message_id for m in messages}
    for qid, speaker, said, text, src in quote_texts:
        if src not in msg_ids:
            docs.append((qid, speaker, said.date().isoformat() if said else None, 0, text))
    index: dict[tuple[str, ...], list[tuple[str, str, Optional[str], int]]] = {}
    for sid, speaker, day, reacts, text in docs:
        toks = [w for w in words(re.sub(r"\d+", " ", text))]
        grams = set()
        for g in ngrams(toks, 4):
            if all(t in STOPWORDS or t in JOKE_STOP for t in g) or (len(g) == 1 and (g[0] in STOPWORDS or len(g[0]) < 4)):
                continue
            if g[0] in STOPWORDS or g[-1] in STOPWORDS:
                continue
            grams.add(g)
        for g in grams:
            index.setdefault(g, []).append((sid, speaker, day, reacts))
    jokes = []
    for g, hits in index.items():
        if len({h[0] for h in hits}) < 2:
            continue
        speakers = sorted({h[1] for h in hits})
        days = len({h[2] for h in hits if h[2]})
        reacts = sum(h[3] for h in hits)
        if (days >= 2 or len(speakers) >= 2) and reacts >= 3:
            jokes.append(RunningJoke(" ".join(g), len(hits), speakers, days, reacts, sorted({h[0] for h in hits})))
    # Keep the longest phrase per set of sources (drop "made" when "made it" covers the same messages).
    jokes.sort(key=lambda j: (-len(j.source_ids), -len(j.phrase.split()), -j.reactions, j.phrase))
    kept: list[RunningJoke] = []
    for j in jokes:
        if any(set(j.source_ids) <= set(k.source_ids) and j.phrase in k.phrase for k in kept):
            continue
        kept.append(j)
    return kept[:8]


_COUNT_RE = re.compile(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+"
                       r"(alarms?|snoozes?|tries|attempts|wake-?up calls?)\b", re.I)


_SLEEP_RE = re.compile(r"\b(\d+|zero|one|two|three|four|five)\s+hours?\b(?:\s+of\s+sleep)?", re.I)


def contrast_lines(memory: ExperienceMemory, rows: list[RealityRow], tz=None) -> list[Contrast]:
    """Affectionate plan-vs-reality one-liners, only when every claim is supported."""
    out: list[Contrast] = []
    for r in rows:
        if r.status != "skipped" or not r.planned or not r.supporting:
            continue
        ptoks = content_tokens(r.planned.name + " " + " ".join(a.name for a in r.actual))

        def relevance(m: GroupChatMessage) -> tuple:
            return (bool(_COUNT_RE.search(m.text) or _SLEEP_RE.search(m.text)), len(content_tokens(m.text) & ptoks),
                    m.sent_at >= r.planned.start, len(m.reactions), -m.sent_at.timestamp())

        msg = max(r.supporting, key=relevance)
        sleep_slot = bool(re.search(r"\b(sleep|rest|nap)\b", r.planned.name + " " + r.planned.category, re.I))
        parts: list[str] = []
        facts: dict[str, str] = {}
        if memory.confirmed_at and memory.confirmed_at < r.planned.start:
            weeks = (r.planned.start - memory.confirmed_at).days // 7
            if weeks >= 1:
                parts.append(f"{num_word(weeks, True)} week{'s' if weeks != 1 else ''} of planning.")
                facts["weeks"] = f"({r.planned.start.date()} - confirmed_at {memory.confirmed_at.date()}) // 7 = {weeks}"
        m = _COUNT_RE.search(msg.text)
        sm = _SLEEP_RE.search(msg.text) if sleep_slot else None
        if sm and parse_count(sm.group(1)) is not None:
            n = parse_count(sm.group(1))
            parts.append(f"{num_word(n, True)} hour{'s' if n != 1 else ''} of sleep.")
            facts["sleep"] = f"message {msg.message_id}: '{sm.group(0)}'"
        elif m and parse_count(m.group(1)) is not None:
            n = parse_count(m.group(1))
            noun = m.group(2).lower().rstrip("s")
            parts.append(f"{num_word(n, True)} {noun}{'s' if n != 1 else ''}.")
            facts["count"] = f"message {msg.message_id}: '{m.group(0)}'"
        target = "sunrise" if "sunrise" in r.planned.name.lower() else f"the {r.planned.name.lower()}"
        if sleep_slot:
            if r.nobody and "sleep" not in facts:
                parts.append("Zero people slept.")
                facts["nobody"] = "actual itinerary / message says nobody slept"
        elif r.nobody:
            parts.append(f"Zero people awake for {target}." if r.planned.start.hour < 9 else
                         f"Zero people made it to {target}.")
            facts["nobody"] = "actual itinerary / message says nobody made it"
        else:
            parts.append(f"{target.capitalize()}: skipped.")
        if len(parts) >= 2:
            out.append(Contrast(" ".join(parts), r, msg, facts))
    return out


def eta_delta(text: str) -> Optional[float]:
    """Hours promised in a message like 'ETA 3 hours trust'."""
    m = re.search(r"\b(?:eta|be there in|there in)\D{0,6}(\d+(?:\.\d+)?|" + "|".join(
        ["one", "two", "three", "four", "five", "six"]) + r")\s*(h|hr|hrs|hours?)\b", text, re.I)
    if not m:
        return None
    v = m.group(1)
    return float(v) if v[0].isdigit() else float(parse_count(v) or 0) or None
