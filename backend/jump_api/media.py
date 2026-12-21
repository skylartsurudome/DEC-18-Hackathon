"""Private photo storage for plans. Photos are never public: the browser only gets short-lived signed links.

``LocalMediaStore`` keeps files under ``$JUMP_DATA_DIR/media`` and signs links with HMAC (served by
``GET /v1/media/{key}``). ``SupabaseMediaStore`` keeps them in a private Supabase Storage bucket and asks Supabase
for signed links. Uploaded images are checked by actually decoding them, downsized if huge, and re-saved without
their GPS location (the capture date is kept for the recap).
"""

from __future__ import annotations

import hashlib
import hmac
import io
import os
import re
import secrets
import time
from pathlib import Path
from typing import Optional, Protocol

import httpx

MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_SIDE = 3072                       # plenty for a full-screen story slide
MAX_PIXELS = 50_000_000               # a 48-megapixel phone photo fits; bigger files are refused before decoding
TOO_LARGE = "That photo is too large to process. Try a smaller copy (up to 50 megapixels)."
FORMATS = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}
CONTENT_TYPES = {ext: ctype for ctype, ext in FORMATS.values()}
GPS_IFD = 0x8825
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}/[A-Za-z0-9_-]{1,64}\.(jpg|png|webp)$")
BATCH = 100                           # paths per Supabase batch request


