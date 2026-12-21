"""TikTok public oEmbed (https://developers.tiktok.com/doc/embed-videos): title = the post caption."""

from __future__ import annotations

from typing import Optional

from .base import fetch_oembed

ENDPOINT = "https://www.tiktok.com/oembed"


def matches(url: str) -> bool:
    return "tiktok.com/" in url


def caption(url: str) -> Optional[str]:
    data = fetch_oembed(ENDPOINT, url)
    return (data or {}).get("title") or None
