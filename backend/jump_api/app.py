"""FastAPI app: GET /health, POST /v1/run (one endpoint for all four engines) and the plan API (``plans.py``).

The /v1/run request and response JSON keep the shape the website already speaks:
    request  {"contract": str, "payload": object, "request_id"?: str}
    response {"request_id", "contract", "ok", "payload", "error", "is_mock"}
Every error, from any route, carries ``"ok": false`` and a readable ``"error"``.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import Engine
from starlette.exceptions import HTTPException as StarletteHTTPException

from jump_shared.contracts import to_payload
from jump_shared.ids import new_id

from . import __version__
from .db import init_db, make_engine, session_factory
from .kv import JsonFileStore, KeyValueStore
from .plans import router as plans_router
from .registry import HANDLERS, accepted

log = logging.getLogger("jump.api")
DEFAULT_MAX_BODY = 5_000_000


class RunRequest(BaseModel):
    contract: str
    payload: dict[str, Any] = {}
    request_id: Optional[str] = None


class BodyTooLarge(Exception):
    pass


def _error(status: int, error: str, contract: str = "", request_id: Optional[str] = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={
        "request_id": request_id or "", "contract": contract, "ok": False, "payload": {}, "error": error,
        "is_mock": False})


class BodyLimit:
    """Reject request bodies over ``max_body`` bytes: by Content-Length up front, or while streaming."""

    def __init__(self, app, max_body: int):
        self.app = app
        self.max_body = max_body

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        length = dict(scope.get("headers") or []).get(b"content-length")
        if length is not None and length.isdigit() and int(length) > self.max_body:
            await _error(413, f"Request body is over {self.max_body:,} bytes.")(scope, receive, send)
            return
        seen = 0

        async def limited():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.max_body:
                    raise BodyTooLarge()
            return message

        await self.app(scope, limited, send)


def default_store() -> KeyValueStore:
    root = Path(os.getenv("JUMP_DATA_DIR", ".jump-data"))
    return JsonFileStore(root / "kv.json")


def create_app(store: Optional[KeyValueStore] = None, engine: Optional[Engine] = None) -> FastAPI:
    """``store`` keeps demo event state; ``engine`` is the plan database (SQLite tables are created here; on Postgres
    run ``python -m jump_api.db init`` once)."""
    kv = store if store is not None else default_store()
    engine = engine if engine is not None else make_engine()
    if engine.url.get_backend_name() == "sqlite":
        init_db(engine)
    max_body = int(os.getenv("JUMP_API_MAX_BODY", DEFAULT_MAX_BODY))
    app = FastAPI(title="Jump API", version=__version__)
    app.state.engine = engine
    app.state.sessions = session_factory(engine)
    app.add_middleware(BodyLimit, max_body=max_body)
    app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)   # option lists can be large

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        return JSONResponse(status_code=exc.status_code, content={"ok": False, "error": exc.detail},
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _bad_request(request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(x) for x in first.get("loc", []))
        return _error(422, f"Invalid request: {first.get('msg', 'malformed JSON')} ({where})"[:500])

    @app.exception_handler(BodyTooLarge)
    async def _too_large(request: Request, exc: BodyTooLarge):
        return _error(413, f"Request body is over {max_body:,} bytes.")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    @app.post("/v1/run")
    def run(req: RunRequest):
        rid = req.request_id or new_id("request")
        handler = HANDLERS.get(req.contract)
        if handler is None:
            return _error(404, f"Unknown contract '{req.contract}'. Accepted: {', '.join(accepted())}",
                          req.contract, rid)
        try:
            result = handler(req.payload, kv)
        except ValueError as exc:   # includes pydantic ValidationError
            return _error(422, str(exc)[:500], req.contract, rid)
        except Exception:
            log.exception("handler %s failed", req.contract)
            return _error(500, "The engine hit an unexpected error. It has been logged.", req.contract, rid)
        prov = getattr(result, "provenance", None)
        return {"request_id": rid, "contract": type(result).__name__, "ok": True, "payload": to_payload(result),
                "error": None, "is_mock": bool(prov and prov.mode != "live")}

    app.include_router(plans_router)
    return app
