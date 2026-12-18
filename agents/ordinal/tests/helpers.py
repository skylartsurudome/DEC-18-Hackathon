from datetime import date, datetime
from zoneinfo import ZoneInfo

from jump_shared import fixtures as fx

PT = ZoneInfo("America/Los_Angeles")


def pt(y, m, d, hh=0, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=PT)


def by_pair(result):
    return {(w.start.date(), w.end.date()): w for w in result.windows}


def private_strings():
    return ([e.title for e in fx.calendars()] + [w.title for w in fx.workloads()]
            + [w.course for w in fx.workloads() if w.course])


SAMPLE_DAY = date(2027, 1, 17)
