from datetime import date

from helpers import by_pair

from jump_ordinal import core


def _result():
    return core.run(core.demo_input())


def test_best_window_is_fri_jan15_to_sun_jan17_with_everyone():
    r = _result()
    w = r.windows[0]
    assert (w.start.date(), w.end.date()) == (date(2027, 1, 15), date(2027, 1, 17))
    assert w.start.hour == 16 and w.end.hour == 15
    assert len(w.participants_available) == 6 and not w.participants_unavailable
    assert w.travel_buffer_minutes == 210
    assert [x.rank for x in r.windows] == [1, 2, 3]
    assert all(0 <= x.feasibility_score <= 1 for x in r.windows)
    assert r.windows[0].feasibility_score >= r.windows[1].feasibility_score


def _two_night():
    inp = core.demo_input()
    req = inp.request.model_copy(update={"duration": inp.request.duration.model_copy(
        update={"min_nights": 2, "max_nights": 2})})
    return core.run(inp.model_copy(update={"request": req}))


def test_mlk_long_weekend_rejected_for_jordan_protected_study():
    r = _two_night()
    pairs = by_pair(r)
    mlk = pairs[(date(2027, 1, 16), date(2027, 1, 18))]
    reasons = {c.user_id: c.public_reason for c in mlk.participants_unavailable}
    assert reasons == {"usr_jordan": "protected study time"}


def test_jan8_weekend_loses_sam_and_jan22_loses_sam_and_maya():
    from jump_shared.contracts import AcademicWorkload  # noqa: F401
    inp = core.demo_input()
    from jump_ordinal.engine import solve_sync
    from jump_ordinal.negotiation.coordinator import Coordinator, LocalTransport
    from jump_ordinal.engine import evaluators_for, run_coro_sync
    coord = Coordinator(inp.request, LocalTransport(evaluators_for(inp)))
    out = run_coro_sync(coord.run())
    best = {}
    for s in out.scored:
        best.setdefault(s.cand.pair, s)
    jan8 = best[(date(2027, 1, 8), date(2027, 1, 10))]
    assert "usr_sam" not in jan8.available
    jan22 = best[(date(2027, 1, 22), date(2027, 1, 24))]
    assert {"usr_sam", "usr_maya"}.isdisjoint(jan22.available)
    assert dict(jan22.unavailable)["usr_maya"] == "prior commitment"
    assert not jan22.meets_min  # 4 of 6 < min_participants 5
    del solve_sync


def test_min_participants_respected():
    inp = core.demo_input()
    req = inp.request.model_copy(update={"min_participants": 6})
    r = core.run(inp.model_copy(update={"request": req}))
    assert len(r.windows[0].participants_available) == 6
    for w in r.windows:
        if len(w.participants_available) < 6:
            assert w.feasibility_score < r.windows[0].feasibility_score


def test_short_event_search():
    from jump_shared.contracts import DateRange, DurationSpec
    inp = core.demo_input()
    req = inp.request.model_copy(update={"duration": DurationSpec(min_hours=2, max_hours=2), "travel_minutes_each_way": 0,
                                         "search_range": DateRange(start=date(2027, 1, 11), end=date(2027, 1, 15)),
                                         "preferred_days": [], "min_participants": 6})
    r = core.run(inp.model_copy(update={"request": req}))
    assert r.windows and all((w.end - w.start).total_seconds() == 7200 for w in r.windows)
    assert all(len(w.participants_available) == 6 for w in r.windows)
    assert all(8 <= w.start.hour < 22 for w in r.windows)


def test_unknown_calendar_lowers_confidence_not_free():
    inp = core.demo_input()
    req = inp.request.model_copy(update={"participants": [*inp.request.participants, "usr_newfriend"]})
    r = core.run(inp.model_copy(update={"request": req}))
    w = r.windows[0]
    assert "usr_newfriend" in w.participants_available
    assert "no calendar connected" in w.explanation
    assert w.confidence < 0.8


def test_family_holidays_rank_lower_but_stay_allowed():
    from datetime import date

    from jump_ordinal.scoring import family_days

    assert family_days(date(2026, 12, 24), date(2026, 12, 27)) == ["Christmas Eve", "Christmas"]
    assert family_days(date(2026, 11, 25), date(2026, 11, 27)) == ["Thanksgiving"]
    assert family_days(date(2027, 1, 1), date(2027, 1, 3)) == []
