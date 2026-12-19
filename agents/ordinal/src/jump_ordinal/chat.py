"""Free-text understanding for the chat protocol: regex first, LLM (optional) for anything ambiguous.

Code owns the numbers; the LLM only maps a sentence to a small intent object. With no LLM configured the regex path
handles every example prompt in MARKETPLACE.md.
"""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .timegrid import DAY_NAMES

_WORD_NUM = {"one": 1, "a": 1, "an": 1, "single": 1, "two": 2, "couple": 2, "three": 3, "four": 4, "five": 5,
             "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12}
_DAYS_FULL = {"monday": "mon", "tuesday": "tue", "wednesday": "wed", "thursday": "thu", "friday": "fri",
              "saturday": "sat", "sunday": "sun"}


class ChatIntent(BaseModel):
    intent: Literal["trip", "event", "free_time", "about", "sample"] = "sample"
    nights: Optional[int] = Field(None, ge=1, le=7)
    hours: Optional[float] = Field(None, gt=0, le=12)
    group_size: Optional[int] = Field(None, ge=1, le=50)
    day: Optional[str] = Field(None, description="mon..sun")
    next_week: bool = False


def _num(tok: str) -> Optional[int]:
    tok = tok.lower()
    if tok.isdigit():
        return int(tok)
    return _WORD_NUM.get(tok)


def parse(text: str) -> tuple[ChatIntent, bool]:
    """Return (intent, confident). Not confident -> the caller may ask an LLM."""
    t = text.lower()
    it = ChatIntent()
    m = re.search(r"\b(\d+|one|two|three|four|five|six|seven|a|an|single|couple)[- ](?:of )?nights?\b", t)
    if m:
        it.nights = _num(m.group(1))
    elif "weekend" in t and "long weekend" not in t and re.search(r"\b(trip|getaway|go|away)\b", t):
        it.nights = 2
    m = re.search(r"\b(\d+(?:\.\d+)?|one|two|three|four|five|six|a|an)[- ]?(?:hours?|hrs?|h)\b", t)
    if m:
        try:
            it.hours = float(m.group(1))
        except ValueError:
            it.hours = float(_num(m.group(1)) or 2)
    m = re.search(r"\b(?:of|for|with)\s+(\d+|two|three|four|five|six|seven|eight|nine|ten|twelve)\b(?!\s*(?:nights?|hours?))", t) \
        or re.search(r"\b(\d+|two|three|four|five|six|seven|eight|nine|ten)\s+(?:friends|people|of us|students|players|members)\b", t)
    if m:
        it.group_size = _num(m.group(1))
    for full, short in _DAYS_FULL.items():
        if re.search(rf"\b{full}\b", t):
            it.day = short
            break
    it.next_week = "next week" in t
    if re.search(r"\b(free time|how much (free )?time|really (have|free)|genuinely free|actually free|am i free)\b", t):
        it.intent = "free_time"
        return it, True
    if re.search(r"\b(what (can|do) you do|who are you|help|how does this work|what is ordinal|about)\b", t):
        it.intent = "about"
        return it, True
    if it.nights or re.search(r"\b(trip|getaway|ski|cabin|vacation|road ?trip|weekend away|nights?)\b", t):
        it.intent = "trip"
        return it, True
    if it.hours or re.search(r"\b(study group|meeting|meet|session|practice|dinner|lunch|hang ?out|call|event)\b", t):
        it.intent = "event"
        return it, True
    confident = len(t.split()) <= 3  # "hi", "hello there": just show the sample
    return it, confident


def parse_with_llm(text: str) -> ChatIntent:
    it, confident = parse(text)
    if confident:
        return it
    try:
        from jump_shared.llm import get_llm
        llm = get_llm()
        if llm.is_mock:
            return it
        out = llm.structured(
            "You classify messages sent to Ordinal, a scheduling agent that finds when a group is genuinely free. "
            "intent: trip (multi-night trip), event (a few hours), free_time (how much free time someone really has), "
            "about (what can you do), sample (anything else). Extract nights, hours, group_size, day (mon..sun).",
            text[:1000], ChatIntent, max_tokens=300)
        return out or it
    except Exception:
        return it


def day_index(short: Optional[str]) -> Optional[int]:
    return DAY_NAMES.index(short) if short in DAY_NAMES else None
