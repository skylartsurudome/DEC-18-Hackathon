"""Rate limits for a public site: no unbounded cost from anonymous traffic.

Every write (POST, PUT, PATCH, DELETE) counts against an hourly limit per client IP. The expensive actions also
have their own limit per IP, and one per plan that only the plan's own members count against: a stranger can't
use up a plan's limits and lock its organizer out, and requests for plans that don't exist leave no per-plan
records. Each attempt is recorded in its own transaction, so failed or invalid requests count too. Set
``JUMP_RATE_LIMITS=off`` only for local development.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .models import Participant, RateEvent, utcnow
from .security import hash_token

WINDOW_S = 3600
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
WRITE_LIMIT = 300    # every write, per client IP per hour
# (method, route) -> (bucket, limit per hour per client IP, limit per hour per plan); None means no such limit
RULES: dict[tuple[str, str], tuple[str, Optional[int], Optional[int]]] = {
    ("POST", "/v1/plans"): ("create_plan", 10, None),
    ("POST", "/v1/plans/{plan_id}/join"): ("join", 30, None),
    ("POST", "/v1/plans/{plan_id}/plan"): ("plan_run", 60, 20),
    ("POST", "/v1/plans/{plan_id}/memories"): ("memories", None, 120),
    ("POST", "/v1/plans/{plan_id}/recap"): ("recap", 30, 10),
    ("POST", "/v1/run"): ("engine_run", 60, None),     # sample-data demos: each run is real engine work
}
KEY_MAX = 128        # the column's size
KEEP = timedelta(days=1)  # no rate record (they hold IP addresses) outlives a day once anyone uses Jump again
SWEEP_S = 60              # at most one sweep a minute per process
_last_sweep = 0.0


def enabled() -> bool:
    return os.getenv("JUMP_RATE_LIMITS", "on").strip().lower() not in {"0", "off", "false", "no"}


def client_ip(request: Request) -> str:
    """The visitor's IP as the website's proxy reports it (this API is private: only that proxy reaches it in
    production): X-Jump-Client-IP, else the first X-Forwarded-For hop, else the socket peer."""
    own = (request.headers.get("x-jump-client-ip") or "").strip()
    if own:
        return own[:128]
    fwd = request.headers.get("x-forwarded-for")
    if fwd and fwd.split(",")[0].strip():
        return fwd.split(",")[0].strip()[:128]
    return (request.client.host if request.client else "unknown")[:128]


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def check(session: Session, bucket: str, key: str, limit: int, window_s: int = WINDOW_S,
          now: Optional[datetime] = None) -> None:
    """Record one event for (bucket, key), or raise 429 with Retry-After if the window is already full."""
    now = now or utcnow()
    key = key[:KEY_MAX]
    cutoff = now - timedelta(seconds=window_s)
    where = (RateEvent.bucket == bucket, RateEvent.key == key)
    global _last_sweep
    session.execute(delete(RateEvent).where(*where, RateEvent.at < cutoff))
    if time.monotonic() - _last_sweep >= SWEEP_S:
        session.execute(delete(RateEvent).where(RateEvent.at < now - KEEP))
        _last_sweep = time.monotonic()
    used = session.scalar(select(func.count()).select_from(RateEvent).where(*where))
    if used >= limit:
        oldest = _aware(session.scalar(select(func.min(RateEvent.at)).where(*where)))
        retry = max(1, int((oldest + timedelta(seconds=window_s) - now).total_seconds()) + 1)
        raise HTTPException(429, "Too many requests right now. Please try again in a little while.",
                            headers={"Retry-After": str(retry)})
    session.add(RateEvent(bucket=bucket, key=key, at=now))


def _member(session: Session, plan_id: Optional[str], token: Optional[str]) -> bool:
    if not plan_id or not token:
        return False
    found = session.scalar(select(Participant.id).where(Participant.plan_id == plan_id[:KEY_MAX],
                                                        Participant.token_hash == hash_token(token)))
    return found is not None


def rate_limit(request: Request) -> None:
    """App-wide dependency: counts every write before the endpoint runs (in its own transaction)."""
    if request.method not in WRITE_METHODS or not enabled():
        return
    route = request.scope.get("route")
    rule = RULES.get((request.method, getattr(route, "path", request.url.path)))
    ip = f"ip:{client_ip(request)}"
    with request.app.state.sessions() as session:
        check(session, "write", ip, WRITE_LIMIT)
        if rule:
            bucket, per_ip, per_plan = rule
            if per_ip is not None:
                check(session, bucket, ip, per_ip)
            plan_id = request.path_params.get("plan_id")
            if per_plan is not None and _member(session, plan_id, request.headers.get("x-jump-token")):
                check(session, bucket, f"plan:{plan_id}", per_plan)
        session.commit()
