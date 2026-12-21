"""Request bodies for the plan API, with the size and range limits a public site needs."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional, get_args
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from jump_synapse import lexicon

INTEREST_KEYS = {o.key for o in lexicon.OPTIONS if o.component}
MAX_SPAN_DAYS = 120
Feature = Literal["hot_tub", "fireplace", "lake_view", "lakefront", "full_kitchen", "sauna", "pool", "pet_friendly",
                  "accessible"]
PLACE_FEATURES: tuple[str, ...] = get_args(Feature)


def interests_list() -> list[dict]:
    return [{"key": o.key, "label": o.label} for o in lexicon.OPTIONS if o.component]


def _check_tz(v: Optional[str]) -> Optional[str]:
    if v is None:
        return v
    try:
        ZoneInfo(v)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Unknown time zone. Use an IANA name like America/Los_Angeles.")
    return v


def check_dates(start: date, end: date, nights_min: int, nights_max: int, check_past: bool = True) -> None:
    """The date rules for creating a plan and for changing its dates. Raises ValueError with a readable message."""
    if end < start:
        raise ValueError("The end date is before the start date.")
    if (end - start).days > MAX_SPAN_DAYS:
        raise ValueError(f"Pick a date range of {MAX_SPAN_DAYS} days or less.")
    if check_past and start < datetime.now(timezone.utc).date() - timedelta(days=1):
        raise ValueError("The dates are in the past.")
    if nights_max < nights_min:
        raise ValueError("Maximum nights is less than minimum nights.")


def _check_known_interest(v: str) -> str:
    if v not in INTEREST_KEYS:
        raise ValueError(f"Unknown interest: {v}")
    return v


CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")    # control characters other than tab and newline
MULTILINE = {"chat_text"}


class Strict(BaseModel):
    """Trims text, rejects control characters (they could inject lines into calendar files) and fields the API
    doesn't know (a typo shouldn't be silently ignored)."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("*")
    @classmethod
    def _plain_text(cls, v, info):
        if isinstance(v, str) and (CONTROL.search(v) or ("\n" in v and info.field_name not in MULTILINE)):
            raise ValueError("Use plain text, on one line.")
        return v


class CreatePlan(Strict):
    organizer_name: str = Field(min_length=1, max_length=60)
    idea: str = Field(min_length=1, max_length=500)
    date_start: date
    date_end: date
    chat_text: Optional[str] = Field(None, max_length=100_000)
    origin: Optional[str] = Field(None, max_length=120)
    nights_min: int = Field(1, ge=1, le=14)
    nights_max: int = Field(3, ge=1, le=14)
    tz: str = "America/Los_Angeles"

    _tz = field_validator("tz")(_check_tz)

    @model_validator(mode="after")
    def _dates(self):
        check_dates(self.date_start, self.date_end, self.nights_min, self.nights_max)
        return self


class JoinPlan(Strict):
    name: str = Field(min_length=1, max_length=60)


class PatchPlan(Strict):
    """Any subset of the plan's settings. ``destination``, ``origin`` and ``gas_price`` may be set to null."""
    title: Optional[str] = Field(None, min_length=1, max_length=120)
    destination: Optional[str] = Field(None, max_length=120)
    origin: Optional[str] = Field(None, max_length=120)
    date_start: Optional[date] = None
    date_end: Optional[date] = None
    nights_min: Optional[int] = Field(None, ge=1, le=14)
    nights_max: Optional[int] = Field(None, ge=1, le=14)
    tz: Optional[str] = None
    gas_price: Optional[float] = Field(None, ge=1, le=15)

    _tz = field_validator("tz")(_check_tz)

    @model_validator(mode="after")
    def _required_stay_set(self):
        for f in ("title", "date_start", "date_end", "nights_min", "nights_max", "tz"):
            if f in self.model_fields_set and getattr(self, f) is None:
                raise ValueError(f"{f} can't be empty.")
        return self


class NewPlace(Strict):
    name: str = Field(min_length=1, max_length=120)
    price_per_night: float = Field(ge=1, le=20_000)
    sleeps: int = Field(ge=1, le=50)
    drive_hours: float = Field(ge=0.1, le=24)
    url: Optional[str] = Field(None, max_length=500)
    fees: float = Field(0, ge=0, le=20_000)
    bedrooms: Optional[int] = Field(None, ge=1, le=30)
    distance_miles: Optional[float] = Field(None, ge=1, le=3000)
    features: list[Feature] = Field(default_factory=list, max_length=len(PLACE_FEATURES) * 2)

    @field_validator("url")
    @classmethod
    def _web_link(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return None
        parts = urlsplit(v)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError("The link must start with http:// or https://.")
        return v

    @field_validator("features")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))


class NewActivity(Strict):
    name: str = Field(min_length=1, max_length=120)
    price_per_person: float = Field(ge=0, le=5000)
    interest: str
    hours: float = Field(2, ge=0.5, le=12)
    weather_sensitive: bool = False

    _interest = field_validator("interest")(_check_known_interest)


class NewRental(Strict):
    name: str = Field(min_length=1, max_length=120)
    seats: int = Field(ge=2, le=15)
    price_per_day: float = Field(ge=1, le=2000)
    mpg: Optional[float] = Field(None, ge=10, le=80)


class DateSpan(Strict):
    start: date
    end: date

    @model_validator(mode="after")
    def _order(self):
        if self.end < self.start:
            raise ValueError("An unavailable range ends before it starts.")
        return self


class Answers(Strict):
    interests: dict[str, float] = Field(default_factory=dict, max_length=20)
    budget_max: float = Field(ge=10, le=20_000)
    unavailable: list[DateSpan] = Field(default_factory=list, max_length=20)
    unavailable_text: Optional[str] = Field(None, max_length=500)
    car_seats: Optional[int] = Field(None, ge=2, le=9)

    @field_validator("interests")
    @classmethod
    def _known(cls, v: dict[str, float]) -> dict[str, float]:
        unknown = sorted(set(v) - INTEREST_KEYS)
        if unknown:
            raise ValueError(f"Unknown interests: {', '.join(unknown)}")
        if any(not 0 <= x <= 1 for x in v.values()):
            raise ValueError("Interest weights go from 0 to 1.")
        return v


class ChooseOption(Strict):
    label: Literal["best_overall", "best_value", "most_memorable"]


class RsvpBody(Strict):
    status: Literal["in", "maybe", "out"]
