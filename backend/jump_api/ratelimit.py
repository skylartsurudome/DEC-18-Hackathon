"""Rate limits for a public site: no unbounded cost from anonymous traffic.

Every write (POST, PUT, PATCH, DELETE) counts against an hourly limit: per client IP for anonymous actions, per
plan for the expensive ones. Each attempt is recorded in its own transaction, so failed or invalid requests count
too. Set ``JUMP_RATE_LIMITS=off`` only for local development.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .models import RateEvent, utcnow

WINDOW_S = 3600
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# (method, route) -> (bucket, limit per hour, "ip" | "plan")
RULES: dict[tuple[str, str], tuple[str, int, str]] = {
    ("POST", "/v1/plans"): ("create_plan", 10, "ip"),
    ("POST", "/v1/plans/{plan_id}/join"): ("join", 30, "ip"),
    ("POST", "/v1/plans/{plan_id}/plan"): ("plan_run", 20, "plan"),
    ("POST", "/v1/plans/{plan_id}/memories"): ("memories", 120, "plan"),
    ("POST", "/v1/plans/{plan_id}/recap"): ("recap", 10, "plan"),
    ("POST", "/v1/run"): ("engine_run", 60, "ip"),     # sample-data demos: each run is real engine work
}
DEFAULT_RULE = ("write", 300, "ip")
KEEP = timedelta(days=1)  # no rate record (they hold IP addresses) outlives a day once anyone uses Jump again
SWEEP_S = 60              # at most one sweep a minute per process
_last_sweep = 0.0


def enabled() -> bool:
    return os.getenv("JUMP_RATE_LIMITS", "on").strip().lower() not in {"0", "off", "false", "no"}


def client_ip(request: Request) -> str:
    """First X-Forwarded-For hop (set by the website's proxy, which sits in front of this private API), else the
    socket peer."""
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


def rate_limit(request: Request) -> None:
    """App-wide dependency: counts every write before the endpoint runs (in its own transaction)."""
    if request.method not in WRITE_METHODS or not enabled():
        return
    route = request.scope.get("route")
    bucket, limit, per = RULES.get((request.method, getattr(route, "path", request.url.path)), DEFAULT_RULE)
    key = request.path_params.get("plan_id") if per == "plan" else client_ip(request)
    with request.app.state.sessions() as session:
        check(session, bucket, f"{per}:{key or 'unknown'}", limit)
        session.commit()
