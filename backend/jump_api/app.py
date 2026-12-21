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

from fastapi import Depends, FastAPI, Request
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
from .media import MediaStore
from .media import from_env as media_from_env
from .memories import router as memories_router
from .plans import router as plans_router
from .ratelimit import rate_limit
from .registry import HANDLERS, accepted

log = logging.getLogger("jump.api")
DEFAULT_MAX_BODY = 5_000_000            # /v1/run (engine payloads)
PHOTO_BODY = 11 * 1024 * 1024           # /v1/plans/{id}/memories: one photo up to 10 MB plus form overhead
JSON_BODY = 1024 * 1024                 # everything else


class RunRequest(BaseModel):
    contract: str
    payload: dict[str, Any] = {}
    request_id: Optional[str] = None


class BodyTooLarge(Exception):
    def __init__(self, limit: int):
        super().__init__(limit)
        self.limit = limit


def body_limit_for(path: str, run_max: int = DEFAULT_MAX_BODY) -> int:
    if path.startswith("/v1/plans/") and path.rstrip("/").endswith("/memories"):
        return PHOTO_BODY
    if path.rstrip("/") == "/v1/run":
        return run_max
    return JSON_BODY


def _error(status: int, error: str, contract: str = "", request_id: Optional[str] = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={
        "request_id": request_id or "", "contract": contract, "ok": False, "payload": {}, "error": error,
        "is_mock": False})


class BodyLimit:
    """Reject request bodies over the path's cap (photos 11 MB, /v1/run 5 MB, else 1 MB): by Content-Length up
    front, or while streaming."""

    def __init__(self, app, run_max: int = DEFAULT_MAX_BODY):
        self.app = app
        self.run_max = run_max

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = body_limit_for(scope.get("path", ""), self.run_max)
        length = dict(scope.get("headers") or []).get(b"content-length")
        if length is not None and length.isdigit() and int(length) > limit:
            await _error(413, f"Request body is over {limit:,} bytes.")(scope, receive, send)
            return
        seen = 0

        async def limited():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise BodyTooLarge(limit)
            return message

        await self.app(scope, limited, send)


def default_store() -> KeyValueStore:
    root = Path(os.getenv("JUMP_DATA_DIR", ".jump-data"))
    return JsonFileStore(root / "kv.json")


def create_app(store: Optional[KeyValueStore] = None, engine: Optional[Engine] = None,
               media: Optional[MediaStore] = None) -> FastAPI:
    """``store`` keeps demo event state; ``engine`` is the plan database (SQLite tables are created here; on Postgres
    run ``python -m jump_api.db init`` once); ``media`` stores photos (default: ``media.from_env()``)."""
    kv = store if store is not None else default_store()
    engine = engine if engine is not None else make_engine()
    if engine.url.get_backend_name() == "sqlite":
        init_db(engine)
    max_body = int(os.getenv("JUMP_API_MAX_BODY", DEFAULT_MAX_BODY))
    app = FastAPI(title="Jump API", version=__version__, dependencies=[Depends(rate_limit)])
    app.state.engine = engine
    app.state.sessions = session_factory(engine)
    app.state.media = media if media is not None else media_from_env()
    app.add_middleware(BodyLimit, run_max=max_body)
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
        return _error(413, f"Request body is over {exc.limit:,} bytes.")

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

    app.include_router(memories_router)   # before plans: its /memories/{id} routes must win over /{kind}/{id}
    app.include_router(plans_router)
    return app
