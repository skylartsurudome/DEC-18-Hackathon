"""Deterministic language rules for group chats: options, slang, intent, budgets, blockers.

Everything here is plain regex + small lexicons so Synapse works with no API keys and
produces the same answer every time. The optional LLM layer (``extract.py``) can only
add signals on top of these.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Optional

# ---------------------------------------------------------------------------
# Option vocabulary (canonical keys are what Atlas reads in member weights)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OptionDef:
    key: str
    label: str
    aliases: tuple[str, ...]
    category: str = "activity"          # contract PreferenceCategory
    cost_tier: float = 0.0              # 0 free .. 1 expensive (per person)
    component: bool = True              # can be part of an experience bundle


OPTIONS: tuple[OptionDef, ...] = (
    OptionDef("skiing", "skiing / snowboarding",
              ("ski", "skis", "skiing", "skier", "snowboard", "snowboarding", "boarding", "boarded", "first chair",
               "powder", "lift ticket", "lift tickets", "the slopes", "shred", "ski resort"), cost_tier=0.9),
    # (resort names are destination aliases only: a budget video tagged with a resort is not a skiing vote)
    OptionDef("cozy_cabin", "cozy cabin", ("cabin", "cozy", "a-frame", "a frame", "glass cabin", "glass_cabin",
              "unique_cabin", "fireplace", "chalet", "lodge", "airbnb", "cozy_cabin", "night in"),
              category="lodging", cost_tier=0.4),
    OptionDef("hot_tub", "hot tub", ("hot tub", "hot_tub", "jacuzzi", "hottub", "sauna"), category="lodging",
              cost_tier=0.1, component=False),  # a lodging feature Atlas filters on, not a separate activity
    OptionDef("photography", "scenic photo spots", ("camera", "photo", "photos", "photography", "pics", "film camera",
              "tunnel view", "emerald bay", "emerald_bay", "golden hour", "viewpoint", "scenic", "lake_view"), cost_tier=0.0),
    OptionDef("sledding", "sledding", ("sled", "sledding", "tubing", "snow tubing", "snowball"), cost_tier=0.15),
    OptionDef("snowshoeing", "snowshoeing", ("snowshoe", "snowshoeing"), cost_tier=0.2),
    OptionDef("board_games", "board games", ("board games", "board_games", "boardgames", "game night", "card games",
              "catan", "mafia"), cost_tier=0.0),
    OptionDef("cook_together", "cooking together", ("we cook", "cook together", "cooking", "cook_together", "groceries",
              "potluck", "bbq", "barbecue"), category="food", cost_tier=0.05),
    OptionDef("food", "eating out", ("restaurant", "pizza", "dinner out", "brunch", "food spot", "eating here",
              "eat here", "tacos", "ramen", "sushi", "base camp pizza", "food"), category="food", cost_tier=0.35),
    OptionDef("hiking", "hiking", ("hike", "hiking", "trail", "trek", "summit"), cost_tier=0.0),
    OptionDef("beach", "beach day", ("beach day", "the beach", "surf", "surfing", "swim", "boardwalk"), cost_tier=0.05),
    OptionDef("camping", "camping", ("camping", "camp out", "tent", "campfire", "campsite", "s'mores"), cost_tier=0.15),
    OptionDef("nightlife", "nightlife", ("club", "clubbing", "bar hop", "bars", "nightlife", "going out", "party"),
              cost_tier=0.5),
    OptionDef("concert", "live music", ("concert", "festival", "live music", "show tickets", "gig"), cost_tier=0.7),
    OptionDef("karaoke", "karaoke", ("karaoke",), cost_tier=0.25),
    OptionDef("movie", "movie night", ("movie", "movies", "cinema", "film night"), cost_tier=0.15),
    OptionDef("museum", "museums", ("museum", "gallery", "exhibit"), cost_tier=0.2),
    OptionDef("road_trip", "road trip", ("road trip", "roadtrip", "drive down", "drive up"), cost_tier=0.3),
    OptionDef("spa", "spa / relaxing", ("spa", "massage", "relaxing", "chill weekend", "relax"), cost_tier=0.5),
    OptionDef("theme_park", "theme park", ("disneyland", "six flags", "theme park", "roller coaster"), cost_tier=0.9),
    OptionDef("escape_room", "escape room", ("escape room",), cost_tier=0.35),
    OptionDef("bowling", "bowling", ("bowling",), cost_tier=0.2),
    OptionDef("wine", "wine tasting", ("wine tasting", "winery", "vineyard"), cost_tier=0.6),
    # Non-component preference keys (timing / budget / travel signals)
    OptionDef("low_cost", "keeping it cheap", ("cheap", "budget", "affordable", "not expensive", "on a budget",
              "low_cost", "broke"), category="budget", component=False),
    OptionDef("early_start", "early starts", ("sunrise", "5am", "6am", "early_departure", "first light", "wake up early"),
              category="timing", component=False),
)
OPTION_BY_KEY = {o.key: o for o in OPTIONS}
COMPONENT_KEYS = [o.key for o in OPTIONS if o.component]

# Preference values used by other tools/profiles mapped onto canonical keys.
VALUE_ALIASES = {
    "snowboarding": "skiing", "ski": "skiing", "unique_cabin": "cozy_cabin", "cabin": "cozy_cabin",
    "glass_cabin": "cozy_cabin", "emerald_bay": "photography", "pizza": "food", "restaurant": "food",
    "restaurants": "food", "early_departure": "early_start", "budget": "low_cost", "cheap": "low_cost",
}

# Destination gazetteer: canonical name -> (region, aliases). Extendable; unknown places
# are still picked up from inspiration location hints and "go to X" phrases.
DESTINATIONS: dict[str, tuple[str, tuple[str, ...]]] = {
    "Lake Tahoe": ("California / Nevada", ("tahoe", "kings beach", "heavenly", "emerald bay", "south lake", "truckee",
                                           "north shore", "zephyr cove", "incline village", "meyers", "palisades",
                                           "northstar", "kirkwood", "sierra at tahoe")),
    "Yosemite": ("California", ("yosemite", "half dome", "tunnel view", "el capitan")),
    "Big Sur": ("California", ("big sur", "mcway falls")),
    "Mammoth Lakes": ("California", ("mammoth",)),
    "Napa Valley": ("California", ("napa", "sonoma")),
    "Santa Cruz": ("California", ("santa cruz",)),
    "San Francisco": ("California", ("san francisco", "sf ", "the city")),
    "Los Angeles": ("California", ("los angeles", " la ", "socal")),
    "San Diego": ("California", ("san diego",)),
    "Joshua Tree": ("California", ("joshua tree",)),
    "Las Vegas": ("Nevada", ("vegas", "las vegas")),
    "Portland": ("Oregon", ("portland",)),
    "Seattle": ("Washington", ("seattle",)),
    "New York City": ("New York", ("nyc", "new york")),
    "Chicago": ("Illinois", ("chicago",)),
    "Austin": ("Texas", ("austin",)),
    "Miami": ("Florida", ("miami",)),
    "Mexico City": ("Mexico", ("cdmx", "mexico city")),
    "Tokyo": ("Japan", ("tokyo",)),
}

# ---------------------------------------------------------------------------
# Intent, stance, tone
# ---------------------------------------------------------------------------

COMMIT = re.compile(
    r"\b(i'?m in\b|count me in|i'?ll book|i'?ll pay|let'?s do it|let'?s book|booking it|i'?m coming|i'?ll be there|"
    r"i'?m bringing|i can drive|i'?ll drive|sign me up|i'?m so in|already booked|deposit|venmo me)", re.I)
DOWN = re.compile(r"\b(i'?m down|i'?d be down|down for|i'?m game|sounds good|bet\b|say less|why not)", re.I)
TENTATIVE = re.compile(r"\b(maybe|might|probably|possibly|could work|depends|if\b|idk|not sure|we'?ll see|"
                       r"down if|in if|tentatively|kinda)", re.I)
DECLINE = re.compile(r"\b(i'?m out\b|can'?t make it|count me out|i'?ll pass|not going|i can'?t go|"
                     r"no way i|not for me|hard pass|won'?t be able)", re.I)
STRONG = re.compile(r"\b(actually|need to|have to|we should|let'?s|fr\b|for real|make this happen|no matter what|"
                    r"non-negotiable|need this|so sick|elite|all i want|we need|has to happen|are we ever|"
                    r"still the dream)", re.I)
HYPE = re.compile(r"(!!|\bsick\b|\binsane\b|\belite\b|\bobsessed\b|\bdream\b|\bcrying\b|\bneed this\b|"
                  r"\bso good\b|\bperfect\b|\bunreal\b|\bno matter what\b|non-negotiable|\bi said what i said\b|"
                  r"\bliterally all i want\b|\bevery single day\b|\bSAME\b)", re.I)
LOWKEY = re.compile(r"\b(lowkey|kinda|sorta|ngl)\b", re.I)
HUMOR_TEXT = re.compile(r"\b(lol|lmao|lmfao|haha+|hehe|jk|just kidding|😂|💀|🤣)", re.I)
HUMOR_EMOJI = ("😂", "💀", "🤣", "😆", "😹")
QUESTION_JOKE = re.compile(r"\bwho (is|tf is|even) (waking|getting|going)", re.I)
NEGATION = re.compile(r"\b(not|no|never|hate|don'?t|can'?t stand|rather not|isn'?t|not a good|bad at|"
                      r"skip|sick of|over it|terrible at)\b", re.I)
RATHER = re.compile(r"(?:i'?d\s+)?rather\s+(?:do\s+|have\s+|go\s+)?(?P<a>.+?)\s+than\s+(?P<b>.+?)(?:[.!?,]|$)", re.I)
TRIGGER = re.compile(
    r"\b(are we ever|we (actually )?need to|let'?s (actually )?(go|do|make|plan|book)|we should (actually )?(go|do|plan)|"
    r"make this happen|have to plan|who'?s in|when are we)", re.I)
TIMING = re.compile(
    r"\b(after finals|before break ends|winter break|spring break|summer|this winter|next weekend|this weekend|"
    r"long weekend|thanksgiving( break)?|in (january|february|march|april|may|june|july|august|september|october|"
    r"november|december)|in spring|in the spring|in fall|next month|before (christmas|new year'?s))\b", re.I)

POSITIVE_REACTIONS = {"😍": 1.0, "❤️": 1.0, "❤": 1.0, "🔥": 1.0, "💯": 0.9, "👍": 0.6, "🙏": 0.6, "🙌": 0.9,
                      "🥹": 0.6, "😭": 0.3, "🤩": 1.0, "✅": 0.8, "🍕": 0.6, "⛷️": 1.0, "🏂": 1.0}
NEGATIVE_REACTIONS = {"👎": -0.8, "🙄": -0.5, "😬": -0.3}


def reaction_value(emoji: str) -> float:
    """Polarity of a reaction. Humor reactions are 0: laughing at a message is not support."""
    if emoji in HUMOR_EMOJI:
        return 0.0
    return POSITIVE_REACTIONS.get(emoji, NEGATIVE_REACTIONS.get(emoji, 0.3))


# ---------------------------------------------------------------------------
# Matching helpers
# ---------------------------------------------------------------------------

def _alias_regex(alias: str) -> re.Pattern:
    a = re.escape(alias.strip().lower()).replace(r"\_", "[_ ]").replace(r"\ ", r"[\s_-]+")
    return re.compile(rf"(?<![a-z]){a}(?![a-z])")


_OPTION_PATTERNS = [(o.key, [_alias_regex(a) for a in o.aliases]) for o in OPTIONS]
_DEST_PATTERNS = [(name, [_alias_regex(name)] + [_alias_regex(a) for a in aliases])
                  for name, (_, aliases) in DESTINATIONS.items()]


def canonical_value(value: str) -> str:
    v = value.strip().lower().replace(" ", "_").replace("-", "_")
    if v in OPTION_BY_KEY:
        return v
    if v in VALUE_ALIASES:
        return VALUE_ALIASES[v]
    for key, pats in _OPTION_PATTERNS:
        if any(p.search(v.replace("_", " ")) for p in pats):
            return key
    return v


def find_options(text: str) -> list[tuple[str, int]]:
    """Return (option_key, char_position) for every option mentioned in text."""
    low = " " + text.lower() + " "
    out: list[tuple[str, int]] = []
    for key, pats in _OPTION_PATTERNS:
        positions = [m.start() for p in pats for m in p.finditer(low)]
        if positions:
            out.append((key, min(positions)))
    return out


def find_destinations(text: str) -> list[str]:
    low = " " + text.lower() + " "
    return [name for name, pats in _DEST_PATTERNS if any(p.search(low) for p in pats)]


def resolve_place(hint: Optional[str]) -> Optional[str]:
    """Map a free-text location hint ('Kings Beach, Lake Tahoe') onto a canonical destination."""
    if not hint:
        return None
    found = find_destinations(hint)
    if found:
        return found[0]
    return hint.split(",")[-1].strip() or None


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------

_MONEY = r"\$?\s?(\d{2,5}(?:\.\d{1,2})?)\s?(?:k\b)?(?:\s?(?:dollars|bucks|usd))?"
HARD_BUDGET = [
    re.compile(_MONEY + r"\s+(?:is\s+)?(?:my\s+)?(?:absolute\s+|hard\s+|total\s+)?(?:max|limit|cap|ceiling)\b", re.I),
    re.compile(r"\b(?:absolute\s+max|hard\s+max|hard\s+cap|max(?:imum)?\s+(?:is|of)?|can'?t\s+(?:go|spend|do)\s+"
               r"(?:over|above|more\s+than)|no\s+more\s+than|not\s+a\s+(?:dollar|cent)\s+over)\s*" + _MONEY, re.I),
]
SOFT_BUDGET = [
    re.compile(r"\b(?:ideally|preferably|hopefully|rather|like)?\s*(?:under|below|less\s+than|around|about|~)\s*" + _MONEY, re.I),
    re.compile(_MONEY + r"\s+(?:or\s+less|ish|tops)\b", re.I),
]


@dataclass
class BudgetStatement:
    soft: Optional[float] = None
    hard: Optional[float] = None
    sensitive: bool = False


def parse_budget(text: str) -> BudgetStatement:
    """'ideally under 200 all in, 240 is my absolute max' -> soft 200, hard 240."""
    out = BudgetStatement()
    hard_spans: list[tuple[int, int]] = []
    for pat in HARD_BUDGET:
        for m in pat.finditer(text):
            val = float(m.group(1))
            if 10 <= val <= 20000:
                out.hard = val if out.hard is None else min(out.hard, val)
                hard_spans.append(m.span())
    for pat in SOFT_BUDGET:
        for m in pat.finditer(text):
            if any(a <= m.start(1) < b for a, b in hard_spans):
                continue
            val = float(m.group(1))
            if 10 <= val <= 20000:
                out.soft = val if out.soft is None else min(out.soft, val)
    if out.hard is not None and out.soft is not None and out.soft > out.hard:
        out.soft = out.hard
    low = text.lower()
    out.sensitive = bool(out.hard or out.soft) or any(w in low for w in ("expensive", "cheap", "broke", "budget",
                                                                            "afford", "too much money", "pricey"))
    return out


# ---------------------------------------------------------------------------
# Blockers and logistics
# ---------------------------------------------------------------------------

WEEKDAYS = {"monday": 0, "mondays": 0, "mon": 0, "tuesday": 1, "tuesdays": 1, "tue": 1, "wednesday": 2,
            "wednesdays": 2, "wed": 2, "thursday": 3, "thursdays": 3, "thu": 3, "friday": 4, "fridays": 4, "fri": 4,
            "saturday": 5, "saturdays": 5, "sat": 5, "sunday": 6, "sundays": 6, "sun": 6}
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                           "september", "october", "november", "december"])}
MONTHS.update({m[:3]: i for m, i in list(MONTHS.items())})

EXAM = re.compile(r"\b(midterm|final exam|exam|test|quiz|finals|presentation|deadline|essay due|lab report|"
                  r"interview)\b", re.I)
WORK = re.compile(r"\b(i work|work(?:ing)?\s+(?:on\s+)?(?:fridays|saturdays|sundays|mondays|weekends)|shift|"
                  r"on call|closing shift)\b", re.I)
DAY_OF_MONTH = re.compile(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b|\b(" + "|".join(sorted(MONTHS, key=len, reverse=True))
                          + r")\.?\s+(\d{1,2})\b|\b(\d{1,2})/(\d{1,2})\b", re.I)
RECURRING_DAY = re.compile(r"\b(mondays|tuesdays|wednesdays|thursdays|fridays|saturdays|sundays|weekends)\b", re.I)
UNTIL = re.compile(r"\b(?:till|until|til|to)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", re.I)
COURSE = re.compile(r"\b([a-z]{2,5}\s?\d{1,3}[a-z]?)\b", re.I)
LONG_WEEKEND_LIMIT = re.compile(r"can'?t be gone (?:the )?(?:whole|entire|full) (?:long )?weekend", re.I)
SEATS = re.compile(r"\b(?:fits|seats|holds)\s+(\d{1,2})\b|\b(\d{1,2})[-\s]seat(?:er)?\b", re.I)
DRIVE_OFFER = re.compile(r"\b(i can drive|i'?ll drive|i have a car|i can take my car|my car fits)\b", re.I)


@dataclass
class Blocker:
    kind: str                       # exam | work | other
    public_reason: str
    on_date: Optional[date] = None
    weekday: Optional[int] = None   # recurring weekly blocker
    until: Optional[time] = None
    soft_note: Optional[str] = None


def resolve_day(text: str, sent: datetime, window: Optional[tuple[date, date]] = None) -> Optional[date]:
    """Resolve 'the 19th' / 'jan 19' / '1/19' relative to the message date.

    A bare day-of-month picks the next occurrence; if a planning window is known and an
    occurrence falls inside it, that one wins (a midterm 'the 19th' mentioned on Dec 18
    for a January trip means Jan 19).
    """
    m = DAY_OF_MONTH.search(text)
    if not m:
        return None
    base = sent.date()
    try:
        if m.group(2):
            month, day = MONTHS[m.group(2).lower()[:3] if m.group(2).lower()[:3] in MONTHS else m.group(2).lower()], int(m.group(3))
            cand = date(base.year, month, day)
            return cand if cand >= base else date(base.year + 1, month, day)
        if m.group(4):
            month, day = int(m.group(4)), int(m.group(5))
            cand = date(base.year, month, day)
            return cand if cand >= base else date(base.year + 1, month, day)
        day = int(m.group(1))
    except ValueError:
        return None
    if not 1 <= day <= 31:
        return None
    candidates = []
    y, mo = base.year, base.month
    for _ in range(4):
        try:
            d = date(y, mo, day)
            if d >= base:
                candidates.append(d)
        except ValueError:
            pass
        mo += 1
        if mo > 12:
            y, mo = y + 1, 1
    if not candidates:
        return None
    if window:
        inside = [d for d in candidates if window[0] <= d <= window[1]]
        if inside:
            return inside[0]
    return candidates[0]


def parse_blockers(text: str, sent: datetime, window: Optional[tuple[date, date]] = None) -> list[Blocker]:
    out: list[Blocker] = []
    exam = EXAM.search(text)
    if exam and re.search(r"\b(after|before|post)\s+" + re.escape(exam.group(1)), text, re.I):
        exam = None
    if exam:
        course = None
        for cm in COURSE.finditer(text):
            if any(ch.isdigit() for ch in cm.group(1)) and not re.match(r"^\d", cm.group(1)):
                course = cm.group(1)
                break
        word = exam.group(1).lower()
        b = Blocker(kind="exam", public_reason="exam" if word in ("midterm", "exam", "final exam", "finals", "test", "quiz")
                    else "deadline", on_date=resolve_day(text, sent, window))
        if LONG_WEEKEND_LIMIT.search(text):
            b.soft_note = "can't be away the whole long weekend"
        _ = course  # course names are private; only the public reason travels
        if b.on_date or b.soft_note:
            out.append(b)
    if WORK.search(text):
        rec = RECURRING_DAY.search(text)
        until = UNTIL.search(text)
        t = None
        if until:
            hour = int(until.group(1))
            ampm = (until.group(3) or "").lower()
            if ampm == "pm" and hour < 12 or (not ampm and 1 <= hour <= 7):
                hour += 12
            t = time(min(hour, 23), int(until.group(2) or 0))
        wd = WEEKDAYS.get(rec.group(1).lower()) if rec and rec.group(1).lower() != "weekends" else None
        out.append(Blocker(kind="work", public_reason="work shift", weekday=wd, until=t,
                           on_date=None if wd is not None else resolve_day(text, sent, window)))
    return out


def parse_seats(text: str) -> Optional[int]:
    m = SEATS.search(text)
    if not m:
        return None
    n = int(m.group(1) or m.group(2))
    return n if 2 <= n <= 15 else None


# ---------------------------------------------------------------------------
# Message classification
# ---------------------------------------------------------------------------

@dataclass
class MessageFeatures:
    intent: str = "casual"                     # IntentStrength
    commit: bool = False
    down: bool = False
    tentative: bool = False
    decline: bool = False
    humor: bool = False
    joke_question: bool = False
    hype: float = 0.0
    lowkey: bool = False
    trigger: bool = False
    timing: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)


def classify(text: str) -> MessageFeatures:
    f = MessageFeatures()
    f.commit = bool(COMMIT.search(text))
    f.down = bool(DOWN.search(text))
    f.tentative = bool(TENTATIVE.search(text))
    f.decline = bool(DECLINE.search(text))
    f.humor = bool(HUMOR_TEXT.search(text))
    f.joke_question = bool(QUESTION_JOKE.search(text))
    f.lowkey = bool(LOWKEY.search(text))
    f.trigger = bool(TRIGGER.search(text))
    f.timing = sorted({m.group(0).lower() for m in TIMING.finditer(text)})
    hype_hits = len(HYPE.findall(text)) + (1 if re.search(r"[A-Z]{4,}", text) else 0) + text.count("!") // 2
    f.hype = min(1.0, 0.35 * hype_hits)
    strong = bool(STRONG.search(text))

    cond = re.search(r"\b(?:down|in|go|come)\s+if\s+(.+?)(?:[.,!?]|$)", text, re.I) or \
        re.search(r"\bif\s+(it'?s\s+.+?|we\s+.+?)(?:[.,!?]|$)", text, re.I)
    if cond:
        f.conditions.append("if " + cond.group(1).strip()[:60])
    but = re.search(r"\bbut\s+(.+?)(?:[.!?]|$)", text, re.I)
    if but and (f.commit or f.down):
        f.conditions.append(but.group(1).strip()[:80])

    if f.decline:
        f.intent = "casual"
    elif f.commit:
        f.intent = "committed"
    elif (f.humor or f.joke_question) and not strong and not f.down and not RATHER.search(text):
        f.intent = "joke"
    elif f.down and (f.tentative or f.conditions):
        f.intent = "tentative"
    elif RATHER.search(text):
        f.intent = "tentative" if f.lowkey else "strong"
    elif strong or f.down or f.hype >= 0.7:
        f.intent = "strong" if not f.lowkey or strong else "tentative"
    elif f.tentative or "?" in text or (f.timing and find_destinations(text)):
        f.intent = "tentative"
    return f


def negative_options(text: str, mentioned: list[tuple[str, int]]) -> dict[str, float]:
    """Polarity overrides for mentioned options: 'rather A than B' makes B negative; a negation
    shortly before an option ('not a good skier', "don't want to ski") makes it negative."""
    pol: dict[str, float] = {}
    low = text.lower()
    rm = RATHER.search(text)
    if rm:
        for key, _ in find_options(rm.group("a")):
            pol[key] = 1.0
        for key, _ in find_options(rm.group("b")):
            pol[key] = -0.8
    for key, pos in mentioned:
        if key in pol:
            continue
        window = low[max(0, pos - 28):pos]
        if NEGATION.search(window) and not re.search(r"\bno matter\b", window):
            pol[key] = -0.7
    return pol


def next_weekdays(weekday: int, start: date, end: date) -> list[date]:
    d = start + timedelta(days=(weekday - start.weekday()) % 7)
    out = []
    while d <= end:
        out.append(d)
        d += timedelta(days=7)
    return out
