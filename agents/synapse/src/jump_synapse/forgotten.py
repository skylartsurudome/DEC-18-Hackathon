"""Forgotten plans and plan history: respectful, computed from evidence only.

A plan (destination) is *forgotten* when it was mentioned on >= 3 distinct days by >= 2 people
and never followed by a commitment within 21 days. It is *resurfacing* when mentioned in the
last 30 days. The plan the group is acting on right now is never flagged.

An *abandoned attempt* is a timed proposal ("tahoe in november??") that got no commitment
within 21 days: it explains why this time Synapse turns talk into a concrete brief.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from .extract import Extraction


@dataclass
class PlanCluster:
    name: str
    mentions: int
    days: int
    people: list[str]
    first: datetime
    last: datetime
    committed: bool
    resurfacing: bool
    source_ids: list[str]


def clusters(ex: Extraction, now: datetime) -> list[PlanCluster]:
    by_dest = defaultdict(list)
    for dest, uid, sid, at, _stype, _q in ex.destination_mentions:
        by_dest[dest].append((at, uid, sid))
    # a commitment without a place name ("I'm in") belongs to the destination being discussed
    commit_times = []
    topic: set[str] = set()
    for m in sorted(ex.messages, key=lambda x: x.sent_at):
        if m.destinations:
            topic = set(m.destinations)
        if m.commit:
            commit_times.append((m.sent_at, set(m.destinations) or set(topic)))
    out = []
    for dest, rows in by_dest.items():
        rows.sort()
        days = {r[0].date() for r in rows}
        people = sorted({r[1] for r in rows})
        committed = False
        for at, _uid, _sid in rows:
            for ct, dests in commit_times:
                if at <= ct <= at + timedelta(days=21) and dest in dests:
                    committed = True
        out.append(PlanCluster(name=dest, mentions=len(rows), days=len(days), people=people, first=rows[0][0],
                               last=rows[-1][0], committed=committed,
                               resurfacing=(now - rows[-1][0]) <= timedelta(days=30),
                               source_ids=sorted({r[2] for r in rows})))
    out.sort(key=lambda c: (-c.mentions, c.name))
    return out


def forgotten_plans(ex: Extraction, now: datetime, current: Optional[str],
                    names: dict[str, str]) -> list[tuple[PlanCluster, str]]:
    out = []
    for c in clusters(ex, now):
        if c.name == current or c.committed or c.days < 3 or len(c.people) < 2:
            continue
        since = c.first.strftime("%b %-d")
        who = len(c.people)
        text = (f"{c.name} has come up {c.mentions} times on {c.days} different days since {since} "
                f"({who} people brought it up) but never turned into a plan.")
        if c.resurfacing:
            text += f" It came up again recently ({c.last.strftime('%b %-d')}), so it could be a great next trip."
        out.append((c, text))
    return out


def abandoned_attempts(ex: Extraction, now: datetime) -> list[str]:
    out = []
    msgs = sorted(ex.messages, key=lambda m: m.sent_at)
    for i, m in enumerate(msgs):
        if not (m.destinations and m.timing and m.intent in ("tentative", "strong")):
            continue
        horizon = m.sent_at + timedelta(days=21)
        if horizon > now:
            continue
        later = [x for x in msgs[i + 1:] if x.sent_at <= horizon]
        if any(x.commit for x in later):
            continue
        out.append(f"\"{m.destinations[0]} {m.timing[0]}\" was proposed on {m.sent_at.strftime('%b %-d')} but "
                   f"nobody committed and no date was set, so it fizzled.")
    return out
