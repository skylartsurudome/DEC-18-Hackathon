"""Calendar and academic adapters. Each is optional; failures become notes, never crashes.

Order for a participant (first source with data wins for calendars; workloads are merged):
  1. ICS file ``$ORDINAL_ICS_DIR/<user_id>.ics`` (Apple / Outlook export, Google secret iCal address download)
  2. Canvas planner items when ``CANVAS_BASE_URL`` + ``CANVAS_API_TOKEN`` are set and ``ORDINAL_CANVAS_USER``
     names the participant the token belongs to
  3. the labeled Tahoe sample fixture
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from jump_shared.contracts import AcademicWorkload, CalendarEvent, DateRange, PersonalSchedulingPrefs

from . import canvas, fixture, ics

log = logging.getLogger("jump.ordinal.adapters")


@dataclass
class Loaded:
    calendars: list[CalendarEvent] = field(default_factory=list)
    workloads: list[AcademicWorkload] = field(default_factory=list)
    prefs: list[PersonalSchedulingPrefs] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    live_users: list[str] = field(default_factory=list)


def load_for(participants: list[str], rng: DateRange, tz: str = "America/Los_Angeles") -> Loaded:
    out = Loaded()
    ws, we = ics.date_window(rng.start, rng.end, tz)
    ics_dir = os.getenv("ORDINAL_ICS_DIR")
    from_ics: set[str] = set()
    if ics_dir:
        for uid in participants:
            p = Path(ics_dir) / f"{uid}.ics"
            if not p.is_file():
                continue
            try:
                evs = ics.parse_ics(p.read_text(errors="replace"), uid, window_start=ws, window_end=we, default_tz=tz)
                out.calendars.extend(evs)
                from_ics.add(uid)
            except Exception as exc:  # skip the source, keep going
                out.notes.append(f"ICS import failed for one participant ({type(exc).__name__}); skipped.")
    canvas_user = os.getenv("ORDINAL_CANVAS_USER")
    if canvas.configured() and canvas_user in participants:
        try:
            out.workloads.extend(canvas.fetch_workloads(canvas_user, rng.start, rng.end))
            out.live_users.append(canvas_user)
        except Exception as exc:
            out.notes.append(f"Canvas import failed ({type(exc).__name__}); used other sources.")
    fx_cal, fx_wl, fx_prefs = fixture.load(participants)
    out.calendars.extend(e for e in fx_cal if e.user_id not in from_ics)
    have_wl = {w.user_id for w in out.workloads}
    out.workloads.extend(w for w in fx_wl if w.user_id not in have_wl)
    from .. import store
    learned = store.load()
    out.prefs.extend(store.apply(p, learned) for p in fx_prefs)
    if from_ics:
        out.notes.append(f"Calendars from ICS for {len(from_ics)} participant(s).")
    missing = [u for u in participants if u not in from_ics and not any(e.user_id == u for e in fx_cal)
               and not any(p.user_id == u for p in fx_prefs)]
    if missing:
        out.notes.append(f"No calendar connected for {len(missing)} participant(s): availability unknown, not free.")
    return out
