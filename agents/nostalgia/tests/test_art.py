"""Runware art: read from a cached manifest only, labeled, gated by theme, never replaces a photo, never calls out.

Runware is mocked: every test points NOSTALGIA_ART_MANIFEST at a temp manifest, and the network is blocked so a
regression that tried to (re)generate art would fail loudly instead of spending money.
"""

import json

import httpx
import pytest

from jump_nostalgia import art, core, samples


def _manifest(tmp_path, **extra):
    entries = {
        f"bg_{k}": {"path": f"/generated/nostalgia/bg_{k}.webp", "group": "nostalgia", "prompt": f"{k} scene, no people",
                    "model": "mock-model", "cost_usd": 0.0, "ai_generated": True, "provider": "Runware"}
        for k in ("opening", "how_it_started", "made_it_out", "numbers", "awards", "expectations_vs_reality",
                  "friendship", "next_adventure")
    }
    for b in ("photographer", "alarm_clock", "chef", "navigator", "planner", "made_it_happen"):
        entries[f"award_{b}"] = {"path": f"/generated/nostalgia/award_{b}.webp", "group": "nostalgia",
                                 "ai_generated": True, "provider": "Runware", "model": "mock-model"}
    entries.update(extra)
    p = tmp_path / "manifest.json"
    p.write_text(json.dumps(entries))
    return p


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network call during a Nostalgia art test (Runware must never be called at run time)")

    monkeypatch.setattr(httpx.Client, "send", boom)
    monkeypatch.setattr(httpx.AsyncClient, "send", boom)
    monkeypatch.setenv("NOSTALGIA_VISION", "off")


def test_tahoe_gets_labeled_backgrounds_and_badges(tmp_path, monkeypatch):
    monkeypatch.setenv("NOSTALGIA_ART_MANIFEST", str(_manifest(tmp_path)))
    r = core.run(core.demo_input())
    by_kind = {s.kind: s for s in r.slides}
    assert by_kind["opening"].background_art.uri == "/generated/nostalgia/bg_opening.webp"
    assert by_kind["numbers"].background_art.asset_id == "bg_numbers"
    for s in r.slides:
        if s.background_art:
            assert s.background_art.ai_generated and s.background_art.label == "AI-generated art (Runware)"
    # Slides with no matching art keep the CSS/gradient fallback.
    assert by_kind["funniest_moment"].background_art is None
    assert r.award_badges["award_alarm"].asset_id == "award_alarm_clock"
    assert set(r.award_badges) <= {w.award_id for s in r.slides for w in s.awards}
    assert any(src.name.startswith("Runware") and src.kind == "api" for src in r.provenance.sources)
    assert any("AI-generated art (Runware)" in n for n in r.provenance.notes)


def test_winter_scenes_skip_non_winter_experiences(tmp_path, monkeypatch):
    monkeypatch.setenv("NOSTALGIA_ART_MANIFEST", str(_manifest(tmp_path)))
    r = core.run(samples.hackathon_input())
    by_kind = {s.kind: s for s in r.slides}
    assert by_kind["opening"].background_art is None  # snowy sunrise does not fit a city hackathon
    assert by_kind["next_adventure"].background_art is not None  # generic scene is fine


def test_art_off_and_bad_entries(tmp_path, monkeypatch):
    bad = {
        "bg_opening": {"path": "/generated/../../.env", "group": "nostalgia", "ai_generated": True},
        "bg_numbers": {"path": "/generated/nostalgia/bg_numbers.webp", "group": "atlas", "ai_generated": True},
        "bg_awards": {"path": "/generated/nostalgia/bg_awards.webp", "group": "nostalgia", "ai_generated": False},
    }
    monkeypatch.setenv("NOSTALGIA_ART_MANIFEST", str(_manifest(tmp_path, **bad)))
    assets = art.load()
    assert "bg_opening" not in assets and "bg_numbers" not in assets and "bg_awards" not in assets
    monkeypatch.setenv("NOSTALGIA_ART", "off")
    r = core.run(core.demo_input())
    assert all(s.background_art is None for s in r.slides) and not r.award_badges
    assert not any(src.name.startswith("Runware") for src in r.provenance.sources)


def test_missing_manifest_falls_back(tmp_path, monkeypatch):
    monkeypatch.setenv("NOSTALGIA_ART_MANIFEST", str(tmp_path / "nope.json"))
    r = core.run(core.demo_input())
    assert len(r.slides) >= 8 and all(s.background_art is None for s in r.slides)


def test_art_module_never_imports_runware_client():
    src = art.__file__ and open(art.__file__).read()
    assert "runware_client" not in src.split('"""', 2)[2]
