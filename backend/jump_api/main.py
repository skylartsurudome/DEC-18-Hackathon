"""ASGI entry point: ``uvicorn jump_api.main:app --port 8000``. Reads ``.env`` first (e.g. ``DATABASE_URL``)."""

from jump_shared.config import load_env

from .app import create_app

load_env()
app = create_app()