class MediaError(ValueError):
    """An upload that isn't a usable photo. ``status`` is the HTTP status to answer with."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


class MediaStore(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def signed_url(self, key: str, expires_s: int = 3600) -> str: ...
    def signed_urls(self, keys: list[str], expires_s: int = 3600) -> dict[str, str]: ...
    def delete(self, key: str) -> None: ...
    def delete_many(self, keys: list[str]) -> None: ...


def check_key(key: str) -> str:
    if not KEY_RE.match(key):
        raise MediaError("Bad media key.", 404)
    return key


# ------------------------------------------------------------------------------------------------- images


def clean_photo(data: bytes) -> tuple[bytes, str, str]:
    """Decode the upload, drop its GPS location, keep the capture date. Returns (bytes, content_type, ext)."""
    from PIL import Image, UnidentifiedImageError

    if len(data) > MAX_PHOTO_BYTES:
        raise MediaError("Photos can be up to 10 MB.", 413)
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS     # Pillow itself refuses anything over twice this when opening
    try:
        with Image.open(io.BytesIO(data)) as probe:   # reads the header only
            fmt = probe.format
            if probe.size[0] * probe.size[1] > MAX_PIXELS:
                raise MediaError(TOO_LARGE)
            probe.verify()
        if fmt not in FORMATS:
            raise MediaError("Photos must be JPEG, PNG or WebP.")
        img = Image.open(io.BytesIO(data))
        img.load()
    except MediaError:
        raise
    except Image.DecompressionBombError:
        raise MediaError(TOO_LARGE)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise MediaError("That file isn't a photo we can read (JPEG, PNG or WebP).")
    exif = img.getexif()
    exif.pop(GPS_IFD, None)
    if max(img.size) > MAX_SIDE:
        img.thumbnail((MAX_SIDE, MAX_SIDE))
    if fmt == "JPEG" and img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    out = io.BytesIO()
    kw = {"exif": exif.tobytes()}
    if img.info.get("icc_profile"):
        kw["icc_profile"] = img.info["icc_profile"]
    if fmt == "JPEG":
        kw.update(quality=90, optimize=True)
    elif fmt == "WEBP":
        kw.update(quality=90)
    img.save(out, fmt, **kw)
    ctype, ext = FORMATS[fmt]
    return out.getvalue(), ctype, ext


# --------------------------------------------------------------------------------------------- local disk


class LocalMediaStore:
    """Files on disk; links are ``{base_url}/v1/media/{key}?exp=...&sig=HMAC-SHA256(secret, "key|exp")``."""

    def __init__(self, root: Path, secret: bytes, base_url: str = "/api"):
        self.root = Path(root)
        self.secret = secret
        self.base_url = base_url.rstrip("/")

    def _path(self, key: str) -> Path:
        return self.root / check_key(key)

    def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def _sig(self, key: str, exp: int) -> str:
        return hmac.new(self.secret, f"{key}|{exp}".encode(), hashlib.sha256).hexdigest()

    def signed_url(self, key: str, expires_s: int = 3600) -> str:
        exp = int(time.time()) + expires_s
        return f"{self.base_url}/v1/media/{check_key(key)}?exp={exp}&sig={self._sig(key, exp)}"

    def signed_urls(self, keys: list[str], expires_s: int = 3600) -> dict[str, str]:
        return {k: self.signed_url(k, expires_s) for k in keys}

    def verify(self, key: str, exp: int, sig: str) -> bool:
        return sig.isascii() and exp >= int(time.time()) and hmac.compare_digest(self._sig(key, exp), sig)

    def delete(self, key: str) -> None:
        try:
            self._path(key).unlink()
        except FileNotFoundError:
            pass

    def delete_many(self, keys: list[str]) -> None:
        for k in keys:
            self.delete(k)


# ------------------------------------------------------------------------------------------ Supabase Storage


class SupabaseMediaStore:
    """A private Supabase Storage bucket via its REST API (``/storage/v1/object/...``).

    New secret keys (``sb_secret_...``) go only in the ``apikey`` header; legacy service-role JWTs also go in
    ``Authorization: Bearer``.
    """

    def __init__(self, project_url: str, service_key: str, bucket: str, timeout: float = 20.0):
        self.base = project_url.rstrip("/") + "/storage/v1"
        self.bucket = bucket
        self.headers = {"apikey": service_key}
        if not service_key.startswith("sb_"):
            self.headers["Authorization"] = f"Bearer {service_key}"
        self.timeout = timeout

    def put(self, key: str, data: bytes, content_type: str) -> None:
        r = httpx.post(f"{self.base}/object/{self.bucket}/{check_key(key)}", content=data, timeout=self.timeout,
                       headers={**self.headers, "content-type": content_type, "x-upsert": "true"})
        r.raise_for_status()

    def get(self, key: str) -> bytes:
        r = httpx.get(f"{self.base}/object/authenticated/{self.bucket}/{check_key(key)}", headers=self.headers,
                      timeout=self.timeout)
        r.raise_for_status()
        return r.content

    def signed_url(self, key: str, expires_s: int = 3600) -> str:
        r = httpx.post(f"{self.base}/object/sign/{self.bucket}/{check_key(key)}", json={"expiresIn": max(1, expires_s)},
                       headers=self.headers, timeout=self.timeout)
        r.raise_for_status()
        return self.base + r.json()["signedURL"]

    def signed_urls(self, keys: list[str], expires_s: int = 3600) -> dict[str, str]:
        out: dict[str, str] = {}
        for i in range(0, len(keys), BATCH):
            chunk = [check_key(k) for k in keys[i:i + BATCH]]
            r = httpx.post(f"{self.base}/object/sign/{self.bucket}", json={"expiresIn": max(1, expires_s),
                                                                         "paths": chunk},
                           headers=self.headers, timeout=self.timeout)
            r.raise_for_status()
            out.update({item["path"]: self.base + item["signedURL"] for item in r.json() if item.get("signedURL")})
        return out

    def delete(self, key: str) -> None:
        self.delete_many([key])

    def delete_many(self, keys: list[str]) -> None:
        for i in range(0, len(keys), BATCH):
            chunk = [check_key(k) for k in keys[i:i + BATCH]]
            r = httpx.request("DELETE", f"{self.base}/object/{self.bucket}", json={"prefixes": chunk},
                              headers=self.headers, timeout=self.timeout)
            r.raise_for_status()


def from_env() -> MediaStore:
    """``JUMP_MEDIA_BACKEND=local`` (default) or ``supabase`` (needs SUPABASE_URL, SUPABASE_SECRET_KEY or
    SUPABASE_SERVICE_ROLE_KEY, and JUMP_MEDIA_BUCKET, default ``memories``)."""
    backend = os.getenv("JUMP_MEDIA_BACKEND", "local").strip().lower()
    if backend == "supabase":
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not key:
            raise RuntimeError("JUMP_MEDIA_BACKEND=supabase needs SUPABASE_URL and SUPABASE_SECRET_KEY.")
        return SupabaseMediaStore(url, key, os.getenv("JUMP_MEDIA_BUCKET", "memories"))
    root = Path(os.getenv("JUMP_DATA_DIR", ".jump-data")) / "media"
    secret = os.getenv("JUMP_MEDIA_SECRET")
    return LocalMediaStore(root, secret.encode() if secret else secrets.token_bytes(32),
                           os.getenv("JUMP_MEDIA_BASE_URL", "/api"))


def media_key(plan_id: str, memory_id: str, ext: str) -> str:
    return check_key(f"{plan_id}/{memory_id}.{ext}")


def content_type_for(key: str) -> Optional[str]:
    return CONTENT_TYPES.get(key.rsplit(".", 1)[-1])
