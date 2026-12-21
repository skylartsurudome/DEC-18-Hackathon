"""Commitment: event card data, one-tap RSVP, honest cost re-split, confirmation + calendar invite.

Rules
* Shared costs (lodging, car rental, gas, parking) are re-split among the people whose status is "in".
  Personal costs (food, lift tickets, activities, transit fares) stay with the person.
* Every displayed number is recomputed from the expense items; nothing is estimated in the UI.
* No fake urgency or social proof: committed_count counts real "in" RSVPs only.
* Nothing is booked or paid here. Confirmation produces a calendar invite and a checklist.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Optional

from jump_shared.contracts import (
    RSVP, AtlasPlan, ConfirmedEvent, EventProposal, ExpenseBreakdown, ExpenseItem, RankedExperience,
)
from jump_shared.ids import stable_id

from .people import display_names

PERSONAL = {"food", "tickets", "activities", "rentals"}


def is_personal(item: ExpenseItem) -> bool:
    return item.category in PERSONAL or "per rider" in item.label


def resplit(base: ExpenseBreakdown, going: list[str]) -> ExpenseBreakdown:
    """Re-split ``base`` (computed for the full invited group) among ``going``."""
    going = [u for u in going]
    gset = set(going)
    items: list[ExpenseItem] = []
    for it in base.items:
        if is_personal(it):
            among = [u for u in it.split_among if u in gset]
            if not among:
                continue
            items.append(it.model_copy(update={"split_among": among, "total": round(it.per_person * len(among), 2)}))
        else:
            among = [u for u in it.split_among if u in gset] or list(going)
            if not among:
                continue
            items.append(it.model_copy(update={"split_among": among,
                                               "per_person": round(it.total / len(among), 2)}))
    per_member = {u: round(sum(i.per_person for i in items if u in i.split_among), 2) for u in going}
    total = round(sum(i.total for i in items), 2)
    return ExpenseBreakdown(currency=base.currency, items=items, total=total,
                            per_person=round(total / len(going), 2) if going else 0.0, per_member=per_member)


def _base_expenses(p: EventProposal) -> ExpenseBreakdown:
    """The full-group breakdown the plan was optimized for (kept in alternatives-independent form)."""
    return p.selected.candidate.expenses


def going(p: EventProposal) -> list[str]:
    order = p.selected.candidate.participants
    ins = {r.user_id for r in p.rsvps if r.status == "in"}
    return [u for u in order if u in ins]


def current_price(p: EventProposal) -> float:
    """Average per-person price among committed people; the full-group estimate when nobody is in yet."""
    g = going(p)
    base = _base_expenses(p)
    return resplit(base, g).per_person if g else base.per_person


def propose(plan: AtlasPlan, label: str = "best_overall", group_id: Optional[str] = None,
            title: Optional[str] = None) -> EventProposal:
    recs = {r.label: r for r in plan.recommendations}
    if not recs:
        raise ValueError("This plan has no feasible recommendation to propose.")
    sel: RankedExperience = recs.get(label) or plan.recommendations[0]
    c = sel.candidate
    lodging = c.accommodation.name if c.accommodation else c.destination.name
    region = c.destination.region or c.destination.name
    eid = stable_id("event", plan.experience_id, c.candidate_id)
    n = len(c.participants)
    return EventProposal(
        event_id=eid, experience_id=plan.experience_id, group_id=group_id or "grp_unknown",
        title=title or f"{region}: {lodging}", cover_image_url=c.accommodation.image_url if c.accommodation else None,
        location=c.accommodation.location if c.accommodation else c.destination, start=c.start, end=c.end,
        selected=sel, alternatives=[r for r in plan.recommendations if r.label != sel.label],
        price_per_person_estimate=c.expenses.per_person,
        rsvps=[RSVP(event_id=eid, user_id=u, status="pending") for u in c.participants],
        committed_count=0, min_participants=max(2, math.ceil(n / 2)), status="proposed")


def apply_rsvp(p: EventProposal, rsvp: RSVP, names: Optional[dict[str, str]] = None) -> tuple[EventProposal, dict]:
    """Record one RSVP; returns the updated proposal and a computed change summary. ``names`` maps user ids to
    display names (real groups); without it, names come from the sample profiles."""
    if rsvp.event_id != p.event_id:
        raise ValueError(f"RSVP is for {rsvp.event_id}, not {p.event_id}.")
    invited = set(p.selected.candidate.participants)
    if rsvp.user_id not in invited:
        raise ValueError(f"{rsvp.user_id} is not invited to this event.")
    before = current_price(p)
    before_n = len(going(p))
    rsvps = [r for r in p.rsvps if r.user_id != rsvp.user_id]
    rsvps.append(rsvp.model_copy(update={"responded_at": rsvp.responded_at or datetime.now(timezone.utc)}))
    order = {u: i for i, u in enumerate(p.selected.candidate.participants)}
    rsvps.sort(key=lambda r: order.get(r.user_id, 99))
    q = p.model_copy(update={"rsvps": rsvps})
    g = going(q)
    after = current_price(q)
    status = q.status
    if status == "confirmed" and rsvp.status == "out":
        status = "proposed"   # a cancellation re-opens the plan; re-plan with the new group
    q = q.model_copy(update={"committed_count": len(g), "price_per_person_estimate": after, "status": status})
    name = (names or {}).get(rsvp.user_id) or display_names([rsvp.user_id])[rsvp.user_id]
    verb = {"in": "is in", "maybe": "is a maybe", "out": "can't make it", "pending": "hasn't answered"}[rsvp.status]
    msg = f"{name} {verb}. {len(g)} committed"
    if before_n and len(g) != before_n:
        d = round(after - before, 2)
        msg += f"; average share {'drops' if d < 0 else 'rises'} ${abs(d):.2f} to ${after:.2f}" \
               f" (shared lodging, car and gas split {len(g)} ways)."
    elif len(g):
        msg += f"; average share ${after:.2f} split among those in."
    else:
        msg += "."
    return q, {"user_id": rsvp.user_id, "status": rsvp.status, "before": round(before, 2), "after": after,
               "delta": round(after - before, 2), "committed": len(g), "message": msg}


def _ics_escape(s: str) -> str:
    s = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", s.replace("\r\n", "\n").replace("\r", "\n"))   # no line injection
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    out, b = [], line.encode()
    while len(b) > 74:
        cut = 74
        while (b[cut] & 0xC0) == 0x80:
            cut -= 1
        out.append(b[:cut].decode())
        b = b" " + b[cut:]
    out.append(b.decode())
    return "\r\n".join(out)


def _utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def responsibilities(p: EventProposal, attendees: list[str], names: Optional[dict[str, str]] = None) -> list[str]:
    c = p.selected.candidate
    names = {**display_names(attendees), **(names or {})}
    out = []
    drivers = [u for u in c.transport.drivers if u in attendees]
    if drivers:
        out.append(f"Driver: {', '.join(names[u] for u in drivers)}")
    roles = ["Groceries run", "Playlist", "Splitwise / expenses", "Board games"]
    others = [u for u in attendees if u not in drivers] or attendees
    for i, role in enumerate(roles):
        if others:
            out.append(f"{role}: {names[others[i % len(others)]]} (suggested, swap freely)")
    return out


def ics(p: EventProposal, attendees: list[str], expenses: ExpenseBreakdown, names: Optional[dict[str, str]] = None,
        price_note: str = "estimated, sample prices", confirmed: bool = True) -> str:
    """Calendar invite for the trip. Real groups pass ``names``, an honest ``price_note`` and whether it's confirmed
    (a trip that isn't confirmed yet goes in as tentative)."""
    c = p.selected.candidate
    names = {**display_names(attendees), **(names or {})}
    who = ", ".join(names[u] for u in attendees) or "nobody has said they're in yet"
    lines = [f"Who: {who}", f"Average share: ${expenses.per_person:.2f} ({price_note})", "", "Itinerary:"]
    for a in c.activities:
        lines.append(f"- {a.start:%a %-I:%M %p}: {a.name}")
    lines += ["", "Nothing has been booked or paid. Each reservation needs someone's explicit approval."]
    now = _utc(datetime.now(timezone.utc))
    ev = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Jump//Atlas//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
          "BEGIN:VEVENT", f"UID:{p.event_id}@jump", f"DTSTAMP:{now}", f"DTSTART:{_utc(c.start)}",
          f"DTEND:{_utc(c.end)}", f"SUMMARY:{_ics_escape(p.title)}",
          f"LOCATION:{_ics_escape(p.location.name)}", f"DESCRIPTION:{_ics_escape(chr(10).join(lines))}",
          f"STATUS:{'CONFIRMED' if confirmed else 'TENTATIVE'}", "END:VEVENT"]
    for a in c.activities:
        if a.category == "travel":
            continue
        ev += ["BEGIN:VEVENT", f"UID:{a.activity_id}@jump", f"DTSTAMP:{now}", f"DTSTART:{_utc(a.start)}",
               f"DTEND:{_utc(a.end)}", f"SUMMARY:{_ics_escape(a.name)}", "END:VEVENT"]
    ev.append("END:VCALENDAR")
    return "\r\n".join(_fold(x) for x in ev) + "\r\n"


def confirm(p: EventProposal) -> ConfirmedEvent:
    g = going(p)
    if len(g) < p.min_participants:
        raise ValueError(f"Needs at least {p.min_participants} people in to confirm; {len(g)} so far.")
    exp = resplit(_base_expenses(p), g)
    plan = p.selected.model_copy(update={"candidate": p.selected.candidate.model_copy(update={"expenses": exp})})
    return ConfirmedEvent(event_id=p.event_id, experience_id=p.experience_id, group_id=p.group_id, title=p.title,
                          plan=plan, attendees=g, expenses=exp, confirmed_at=datetime.now(timezone.utc),
                          calendar_ics=ics(p, g, exp))
