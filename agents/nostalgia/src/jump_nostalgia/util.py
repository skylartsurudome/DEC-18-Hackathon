"""Small helpers shared by the Nostalgia engine (names, time formatting, tokenization)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from typing import Iterable, Optional

from jump_shared.contracts import ExperienceMemory

PKG_DIR = Path(__file__).resolve().parent
AGENT_DIR = PKG_DIR.parents[1]
OUTPUT_DIR = AGENT_DIR / "output"  # gitignored

NUM_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
             "eleven", "twelve"]
WORD_NUMS = {w: i for i, w in enumerate(NUM_WORDS)}

STOPWORDS = set("""
a an the and or but if of to in on at by for with from up down out over under again further then once here there
when where why how all any both each few more most other some such no nor not only own same so than too very s t can
will just don should now is are was were be been being have has had do does did i me my we our you your he him his
she her it its they them their what which who whom this that these those am im it's i'm us let lets get got go going
gonna just like really ever actually bro lol
""".split())

LAUGH_EMOJI = {"😂", "🤣", "💀", "😭", "😆", "😹"}
HUMOR_MARKERS = re.compile(
    r"\b(lol|lmao|lmfao|haha+|zero survivors|who\?|trust|ended friendships|it counts|won|rip|literally|"
    r"michelin|survivors|nobody|no one|vs)\b|[?!]{2,}", re.I)


def first_names(memory: ExperienceMemory) -> dict[str, str]:
    """user_id -> first name (unique within the group; falls back to the full display name on clashes)."""
    firsts = {p.user_id: p.display_name.split()[0] if p.display_name.strip() else p.user_id
              for p in memory.participants}
    counts: dict[str, int] = {}
    for f in firsts.values():
        counts[f] = counts.get(f, 0) + 1
    return {uid: (f if counts[f] == 1 else next(p.display_name for p in memory.participants if p.user_id == uid))
            for uid, f in firsts.items()}


def trip_tz(memory: ExperienceMemory) -> Optional[tzinfo]:
    return memory.start.tzinfo


def local(dt: datetime, tz: Optional[tzinfo]) -> datetime:
    if tz is None or dt.tzinfo is None:
        return dt
    return dt.astimezone(tz)


def fmt_time(dt: datetime) -> str:
    """6:15 AM style, no leading zero, portable (no %-I)."""
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"


def fmt_day(dt: datetime, ref_year: Optional[int] = None) -> str:
    """'Sat Jan 16' (adds the year when it differs from ``ref_year``)."""
    out = f"{dt:%a} {dt:%b} {dt.day}"
    return out + f", {dt.year}" if ref_year is not None and dt.year != ref_year else out


def fmt_duration(td: timedelta) -> str:
    mins = int(round(td.total_seconds() / 60))
    h, m = divmod(mins, 60)
    if h and m:
        return f"{h} h {m} min"
    if h:
        return f"{h} hour{'s' if h != 1 else ''}"
    return f"{m} min"


def num_word(n: int, capital: bool = False) -> str:
    w = NUM_WORDS[n] if 0 <= n < len(NUM_WORDS) else str(n)
    return w.capitalize() if capital else w


def parse_count(token: str) -> Optional[int]:
    token = token.lower()
    if token.isdigit():
        return int(token)
    return WORD_NUMS.get(token)


def stem(word: str) -> str:
    w = word.lower()
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def words(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9']+", text.lower())]


def content_tokens(text: str) -> set[str]:
    return {w for w in words(text) if w not in STOPWORDS and len(w) >= 3 and not w.isdigit()}


def ngrams(tokens: list[str], n_max: int = 4) -> Iterable[tuple[str, ...]]:
    for n in range(1, n_max + 1):
        for i in range(len(tokens) - n + 1):
            yield tuple(tokens[i:i + n])


def short(text: str, limit: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def join_names(names: list[str]) -> str:
    names = [n for n in names if n]
    if len(names) <= 1:
        return "".join(names)
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f" and {names[-1]}"


def overlap_seconds(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> float:
    """Overlap of two intervals; a zero-length interval inside the other counts as a tiny overlap."""
    if a_end < a_start:
        a_start, a_end = a_end, a_start
    if b_end < b_start:
        b_start, b_end = b_end, b_start
    if a_start == a_end and b_start <= a_start <= b_end:
        return 1.0
    if b_start == b_end and a_start <= b_start <= a_end:
        return 1.0
    return max(0.0, (min(a_end, b_end) - max(a_start, b_start)).total_seconds())
