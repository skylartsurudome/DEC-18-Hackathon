from jump_nostalgia import core
from jump_nostalgia.models import Approvals, NostalgiaRequest
from jump_nostalgia.story import ORDER
from jump_shared import fixtures as fx
from jump_shared.contracts import NostalgiaInput

from helpers import slide


def test_all_eleven_slides_in_narrative_order():
    r = core.run(core.demo_input())
    kinds = [s.kind for s in r.slides]
    assert kinds == ORDER
    assert [s.order for s in r.slides] == list(range(len(kinds)))
    assert len({s.slide_id for s in r.slides}) == len(kinds)
    for s in r.slides:
        assert 4000 <= s.duration_ms <= 12000
        assert s.palette is not None


def test_eligibility_drops_unsupported_slides():
    mem = fx.completed_trip().model_copy(update={"origin_message": None, "planning_started_at": None,
                                                 "planned_itinerary": [], "quotes": []})
    r = core.run(NostalgiaInput(memory=mem))
    kinds = [s.kind for s in r.slides]
    for k in ("how_it_started", "made_it_out", "expectations_vs_reality", "quote"):
        assert k not in kinds
    assert kinds[0] == "opening" and kinds[-1] == "next_adventure"


def test_max_slides_keeps_bookends():
    r = core.run(core.demo_input().model_copy(update={"max_slides": 5}))
    kinds = [s.kind for s in r.slides]
    assert len(kinds) == 5 and kinds[0] == "opening" and kinds[-1] == "next_adventure"
    assert "made_it_out" in kinds  # the signature moment survives


def test_text_only_recap_without_media():
    mem = fx.completed_trip().model_copy(update={"media": []})
    r = core.run(NostalgiaInput(memory=mem))
    assert r.slides[0].kind == "opening" and r.slides[-1].kind == "next_adventure"
    assert slide(r, "funniest_moment") is not None


def test_approvals_remove_reorder_reject():
    base = core.run(core.demo_input())
    ids = {s.kind: s.slide_id for s in base.slides}
    ap = Approvals(removed_slide_ids=[ids["numbers"]], rejected_caption_slide_ids=[ids["funniest_moment"]],
                   slide_order=[ids["quote"], ids["awards"]], approved_slide_ids=[ids["opening"]])
    r = core.run(NostalgiaRequest(memory=fx.completed_trip(), approvals=ap))
    kinds = [s.kind for s in r.slides]
    assert "numbers" not in kinds
    assert kinds[:3] == ["opening", "quote", "awards"] and kinds[-1] == "next_adventure"
    f = slide(r, "funniest_moment")
    assert f.title == "Funniest moment" and f.body is None
    assert slide(r, "opening").approved and not slide(r, "quote").approved


def test_tahoe_demo_beats():
    r = core.run(core.demo_input())
    assert slide(r, "made_it_out").subtitle == "153 days from the first idea to the trip."
    assert slide(r, "how_it_started").title == "“Bro are we ever actually going to Tahoe?”"
    assert slide(r, "friendship").media_ids
    rows = slide(r, "expectations_vs_reality").rows
    assert [x.status for x in rows] == ["happened", "skipped", "changed", "happened", "changed", "happened"]
