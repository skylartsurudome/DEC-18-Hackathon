"""Rule-based group awards. Each award needs evidence and a threshold; otherwise it is omitted.

Awards are affectionate and positive only (no "worst", no negative traits), always removable.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

from jump_shared.contracts import (ApprovedQuote, Evidence, ExperienceMemory, GroupChatMessage, MediaContribution,
                                   RecapAward)

from .humor import eta_delta
from .reality import RealityRow
from .util import content_tokens, fmt_duration, fmt_time, local, short

FOOD_WORDS = re.compile(r"\b(chili|cook\w*|chef|served|dinner|breakfast|pancakes?|snacks?|grill\w*|bak\w*|soup|tacos?|"
                        r"pasta|brunch|recipe|kitchen)\b", re.I)
DRIVE_WORDS = re.compile(r"\b(drove|driver|driving|behind the wheel|took the wheel)\b", re.I)
MUSIC_WORDS = re.compile(r"\b(playlist|aux|dj|song|spotify|music)\b", re.I)
PLAN_CHANGE_WORDS = re.compile(r"\b(plan change|plan b|change of plans|new plan|pivot|best plan|instead)\b", re.I)


@dataclass
class AwardCandidate:
    award: RecapAward
    strength: float


def _possessive_owner(text: str, names: dict[str, str]) -> Optional[str]:
    for uid, n in names.items():
        if re.search(rf"\b{re.escape(n)}'s\b", text):
            return uid
    return None


def compute(memory: ExperienceMemory, media: list[MediaContribution], messages: list[GroupChatMessage],
            quotes: list[ApprovedQuote], rows: list[RealityRow], names: dict[str, str], tz=None) -> list[AwardCandidate]:
    out: list[AwardCandidate] = []

    def add(key: str, title: str, uid: str, reason: str, ev: list[Evidence], strength: float) -> None:
        if uid not in names:
            return
        out.append(AwardCandidate(RecapAward(award_id=f"award_{key}", title=title, recipient_id=uid, reason=reason,
                                             evidence=ev, removable=True), strength))

    # Designated Photographer: strict maximum of contributed media and >= 25% share.
    if media:
        c = Counter(m.contributed_by for m in media)
        (top, n), *rest = c.most_common() + [("", 0)]
        runner = rest[0][1] if rest else 0
        if n > runner and n >= 3 and n / len(media) >= 0.25:
            add("photographer", "The Designated Photographer", top,
                f"Shared {n} of the {len(media)} photos and videos. Most of this recap exists because of them.",
                [Evidence(source_type="media", source_id=m.media_id) for m in media if m.contributed_by == top][:6],
                0.9 + n / len(media) / 10)

    # Human Alarm Clock: first message on early mornings (before 8 AM local) during the trip.
    trip_msgs = sorted([m for m in messages if memory.start - timedelta(hours=2) <= m.sent_at <= memory.end],
                       key=lambda m: m.sent_at)
    early: dict[str, list[GroupChatMessage]] = {}
    seen_days = set()
    for m in trip_msgs:
        lt = local(m.sent_at, tz)
        if lt.date() in seen_days:
            continue
        seen_days.add(lt.date())
        if 4 <= lt.hour < 8:
            early.setdefault(m.sender_id, []).append(m)
    if early:
        uid, msgs = max(early.items(), key=lambda kv: (len(kv[1]), -kv[1][0].sent_at.timestamp()))
        first = msgs[0]
        add("alarm", "The Human Alarm Clock", uid,
            f"First one awake: “{short(first.text, 60)}” at {fmt_time(local(first.sent_at, tz))}.",
            [Evidence(source_type="chat_message", source_id=m.message_id, quote=m.text, timestamp=m.sent_at)
             for m in msgs], 0.7)

    # Head Chef: food they made, from the actual itinerary ("Sam's chili"), their messages or their media captions.
    chef_ev: dict[str, list[Evidence]] = {}
    for a in memory.actual_itinerary:
        if FOOD_WORDS.search(a.name):
            owner = _possessive_owner(a.name, names)
            if owner:
                chef_ev.setdefault(owner, []).append(Evidence(source_type="itinerary", source_id=a.activity_id))
    for m in messages:
        if FOOD_WORDS.search(m.text) and re.search(r"\b(served|made|cooked|cooking|chef)\b", m.text, re.I):
            chef_ev.setdefault(m.sender_id, []).append(Evidence(source_type="chat_message", source_id=m.message_id,
                                                                quote=m.text, timestamp=m.sent_at))
    if chef_ev:
        uid, ev = max(chef_ev.items(), key=lambda kv: len(kv[1]))
        if len(ev) >= 2 or any(e.source_type == "itinerary" for e in ev):
            dish = next((FOOD_WORDS.search(e.quote).group(0) for e in ev if e.quote), "dinner").lower()
            fire = max((len(m.reactions) for m in messages if m.sender_id == uid and FOOD_WORDS.search(m.text)), default=0)
            reason = f"Cooked for the group. The {dish} got {fire} reactions." if fire >= 3 else \
                f"Cooked for the group: {dish} night."
            add("chef", "Head Chef", uid, reason, ev, 0.75)

    # Professional Navigator: named as a driver in the itinerary or expense notes.
    drive_ev: dict[str, list[Evidence]] = {}
    for a in memory.actual_itinerary + memory.planned_itinerary:
        if a.category == "travel" and DRIVE_WORDS.search(a.name):
            owner = _possessive_owner(a.name, names) or next((u for u, n in names.items() if n in a.name), None)
            if owner:
                drive_ev.setdefault(owner, []).append(Evidence(source_type="itinerary", source_id=a.activity_id))
    if memory.expenses:
        for i, item in enumerate(memory.expenses.items):
            if DRIVE_WORDS.search(item.label):
                owner = next((u for u, n in names.items() if n in item.label), None)
                if owner:
                    drive_ev.setdefault(owner, []).append(Evidence(source_type="computed", source_id=f"expense[{i}]"))
    if drive_ev:
        uid, ev = max(drive_ev.items(), key=lambda kv: len(kv[1]))
        add("navigator", "Professional Navigator", uid, "Got everyone there (and back).", ev, 0.6)

    # Trip DJ: music messages.
    dj = Counter(m.sender_id for m in messages if MUSIC_WORDS.search(m.text))
    if dj:
        uid, n = dj.most_common(1)[0]
        if n >= 2:
            add("dj", "Trip DJ", uid, f"Ran the aux ({n} music messages).",
                [Evidence(source_type="chat_message", source_id=m.message_id) for m in messages
                 if m.sender_id == uid and MUSIC_WORDS.search(m.text)], 0.5)

    # The Person Who Made It Happen: sender of the origin message.
    if memory.origin_message and memory.origin_message.sender_id in names:
        om = memory.origin_message
        days = (memory.start - om.sent_at).days
        add("made_it_happen", "The Person Who Made It Happen", om.sender_id,
            f"Sent “{short(om.text, 60)}”. {days} days later, everyone was there.",
            [Evidence(source_type="chat_message", source_id=om.message_id, quote=om.text, timestamp=om.sent_at)], 0.85)

    # Most Optimistic Planner: an approved quote promising a time that reality beat.
    travel = [r for r in rows if r.planned and r.planned.category == "travel" and r.actual and r.status == "happened"]
    for q in quotes:
        hours = eta_delta(q.text)
        if not hours or not q.said_at:
            continue
        leg = next((r for r in travel if r.actual[0].start <= q.said_at <= r.actual[0].end + timedelta(hours=1)), None)
        if not leg:
            continue
        actual = leg.actual[0].end - leg.actual[0].start
        if actual.total_seconds() / 3600 >= hours + 0.75:
            add("optimist", "Most Optimistic Planner", q.speaker_id,
                f"“{q.text}”. The drive took {fmt_duration(actual)}.",
                [Evidence(source_type="chat_message", source_id=q.source_message_id or q.quote_id, quote=q.text,
                          timestamp=q.said_at),
                 Evidence(source_type="itinerary", source_id=leg.actual[0].activity_id)], 0.8)
            break

    # Plan B Champion: celebrated a change of plans while it was happening.
    for r in rows:
        if r.status != "changed":
            continue
        for a in r.actual:
            atoks = content_tokens(a.name + " " + a.category) | {a.category[:4]}
            for m in messages:
                if a.start - timedelta(hours=1) <= m.sent_at <= a.end + timedelta(hours=1):
                    mt = content_tokens(m.text)
                    if PLAN_CHANGE_WORDS.search(m.text) or (mt & atoks and re.search(r"\b(best|love|ever)\b", m.text, re.I)):
                        add("plan_b", "Plan B Champion", m.sender_id,
                            f"Turned “{r.planned.name}” into “{a.name}” and called it: "
                            f"“{short(m.text, 60)}”", [Evidence(source_type="chat_message", source_id=m.message_id,
                                                                    quote=m.text, timestamp=m.sent_at),
                                                           Evidence(source_type="itinerary", source_id=a.activity_id)],
                            0.65)
                        break
            if any(c.award.award_id == "award_plan_b" for c in out):
                break
        if any(c.award.award_id == "award_plan_b" for c in out):
            break

    # Group Chat MVP: strict maximum of reactions received on trip messages (>= 5).
    rc = Counter()
    for m in messages:
        rc[m.sender_id] += len(m.reactions)
    if rc:
        ranked = rc.most_common()
        uid, n = ranked[0]
        if n >= 5 and (len(ranked) == 1 or n > ranked[1][1]):
            add("mvp", "Group Chat MVP", uid, f"Collected {n} reactions on trip messages, the most of anyone.",
                [Evidence(source_type="chat_message", source_id=m.message_id) for m in messages if m.sender_id == uid],
                0.55)
    # Chat-only awards (useful when a group shares just its chat): strict maximum, minimum counts, cited messages.
    def strict_top(counter: Counter, minimum: int) -> Optional[tuple[str, int]]:
        ranked = counter.most_common()
        if not ranked or ranked[0][1] < minimum or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
            return None
        return ranked[0]

    def cite(pred) -> list[Evidence]:
        return [Evidence(source_type="chat_message", source_id=m.message_id, quote=m.text[:120])
                for m in messages if pred(m)][:4]

    if len(messages) >= 8:
        sent = Counter(m.sender_id for m in messages)
        top = strict_top(sent, 4)
        if top and top[1] / len(messages) >= 0.3:
            uid, n = top
            add("chat_engine", "The Group Chat Engine", uid, f"Sent {n} of {len(messages)} messages. The chat ran on them.",
                cite(lambda m, u=uid: m.sender_id == u), 0.42)
    is_q = lambda m: m.text.rstrip().endswith("?")  # noqa: E731
    top = strict_top(Counter(m.sender_id for m in messages if is_q(m)), 3)
    if top:
        uid, n = top
        add("questions", "Asked the Real Questions", uid, f"{n} questions, the most of anyone.",
            cite(lambda m, u=uid: m.sender_id == u and is_q(m)), 0.4)
    hype_rx = re.compile(r"(!{2,}|🔥|🙌|🎉|\b(let'?s go+|lfg|yes+s|so (hyped|excited)|can'?t wait)\b)", re.I)
    top = strict_top(Counter(m.sender_id for m in messages if hype_rx.search(m.text)), 3)
    if top:
        uid, n = top
        add("hype", "Chief Hype Officer", uid, f"{n} all-caps-energy messages (“let's go”, 🔥, !!).",
            cite(lambda m, u=uid: m.sender_id == u and bool(hype_rx.search(m.text))), 0.38)

    out.sort(key=lambda c: -c.strength)
    return out


def select(cands: list[AwardCandidate], limit: int = 7, per_person: int = 2) -> list[RecapAward]:
    """Spread the love: at most ``per_person`` awards each, strongest first."""
    chosen: list[RecapAward] = []
    count: Counter = Counter()
    for c in cands:
        if count[c.award.recipient_id] >= per_person:
            continue
        chosen.append(c.award)
        count[c.award.recipient_id] += 1
        if len(chosen) >= limit:
            break
    return chosen
