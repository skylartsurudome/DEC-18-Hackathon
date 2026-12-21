import shutil
import subprocess

import pytest
from PIL import Image

from jump_nostalgia import ingest
from jump_nostalgia.util import AGENT_DIR
from jump_shared.contracts import MediaContribution


def _mc(mid, uri, kind="photo"):
    return MediaContribution(media_id=mid, experience_id="e", contributed_by="u", kind=kind, uri=uri)


@pytest.fixture
def media_dir():
    d = AGENT_DIR / "output" / "test_media"
    d.mkdir(parents=True, exist_ok=True)
    yield d
    shutil.rmtree(d, ignore_errors=True)


def test_exif_timestamp_hash_and_colors(media_dir):
    img = Image.new("RGB", (200, 120), (20, 120, 200))
    exif = Image.Exif()
    exif.get_ifd(0x8769)[36867] = "2027:01:16 09:05:00"
    p = media_dir / "a.jpg"
    img.save(p, exif=exif)
    info = ingest.analyze_one(_mc("a", str(p)))
    assert info.status == "ok" and info.width == 200
    assert info.exif_time and info.exif_time.hour == 9
    assert info.dhash is not None and info.colors


def test_missing_and_remote(media_dir):
    assert ingest.analyze_one(_mc("m", "agents/nostalgia/output/test_media/nope.jpg")).status == "missing"
    assert ingest.analyze_one(_mc("r", "https://example.com/x.jpg")).status == "remote"


@pytest.mark.skipif(not ingest.ffmpeg_available(), reason="ffmpeg not installed")
def test_video_duration_and_keyframe(media_dir):
    p = media_dir / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=10",
                    "-pix_fmt", "yuv420p", str(p)], check=True, capture_output=True)
    info = ingest.analyze_one(_mc("v", str(p), kind="video"))
    assert info.duration_s and 1.5 <= info.duration_s <= 2.5
    assert info.keyframes and info.dhash is not None
