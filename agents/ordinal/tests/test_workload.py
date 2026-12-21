from datetime import date

from helpers import pt

from jump_shared import fixtures as fx
from jump_shared.contracts import AcademicWorkload, PersonalSchedulingPrefs
from jump_ordinal.personal import PersonalCalendar
from jump_ordinal.timegrid import Grid
from jump_ordinal.workload import classify, estimate


def _jordan():
    g = Grid.for_range(date(2027, 1, 8), date(2027, 1, 24))
    prefs = {p.user_id: p for p in fx.scheduling_prefs()}
    return PersonalCalendar("usr_jordan", g, fx.calendars(), fx.workloads(), prefs["usr_jordan"])


def test_jordans_empty_sunday_is_not_free():
    rep = _jordan().day_report(date(2027, 1, 17))
    assert rep["looked_free_hours"] == 8.0            # a calendar app sees 10 AM-6 PM wide open
    assert 1.5 <= rep["genuinely_free_hours"] <= 2.5   # Ordinal: ~2 h genuinely free
    labels = {b["label"] for b in rep["breakdown"]}
    assert {"exam prep", "assignments"} <= labels


def test_all_work_fits_and_exam_eve_is_protected():
    pc = _jordan()
    assert pc.base_plan.feasible
    monday = pc.grid.day_span(date(2027, 1, 18))
    assert not any(pc.base_plan.reserved[i] for i in monday)   # day before the midterm stays protected
    assert 16 <= pc.hidden_workload_hours <= 18


def test_estimates_confirmed_vs_estimated_and_buffers():
    w = {x.workload_id: x for x in fx.workloads()}
    mid = estimate(w["wl_jordan_chem_mt1"])
    assert mid.category == "exam" and not mid.confirmed and mid.buffer == 0.25 and mid.hours == 7.5
    hw = estimate(w["wl_jordan_data8_hw02"])
    assert hw.category == "homework" and hw.hours == round(3.0 * 0.9 * 1.225, 2)
    lab = estimate(w["wl_jordan_data8_lab02"])
    assert lab.category == "lab" and lab.hours < hw.hours          # not every assignment takes the same time
    ugba = estimate(w["wl_jordan_ugba_proj"])
    assert ugba.confirmed and ugba.buffer == 0.10 and ugba.hours == 4.4
    assert classify(w["wl_priya_bio_essay"]) == "report"


def test_blend_weights_user_history_heuristic():
    base = dict(workload_id="w1", user_id="u", title="Problem set 4", kind="assignment",
                due_at=pt(2027, 1, 20, 23), confidence=1.0)
    user = estimate(AcademicWorkload(**base, estimated_hours=5, estimate_source="user"))
    assert user.base_hours == round(0.6 * 5 + 0.4 * 3, 2)
    both = estimate(AcademicWorkload(**base, estimated_hours=5, estimate_source="user"), history_median=4)
    assert both.base_hours == round(0.6 * 5 + 0.3 * 4 + 0.1 * 3, 2)
    hard = estimate(AcademicWorkload(**base, estimated_hours=0), difficulty=1.4)
    assert hard.base_hours == round(3 * 1.4, 2)


def test_impossible_deadline_reports_shortfall():
    g = Grid.for_range(date(2027, 1, 8), date(2027, 1, 12))
    w = AcademicWorkload(workload_id="w", user_id="u", title="Final exam", kind="exam",
                         due_at=pt(2027, 1, 5, 9), estimated_hours=60)
    pc = PersonalCalendar("u", g, [], [w], PersonalSchedulingPrefs(user_id="u"))
    assert not pc.base_plan.feasible

