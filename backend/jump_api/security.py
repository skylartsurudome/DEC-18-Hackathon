"""Identity without accounts: a private token per person, stored on their device. Only its hash is in the database."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Optional

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_session
from .models import Participant, Plan, new_id  # noqa: F401  (new_id re-exported: security.new_id)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def get_plan(plan_id: str, session: Session = Depends(get_session)) -> Plan:
    plan = session.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(404, "This plan doesn't exist (or was deleted).")
    return plan


def _lookup(session: Session, token: Optional[str]) -> Optional[Participant]:
    if not token:
        return None
    h = hash_token(token)
    p = session.scalar(select(Participant).where(Participant.token_hash == h))
    return p if p is not None and hmac.compare_digest(p.token_hash, h) else None


def current_participant(plan: Plan = Depends(get_plan), x_jump_token: Optional[str] = Header(None),
                        session: Session = Depends(get_session)) -> Optional[Participant]:
    p = _lookup(session, x_jump_token)
    return p if p is not None and p.plan_id == plan.id else None


def require_participant(plan: Plan = Depends(get_plan), x_jump_token: Optional[str] = Header(None),
                        session: Session = Depends(get_session)) -> Participant:
    p = _lookup(session, x_jump_token)
    if p is None:
        raise HTTPException(401, "Join this plan first (your device has no valid token for it).")
    if p.plan_id != plan.id:
        raise HTTPException(403, "That token belongs to a different plan.")
    return p


def require_organizer(p: Participant = Depends(require_participant)) -> Participant:
    if p.role != "organizer":
        raise HTTPException(403, "Only the organizer can do that.")
    return p
