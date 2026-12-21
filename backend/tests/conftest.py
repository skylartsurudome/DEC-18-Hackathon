import os

import pytest

os.environ.setdefault("ATLAS_OFFLINE", "1")   # deterministic weather in Atlas


@pytest.fixture(autouse=True)
def _scratch_state(tmp_path, monkeypatch):
    # Ordinal's learned-preferences file and the local database must never land in the repo during tests.
    monkeypatch.setenv("ORDINAL_STORE", str(tmp_path / "ordinal_learned.json"))
    monkeypatch.setenv("JUMP_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("DATABASE_URL", raising=False)


@pytest.fixture()
def engine():
    from jump_api.db import init_db, make_engine
    eng = make_engine("sqlite://")
    init_db(eng)
    return eng


@pytest.fixture()
def session(engine):
    from sqlalchemy.orm import Session
    with Session(engine) as s:
        yield s


@pytest.fixture()
def client(engine):
    from fastapi.testclient import TestClient

    from jump_api.app import create_app
    from jump_api.kv import MemoryStore
    return TestClient(create_app(MemoryStore(), engine))
