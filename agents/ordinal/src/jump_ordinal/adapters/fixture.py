"""The labeled Tahoe sample fixture (fictional people). Always available, always marked mock."""

from __future__ import annotations

from jump_shared import fixtures as fx
from jump_shared.contracts import AcademicWorkload, CalendarEvent, PersonalSchedulingPrefs


def load(user_ids: list[str]) -> tuple[list[CalendarEvent], list[AcademicWorkload], list[PersonalSchedulingPrefs]]:
    ids = set(user_ids)
    return ([e for e in fx.calendars() if e.user_id in ids], [w for w in fx.workloads() if w.user_id in ids],
            [p for p in fx.scheduling_prefs() if p.user_id in ids])
