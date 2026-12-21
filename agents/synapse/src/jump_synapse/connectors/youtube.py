"""YouTube public oEmbed: returns the video title for public videos."""

from __future__ import annotations

from typing import Optional

from .base import fetch_oembed

ENDPOINT = "https://www.youtube.com/oembed"


def matches(url: str) -> bool:
    return "youtube.com/" in url or "youtu.be/" in url


def caption(url: str) -> Optional[str]:
    data = fetch_oembed(ENDPOINT, url)
    return (data or {}).get("title") or None
