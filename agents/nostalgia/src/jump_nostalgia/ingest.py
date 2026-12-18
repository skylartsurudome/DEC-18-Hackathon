"""Media ingest: URI resolution, EXIF, perceptual hashes, dominant colors, video probe + keyframes.

Privacy rules: only ``approved_for_recap`` media reach this module; local paths are only read inside allowed roots
(the repo, plus ``NOSTALGIA_MEDIA_ROOTS``); remote URLs are fetched only when ``NOSTALGIA_FETCH_REMOTE=true``;
nothing here identifies people (no face detection). Full paths are never logged.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from jump_shared.config import FIXTURES_DIR, REPO_ROOT
from jump_shared.contracts import MediaContribution

from . import palette as pal
from .dedupe import dhash
from .util import OUTPUT_DIR

log = logging.getLogger("jump.nostalgia.ingest")

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".heic"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
MAX_REMOTE_BYTES = 15 * 1024 * 1024


@dataclass
class MediaInfo:
    media_id: str
    kind: str
    status: str = "pending"  # ok | missing | remote | unsupported | error | placeholder
    fmt: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    exif_time: Optional[datetime] = None
    exif_gps: Optional[tuple[float, float]] = None
    dhash: Optional[int] = None
    colors: list[str] = field(default_factory=list)
    duration_s: Optional[float] = None
    keyframes: list[str] = field(default_factory=list)  # paths relative to the agent output dir
    content_hash: Optional[str] = None
    local_path: Optional[Path] = None
    note: Optional[str] = None

    def public(self) -> dict:
        return {"media_id": self.media_id, "status": self.status, "format": self.fmt, "width": self.width,
                "height": self.height, "exif_time": self.exif_time.isoformat() if self.exif_time else None,
                "has_gps": self.exif_gps is not None, "dhash": f"{self.dhash:016x}" if self.dhash is not None else None,
                "colors": self.colors, "duration_s": self.duration_s, "keyframes": len(self.keyframes),
                "note": self.note}


def _allowed_roots() -> list[Path]:
    roots = [REPO_ROOT.resolve()]
    for r in os.getenv("NOSTALGIA_MEDIA_ROOTS", "").split(os.pathsep):
        if r.strip():
            roots.append(Path(r).expanduser().resolve())
    return roots


def _inside(path: Path, roots: list[Path]) -> bool:
    try:
        rp = path.resolve()
    except OSError:
        return False
    return any(rp == r or r in rp.parents for r in roots)


def resolve_uri(uri: str) -> tuple[Optional[Path], str]:
    """Return (local path, status). Status is 'ok', 'remote', 'missing' or 'forbidden'."""
    uri = uri.strip()
    if uri.startswith(("http://", "https://")):
        return None, "remote"
    if uri.startswith("file://"):
        uri = uri[len("file://"):]
    if uri.startswith("/fixtures/"):
        path = FIXTURES_DIR / uri[len("/fixtures/"):]
    elif uri.startswith("/") or uri.startswith("~"):
        path = Path(uri).expanduser()
    else:
        path = REPO_ROOT / uri
    if not _inside(path, _allowed_roots()):
        return None, "forbidden"
    if not path.is_file():
        return None, "missing"
    return path, "ok"


def _fetch_remote(uri: str) -> Optional[Path]:
    if os.getenv("NOSTALGIA_FETCH_REMOTE", "false").lower() not in {"1", "true", "yes"}:
        return None
    try:
        import httpx

        cache = OUTPUT_DIR / "remote_cache"
        cache.mkdir(parents=True, exist_ok=True)
        name = hashlib.sha256(uri.encode()).hexdigest()[:20] + Path(uri.split("?")[0]).suffix[:6]
        dest = cache / name
        if dest.is_file():
            return dest
        with httpx.stream("GET", uri, timeout=8.0, follow_redirects=True) as r:
            r.raise_for_status()
            data = bytearray()
            for chunk in r.iter_bytes():
                data.extend(chunk)
                if len(data) > MAX_REMOTE_BYTES:
                    return None
        dest.write_bytes(bytes(data))
        return dest
    except Exception as exc:  # network is optional
        log.info("remote media skipped (%s)", type(exc).__name__)
        return None


def _exif(img) -> tuple[Optional[datetime], Optional[tuple[float, float]]]:
    try:
        ex = img.getexif()
    except Exception:
        return None, None
    when = None
    try:
        sub = ex.get_ifd(0x8769)
        raw = sub.get(36867) or sub.get(36868) or ex.get(306)
        if raw:
            when = datetime.strptime(str(raw).strip(), "%Y:%m:%d %H:%M:%S")
    except Exception:
        when = None
    gps = None
    try:
        g = ex.get_ifd(0x8825)
        if g and 2 in g and 4 in g:
            def deg(v) -> float:
                d, m, s = (float(x) for x in v)
                return d + m / 60 + s / 3600
            lat, lon = deg(g[2]), deg(g[4])
            if g.get(1) == "S":
                lat = -lat
            if g.get(3) == "W":
                lon = -lon
            gps = (round(lat, 5), round(lon, 5))
    except Exception:
        gps = None
    return when, gps


def _analyze_image(path: Path, info: MediaInfo) -> None:
    from PIL import Image

    with Image.open(path) as img:
        info.fmt = (img.format or path.suffix.lstrip(".")).lower()
        info.width, info.height = img.size
        info.exif_time, info.exif_gps = _exif(img)
        img.load()
        info.dhash = dhash(img)
        info.colors = pal.image_colors(img)
    info.status = "ok"


def ffmpeg_available() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _probe_duration(path: Path) -> Optional[float]:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                             capture_output=True, text=True, timeout=20, check=True).stdout
        return round(float(json.loads(out)["format"]["duration"]), 2)
    except Exception:
        return None


def _analyze_video(path: Path, info: MediaInfo, content_hash: str) -> None:
    info.fmt = path.suffix.lstrip(".").lower()
    if not ffmpeg_available():
        info.status = "ok"
        info.note = "ffmpeg not installed: video not analyzed"
        return
    info.duration_s = _probe_duration(path)
    kdir = OUTPUT_DIR / "keyframes"
    kdir.mkdir(parents=True, exist_ok=True)
    at = max(0.0, (info.duration_s or 1.0) / 2)
    frame = kdir / f"{content_hash[:16]}.jpg"
    if not frame.is_file():
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", str(path), "-frames:v", "1",
                            "-vf", "scale=720:-2", str(frame)], capture_output=True, timeout=30, check=True)
        except Exception:
            info.status = "ok"
            info.note = "keyframe extraction failed"
            return
    if frame.is_file():
        info.keyframes.append(str(frame.relative_to(OUTPUT_DIR)))
        from PIL import Image

        with Image.open(frame) as img:
            info.width, info.height = img.size
            img.load()
            info.dhash = dhash(img)
            info.colors = pal.image_colors(img)
    info.status = "ok"


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def analyze_one(m: MediaContribution) -> MediaInfo:
    info = MediaInfo(media_id=m.media_id, kind=m.kind)
    path, status = resolve_uri(m.uri)
    if status == "remote":
        path = _fetch_remote(m.uri)
        if path is None:
            info.status = "remote"
            info.note = "remote URI not fetched (set NOSTALGIA_FETCH_REMOTE=true to analyze)"
            return info
    elif status != "ok":
        info.status = status
        info.note = "media file not found" if status == "missing" else "path outside allowed media roots"
        return info
    assert path is not None
    info.local_path = path
    suffix = path.suffix.lower()
    try:
        info.content_hash = _sha(path)
        if suffix == ".svg":
            info.fmt = "svg"
            info.colors = pal.svg_colors(path.read_text(errors="ignore")[:200_000])
            info.status = "placeholder" if m.is_demo_placeholder else "ok"
            info.note = "vector placeholder: colors read from the SVG, no pixel hash"
        elif suffix in VIDEO_EXT or (m.kind == "video" and suffix not in IMAGE_EXT):
            _analyze_video(path, info, info.content_hash)
        elif suffix in IMAGE_EXT or m.kind in ("photo", "screenshot"):
            try:
                _analyze_image(path, info)
            except ImportError:
                info.status = "ok"
                info.note = "Pillow not installed: image not analyzed"
        else:
            info.status = "unsupported"
            info.note = f"unsupported media type {suffix or '?'}"
    except Exception as exc:
        info.status = "error"
        info.note = f"could not read media ({type(exc).__name__})"
    return info


def analyze_media(media: list[MediaContribution], workers: int = 4) -> dict[str, MediaInfo]:
    if not media:
        return {}
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(media)))) as ex:
        infos = list(ex.map(analyze_one, media))
    return {i.media_id: i for i in infos}


def utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
