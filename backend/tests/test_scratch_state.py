"""The sample-data demos keep a little scratch state (demo RSVPs, consented feedback). Anyone can call the demos, so
that state is bounded, lives in the writable data folder, and a read-only disk never breaks a demo."""

import pytest


@pytest.mark.parametrize("kind", ["memory", "file"])
def test_demo_store_keeps_only_the_newest_keys(kind, tmp_path, monkeypatch):
    from jump_api import kv
    monkeypatch.setattr(kv, "MAX_KEYS", 3)
    store = kv.MemoryStore() if kind == "memory" else kv.JsonFileStore(tmp_path / "kv.json")
    for i in range(5):
        store.set(f"event:{i}", {"n": i})
    store.set("event:2", {"n": 22})          # updating a key makes it the newest
    store.set("event:5", {"n": 5})
    assert store.get("event:0") is None and store.get("event:1") is None and store.get("event:3") is None
    assert store.get("event:4") == {"n": 4} and store.get("event:2") == {"n": 22} and store.get("event:5") == {"n": 5}


def test_feedback_preferences_are_bounded(monkeypatch):
    from jump_api.kv import MemoryStore
    from jump_shared.contracts import Preference
    from jump_synapse import store as synapse_store
    from typing import get_args

    from jump_shared.contracts import PreferenceCategory
    CATEGORY = get_args(PreferenceCategory)[0]
    monkeypatch.setattr(synapse_store, "MAX_USERS", 2)
    s = MemoryStore()
    for u in ("a", "b", "c"):
        synapse_store.save_prefs(s, [Preference(preference_id=f"p_{u}", user_id=u, category=CATEGORY,
                                                value="skiing", sentiment=1.0, strength=0.8, confidence=0.9,
                                                user_confirmed=True)])
    assert list(synapse_store.load(s)) == ["b", "c"]


def test_ordinal_learning_lives_in_the_data_folder(tmp_path, monkeypatch):
    monkeypatch.delenv("ORDINAL_STORE", raising=False)
    monkeypatch.setenv("JUMP_DATA_DIR", str(tmp_path / "data"))
    from jump_api.app import create_app
    from jump_api.db import init_db, make_engine
    from jump_api.kv import MemoryStore
    engine = make_engine("sqlite://")
    init_db(engine)
    create_app(MemoryStore(), engine)
    import os
    assert os.environ["ORDINAL_STORE"] == str(tmp_path / "data" / "ordinal_learned.json")


def test_ordinal_never_crashes_on_a_read_only_disk(tmp_path, monkeypatch):
    from jump_ordinal import store
    blocker = tmp_path / "a-file"
    blocker.write_text("not a folder")
    monkeypatch.setenv("ORDINAL_STORE", str(blocker / "ordinal_learned.json"))   # its folder can't be created
    assert store.load() == {}
    from jump_ordinal.models import OrdinalFeedback
    fb = OrdinalFeedback(user_id="u1", outcome="declined", reason="too_early", consent_to_learn=True)
    assert store.record(fb) == {}


def test_ordinal_learning_is_bounded(tmp_path, monkeypatch):
    from jump_ordinal import store
    from jump_ordinal.models import OrdinalFeedback
    monkeypatch.setenv("ORDINAL_STORE", str(tmp_path / "learned.json"))
    monkeypatch.setattr(store, "MAX_USERS", 2)
    for u in ("a", "b", "c"):
        store.record(OrdinalFeedback(user_id=u, outcome="declined", reason="too_early", consent_to_learn=True))
    assert list(store.load()) == ["b", "c"]
