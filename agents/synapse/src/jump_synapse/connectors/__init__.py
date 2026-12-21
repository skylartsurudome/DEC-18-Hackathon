"""Inspiration connectors. Only fill captions that are missing; user-provided text always wins."""

from __future__ import annotations

from jump_shared.contracts import InspirationItem

from . import tiktok, youtube
from .base import enabled

MAX_LOOKUPS = 10


def enrich_inspirations(items: list[InspirationItem]) -> tuple[list[InspirationItem], list[str]]:
    if not items or not enabled():
        return items, []
    todo = [i for i in items if not (i.caption or i.transcript) and i.url
            and (tiktok.matches(i.url) or youtube.matches(i.url))][:MAX_LOOKUPS]
    if not todo:
        return items, []
    out, got = [], 0
    for item in items:
        if item in todo:
            mod = tiktok if tiktok.matches(item.url or "") else youtube
            cap = mod.caption(item.url or "")
            if cap:
                got += 1
                item = item.model_copy(update={"caption": cap[:500]})
        out.append(item)
    note = f"Public oEmbed captions fetched for {got} of {len(todo)} shared links without captions."
    if got < len(todo):
        note += " The rest timed out or were unavailable; used tags/location only."
    return out, [note]
