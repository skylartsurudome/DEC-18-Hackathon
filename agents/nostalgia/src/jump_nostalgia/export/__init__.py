"""Modular exporters: PNG story cards (Pillow), story video (ffmpeg), recap JSON.

Exports are local files under ``agents/nostalgia/output/`` (gitignored). Nothing is published automatically.
``export_all`` refuses to run on a recap with unapproved slides unless ``allow_unapproved=True`` (private preview).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from ..approvals import ready_to_share
from ..models import NostalgiaRecap
from ..util import OUTPUT_DIR
from .cards import render_cards


def export_json(recap: NostalgiaRecap, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json.loads(recap.model_dump_json()), indent=2, ensure_ascii=False))
    return path


def export_video(recap: NostalgiaRecap, cards: list[Path], path: Path) -> Optional[Path]:
    """Vertical 1080x1920 story video from the cards, each held for its slide duration. Needs ffmpeg."""
    if not shutil.which("ffmpeg") or not cards:
        return None
    lst = path.with_suffix(".txt")
    lines = []
    for s, c in zip(recap.slides, cards):
        lines += [f"file '{c.resolve()}'", f"duration {s.duration_ms / 1000:.2f}"]
    lines.append(f"file '{cards[-1].resolve()}'")
    lst.write_text("\n".join(lines) + "\n")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart", str(path)],
                       check=True, capture_output=True, timeout=180)
    except Exception:
        return None
    finally:
        lst.unlink(missing_ok=True)
    return path


def export_all(recap: NostalgiaRecap, out_dir: Optional[Path] = None, video: bool = True,
               allow_unapproved: bool = False) -> dict[str, object]:
    if not allow_unapproved and not ready_to_share(recap):
        raise PermissionError("Every slide must be approved by a participant before exporting for sharing. "
                              "Use allow_unapproved=True for a private preview.")
    out_dir = out_dir or OUTPUT_DIR / recap.recap_id
    cards = render_cards(recap, out_dir / "cards")
    result: dict[str, object] = {"json": str(export_json(recap, out_dir / "recap.json")),
                                 "cards": [str(c) for c in cards]}
    if video:
        v = export_video(recap, cards, out_dir / "story.mp4")
        result["video"] = str(v) if v else None
    return result
