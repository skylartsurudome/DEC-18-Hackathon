"""Connector base: public oEmbed lookups with a hard 3 s timeout. Never private data, never scraping."""

from __future__ import annotations

import logging
import os
from typing import Optional

import httpx

log = logging.getLogger("jump.synapse.connectors")
TIMEOUT_S = 3.0


def enabled() -> bool:
    return os.getenv("JUMP_SYNAPSE_OEMBED", "true").strip().lower() in {"1", "true", "yes", "on"}


def fetch_oembed(endpoint: str, url: str) -> Optional[dict]:
    """GET a public oEmbed endpoint; returns the JSON dict or None (timeouts and errors are expected)."""
    try:
        r = httpx.get(endpoint, params={"url": url, "format": "json"}, timeout=TIMEOUT_S, follow_redirects=True)
        if r.status_code != 200:
            return None
        data = r.json()
        return data if isinstance(data, dict) else None
    except Exception as exc:  # network blocked, timeout, bad JSON
        log.info("oEmbed lookup failed (%s)", type(exc).__name__)
        return None
