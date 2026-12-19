from jump_nostalgia import core, samples
from jump_shared import fixtures as fx
from jump_shared.contracts import NostalgiaInput


def test_unapproved_media_and_quotes_never_appear():
    mem = fx.completed_trip()
    media = [m.model_copy(update={"approved_for_recap": False}) if m.media_id in ("med_03", "med_13") else m
             for m in mem.media]
    quotes = [q.model_copy(update={"approved": False}) if q.quote_id == "q_03" else q for q in mem.quotes]
    r = core.run(NostalgiaInput(memory=mem.model_copy(update={"media": media, "quotes": quotes})))
    blob = r.model_dump_json()
    assert "med_03" not in blob and "med_13" not in blob
    assert "michelin" not in blob.lower()  # vetoed quote also vetoes its source message
    assert "the 6 alarms" not in blob


def test_hackathon_unapproved_items_excluded():
    r = core.run(samples.hackathon_input())
    blob = r.model_dump_json()
    assert "hack_99" not in blob and "NOT APPROVED" not in blob
    assert "40 slices" not in blob  # unapproved quote hq_3 / message hm_03
    assert r.report.excluded_media == 1


def test_private_by_default_and_labeled_sample():
    r = core.run(core.demo_input())
    assert r.visibility == "private"
    assert all(not s.approved for s in r.slides)
    assert r.is_sample and r.provenance.mode == "mock"
    assert all(m.is_demo_placeholder for m in r.media)


def test_paths_outside_allowed_roots_are_not_read():
    mem = fx.completed_trip()
    media = [mem.media[0].model_copy(update={"uri": "/etc/hosts", "media_id": "x1"})]
    r = core.run(NostalgiaInput(memory=mem.model_copy(update={"media": media})))
    assert any(s.startswith("x1: path outside") for s in r.report.skipped_media)
    assert "/etc/hosts" not in " ".join(r.report.skipped_media)
