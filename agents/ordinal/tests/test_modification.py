from datetime import date

from helpers import pt

from jump_ordinal import core
from jump_ordinal.personal import WindowSpec, variants


def test_variants_ordered_by_size():
    spec = WindowSpec(kind="trip", travel_minutes=210, min_nights=1, max_nights=3)
    v = variants(pt(2027, 1, 15, 14), pt(2027, 1, 17, 15), spec)
    assert v[0] == (pt(2027, 1, 15, 15), pt(2027, 1, 17, 15))            # +1 h first
    assert (pt(2027, 1, 15, 14), pt(2027, 1, 16, 15)) in v                 # shorten by a night
    assert all((e.date() - s.date()).days >= 1 for s, e in v)


def test_counters_merge_to_4pm_and_long_weekend_shortened_for_jordan():
    r = core.run(core.demo_input())
    log = r.negotiation_log
    counters = [s for s in log if s.action == "counter"]
    assert any("leave at 4:00 PM instead of 2:00 PM" in s.public_reason for s in counters)   # class ends 3:30 PM
    assert any("leave at 3:00 PM instead of 2:00 PM" in s.public_reason for s in counters)   # shift ends 2 PM
    assert any("come back Sun Jan 17" in s.public_reason for s in counters)                  # Jordan
    final = [s for s in log if s.action == "accept" and s.actor == "ordinal"]
    assert final and "6 of 6" in final[0].public_reason


def test_smallest_modification_when_group_incomplete():
    # Only the MLK long weekend (Sat-Mon) is allowed: Ordinal must say how Jordan could join.
    from jump_shared.contracts import DateRange, DurationSpec
    inp = core.demo_input()
    req = inp.request.model_copy(update={"search_range": DateRange(start=date(2027, 1, 16), end=date(2027, 1, 17)),
                                         "duration": DurationSpec(min_nights=1, max_nights=2, preferred_nights=2)})
    r = core.run(inp.model_copy(update={"request": req}))
    top = r.windows[0]
    assert top.start.date() == date(2027, 1, 16)
    text = " ".join(r.suggested_modifications) + " " + " ".join(s.public_reason for s in r.negotiation_log)
    assert "Jordan" in text or any(len(w.participants_available) == 6 for w in r.windows)
