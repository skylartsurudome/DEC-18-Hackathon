"""Plain-English group scheduling -> ``OrdinalInput``.

"5 of us want a weekend trip in January. I have a midterm Tue Jan 20; Sam works Sat 9-5; Priya is busy Jan 10-11;
Leo can only do Fri night onward" becomes people, busy blocks, deadlines and a date range. The deterministic engine
then does all the scheduling. Extraction is regex first; an LLM (``jump_shared.llm.get_llm()``) may only fill the same
``Scenario`` object, which is validated and converted by code. Nothing here invents availability: people the message
says nothing about are "no calendar connected" (unknown), never "free".
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Literal, Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from jump_shared.contracts import (
    AcademicWorkload,
    CalendarEvent,
    DateRange,
    DurationSpec,
    OrdinalInput,
    PersonalSchedulingPrefs,
    SchedulingRequest,
)

TZ = "America/Los_Angeles"
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MONTH_RE = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|"
            r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_RE = r"(mon(?:day)?s?|tue(?:s(?:day)?)?s?|wed(?:nesday)?s?|thu(?:r(?:s(?:day)?)?)?s?|fri(?:day)?s?|sat(?:urday)?s?|sun(?:day)?s?)"
PART_OF_DAY = {"morning": time(8), "afternoon": time(12), "evening": time(17), "night": time(18), "noon": time(12)}
NUM = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
       "eleven": 11, "twelve": 12, "a couple": 2, "one": 1, "a": 1, "an": 1}
NOT_NAMES = {"i", "we", "they", "he", "she", "the", "my", "our", "everyone", "nobody", "and", "but", "also", "then",
             "maybe", "please", "can", "could", "find", "when", "what", "plan", "help", "us", "it", "this", "that",
             "next", "in", "on", "for", "with", "hey", "hi", "hello", "ordinal", "jump", "friends", "all", "both",
             "any", "if", "so", "just", "only", "most", "some"} | set(MONTHS) | {
             "january", "february", "march", "april", "june", "july", "august", "september", "october",
             "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
             "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun", "weekend", "tahoe"}


# ---------------------------------------------------------------------------
# The extracted scenario (also the LLM's output schema)
# ---------------------------------------------------------------------------


class Busy(BaseModel):
    person: str = Field(description="Name as written; 'You' for I/me.")
    start: datetime
    end: datetime
    weekly: bool = Field(False, description="Repeats every week inside the search range.")
    kind: Literal["work", "class", "other", "travel"] = "other"
    note: str = Field("", description="What the message said, for the 'what I understood' list (never shared).")


class Deadline(BaseModel):
    person: str
    title: str = Field(description="e.g. 'midterm', 'essay'")
    kind: Literal["exam", "assignment", "project"] = "exam"
    due: datetime
    hours: Optional[float] = Field(None, description="Only if the message states the prep/work hours.")


class Scenario(BaseModel):
    people: list[str] = Field(default_factory=list, description="Named people; 'You' for I/me.")
    group_size: Optional[int] = Field(None, ge=1, le=50)
    kind: Literal["trip", "event"] = "trip"
    nights: Optional[int] = Field(None, ge=1, le=7)
    hours: Optional[float] = Field(None, gt=0, le=12)
    start: Optional[date] = None
    end: Optional[date] = None
    preferred_days: list[str] = Field(default_factory=list)
    busy: list[Busy] = Field(default_factory=list)
    deadlines: list[Deadline] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list, description="Assumptions the reader should see.")
    nights_explicit: bool = Field(False, description="True only if the message states a number of nights.")
    meal: Optional[Literal["breakfast", "lunch", "dinner"]] = Field(None, description="Meal named in the message, if any.")

    @property
    def has_constraints(self) -> bool:
        return bool(self.busy or self.deadlines)


# ---------------------------------------------------------------------------
# Small parsers
# ---------------------------------------------------------------------------


def _resolve_date(month: int, day: int, today: date) -> date:
    """Next occurrence of month/day on or after (today - 7 days)."""
    for y in (today.year, today.year + 1):
        try:
            d = date(y, month, day)
        except ValueError:
            continue
        if d >= today - timedelta(days=7):
            return d
    return date(today.year + 1, month, min(day, 28))


def _day_idx(tok: str) -> int:
    return DAYS.index(tok.lower()[:3])


def _hour(h: str, m: Optional[str], ampm: Optional[str]) -> tuple[int, int, bool]:
    hh, mm = int(h), int(m or 0)
    if ampm:
        a = ampm.lower().startswith("p")
        hh = (hh % 12) + (12 if a else 0)
    return hh, mm, bool(ampm)


TIME_RANGE = re.compile(
    r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a|p)?\s*(?:-|–|to|until|till)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm|a|p)?", re.I)


def parse_time_range(text: str) -> Optional[tuple[time, time]]:
    m = TIME_RANGE.search(text)
    if not m:
        return None
    h1, m1, ex1 = _hour(m.group(1), m.group(2), m.group(3))
    h2, m2, ex2 = _hour(m.group(4), m.group(5), m.group(6))
    if not ex2 and h2 <= 12 and (h2 < h1 or h2 <= 7):
        h2 = (h2 + 12) % 24
    if not ex1 and h1 < 7:
        h1 += 12
    if not (0 <= h1 < 24 and 0 <= h2 < 24):
        return None
    return time(h1, m1), time(h2, m2)


DATE_SPAN = re.compile(
    rf"\b{MONTH_RE}\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*(?:-|–|to|through|thru|until)\s*(?:{MONTH_RE}\.?\s+)?(\d{{1,2}})(?:st|nd|rd|th)?)?\b",
    re.I)
NUM_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:\s*(?:-|–|to)\s*(?:(\d{1,2})/)?(\d{1,2}))?\b")


def parse_dates(text: str, today: date) -> list[tuple[date, date]]:
    """All explicit dates/date spans in text, as inclusive (first, last) pairs."""
    out = []
    for m in DATE_SPAN.finditer(text):
        mon = MONTHS[m.group(1).lower()[:3]]
        first = _resolve_date(mon, int(m.group(2)), today)
        last = first
        if m.group(4):
            mon2 = MONTHS[m.group(3).lower()[:3]] if m.group(3) else mon
            last = _resolve_date(mon2, int(m.group(4)), first)
            if last < first:
                last = first
        out.append((first, last))
    for m in NUM_DATE.finditer(text):
        try:
            first = _resolve_date(int(m.group(1)), int(m.group(2)), today)
            last = first
            if m.group(4):
                last = _resolve_date(int(m.group(3) or m.group(1)), int(m.group(4)), first)
            out.append((first, max(first, last)))
        except (ValueError, KeyError):
            continue
    return out


def _local(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=ZoneInfo(TZ))


# ---------------------------------------------------------------------------
# Clause splitting and person detection
# ---------------------------------------------------------------------------

_NOT_CAP = r"(?!(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\b)"
SPLIT = re.compile(rf"(?:[;\n]+|\.\s+|,\s*(?:and\s+|but\s+|while\s+)?(?={_NOT_CAP}(?:[A-Z]|I\b))|"
                   rf"\s+(?:and|but|while|plus)\s+(?={_NOT_CAP}(?:[A-Z][a-z]+\s+(?:is|has|works|can|can't|cannot|"
                   rf"won't|will|only|must|needs?|'s|has to)|I\s)))")
SUBJECT = re.compile(r"^\s*(?:also\s+|and\s+|but\s+|oh\s+and\s+)?(I|me|my|[A-Z][a-zA-Z'-]+)(?:'s)?\b")


def _person(clause: str) -> Optional[str]:
    m = SUBJECT.match(clause)
    if not m:
        return None
    tok = m.group(1)
    if tok in ("I", "me", "my"):
        return "You"
    if tok.lower() in NOT_NAMES:
        return None
    return tok[:1].upper() + tok[1:]


# ---------------------------------------------------------------------------
# Regex extraction
# ---------------------------------------------------------------------------

EXAM = r"(midterm|final(?: exam)?|exam|test|quiz|mcat|lsat|gre|interview|presentation)"
ASSIGN = r"(paper|essay|project|problem set|pset|lab report|report|assignment|thesis|application|homework|hw)"


def _search_range(t: str, today: date, mentioned: list[tuple[date, date]]) -> tuple[date, date, Optional[str]]:
    tl = t.lower()
    m = re.search(rf"\b(?:between|from)\s+{MONTH_RE}\.?\s+(\d{{1,2}})\w*\s+(?:and|to|-|through|until)\s+(?:{MONTH_RE}\.?\s+)?(\d{{1,2}})", tl)
    if m:
        a = _resolve_date(MONTHS[m.group(1)[:3]], int(m.group(2)), today)
        b = _resolve_date(MONTHS[(m.group(3) or m.group(1))[:3]], int(m.group(4)), a)
        return a, b, None
    m = re.search(rf"\b(?:in|during|for|this|next|over)?\s*(early|mid|late)?\s*-?\s*{MONTH_RE}\b(?!\.?\s*\d)", tl)
    if m and (m.group(1) or re.search(rf"\b(?:in|during|for|this|next|over)\s+(?:early\s+|mid\s*-?\s*|late\s+)?{MONTH_RE}\b", tl)):
        mon = MONTHS[m.group(2)[:3]]
        y = today.year if mon >= today.month else today.year + 1
        last = (date(y + (mon == 12), mon % 12 + 1, 1) - timedelta(days=1)).day
        lo, hi = {"early": (1, 10), "mid": (10, 20), "late": (20, last)}.get(m.group(1) or "", (1, last))
        a = max(date(y, mon, lo), today + timedelta(days=1))
        b = date(y, mon, hi)
        return a, b, None
    if re.search(r"\bnext weekend\b", tl):
        fri = today + timedelta(days=(4 - today.weekday()) % 7 + 7)
        return fri - timedelta(days=1), fri + timedelta(days=3), None
    if re.search(r"\bthis weekend\b", tl):
        fri = today + timedelta(days=(4 - today.weekday()) % 7)
        return max(today, fri - timedelta(days=1)), fri + timedelta(days=3), None
    if re.search(r"\bnext week\b", tl):
        mon = today + timedelta(days=7 - today.weekday())
        return mon, mon + timedelta(days=6), None
    m = re.search(r"\bnext\s+(\d+|two|three|four|five|six)\s+weeks\b", tl)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else NUM[m.group(1)]
        return today + timedelta(days=1), today + timedelta(days=7 * n), None
    if re.search(r"\bnext month\b", tl):
        y, mon = (today.year + (today.month == 12), today.month % 12 + 1)
        return date(y, mon, 1), date(y + (mon == 12), mon % 12 + 1, 1) - timedelta(days=1), None
    if mentioned:  # span the dates the message talks about, padded a little
        a = max(today + timedelta(days=1), min(d for d, _ in mentioned) - timedelta(days=7))
        b = max(e for _, e in mentioned) + timedelta(days=3)
        return a, max(b, a + timedelta(days=14)), "No date range given: searched around the dates you mentioned."
    return today + timedelta(days=1), today + timedelta(days=28), "No date range given: searched the next 4 weeks."


def regex_scenario(text: str, today: Optional[date] = None) -> Scenario:
    today = today or date.today()
    sc = Scenario()
    t = " ".join((text or "").split())
    tl = t.lower()
    mentioned = parse_dates(t, today)

    # shape of the plan
    m = re.search(r"\b(\d+|one|two|three|four|five|a|an|a couple)[- ](?:of )?nights?\b", tl)
    if m:
        sc.nights = int(m.group(1)) if m.group(1).isdigit() else NUM.get(m.group(1), 2)
        sc.nights_explicit = True
    hours_m = re.search(r"\b(\d+(?:\.\d+)?|one|two|three|four|a|an)[- ]?(?:hours?|hrs?)\b(?!\s+of\s+(?:prep|study|studying|work)|\s+(?:prep|studying|left))", tl)
    trip_words = re.search(r"\b(trip|getaway|cabin|ski|skiing|camping|vacation|road ?trip|weekend away|go away|nights?|airbnb|retreat)\b", tl)
    if hours_m and not trip_words and not sc.nights:
        sc.kind = "event"
        v = hours_m.group(1)
        sc.hours = float(v) if v[0].isdigit() else float(NUM.get(v, 2))
    elif trip_words or sc.nights or "weekend" in tl:
        sc.kind = "trip"
        if not sc.nights and "weekend" in tl:
            sc.nights = 2
            sc.preferred_days = ["fri", "sat", "sun"]
    else:
        sc.kind = "event"
        sc.hours = 2.0 if re.search(r"\b(dinner|lunch|study|meet|hang|movie|game|party|call|session)\b", tl) else None
    m = re.search(r"\b(\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(?:of us|people|friends|students|guys|roommates)\b", tl) \
        or re.search(r"\b(?:group|party|team) of\s+(\d+|two|three|four|five|six|seven|eight|nine|ten)\b", tl)
    if m:
        sc.group_size = int(m.group(1)) if m.group(1).isdigit() else NUM[m.group(1)]
        if re.search(rf"\b(?:me|i)\s+and\s+{m.group(1)}\s+(?:friends|people|others|roommates)\b|"
                     rf"\b{m.group(1)}\s+(?:friends|people|others|roommates)\s+and\s+(?:me|i)\b", tl):
            sc.group_size += 1  # "me and 3 friends" = 4 people
    if re.search(r"\b(i|me|my|we|us|our)\b", tl):
        sc.people.append("You")

    mm = re.search(r"\b(breakfast|brunch|lunch|dinner|drinks)\b", tl)
    if mm:
        sc.meal = {"brunch": "lunch", "drinks": "dinner"}.get(mm.group(1), mm.group(1))
    a, b, note = _search_range(t, today, mentioned)
    sc.start, sc.end = a, b
    if note:
        sc.notes.append(note)

    # a list of names: "with Sam, Priya and Leo" / "me, Sam, Priya and Leo"
    m = re.search(r"\b(?:with|me,|me and|friends?:?)\s+((?:[A-Z][a-z]+(?:,\s*|\s+and\s+|\s*&\s*))+[A-Z][a-z]+)", t)
    if m:
        for n in re.split(r",\s*|\s+and\s+|\s*&\s*", m.group(1)):
            if n and n.lower() not in NOT_NAMES and n not in sc.people:
                sc.people.append(n)

    for clause in SPLIT.split(t):
        clause = clause.strip(" ,.")
        if not clause:
            continue
        who = _person(clause)
        if not who:
            continue
        cl = clause.lower()
        found = False
        dates = parse_dates(clause, today)
        tr = parse_time_range(re.sub(DATE_SPAN, " ", clause))

        # deadlines: "I have a midterm Tue Jan 20", "Maya's essay is due Jan 14 at 5pm"
        em = re.search(rf"\b{EXAM}\b", cl)
        am = re.search(rf"\b{ASSIGN}\b", cl)
        if (em or am) and dates:
            d = dates[0][0]
            at = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", cl)
            if at:
                hh, mm, ex = _hour(at.group(1), at.group(2), at.group(3))
                if not ex and hh < 8:
                    hh += 12
                due_t = time(hh % 24, mm)
            else:
                due_t = time(9) if em else time(23, 59)
            kind = "exam" if em else ("project" if am and am.group(1) in ("project", "thesis") else "assignment")
            title = (em or am).group(1)
            hm = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\s+(?:of\s+)?(?:prep|study|studying|work|left)", cl)
            sc.deadlines.append(Deadline(person=who, title=title, kind=kind, due=_local(d, due_t),
                                         hours=float(hm.group(1)) if hm else None))
            wd = re.search(rf"\b{DAY_RE}\b", cl)
            if wd and _day_idx(wd.group(1)) != d.weekday():
                sc.notes.append(f"{d:%b %-d, %Y} is a {d:%A}, not a {DAYS[_day_idx(wd.group(1))].title()}: "
                                f"I used the date.")
            found = True

        # "can only do Fri night onward" / "free only after Fri 6pm" / "can't come until Saturday"
        om = re.search(rf"\b(?:can only (?:do|make it|come|join)|only free|free only|only available|available only|"
                       rf"can't (?:come|make it|join) (?:until|till|before)|not free until|busy until)\s+(?:from\s+|after\s+|on\s+)?"
                       rf"{DAY_RE}(?:\s+(morning|afternoon|evening|night|noon))?(?:\s+(?:at\s+)?(\d{{1,2}})(?::(\d{{2}}))?\s*(am|pm)?)?", cl)
        if om and not found:
            di = _day_idx(om.group(1))
            if om.group(3):
                hh, mm, ex = _hour(om.group(3), om.group(4), om.group(5))
                if not ex and hh < 8:
                    hh += 12
                start_t = time(hh % 24, mm)
            else:
                start_t = PART_OF_DAY.get(om.group(2) or "", time(8) if not om.group(2) else time(18))
            # busy every week from Monday 00:00 until that day/time
            wk0 = sc.start - timedelta(days=sc.start.weekday())
            sc.busy.append(Busy(person=who, start=_local(wk0, time(0)),
                                end=_local(wk0 + timedelta(days=di), start_t), weekly=True, kind="other",
                                note=f"free only from {DAYS[di].title()} {start_t:%-I:%M %p} each week"))
            found = True

        # weekly work/class: "Sam works Sat 9-5", "Maya has class Mondays 10-12"
        wm = re.search(rf"\b(works?|working|shifts?|has (?:a )?(?:class|lab|practice|rehearsal|work)|class(?:es)?|practice)\b.*?\b{DAY_RE}\b", cl) \
            or re.search(rf"\b{DAY_RE}\b.*?\b(works?|work|shift|class|practice)\b", cl)
        if wm and not found and not dates:
            days = sorted({_day_idx(x) for x in re.findall(rf"\b{DAY_RE}\b", cl)})
            if re.search(r"\b(weekends?)\b", cl):
                days = sorted(set(days) | {5, 6})
            rng = tr or (time(9), time(17))
            kind = "work" if re.search(r"\b(work|shift)", cl) else "class"
            wk0 = sc.start - timedelta(days=sc.start.weekday())
            for di in days:
                sc.busy.append(Busy(person=who, start=_local(wk0 + timedelta(days=di), rng[0]),
                                    end=_local(wk0 + timedelta(days=di), rng[1]) if rng[1] > rng[0]
                                    else _local(wk0 + timedelta(days=di + 1), rng[1]),
                                    weekly=True, kind=kind,
                                    note=f"{'works' if kind == 'work' else 'class'} {DAYS[di].title()}s "
                                         f"{rng[0]:%-I:%M %p}-{rng[1]:%-I:%M %p}"))
            found = bool(days)

        # one-off busy: "Priya is busy Jan 10-11", "Theo is away Jan 22 to 24", "Leo can't do Jan 9"
        bm = re.search(r"\b(busy|away|out of town|traveling|travelling|unavailable|not available|can't|cannot|"
                       r"won't|booked|has (?:a )?(?:wedding|game|tournament|family|trip|conference|thing|plans?))\b", cl)
        if bm and not found and dates:
            for d1, d2 in dates:
                if tr:
                    s, e = _local(d1, tr[0]), _local(d2, tr[1])
                    if e <= s:
                        e += timedelta(days=1)
                else:
                    s, e = _local(d1, time(0)), _local(d2 + timedelta(days=1), time(0))
                kind = "travel" if re.search(r"\b(away|out of town|travel)", cl) else "other"
                span = f"{d1:%b %-d}" + (f"-{d2:%-d}" if d2 != d1 else "")
                sc.busy.append(Busy(person=who, start=s, end=e, kind=kind,
                                    note=f"busy {span}" + (f" {tr[0]:%-I:%M %p}-{tr[1]:%-I:%M %p}" if tr else "")))
            found = True
        # weekday-only busy: "Maya can't do Saturdays", "Theo is busy Friday nights"
        if bm and not found and not dates:
            days = sorted({_day_idx(x) for x in re.findall(rf"\b{DAY_RE}\b", cl)})
            pod = re.search(r"\b(morning|afternoon|evening|night)s?\b", cl)
            wk0 = sc.start - timedelta(days=sc.start.weekday())
            for di in days:
                if tr:
                    s_t, e_t, extra = tr[0], tr[1], 0
                elif pod:
                    s_t = PART_OF_DAY[pod.group(1)]
                    e_t, extra = (time(0), 1) if pod.group(1) in ("evening", "night") else (time(17), 0)
                else:
                    s_t, e_t, extra = time(0), time(0), 1
                sc.busy.append(Busy(person=who, start=_local(wk0 + timedelta(days=di), s_t),
                                    end=_local(wk0 + timedelta(days=di + extra), e_t), weekly=True,
                                    note=f"busy {DAYS[di].title()}s" + (f" {pod.group(1)}" if pod else "")))
            found = bool(days)
        if found and who not in sc.people:
            sc.people.append(who)
    return sc


# ---------------------------------------------------------------------------
# Optional LLM extraction (same schema; code validates and converts)
# ---------------------------------------------------------------------------


def llm_scenario(text: str, today: date) -> Optional[Scenario]:
    try:
        from jump_shared.llm import get_llm
        llm = get_llm()
        if llm.is_mock:
            return None
        system = (
            "Extract a group-scheduling problem from the user's message into the JSON schema. Today is "
            f"{today:%A %Y-%m-%d}; timezone {TZ}. Dates without a year are the next occurrence. 'I'/'me' is the "
            "person 'You'. busy = times a person cannot attend (weekly=true for recurring shifts/classes, with the "
            "first occurrence's datetimes). 'X can only do Fri night onward' = X busy weekly from Monday 00:00 to "
            "Friday 18:00. deadlines = exams/assignments with due datetimes (exams 09:00 if no time). kind trip for "
            "trips/weekends away (weekend = 2 nights), event for a few hours. start/end = the date range to search. "
            "Only extract what the message says; never invent people or constraints. If a weekday contradicts a "
            "date, keep the date and add a note. 'Late <month>' = the 20th to month end, 'early' = 1st-10th, 'mid' = 10th-20th.")
        out = llm.structured(system, text[:4000], Scenario, max_tokens=4000)
        return out if isinstance(out, Scenario) else None
    except Exception:
        return None


_SELF = {"i", "me", "myself", "you", "user", "requester", "self"}


def _norm_person(name: str) -> str:
    n = (name or "").strip()
    return "You" if n.lower() in _SELF else (n[:1].upper() + n[1:])


def normalize(sc: Scenario, text: str) -> Scenario:
    """Code-side checks on an LLM scenario: canonical names/days, numbers must appear in the message."""
    sc.people = list(dict.fromkeys(_norm_person(p) for p in sc.people if p))
    sc.preferred_days = [d.lower()[:3] for d in sc.preferred_days if d and d.lower()[:3] in DAYS]
    nums = set(re.findall(r"\d+(?:\.\d+)?", text))
    for b in sc.busy:
        b.person = _norm_person(b.person)
        b.note = re.sub(rf"^\s*{re.escape(b.person)}\s+(?:is\s+|has\s+)?", "", b.note or "", flags=re.I)
        if b.start.tzinfo is None:
            b.start = b.start.replace(tzinfo=ZoneInfo(TZ))
        if b.end.tzinfo is None:
            b.end = b.end.replace(tzinfo=ZoneInfo(TZ))
    for d in sc.deadlines:
        d.person = _norm_person(d.person)
        if d.due.tzinfo is None:
            d.due = d.due.replace(tzinfo=ZoneInfo(TZ))
        if d.hours is not None and f"{d.hours:g}" not in nums:
            d.hours = None  # the LLM may not invent effort numbers
    sc.busy = [b for b in sc.busy if b.end > b.start]
    if sc.nights is not None and str(sc.nights) not in nums and "weekend" not in text.lower():
        sc.nights = None
    return sc


_HINT = re.compile(rf"\b(busy|away|work|works|shift|class|exam|midterm|final|due|can't|cannot|only|free|"
                   rf"out of town|traveling|deadline|essay|paper|project|{MONTH_RE}|{DAY_RE})\b|\d", re.I)


def looks_like_scheduling(text: str) -> bool:
    """Cheap gate so 'hi' or 'what can you do' never waits on an LLM call."""
    return len(text.split()) >= 6 and len(_HINT.findall(text)) >= 2


def extract(text: str, today: Optional[date] = None, use_llm: bool = True) -> tuple[Scenario, str]:
    """(scenario, method). The LLM result is used only if it found at least as many constraints as the regex."""
    today = today or date.today()
    rx = regex_scenario(text, today)
    if use_llm and looks_like_scheduling(text):
        lm = llm_scenario(text, today)
        if lm is not None:
            try:
                lm = normalize(lm, text)
            except Exception:
                lm = None
        if lm is not None and lm.start and lm.end and len(lm.busy) + len(lm.deadlines) >= len(rx.busy) + len(rx.deadlines) \
                and lm.has_constraints:
            lm.group_size = lm.group_size or rx.group_size
            return lm, "llm"
    return rx, "rules"


# ---------------------------------------------------------------------------
# Scenario -> OrdinalInput
# ---------------------------------------------------------------------------


def uid(name: str) -> str:
    return "usr_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


@dataclass
class Built:
    inp: OrdinalInput
    scenario: Scenario
    understood: list[str] = field(default_factory=list)
    unnamed: int = 0


def build_input(sc: Scenario) -> Built:
    people = list(dict.fromkeys(sc.people + [b.person for b in sc.busy] + [d.person for d in sc.deadlines]))
    if "You" in people:  # requester first
        people.remove("You")
        people.insert(0, "You")
    unnamed = 0
    if sc.group_size and sc.group_size > len(people):
        unnamed = sc.group_size - len(people)
        people += [f"Friend {i}" for i in range(len(people) + 1, sc.group_size + 1)]
    start = sc.start or date.today() + timedelta(days=1)
    end = sc.end or start + timedelta(days=28)
    if end < start:
        start, end = end, start
    end = min(end, start + timedelta(days=62))
    events: list[CalendarEvent] = []
    understood: list[str] = []
    for i, b in enumerate(sc.busy):
        occurrences = [(b.start, b.end)]
        if b.weekly:
            occurrences = []
            s, e = b.start, b.end
            while s.date() > start - timedelta(days=7):
                s, e = s - timedelta(days=7), e - timedelta(days=7)
            while s.date() <= end + timedelta(days=1):
                occurrences.append((s, e))
                s, e = s + timedelta(days=7), e + timedelta(days=7)
        for j, (s, e) in enumerate(occurrences):
            if e <= s:
                continue
            events.append(CalendarEvent(event_id=f"nl_{i}_{j}", user_id=uid(b.person), title=f"(from chat) {b.kind}",
                                        start=s, end=e, kind=b.kind if b.kind in ("work", "class", "travel") else "other",
                                        source="manual"))
        note = re.sub(rf"^\s*{re.escape(b.person)}\s+", "", b.note or "", flags=re.I) if b.person != "You" else b.note
        understood.append(f"{b.person}: {note or ('busy ' + b.start.strftime('%a %b %-d'))}")
    workloads: list[AcademicWorkload] = []
    for i, d in enumerate(sc.deadlines):
        workloads.append(AcademicWorkload(
            workload_id=f"nlw_{i}", user_id=uid(d.person), title=d.title, kind=d.kind, due_at=d.due,
            estimated_hours=d.hours or 0.0, estimate_source="user" if d.hours else "heuristic",
            confidence=0.9 if d.hours else 0.5, confirmed=bool(d.hours)))
        understood.append(f"{d.person}: {d.title} due {d.due.astimezone(ZoneInfo(TZ)):%a %b %-d}"
                          + (f" ({d.hours:g} h of work, your number)" if d.hours else ""))
    constrained = {b.person for b in sc.busy} | {d.person for d in sc.deadlines}
    named_free = [p for p in people[: len(people) - unnamed] if p not in constrained]
    for p in named_free:
        understood.append(f"{p}: no constraints mentioned (treated as free)")
    prefs_list = [PersonalSchedulingPrefs(user_id=uid(p)) for p in named_free]
    n = len(people) or 1
    if sc.kind == "trip":
        nights = sc.nights or 2
        explicit = sc.nights_explicit
        dur = DurationSpec(min_nights=nights if explicit else max(1, nights - 1), max_nights=nights, preferred_nights=nights)
        travel = 0
        prefs = sc.preferred_days or (["fri", "sat", "sun"] if nights <= 2 else [])
        activity = "trip"
    else:
        h = sc.hours or 2.0
        dur, travel, prefs, activity = DurationSpec(min_hours=h, max_hours=h), 0, sc.preferred_days, "meetup"
    key = hashlib.sha1(("|".join(people) + str(start) + str(end)).encode()).hexdigest()[:10]
    req = SchedulingRequest(
        experience_id=f"exp_chat_{key}", group_id=f"grp_chat_{key}", participants=[uid(p) for p in people],
        activity_type=activity, duration=dur, search_range=DateRange(start=start, end=end),
        min_participants=max(2, n - 1) if n > 2 else n, travel_minutes_each_way=travel, preferred_days=prefs)
    return Built(inp=OrdinalInput(request=req, calendars=events, workloads=workloads, prefs=prefs_list), scenario=sc,
                 understood=list(dict.fromkeys(understood)), unnamed=unnamed)
