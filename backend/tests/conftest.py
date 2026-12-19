import os

import pytest

os.environ.setdefault("ATLAS_OFFLINE", "1")   # deterministic weather in Atlas


@pytest.fixture(autouse=True)
def _ordinal_store(tmp_path, monkeypatch):
    # Ordinal's learned-preferences file must never land in the repo during tests.
    monkeypatch.setenv("ORDINAL_STORE", str(tmp_path / "ordinal_learned.json"))


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from jump_api.app import create_app
    from jump_api.kv import MemoryStore
    return TestClient(create_app(MemoryStore()))
