"""People who only tell Ordinal when they're busy (no calendar connected) are still scheduled around, and a
request that allows every day can produce trips over weekdays."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from jump_shared.contracts import DateRange, DurationSpec, OrdinalInput, SchedulingConstraint, SchedulingRequest
from jump_ordinal import core

PT = ZoneInfo("America/Los_Angeles")
ALL_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _request(start, end, constraints=(), **over):
    kw = dict(experience_id="exp_stated", group_id="grp_stated", participants=["usr_a", "usr_b"],
              activity_type="trip", duration=DurationSpec(min_nights=1, max_nights=2),
              search_range=DateRange(start=start, end=end), min_participants=2, constraints=list(constraints))
    kw.update(over)
    return SchedulingRequest(**kw)


def test_busy_dates_count_without_a_calendar():
    busy = SchedulingConstraint(constraint_id="c_b", user_id="usr_b", kind="busy", hard=True, public_reason="busy",
                                start=datetime(2027, 1, 8, tzinfo=PT), end=datetime(2027, 1, 11, tzinfo=PT))
    # Only the Jan 8-10 weekend is in range, and usr_b said they're busy all of it.
    res = core.run(OrdinalInput(request=_request(date(2027, 1, 8), date(2027, 1, 10), [busy])), tz="America/Los_Angeles")
    assert res.windows
    for w in res.windows:
        assert "usr_b" not in w.participants_available
        assert "usr_a" in w.participants_available
        assert [c.public_reason for c in w.participants_unavailable] == ["busy"]


def test_someone_without_any_data_is_still_unknown_not_busy():
    res = core.run(OrdinalInput(request=_request(date(2027, 1, 8), date(2027, 1, 10))), tz="America/Los_Angeles")
    assert res.windows and all(set(w.participants_available) == {"usr_a", "usr_b"} for w in res.windows)


def test_every_day_allowed_makes_weekday_trips_possible():
    week = dict(duration=DurationSpec(min_nights=5, max_nights=5))
    weekend_only = core.run(OrdinalInput(request=_request(date(2027, 1, 11), date(2027, 1, 17), **week)),
                            tz="America/Los_Angeles")
    assert not weekend_only.windows   # a 5-night trip can't fit in weekends and holidays
    any_day = core.run(OrdinalInput(request=_request(date(2027, 1, 11), date(2027, 1, 17), preferred_days=ALL_DAYS,
                                                     **week)), tz="America/Los_Angeles")
    assert any_day.windows
    assert all((w.end.date() - w.start.date()).days == 5 for w in any_day.windows)
