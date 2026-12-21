"""Database models for real groups: plans, the people in them, what the organizer adds, memories, rate events.

All ids are long random strings (unguessable plan links). All times are UTC. Deleting a plan deletes everything in it.
"""

from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def new_id() -> str:
    """22-character URL-safe random id (128 bits)."""
    return secrets.token_urlsafe(16)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


def _id() -> Mapped[str]:
    return mapped_column(String(32), primary_key=True, default=new_id)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=utcnow)


def _plan_fk() -> Mapped[str]:
    return mapped_column(String(32), ForeignKey("plans.id", ondelete="CASCADE"), index=True)


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[str] = _id()
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    title: Mapped[str] = mapped_column(String(120))
    idea: Mapped[str] = mapped_column(String(500))
    destination: Mapped[Optional[str]] = mapped_column(String(120))
    origin: Mapped[Optional[str]] = mapped_column(String(120))
    date_start: Mapped[date] = mapped_column(Date)
    date_end: Mapped[date] = mapped_column(Date)
    tz: Mapped[str] = mapped_column(String(64), default="America/Los_Angeles")
    nights_min: Mapped[int] = mapped_column(Integer, default=1)
    nights_max: Mapped[int] = mapped_column(Integer, default=3)
    gas_price: Mapped[Optional[float]] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(16), default="collecting")
    chat_suggestions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    brief: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    schedule: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    results: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    proposal: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    recap: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)

    participants: Mapped[list["Participant"]] = relationship(back_populates="plan", cascade="all, delete-orphan",
                                                             order_by="Participant.created_at")
    places: Mapped[list["Place"]] = relationship(cascade="all, delete-orphan", order_by="Place.created_at")
    activities: Mapped[list["Activity"]] = relationship(cascade="all, delete-orphan", order_by="Activity.created_at")
    rentals: Mapped[list["Rental"]] = relationship(cascade="all, delete-orphan", order_by="Rental.created_at")
    memories: Mapped[list["Memory"]] = relationship(cascade="all, delete-orphan", order_by="Memory.created_at")
    rsvps: Mapped[list["Rsvp"]] = relationship(cascade="all, delete-orphan", order_by="Rsvp.id")


class Participant(Base):
    __tablename__ = "participants"

    id: Mapped[str] = _id()
    plan_id: Mapped[str] = _plan_fk()
    name: Mapped[str] = mapped_column(String(60))
    role: Mapped[str] = mapped_column(String(12), default="member")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    interests: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    budget_max: Mapped[Optional[float]] = mapped_column(Float)
    unavailable: Mapped[list[Any]] = mapped_column(JSON, default=list)
    unavailable_text: Mapped[Optional[str]] = mapped_column(String(500))
    car_seats: Mapped[Optional[int]] = mapped_column(Integer)
    answered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()

    plan: Mapped[Plan] = relationship(back_populates="participants")


class Place(Base):
    __tablename__ = "places"

    id: Mapped[str] = _id()
    plan_id: Mapped[str] = _plan_fk()
    name: Mapped[str] = mapped_column(String(120))
    url: Mapped[Optional[str]] = mapped_column(String(500))
    price_per_night: Mapped[float] = mapped_column(Float)
    fees: Mapped[float] = mapped_column(Float, default=0.0)
    sleeps: Mapped[int] = mapped_column(Integer)
    bedrooms: Mapped[Optional[int]] = mapped_column(Integer)
    drive_hours: Mapped[float] = mapped_column(Float)
    distance_miles: Mapped[Optional[float]] = mapped_column(Float)
    features: Mapped[list[Any]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = _created()


class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[str] = _id()
    plan_id: Mapped[str] = _plan_fk()
    name: Mapped[str] = mapped_column(String(120))
    price_per_person: Mapped[float] = mapped_column(Float, default=0.0)
    interest: Mapped[str] = mapped_column(String(32))
    hours: Mapped[float] = mapped_column(Float, default=2.0)
    weather_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created()


class Rental(Base):
    __tablename__ = "rentals"

    id: Mapped[str] = _id()
    plan_id: Mapped[str] = _plan_fk()
    name: Mapped[str] = mapped_column(String(120))
    seats: Mapped[int] = mapped_column(Integer)
    price_per_day: Mapped[float] = mapped_column(Float)
    mpg: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[datetime] = _created()


class Memory(Base):
    __tablename__ = "memories"

    id: Mapped[str] = _id()
    plan_id: Mapped[str] = _plan_fk()
    participant_id: Mapped[str] = mapped_column(String(32), ForeignKey("participants.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(8))
    text: Mapped[Optional[str]] = mapped_column(String(500))
    media_key: Mapped[Optional[str]] = mapped_column(String(200))
    content_type: Mapped[Optional[str]] = mapped_column(String(40))
    created_at: Mapped[datetime] = _created()


class Rsvp(Base):
    """One person's answer to the chosen option. A row per person (not a list inside the event), so answers that
    arrive at the same moment can't overwrite each other."""
    __tablename__ = "rsvps"
    __table_args__ = (UniqueConstraint("plan_id", "participant_id", name="uq_rsvps_plan_person"),)
    # Deleting a person already removes their answer in the database (ON DELETE CASCADE); that's expected.
    __mapper_args__ = {"confirm_deleted_rows": False}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = _plan_fk()
    participant_id: Mapped[str] = mapped_column(String(32), ForeignKey("participants.id", ondelete="CASCADE"),
                                                index=True)
    event_id: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(8))
    responded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class RateEvent(Base):
    __tablename__ = "rate_events"
    __table_args__ = (Index("ix_rate_events_bucket_key_at", "bucket", "key", "at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bucket: Mapped[str] = mapped_column(String(32))
    key: Mapped[str] = mapped_column(String(128))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
