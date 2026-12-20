"""Request bodies for the plan API, with the size and range limits a public site needs."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator

from jump_synapse import lexicon

INTEREST_KEYS = {o.key for o in lexicon.OPTIONS if o.component}
MAX_SPAN_DAYS = 120


def interests_list() -> list[dict]:
    return [{"key": o.key, "label": o.label} for o in lexicon.OPTIONS if o.component]


def _check_tz(v: str) -> str:
    try:
        ZoneInfo(v)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Unknown time zone. Use an IANA name like America/Los_Angeles.")
    return v


class CreatePlan(BaseModel):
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
        if self.date_end < self.date_start:
            raise ValueError("The end date is before the start date.")
        if (self.date_end - self.date_start).days > MAX_SPAN_DAYS:
            raise ValueError(f"Pick a date range of {MAX_SPAN_DAYS} days or less.")
        if self.date_start < datetime.now(timezone.utc).date() - timedelta(days=1):
            raise ValueError("The dates are in the past.")
        if self.nights_max < self.nights_min:
            raise ValueError("Maximum nights is less than minimum nights.")
        return self


class JoinPlan(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class DateSpan(BaseModel):
    start: date
    end: date

    @model_validator(mode="after")
    def _order(self):
        if self.end < self.start:
            raise ValueError("An unavailable range ends before it starts.")
        return self


class Answers(BaseModel):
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
