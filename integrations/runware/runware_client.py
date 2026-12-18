"""Minimal Runware REST client (https://api.runware.ai/v1). No SDK needed, just httpx.

Auth: RUNWARE_API_KEY (Authorization: Bearer). Verified against Runware docs, Dec 2026:
request body is a JSON array of task objects; response is {"data": [...]} with imageURL /
videoURL per task, or {"errors": [...]}. Image URLs expire after 7 days, so callers download them.

Used by:
  * Atlas      - illustrated destination posters for option/event cards (AI art, labeled)
  * Nostalgia  - story backgrounds, award badges, optional intro video (AI art, labeled)
Never use generated images as fake photos of real places or real events.
"""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path
from typing import Any, Optional

import httpx

API_URL = os.getenv("RUNWARE_API_URL", "https://api.runware.ai/v1")
DEFAULT_IMAGE_MODEL = os.getenv("RUNWARE_IMAGE_MODEL", "bfl:flux@3-image-klein")  # ~$0.0024 per 1024x1024
DEFAULT_VIDEO_MODEL = os.getenv("RUNWARE_VIDEO_MODEL", "minimax:h3@max-turbo")


class RunwareError(RuntimeError):
    pass


def _snap(v: int, multiple: int = 16) -> int:
    return max(128, min(4096, int(round(v / multiple)) * multiple))


class Runware:
    def __init__(self, api_key: Optional[str] = None, timeout: float = 180.0) -> None:
        self.api_key = api_key or os.getenv("RUNWARE_API_KEY")
        if not self.api_key:
            raise RunwareError("RUNWARE_API_KEY is not set (put it in the main checkout's .env)")
        self.timeout = timeout
        self.spent_usd = 0.0

    def _post(self, tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        r = httpx.post(API_URL, json=tasks, timeout=self.timeout,
                       headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"})
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code >= 400 or body.get("errors"):
            errs = body.get("errors") or [{"message": f"HTTP {r.status_code}"}]
            raise RunwareError("; ".join(f"{e.get('parameter', '')}: {e.get('message')}" for e in errs)[:500])
        data = body.get("data", [])
        self.spent_usd += sum(float(d.get("cost") or 0) for d in data)
        return data

    def image(self, prompt: str, width: int = 1024, height: int = 1024, model: str = DEFAULT_IMAGE_MODEL,
              negative: Optional[str] = None, seed: Optional[int] = None, fmt: str = "WEBP") -> dict[str, Any]:
        task: dict[str, Any] = {
            "taskType": "imageInference", "taskUUID": str(uuid.uuid4()), "model": model,
            "positivePrompt": prompt, "width": _snap(width), "height": _snap(height),
            "numberResults": 1, "outputType": "URL", "outputFormat": fmt, "includeCost": True,
        }
        if negative:
            task["negativePrompt"] = negative
        if seed is not None:
            task["seed"] = seed
        data = self._post([task])
        if not data or not data[0].get("imageURL"):
            raise RunwareError("no imageURL in response")
        return data[0]

    def video(self, prompt: str, width: int = 720, height: int = 1280, duration: int = 6,
              model: str = DEFAULT_VIDEO_MODEL, poll_s: float = 5.0, max_wait_s: float = 300) -> dict[str, Any]:
        """Video generation (async on Runware's side). Check the model's schema for accepted sizes first."""
        task_uuid = str(uuid.uuid4())
        task = {"taskType": "videoInference", "taskUUID": task_uuid, "model": model, "positivePrompt": prompt,
                "width": width, "height": height, "duration": duration, "deliveryMethod": "async",
                "includeCost": True}
        self._post([task])
        deadline = time.time() + max_wait_s
        while time.time() < deadline:
            time.sleep(poll_s)
            for d in self._post([{"taskType": "getResponse", "taskUUID": task_uuid}]):
                if d.get("videoURL"):
                    return d
        raise RunwareError("video not ready in time; poll again later with the same taskUUID")

    @staticmethod
    def download(url: str, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with httpx.stream("GET", url, timeout=120, follow_redirects=True) as r:
            r.raise_for_status()
            with dest.open("wb") as fh:
                for chunk in r.iter_bytes():
                    fh.write(chunk)
        return dest
