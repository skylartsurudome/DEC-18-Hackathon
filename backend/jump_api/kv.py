"""Tiny key-value stores for the sample-data demos' scratch state (Synapse feedback preferences, the demo event
card's RSVPs). Real plans live in the database, never here.

Values must be JSON-serializable. Anyone can call the demos, so a store keeps at most ``MAX_KEYS`` keys and drops
the least recently written ones first.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Optional, Protocol

MAX_KEYS = 1000


def _put(data: dict[str, Any], key: str, value: Any) -> None:
    data.pop(key, None)          # re-inserting makes it the newest
    data[key] = value
    while len(data) > MAX_KEYS:
        data.pop(next(iter(data)))


class KeyValueStore(Protocol):
    def get(self, key: str) -> Optional[Any]: ...

    def set(self, key: str, value: Any) -> None: ...


class MemoryStore:
    """In-process store (tests)."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            return json.loads(json.dumps(self._data[key])) if key in self._data else None

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            _put(self._data, key, json.loads(json.dumps(value)))


class JsonFileStore:
    """One JSON file; every write is atomic (temp file + rename) and serialized by a lock."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _read(self) -> dict[str, Any]:
        try:
            return json.loads(self.path.read_text())
        except (OSError, json.JSONDecodeError):
            return {}

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            return self._read().get(key)

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            data = self._read()
            _put(data, key, value)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".kv-", suffix=".json")
            with os.fdopen(fd, "w") as fh:
                json.dump(data, fh)
            os.replace(tmp, self.path)
