import asyncio

from jump_nostalgia import core, samples
from jump_nostalgia.palette import contrast


def test_hackathon_sample_works_standalone():
    r = core.run(samples.hackathon_input())
    kinds = [s.kind for s in r.slides]
    assert kinds[0] == "opening" and kinds[-1] == "next_adventure"
    assert "hackathon" in r.slides[0].title
    f = next(s for s in r.slides if s.kind == "funniest_moment")
    assert f.title == "Three weeks of planning. Zero hours of sleep."


def test_palettes_are_accessible():
    for inp in (core.demo_input(), samples.hackathon_input()):
        for s in core.run(inp).slides:
            assert contrast(s.palette.foreground, s.palette.background) >= 4.5


def test_chat_intents():
    run = lambda t: asyncio.run(core.handle_chat(t))  # noqa: E731
    assert "Funniest moment" in run("What was the funniest moment?")
    assert "Designated Photographer" in run("Give us group awards")
    assert "Expectations vs reality" in run("show expectations vs reality")
    assert "hackathon" in run("make a recap of a hackathon")
    assert "Minimal example" in run("format")
    for t in ("hi", "What was the funniest moment?", "Give us group awards", "format"):
        assert len(run(t)) < 3500
