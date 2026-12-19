"""Optional Claude vision captions + scene tags, with a caption-only fallback.

Runs only when Anthropic credentials exist and ``NOSTALGIA_VISION`` is not ``false``. Images are downscaled to
<= 768 px JPEG, capped at ``NOSTALGIA_VISION_MAX`` (default 8) per run, cached by content hash in
``agents/nostalgia/output/vision_cache.json``. The prompt forbids identifying people or inferring sensitive traits:
people are known only through explicit tags supplied by the group.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Optional

from .ingest import MediaInfo
from .util import OUTPUT_DIR

log = logging.getLogger("jump.nostalgia.vision")

TAG_VOCAB = ["laughing", "together", "celebration", "awe", "food", "snow", "night", "landscape", "action", "cozy",
             "travel", "water", "sunrise", "sunset", "party", "selfie"]
SYSTEM = (
    "You describe a photo for a friend group's private trip recap. Return JSON only: "
    '{"caption": "<= 12 words, warm, factual, no names", "tags": [subset of ' + json.dumps(TAG_VOCAB) + "]}. "
    "Never identify people, guess names, ages, ethnicity, religion, health or any sensitive trait. "
    "Describe the scene and the mood only."
)
_CACHE = OUTPUT_DIR / "vision_cache.json"
_lock = threading.Lock()


@dataclass
class VisionResult:
    caption: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    source: str = "none"  # claude | cache | none


def enabled() -> bool:
    if os.getenv("NOSTALGIA_VISION", "auto").lower() in {"0", "false", "no", "off"}:
        return False
    from jump_shared.config import load_env

    load_env()
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


def _load_cache() -> dict:
    try:
        return json.loads(_CACHE.read_text())
    except Exception:
        return {}


def _save_cache(cache: dict) -> None:
    try:
        _CACHE.parent.mkdir(parents=True, exist_ok=True)
        _CACHE.write_text(json.dumps(cache, indent=1))
    except OSError:
        pass


def _jpeg_b64(info: MediaInfo) -> Optional[str]:
    from PIL import Image

    path = info.local_path
    if info.keyframes:
        path = OUTPUT_DIR / info.keyframes[0]
    if path is None or info.fmt == "svg":
        return None
    with Image.open(path) as img:
        img = img.convert("RGB")
        img.thumbnail((768, 768))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=82)
    return base64.standard_b64encode(buf.getvalue()).decode()


def _call(client, model: str, b64: str) -> VisionResult:
    resp = client.messages.create(
        model=model, max_tokens=200, system=SYSTEM,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}},
            {"type": "text", "text": "Caption and tag this photo."},
        ]}],
    )
    raw = "".join(getattr(b, "text", "") for b in resp.content)
    start, end = raw.find("{"), raw.rfind("}")
    data = json.loads(raw[start:end + 1])
    tags = [t for t in data.get("tags", []) if t in TAG_VOCAB]
    cap = str(data.get("caption") or "").strip()[:120] or None
    return VisionResult(caption=cap, tags=tags, source="claude")


def describe(infos: dict[str, MediaInfo], order: list[str]) -> tuple[dict[str, VisionResult], list[str]]:
    """Caption up to N analyzable images (in ``order`` priority). Returns results and honest notes."""
    notes: list[str] = []
    if not enabled():
        return {}, ["Vision captions off (no Anthropic credentials): used the group's own captions."]
    targets = [mid for mid in order if mid in infos and infos[mid].content_hash
               and infos[mid].fmt != "svg" and infos[mid].status == "ok"
               and (infos[mid].kind != "video" or infos[mid].keyframes)]
    cap = int(os.getenv("NOSTALGIA_VISION_MAX", "8"))
    targets = targets[:cap]
    if not targets:
        return {}, ["Vision captions skipped: no analyzable raster images (placeholders or remote media)."]
    cache = _load_cache()
    out: dict[str, VisionResult] = {}
    todo = []
    for mid in targets:
        hit = cache.get(infos[mid].content_hash or "")
        if hit:
            out[mid] = VisionResult(caption=hit.get("caption"), tags=hit.get("tags", []), source="cache")
        else:
            todo.append(mid)
    if todo:
        try:
            import anthropic

            client = anthropic.Anthropic(timeout=float(os.getenv("NOSTALGIA_VISION_TIMEOUT", "20")), max_retries=1)
            model = os.getenv("JUMP_ANTHROPIC_MODEL", "claude-opus-5-5")

            def work(mid: str) -> tuple[str, Optional[VisionResult]]:
                try:
                    b64 = _jpeg_b64(infos[mid])
                    return mid, (_call(client, model, b64) if b64 else None)
                except Exception as exc:
                    log.info("vision failed for one item (%s)", type(exc).__name__)
                    return mid, None

            with ThreadPoolExecutor(max_workers=4) as ex:
                for mid, res in ex.map(work, todo):
                    if res:
                        out[mid] = res
                        cache[infos[mid].content_hash or mid] = {"caption": res.caption, "tags": res.tags}
            with _lock:
                _save_cache(cache)
        except Exception as exc:
            notes.append(f"Vision unavailable ({type(exc).__name__}); used the group's own captions.")
    failed = len(targets) - len(out)
    notes.append(f"Claude vision described {len(out)} image(s)" + (f"; {failed} fell back to captions." if failed else "."))
    return out, notes
