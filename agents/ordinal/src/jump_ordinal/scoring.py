"""Window feasibility scoring and plain-language explanations (code, not an LLM, owns the numbers).

score = 0.45 attendance + 0.15 protected_ok + 0.10 sleep_ok + 0.10 preference_fit + 0.10 buffer_ok + 0.10 reliability

* attendance = available / participants, hard zero below ``min_participants``
* protected_ok = 1 - share of participants excluded by protected study time
* sleep_ok = share of available people who depart and get home while awake
* preference_fit = 0.4 personal preferences + 0.3 duration fit + 0.3 usable time (vs the best variant of that date range)
* buffer_ok = mean comfort of the gap between each person's last commitment and leaving
* reliability penalizes overlaps with flexible events, re-planned study time and unknown calendars
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

from . import privacy
from .candidates import Candidate
from .personal import WindowSpec
from .timegrid import fmt_dt, fmt_time

WEIGHTS = {"attendance": 0.45, "protected_ok": 0.15, "sleep_ok": 0.10, "preference_fit": 0.10,
           "buffer_ok": 0.10, "reliability": 0.10}


def display_name(user_id: str) -> str:
    base = user_id[4:] if user_id.startswith("usr_") else user_id
    return base.replace("_", " ").strip().title() or user_id


@dataclass
class Scored:
    cand: Candidate
    available: list[str]
    unavailable: list[tuple[str, str]]      # (user_id, public reason)
    components: dict[str, float]
    score: float
    confidence: float
    usable_hours: float
    nights: int
    unknown: list[str] = field(default_factory=list)
    flexible: list[str] = field(default_factory=list)
    replanned: list[str] = field(default_factory=list)
    round: int = 1

    @property
    def meets_min(self) -> bool:
        return self.components["attendance"] > 0


def _nights_fit(nights: int, preferred: Optional[int], lo: Optional[int], hi: Optional[int]) -> float:
    if preferred is None:
        return 1.0 if (lo is None or nights >= lo) and (hi is None or nights <= hi) else 0.5
    diff = abs(nights - preferred)
    return 1.0 if diff == 0 else 0.6 if diff == 1 else 0.3


def family_days(a: date, b: date) -> list[str]:
    """Dates in [a, b] that most people spend with family (Thanksgiving, Christmas Eve/Day)."""
    out = []
    for y in range(a.year, b.year + 1):
        thanks = _thanksgiving(y)
        for d, name in ((thanks, "Thanksgiving"), (date(y, 12, 24), "Christmas Eve"), (date(y, 12, 25), "Christmas")):
            if a <= d <= b:
                out.append(name)
    return out


def _thanksgiving(y: int) -> date:
    first = date(y, 11, 1)
    return first + timedelta(days=(3 - first.weekday()) % 7 + 21)


def score_window(cand: Candidate, votes: dict[str, dict], participants: list[str], min_participants: int,
                 spec: WindowSpec, preferred_nights: Optional[int], best_usable: float, round_: int = 1) -> Scored:
    n = max(1, len(participants))
    available, unavailable, unknown, flexible, replanned = [], [], [], [], []
    sleep, buf, pref, n_est = [], [], [], 0
    for uid in participants:
        v = votes.get(uid)
        if v is None:
            unknown.append(uid)
            available.append(uid)
            continue
        if not v.get("has_data", True):
            unknown.append(uid)
        if v["action"] == "accept":
            available.append(uid)
            sleep.append(1.0 if v.get("sleep_ok", True) else 0.0)
            buf.append(float(v.get("buffer_score", 1.0)))
            pref.append(float(v.get("pref_score", 1.0)))
            n_est += int(v.get("estimated_workloads", 0))
            if v.get("flexible_overlap"):
                flexible.append(uid)
            if v.get("replanned"):
                replanned.append(uid)
        else:
            unavailable.append((uid, v.get("public_reason") or "busy"))
    att = len(available) / n if len(available) >= max(1, min_participants) else 0.0
    protected_excluded = sum(1 for _, r in unavailable if r == privacy.PROTECTED_STUDY)
    mean = lambda xs, d=1.0: sum(xs) / len(xs) if xs else d  # noqa: E731
    travel_h = spec.travel_minutes / 60
    usable = (cand.end - cand.start).total_seconds() / 3600 - (travel_h if spec.kind == "trip" else 0)
    nights = (cand.end.date() - cand.start.date()).days
    if spec.kind == "trip":
        dur_fit = _nights_fit(nights, preferred_nights, spec.min_nights, spec.max_nights)
        usable_fit = max(0.0, min(1.0, 1 - (best_usable - usable) / 24))
    else:
        dur_fit = 1.0
        usable_fit = 1.0 if not spec.max_hours else max(0.0, min(1.0, usable / spec.max_hours))
    family = family_days(cand.start.date(), cand.end.date())
    if family:  # soft cost: most people have family plans; still allowed, just ranked lower
        pref = [p * 0.5 for p in pref] or [0.5]
    comps = {
        "attendance": att,
        "protected_ok": 1 - protected_excluded / n,
        "sleep_ok": mean(sleep),
        "preference_fit": 0.4 * mean(pref) + 0.3 * dur_fit + 0.3 * usable_fit,
        "buffer_ok": mean(buf),
        "reliability": max(0.0, 1 - 0.25 * len(flexible) / n - 0.25 * len(replanned) / n - 0.5 * len(unknown) / n),
    }
    score = sum(WEIGHTS[k] * v for k, v in comps.items())
    confidence = max(0.3, min(0.95, 0.92 - 0.03 * n_est - 0.3 * len(unknown) / n))
    return Scored(cand=cand, available=available, unavailable=unavailable,
                  components={k: round(v, 3) for k, v in comps.items()}, score=round(min(1.0, score), 3),
                  confidence=round(confidence, 2), usable_hours=round(usable, 1), nights=nights, unknown=unknown,
                  flexible=flexible, replanned=replanned, round=round_)


def explain(s: Scored, n_participants: int, spec: WindowSpec, rank: int) -> str:
    when = f"{fmt_dt(s.cand.start)} to {fmt_dt(s.cand.end)}"
    if s.unavailable:
        who = f"{len(s.available)} of {n_participants} can come"
    elif s.unknown:
        who = f"no known conflicts for all {n_participants}"
    else:
        who = f"all {n_participants} are free"
    parts = [who]
    if not s.unavailable or all(r != privacy.PROTECTED_STUDY for _, r in s.unavailable):
        parts.append("no one's protected study time is touched")
    if s.replanned:
        parts.append(f"study time for {_names(s.replanned)} still fits before their deadlines")
    if spec.kind == "trip":
        parts.append(f"{s.nights} night{'s' if s.nights != 1 else ''}, about {s.usable_hours:g} h on site")
        home = s.cand.end + timedelta(minutes=spec.travel_minutes)
        parts.append(f"everyone home by {fmt_time(home)}")
    if s.flexible:
        parts.append(f"{_names(s.flexible)} would skip a flexible commitment")
    fam = family_days(s.cand.start.date(), s.cand.end.date())
    if fam:
        parts.append(f"overlaps {' and '.join(fam)} (family plans likely, ranked lower)")
    if s.unknown:
        parts.append(f"{_names(s.unknown)} {'has' if len(s.unknown) == 1 else 'have'} no calendar connected (assumed free, unconfirmed)")
    missing = "; ".join(f"{display_name(u)}: {r}" for u, r in s.unavailable)
    lead = "Strongest option" if rank == 1 else "Option"
    body = ", ".join(parts)
    text = f"{lead}: {when}. " + body[:1].upper() + body[1:] + "."
    if missing:
        text += f" Missing: {missing}."
    return text


def _names(uids: list[str]) -> str:
    names = [display_name(u) for u in uids]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def describe_shift(orig: Candidate, new_start: datetime, new_end: datetime) -> str:
    """'leave Sat Jan 9 at 4:00 PM instead of Fri Jan 8 at 2:00 PM' / 'come back ... instead of ...'."""
    bits = []
    if new_start != orig.start:
        same_day = new_start.date() == orig.start.date()
        bits.append(f"leave at {fmt_time(new_start)} instead of {fmt_time(orig.start)}" if same_day else
                    f"leave {fmt_dt(new_start)} instead of {fmt_dt(orig.start)}")
    if new_end != orig.end:
        same_day = new_end.date() == orig.end.date()
        bits.append(f"come back at {fmt_time(new_end)} instead of {fmt_time(orig.end)}" if same_day else
                    f"come back {fmt_dt(new_end)} instead of {fmt_dt(orig.end)}")
    return " and ".join(bits)


def names(uids: list[str]) -> str:
    return _names(uids)
