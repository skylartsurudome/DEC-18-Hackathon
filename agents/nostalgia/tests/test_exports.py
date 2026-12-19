import json
import shutil

import pytest
from PIL import Image

from jump_nostalgia import core
from jump_nostalgia.export import export_all, export_json, export_video
from jump_nostalgia.export.cards import render_cards


def test_png_cards_and_json(tmp_path):
    r = core.run(core.demo_input().model_copy(update={"max_slides": 4}))
    cards = render_cards(r, tmp_path / "cards")
    assert len(cards) == 4
    with Image.open(cards[0]) as im:
        assert im.size == (1080, 1920)
    data = json.loads(export_json(r, tmp_path / "recap.json").read_text())
    assert data["slides"][0]["kind"] == "opening" and data["visibility"] == "private"


def test_export_requires_approval_unless_preview(tmp_path):
    r = core.run(core.demo_input().model_copy(update={"max_slides": 2}))
    with pytest.raises(PermissionError):
        export_all(r, tmp_path, video=False)
    assert export_all(r, tmp_path, video=False, allow_unapproved=True)["json"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_story_video(tmp_path):
    r = core.run(core.demo_input().model_copy(update={"max_slides": 2}))
    cards = render_cards(r, tmp_path / "cards")
    v = export_video(r, cards, tmp_path / "story.mp4")
    assert v and v.stat().st_size > 1000
