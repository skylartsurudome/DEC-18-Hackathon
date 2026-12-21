"""Database engine and sessions. SQLite locally (``$JUMP_DATA_DIR/jump.db``, default ``.jump-data``), Postgres in
production (``DATABASE_URL``).

    python -m jump_api.db init     # create the tables (idempotent)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterator, Optional

from fastapi import Depends, Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

from .models import Base


def default_url() -> str:
    return f"sqlite:///{Path(os.getenv('JUMP_DATA_DIR', '.jump-data')) / 'jump.db'}"


def make_engine(url: Optional[str] = None) -> Engine:
    url = url or os.getenv("DATABASE_URL") or default_url()
    if url.startswith("sqlite"):
        if url in ("sqlite://", "sqlite:///:memory:"):
            engine = create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
        else:
            path = url.split("///", 1)[-1]
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            engine = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _):   # SQLite ignores ON DELETE CASCADE unless foreign keys are switched on
            dbapi_conn.execute("PRAGMA foreign_keys=ON")
        return engine
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    # Supabase's transaction pooler: no client-side pool, no prepared statements.
    return create_engine(url, poolclass=NullPool, connect_args={"prepare_threshold": None})


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)


def session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_session(request: Request) -> Iterator[Session]:
    """FastAPI dependency: one session per request (bound to this app's engine); commit on success, roll back on error.
    Always use it as ``SessionDep``: the commit then happens before the response is sent, so a request never reports
    success for changes that weren't saved."""
    session = request.app.state.sessions()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


SessionDep = Depends(get_session, scope="function")


if __name__ == "__main__":
    if sys.argv[1:] == ["init"]:
        eng = make_engine()
        init_db(eng)
        print(f"tables ready at {eng.url.render_as_string(hide_password=True)}")
    else:
        print("usage: python -m jump_api.db init")
        sys.exit(2)
