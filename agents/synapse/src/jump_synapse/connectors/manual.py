"""Instagram / Pinterest / screenshots / web: use only what the user provided (caption, transcript, tags)."""

from __future__ import annotations

from jump_shared.contracts import InspirationItem


def text_of(item: InspirationItem) -> str:
    return " ".join(x for x in [item.caption, item.transcript, " ".join(item.tags)] if x)
