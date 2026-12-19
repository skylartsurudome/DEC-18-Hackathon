from datetime import date, time, timedelta

from helpers import pt

from jump_ordinal.timegrid import Grid, fmt_dt, hours, in_daily_range, runs, to_slots


def test_grid_slots_and_spans():
    g = Grid.for_range(date(2027, 1, 8), date(2027, 1, 24))
    i = g.index(pt(2027, 1, 15, 16))
    assert g.at(i) == pt(2027, 1, 15, 16)
    span = g.span(pt(2027, 1, 15, 16), pt(2027, 1, 15, 18))
    assert len(span) == 8
    assert len(g.day_span(date(2027, 1, 17))) == 96
    assert len(g.day_span(date(2027, 1, 17), time(10), time(18))) == 32


def test_dst_day_has_23_hours():
    # US DST starts Sun Mar 14 2027: that local day is 23 h = 92 slots, and slot times stay correct
    g = Grid.for_range(date(2027, 3, 12), date(2027, 3, 16))
    assert len(g.day_span(date(2027, 3, 14))) == 92
    assert len(g.day_span(date(2027, 3, 15))) == 96
    i = g.index(pt(2027, 3, 14, 12))
    assert g.at(i).hour == 12
    assert g.at(i + 4) - g.at(i) == timedelta(hours=1)


def test_helpers():
    assert runs([False, True, True, False, True]) == [(1, 3), (4, 5)]
    assert in_daily_range(time(23, 30), time(23), time(7)) and in_daily_range(time(3), time(23), time(7))
    assert not in_daily_range(time(12), time(23), time(7))
    assert to_slots(3.31) == 13 and hours(10) == 2.5
    assert fmt_dt(pt(2027, 1, 15, 16)) == "Fri Jan 15, 4:00 PM"
