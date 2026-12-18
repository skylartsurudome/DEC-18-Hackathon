from collections import Counter

from jump_nostalgia import core
from jump_nostalgia.models import Approvals, NostalgiaRequest
from jump_shared import fixtures as fx

from helpers import slide


def _awards(r):
    s = slide(r, "awards")
    return {w.award_id: w for w in (s.awards if s else [])}


def test_expected_awards_with_evidence():
    aw = _awards(core.run(core.demo_input()))
    assert aw["award_photographer"].recipient_id == "usr_leo"
    assert "4 of the 14" in aw["award_photographer"].reason
    assert aw["award_made_it_happen"].recipient_id == "usr_theo"
    assert aw["award_optimist"].recipient_id == "usr_theo" and "5 h 5 min" in aw["award_optimist"].reason
    assert aw["award_chef"].recipient_id == "usr_sam"
    for w in aw.values():
        assert w.evidence and w.removable
        assert not any(bad in w.title.lower() for bad in ("worst", "laziest", "least"))


def test_photographer_needs_strict_maximum():
    mem = fx.completed_trip()
    # Give Maya two more photos so she ties Leo at 4: no photographer award.
    media = [m.model_copy(update={"contributed_by": "usr_maya"}) if m.media_id in ("med_02", "med_14") else m
             for m in mem.media]
    c = Counter(m.contributed_by for m in media)
    assert c["usr_maya"] == c["usr_leo"] == 4
    aw = _awards(core.run(core.demo_input().model_copy(update={"memory": mem.model_copy(update={"media": media})})))
    assert "award_photographer" not in aw


def test_awards_are_removable():
    req = NostalgiaRequest(memory=fx.completed_trip(), approvals=Approvals(removed_award_ids=["award_optimist"]))
    aw = _awards(core.run(req))
    assert "award_optimist" not in aw and "award_photographer" in aw
