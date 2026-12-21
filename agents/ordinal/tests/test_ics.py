from datetime import date

import pytest
from helpers import pt

from jump_ordinal.adapters.ics import ICSError, date_window, parse_duration, parse_ics

SAMPLE = """BEGIN:VCALENDAR\r
VERSION:2.0\r
PRODID:-//Ordinal test//EN\r
X-WR-TIMEZONE:America/Los_Angeles\r
BEGIN:VEVENT\r
UID:lecture-1\r
SUMMARY:CHEM 1A lecture\r
DTSTART;TZID=America/Los_Angeles:20270111T100000\r
DTEND;TZID=America/Los_Angeles:20270111T110000\r
RRULE:FREQ=WEEKLY;BYDAY=MO,WE,FR;UNTIL=20270122T235959Z\r
EXDATE;TZID=America/Los_Angeles:20270118T100000\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:shift-1\r
SUMMARY:Shift @ bookstore\r
DTSTART:20270115T160000Z\r
DURATION:PT6H\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:allday\r
SUMMARY:Mom visiting\r
DTSTART;VALUE=DATE:20270120\r
DTEND;VALUE=DATE:20270121\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:cancelled\r
SUMMARY:Cancelled thing\r
STATUS:CANCELLED\r
DTSTART:20270116T180000Z\r
DTEND:20270116T190000Z\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:long-\r
 folded\r
SUMMARY:Dentist\r
  appointment\r
DTSTART;TZID=America/Los_Angeles:20270112T150000\r
DTEND;TZID=America/Los_Angeles:20270112T160000\r
END:VEVENT\r
END:VCALENDAR\r
"""


def _events():
    ws, we = date_window(date(2027, 1, 8), date(2027, 1, 24))
    return parse_ics(SAMPLE, "usr_x", window_start=ws, window_end=we)


def test_recurrence_exdate_and_kinds():
    evs = _events()
    lectures = [e for e in evs if e.title == "CHEM 1A lecture"]
    # MWF Jan 11-22 = 6 occurrences, minus the MLK Monday EXDATE
    assert len(lectures) == 5
    assert pt(2027, 1, 18, 10) not in {e.start for e in lectures}
    assert all(e.kind == "class" and not e.flexible for e in lectures)


def test_utc_duration_allday_cancelled_folding():
    evs = {e.title: e for e in _events()}
    shift = evs["Shift @ bookstore"]
    assert shift.start == pt(2027, 1, 15, 8) and shift.end == pt(2027, 1, 15, 14) and shift.kind == "work"
    assert evs["Mom visiting"].flexible                       # all-day -> soft
    assert "Cancelled thing" not in evs
    assert evs["Dentist appointment"].kind == "appointment"   # folded SUMMARY line


def test_bad_input():
    with pytest.raises(ICSError):
        parse_ics("hello", "u", window_start=pt(2027, 1, 1), window_end=pt(2027, 2, 1))
    assert parse_duration("P1DT2H").total_seconds() == 26 * 3600


def test_ics_dir_feeds_scheduling(tmp_path, monkeypatch):
    from jump_ordinal import core
    (tmp_path / "usr_theo.ics").write_text(SAMPLE)
    monkeypatch.setenv("ORDINAL_ICS_DIR", str(tmp_path))
    inp, notes = core.input_for_request(core.demo_input().request)
    assert any(e.source == "apple" and e.user_id == "usr_theo" for e in inp.calendars)
    assert any("ICS" in n for n in notes)
    r = core.run(inp)
    assert r.provenance.mode == "mixed"
    # Theo's ICS bookstore shift on Fri Jan 15 8-14 does not block a 4 PM departure
    assert "usr_theo" in r.windows[0].participants_available
