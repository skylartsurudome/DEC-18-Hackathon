"""Pasted group chat -> ExperienceMemory, deterministically.

A buyer pastes their own chat (``Name: message`` lines, or WhatsApp / iMessage-style exports with timestamps) plus
optional trip notes (``Trip: Tahoe, Jan 15-17 2027``). We parse it into the same ``ExperienceMemory`` the engine
already understands, so every slide, stat and award comes from THEIR text with the usual evidence rules.

Honesty rules for pasted text:
- Reactions are only what the text shows: iMessage tapbacks ("Laughed at “…”"), inline counts ("(😂 x4)") and
  laughing replies ("lmaooo", "💀" right after someone's message, counted once per person). The recap says so.
- Without timestamps we never state dates or durations (``timeline_known=False``); without trip dates or an
  arrival message we never state "days from the first idea" (``trip_known=False``).
- Pasted lines are the user's own data for their own private recap: quotes come from them, nothing is published.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from dateutil import parser as dparser

from jump_shared.contracts import (ApprovedQuote, ExperienceMemory, ExpenseBreakdown, GroupChatMessage, GroupMember,
                                   Location, Provenance, Reaction, SourceRef)

UTC = timezone.utc
NAME = r"[A-Za-zÀ-ɏ][\w .'À-ɏ&-]{0,28}?"
LINE_PATTERNS = [
    # [1/15/27, 9:02:11 PM] Maya: text   (WhatsApp iOS / many exporters)
    re.compile(rf"^\[(?P<ts>[^\]]{{6,40}})\]\s*(?P<name>{NAME}):\s?(?P<text>.*)$"),
    # 1/15/27, 9:02 PM - Maya: text      (WhatsApp Android)
    re.compile(rf"^(?P<ts>\d{{1,4}}[/.-]\d{{1,2}}[/.-]\d{{1,4}},?\s+\d{{1,2}}:\d{{2}}(?::\d{{2}})?\s*(?:[AaPp]\.?[Mm]\.?)?)"
               rf"\s+[-–]\s+(?P<name>{NAME}):\s?(?P<text>.*)$"),
    # 2027-01-15 21:02 Maya: text
    re.compile(rf"^(?P<ts>\d{{4}}-\d{{2}}-\d{{2}}[ T]\d{{1,2}}:\d{{2}}(?::\d{{2}})?)\s+[-–]?\s*(?P<name>{NAME}):\s?(?P<text>.*)$"),
    # 9:02 PM Maya: text   (date comes from a header line such as "Sat, Jan 16")
    re.compile(rf"^(?P<time>\d{{1,2}}:\d{{2}}\s*(?:[AaPp]\.?[Mm]\.?)?)\s+[-–]?\s*(?P<name>{NAME}):\s?(?P<text>.*)$"),
    # Maya: text
    re.compile(rf"^(?P<name>{NAME}):\s+(?P<text>\S.*)$"),
]
NOTE_KEYS = {"trip", "destination", "where", "dates", "date", "when", "notes", "note", "title", "spent", "total",
             "budget", "cost", "miles", "distance", "who", "plan", "itinerary"}
SYSTEM_RX = re.compile(r"(end-to-end encrypted|<media omitted>|^(image|video|audio|sticker|gif|photo) omitted$|"
                       r"this message was deleted|joined using this group|changed the (subject|group)|"
                       r"^(added|removed|left)\b|created group)", re.I)
TAPBACK_RX = re.compile(r"^(?P<verb>Laughed at|Haha'?d|Loved|Liked|Disliked|Emphasized|Questioned|"
                        r"Reacted (?P<emo>\S+) to)\s+[“\"'](?P<q>.+?)[”\"']?\s*$", re.I)
TAPBACK_EMOJI = {"laughed at": "😂", "haha'd": "😂", "hahad": "😂", "loved": "❤️", "liked": "👍", "disliked": "👎",
                 "emphasized": "‼️", "questioned": "❓"}
INLINE_RX = re.compile(r"\s*[\(\[]\s*(?:(?P<n1>\d{1,3})\s*[x×]?\s*(?P<e1>[^\w\s\)\]]{1,4})|"
                       r"(?P<e2>[^\w\s\(\[]{1,4})\s*[x×]?\s*(?P<n2>\d{1,3}))\s*[\)\]]\s*$")
LAUGH_RX = re.compile(r"^\s*(?:l+o+l+|l+m+f*a+o+|ha(?:ha)+h?|he(?:he)+|bahaha+|dead|i'?m (?:dead|crying|weak)|"
                      r"crying|screaming|💀|😂|🤣|😭|☠️)+(?![a-z])", re.I)
ARRIVAL_RX = re.compile(r"\b(made it|we'?re here|(?:just )?(?:landed|arrived)|got here|checked in|on the road|"
                        r"wheels up|pulling up|here!+)\b", re.I)
DATE_RANGE_RX = re.compile(
    r"(?P<a>(?:[A-Za-z]{3,9}\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s*\d{4})?)|\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{4}-\d{2}-\d{2})"
    r"\s*(?:-|–|—|to|through|thru|until)\s*"
    r"(?P<b>(?:[A-Za-z]{3,9}\.?\s+)?\d{1,2}(?:st|nd|rd|th)?(?:,?\s*\d{4})?|\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{4}-\d{2}-\d{2})")
PLACE_RX = re.compile(r"\b(?:to|in|at|visit|visiting|doing|hit|hitting)\s+((?:[A-Z][a-zA-Z]+|Lake|San|Los|New|St\.?)(?:\s+[A-Z][a-zA-Z]+){0,2})")
NOT_PLACES = {"I", "The", "We", "It", "This", "That", "Friday", "Saturday", "Sunday", "Monday", "Tuesday",
              "Wednesday", "Thursday", "January", "February", "March", "April", "May", "June", "July", "August",
              "September", "October", "November", "December", "Costco", "Target", "Uber", "Lyft", "Venmo"}


@dataclass
class Parsed:
    memory: ExperienceMemory
    timeline_known: bool
    trip_known: bool
    inferred_reactions: int = 0
    tapbacks: int = 0
    notes: list[str] = field(default_factory=list)


@dataclass
class _Msg:
    name: str
    text: str
    ts: Optional[datetime]
    reactions: list[Reaction] = field(default_factory=list)


def _slug(name: str) -> str:
    return "usr_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:24]


def _is_name(name: str) -> bool:
    n = name.strip()
    return bool(n) and len(n.split()) <= 4 and not n.lower().startswith(("http", "www")) and \
        n.lower() not in NOTE_KEYS and not n.isdigit()


def looks_like_chat(text: str) -> bool:
    """At least 3 'Name: message' lines from at least 2 different people."""
    names = []
    for line in (text or "").splitlines():
        line = line.strip()
        for rx in LINE_PATTERNS:
            m = rx.match(line)
            if m and _is_name(m.group("name")):
                names.append(m.group("name").strip())
                break
    return len(names) >= 3 and len(set(names)) >= 2


def _date_only(line: str) -> Optional[datetime]:
    s = line.strip().strip("-–—=*_ []").strip()
    if not s or len(s) > 40 or ":" in s or not re.search(r"\d", s) and not re.search(r"(?i)\b(today|yesterday)\b", s):
        return None
    if not re.search(r"(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\d{1,4}[/.-]\d{1,2}", s):
        return None
    try:
        return dparser.parse(s, fuzzy=False, default=datetime(datetime.now().year, 1, 1))
    except (ValueError, OverflowError):
        return None


def _parse_ts(ts: str, dayfirst: bool) -> Optional[datetime]:
    try:
        return dparser.parse(ts.replace(" ", " ").replace(" at ", " "), dayfirst=dayfirst)
    except (ValueError, OverflowError):
        return None


def _date_range(text: str, ref_year: int) -> Optional[tuple[datetime, datetime]]:
    m = DATE_RANGE_RX.search(text)
    if not m:
        return None
    a, b = m.group("a"), m.group("b")
    year = next((int(y) for y in re.findall(r"\b(\d{4})\b", f"{a} {b}")), ref_year)
    try:
        da = dparser.parse(re.sub(r"(\d)(st|nd|rd|th)", r"\1", a), default=datetime(year, 1, 1))
        b_clean = re.sub(r"(\d)(st|nd|rd|th)", r"\1", b)
        if re.fullmatch(r"\d{1,2}(,?\s*\d{4})?", b_clean.strip()):
            db = da.replace(day=int(re.match(r"\d{1,2}", b_clean.strip()).group()))
        else:
            db = dparser.parse(b_clean, default=datetime(da.year, da.month, 1))
    except (ValueError, OverflowError):
        return None
    if db < da:
        db = db.replace(year=db.year + 1)
    return da.replace(hour=10), db.replace(hour=18)


def parse(text: str, now: Optional[datetime] = None) -> Parsed:
    now = now or datetime.now(UTC)
    lines = [ln.rstrip() for ln in (text or "").replace("\r\n", "\n").split("\n")]
    # Day-first if any numeric date prefix starts with a value > 12 (e.g. 15/01/2027).
    dayfirst = any(int(m.group(1)) > 12 for m in re.finditer(r"^\[?(\d{1,2})[/.]\d{1,2}[/.]", text or "", re.M))
    notes: dict[str, list[str]] = {}
    msgs: list[_Msg] = []
    cur_date: Optional[datetime] = None
    tapbacks = 0
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        key_m = re.match(r"^([A-Za-z]+)\s*:\s*(.+)$", line)
        if key_m and key_m.group(1).lower() in NOTE_KEYS:
            notes.setdefault(key_m.group(1).lower(), []).append(key_m.group(2).strip())
            continue
        matched = None
        for rx in LINE_PATTERNS:
            m = rx.match(line)
            if m and _is_name(m.group("name")):
                matched = m
                break
        if not matched:
            d = _date_only(line)
            if d:
                cur_date = d
            elif msgs:
                msgs[-1].text = f"{msgs[-1].text} {line}".strip()  # continuation line
            continue
        gd = matched.groupdict()
        name, body = gd["name"].strip(), (gd.get("text") or "").strip()
        ts = None
        if gd.get("ts"):
            ts = _parse_ts(gd["ts"], dayfirst)
        elif gd.get("time") and cur_date:
            ts = _parse_ts(f"{cur_date:%Y-%m-%d} {gd['time']}", False)
        if not body or SYSTEM_RX.search(body):
            continue
        tb = TAPBACK_RX.match(body)
        if tb:
            verb = tb.group("verb").lower()
            emoji = tb.group("emo") or TAPBACK_EMOJI.get(verb, "👍")
            snippet = tb.group("q").rstrip("…. ").lower()[:40]
            target = next((x for x in reversed(msgs) if x.text.lower().startswith(snippet[:25])), None)
            if target and target.name != name and not any(r.user_id == _slug(name) for r in target.reactions):
                target.reactions.append(Reaction(user_id=_slug(name), emoji=emoji))
                tapbacks += 1
            continue
        inline = INLINE_RX.search(body)
        reacts: list[Reaction] = []
        if inline:
            n = int(inline.group("n1") or inline.group("n2"))
            emo = (inline.group("e1") or inline.group("e2")).strip()
            reacts = [Reaction(user_id=f"usr_pasted_reactor_{i}", emoji=emo) for i in range(min(n, 50))]
            body = body[: inline.start()].rstrip()
        msgs.append(_Msg(name=name, text=body, ts=ts, reactions=reacts))

    if not msgs:
        raise ValueError("no 'Name: message' lines found")

    # Laughing replies count as one 😂 from that person on the last different-sender, non-laugh message (<= 4 back).
    inferred = 0
    for i, m in enumerate(msgs):
        if not LAUGH_RX.match(m.text):
            continue
        for j in range(i - 1, max(-1, i - 5), -1):
            t = msgs[j]
            if t.name != m.name and not LAUGH_RX.match(t.text):
                if not any(r.user_id == _slug(m.name) for r in t.reactions):
                    t.reactions.append(Reaction(user_id=_slug(m.name), emoji="😂"))
                    inferred += 1
                break

    timed = [m.ts for m in msgs if m.ts]
    timeline_known = len(timed) >= max(2, int(0.6 * len(msgs)))
    ref_year = (timed[-1].year if timed else now.year)
    note_text = " ".join(" ".join(v) for v in notes.values())

    # Trip window: notes date range > arrival message > unknown.
    trip = _date_range(note_text, ref_year)
    if timeline_known:
        # Fill missing timestamps by interpolation (keep order).
        last = None
        for m in msgs:
            if m.ts:
                last = m.ts
            elif last:
                m.ts = last + timedelta(seconds=30)
        first_ts = next(m.ts for m in msgs if m.ts)
        for m in msgs:
            if not m.ts:
                m.ts = first_ts
    else:
        base = (trip[0] if trip else datetime(now.year, 1, 1, 12, 0))
        for i, m in enumerate(msgs):
            m.ts = base + timedelta(seconds=20 * i)
    for m in msgs:
        m.ts = m.ts.replace(tzinfo=UTC) if m.ts.tzinfo is None else m.ts
    if trip:
        trip = (trip[0].replace(tzinfo=UTC), trip[1].replace(tzinfo=UTC))
    trip_known = bool(trip)
    if not trip and timeline_known:
        arr = next((m for m in msgs if ARRIVAL_RX.search(m.text)), None)
        if arr and arr is not msgs[0]:
            trip = (arr.ts, max(msgs[-1].ts, arr.ts))
            trip_known = True
    if not trip:
        trip = (msgs[0].ts, max(msgs[-1].ts, msgs[0].ts))

    # People, in order of first appearance.
    people: dict[str, str] = {}
    for m in msgs:
        people.setdefault(_slug(m.name), m.name)

    # Destination: notes > most common capitalized place after to/in/at.
    dest_name = None
    for k in ("destination", "where", "trip"):
        for v in notes.get(k, []):
            cand = re.split(r"[,(]|\s[-–—]\s|\bfrom\b|\bon\b", DATE_RANGE_RX.sub("", v))[0].strip(" .")
            if cand and not re.fullmatch(r"[\d/ -]*", cand):
                dest_name = cand
                break
        if dest_name:
            break
    if not dest_name:
        counts: dict[str, int] = {}
        first_names = {n.split()[0] for n in people.values()}
        for m in msgs:
            for p in PLACE_RX.findall(m.text):
                p = p.strip()
                if p.split()[0] in NOT_PLACES or p in first_names:
                    continue
                counts[p] = counts.get(p, 0) + 1
        if counts:
            dest_name = max(counts.items(), key=lambda kv: (kv[1], -len(kv[0])))[0]

    digest = hashlib.sha1((text or "").encode()).hexdigest()[:10]
    exp_id, grp = f"exp_pasted_{digest}", f"grp_pasted_{digest}"
    chat: list[GroupChatMessage] = []
    for i, m in enumerate(msgs):
        chat.append(GroupChatMessage(message_id=f"pm_{i + 1:03d}", group_id=grp, sender_id=_slug(m.name), sent_at=m.ts,
                                     text=m.text, reactions=m.reactions))
    # Quote candidates: the user's own lines (their private recap), 3-22 words, not pure laughter.
    quotes = [ApprovedQuote(quote_id=f"pq_{c.message_id}", speaker_id=c.sender_id, text=c.text,
                            said_at=c.sent_at if timeline_known else None, source_message_id=c.message_id)
              for c in chat if 3 <= len(c.text.split()) <= 22 and not LAUGH_RX.match(c.text)]

    first_ts = chat[0].sent_at
    planning = first_ts if timeline_known and trip_known and (trip[0] - first_ts).days >= 1 else None
    miles = None
    for v in notes.get("miles", []) + notes.get("distance", []):
        mm = re.search(r"[\d,.]+", v)
        if mm:
            miles = float(mm.group().replace(",", ""))
    expenses = None
    for v in notes.get("spent", []) + notes.get("total", []) + notes.get("cost", []):
        mm = re.search(r"\$?\s*([\d,]+(?:\.\d+)?)", v)
        if mm:
            total = float(mm.group(1).replace(",", ""))
            expenses = ExpenseBreakdown(items=[], total=total, per_person=round(total / max(1, len(people)), 2))
    title = (notes.get("title") or [None])[0] or (f"{dest_name}, remembered." if dest_name else
                                                  "The group chat, remembered.")
    extra_notes = [v for k in ("notes", "note", "plan", "itinerary") for v in notes.get(k, [])]
    mem = ExperienceMemory(
        experience_id=exp_id, group_id=grp, title=title,
        destination=Location(name=dest_name or "group"),
        start=trip[0], end=trip[1],
        participants=[GroupMember(user_id=u, display_name=n, role="organizer" if i == 0 else "member")
                      for i, (u, n) in enumerate(people.items())],
        origin_message=chat[0], planning_started_at=planning, confirmed_at=None,
        chat_messages=chat, quotes=quotes, expenses=expenses, miles_traveled=miles, user_memories=extra_notes,
        provenance=Provenance(mode="live", generated_by="nostalgia paste parser",
                              sources=[SourceRef(name="group chat pasted by the user", kind="user")]),
    )
    out_notes = []
    if tapbacks or inferred:
        out_notes.append(f"Reactions come from the pasted text only: {tapbacks} tapback(s) and {inferred} laughing "
                         "repl(ies) counted as 😂.")
    if not timeline_known:
        out_notes.append("No timestamps in the paste, so no dates or durations are stated.")
    elif not trip_known:
        out_notes.append("No trip dates or arrival message found, so time-to-trip is not stated (add "
                         "`Dates: Jan 15-17 2027`).")
    return Parsed(memory=mem, timeline_known=timeline_known, trip_known=trip_known, inferred_reactions=inferred,
                  tapbacks=tapbacks, notes=out_notes)
