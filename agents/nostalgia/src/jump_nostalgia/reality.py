"""Expectations vs reality: align the planned itinerary with what actually happened.

Each planned slot is classified as:
  * ``happened``  same category and overlapping time (with a duration delta note when it ran long/short)
  * ``changed``   something else happened in that time window (or the same activity moved to another time)
  * ``skipped``   the matching actual slot has zero duration / a skip marker, or nothing matches at all
Unmatched actual slots are ``bonus``. Copy is generated only from these classifications plus supporting
messages found near the slot (e.g. a message within 3 hours after a skipped early-morning slot).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from jump_shared.contracts import ActivitySlot, GroupChatMessage

from .util import content_tokens, fmt_day, fmt_duration, fmt_time, local, overlap_seconds

SKIP_MARKERS = re.compile(r"\b(overslept|over-slept|cancel(?:l)?ed|skipped|missed|didn'?t happen|called off|"
                          r"rained out|closed)\b", re.I)
NOBODY_MARKERS = re.compile(r"\b(everyone overslept|nobody|no one|zero survivors|all overslept)\b", re.I)


@dataclass
class RealityRow:
    status: str  # happened | changed | skipped | bonus
    planned: Optional[ActivitySlot]
    actual: list[ActivitySlot] = field(default_factory=list)
    note: Optional[str] = None
    supporting: list[GroupChatMessage] = field(default_factory=list)
    nobody: bool = False  # evidence that nobody did the planned thing
    duration_delta: Optional[timedelta] = None

    @property
    def key_time(self) -> datetime:
        if self.planned:
            return self.planned.start
        return self.actual[0].start


def _dur(s: ActivitySlot) -> timedelta:
    return s.end - s.start


def _is_skip(s: ActivitySlot) -> bool:
    return _dur(s).total_seconds() <= 0 or bool(SKIP_MARKERS.search(s.name))


def _disjoint_participants(slots: list[ActivitySlot]) -> bool:
    seen: set[str] = set()
    for s in slots:
        p = set(s.participants)
        if not p or p & seen:
            return False
        seen |= p
    return True


def align(planned: list[ActivitySlot], actual: list[ActivitySlot],
          messages: list[GroupChatMessage], tz=None) -> list[RealityRow]:
    planned = sorted(planned, key=lambda s: s.start)
    actual = sorted(actual, key=lambda s: s.start)
    used: set[str] = set()
    rows: list[RealityRow] = []

    def free(pred) -> list[ActivitySlot]:
        return [a for a in actual if a.activity_id not in used and pred(a)]

    for p in planned:
        same_overlap = free(lambda a: a.category == p.category and overlap_seconds(p.start, p.end, a.start, a.end) > 0)
        if same_overlap:
            a = max(same_overlap, key=lambda a: overlap_seconds(p.start, p.end, a.start, a.end))
            used.add(a.activity_id)
            if _is_skip(a):
                rows.append(RealityRow("skipped", p, [a], nobody=bool(NOBODY_MARKERS.search(a.name))))
            else:
                delta = _dur(a) - _dur(p)
                row = RealityRow("happened", p, [a], duration_delta=delta)
                if abs(delta) >= timedelta(minutes=30) and _dur(p).total_seconds() > 0:
                    row.note = f"Planned {fmt_duration(_dur(p))}. Took {fmt_duration(_dur(a))}."
                rows.append(row)
            continue
        other_overlap = free(lambda a: overlap_seconds(p.start, p.end, a.start, a.end) > 0 and not _is_skip(a))
        if other_overlap:
            other_overlap.sort(key=lambda a: -overlap_seconds(p.start, p.end, a.start, a.end))
            chosen = [other_overlap[0]]
            # A group that split up: several parallel actual slots with disjoint participants.
            parallel = [a for a in other_overlap[1:] if overlap_seconds(chosen[0].start, chosen[0].end, a.start, a.end) > 0]
            if parallel and _disjoint_participants(chosen + parallel):
                chosen += parallel
            used.update(a.activity_id for a in chosen)
            rows.append(RealityRow("changed", p, sorted(chosen, key=lambda a: a.start)))
            continue
        moved = free(lambda a: a.category == p.category and not _is_skip(a))
        if moved:
            a = min(moved, key=lambda a: abs((a.start - p.start).total_seconds()))
            used.add(a.activity_id)
            if local(a.start, tz).date() == local(p.start, tz).date():
                shift = int((a.start - p.start).total_seconds() // 60)
                note = (f"Started {fmt_duration(timedelta(minutes=abs(shift)))} {'late' if shift > 0 else 'early'}."
                        if abs(shift) >= 10 else None)
                rows.append(RealityRow("happened", p, [a], note=note))
            else:
                rows.append(RealityRow("changed", p, [a], note=f"Moved to {fmt_day(local(a.start, tz))}."))
            continue
        rows.append(RealityRow("skipped", p, []))

    for a in actual:
        if a.activity_id not in used:
            rows.append(RealityRow("bonus", None, [a]))

    # Supporting messages: within [start - 1h, start + 3h] of the planned slot (or the actual slot for bonus rows).
    for r in rows:
        anchor = r.planned or r.actual[0]
        lo, hi = anchor.start - timedelta(hours=1), max(anchor.start + timedelta(hours=3), anchor.end + timedelta(hours=1))
        r.supporting = sorted([m for m in messages if lo <= m.sent_at <= hi], key=lambda m: -len(m.reactions))
        if r.status == "skipped" and not r.nobody:
            r.nobody = any(NOBODY_MARKERS.search(m.text) for m in r.supporting)

    # Redemption: a skipped plan whose place shows up in a later actual slot ("Emerald Bay ... after all").
    for r in rows:
        if r.status != "skipped" or not r.planned:
            continue
        ptoks = content_tokens(r.planned.name)
        for other in rows:
            for a in other.actual:
                if a.start > r.planned.start and len(ptoks & content_tokens(a.name)) >= 2 and not _is_skip(a):
                    shared = [w for w in r.planned.name.split() if w.lower().strip(".,") in
                              {t for t in ptoks & content_tokens(a.name)}]
                    place = " ".join(shared[:3]) or a.name
                    r.note = f"Made it to {place} after all: {fmt_day(local(a.start, tz))}, {fmt_time(local(a.start, tz))}."
                    break
            if r.note:
                break
    return sorted(rows, key=lambda r: r.key_time)


def row_text(r: RealityRow, names: dict[str, str]) -> tuple[str, str]:
    """(planned label, reality label) for UI and chat."""
    planned = r.planned.name if r.planned else "Not on the plan"
    if r.status == "skipped":
        reality = r.actual[0].name if r.actual else "Didn't happen"
    else:
        parts = []
        for a in r.actual:
            label = a.name
            if a.participants and not re.search(r"\(.*\)", a.name):
                label += f" ({', '.join(names.get(u, u) for u in a.participants)})"
            parts.append(label)
        reality = " + ".join(parts)
    return planned, reality
