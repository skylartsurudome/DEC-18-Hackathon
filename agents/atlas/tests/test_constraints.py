"""Each hard constraint rejects with the right reason, and preference never overrides one."""

from jump_shared.contracts import HardConstraint
from jump_atlas import core
from jump_atlas.search import run_search


def _with(cons=None, **brief_updates):
    inp = core.demo_input()
    brief = inp.brief
    if cons:
        brief = brief.model_copy(update={"hard_constraints": list(brief.hard_constraints) + cons})
    if brief_updates:
        brief = brief.model_copy(update=brief_updates)
    return inp.model_copy(update={"brief": brief})


def hc(type_, value, applies_to=()):
    return HardConstraint(constraint_id=f"t_{type_}", type=type_, value=value, applies_to=list(applies_to))


def test_budget_cap_is_a_filter_even_for_a_superfan():
    inp = _with([hc("max_budget_per_person", "200", ["usr_sam"])])
    prefs = [p.model_copy(update={"weights": {k: 1.0 for k in p.weights}}) if p.user_id == "usr_sam" else p
             for p in inp.brief.member_preferences]
    inp = inp.model_copy(update={"brief": inp.brief.model_copy(update={"member_preferences": prefs})})
    plan = core.run(inp)
    assert plan.simulation.rejection_reasons.get("over_budget", 0) > 0
    for r in plan.recommendations:
        share = r.candidate.expenses.per_member.get("usr_sam")
        if share is None:   # a window Sam can't attend: must be disclosed, never silent
            assert any("Sam can't make" in x for x in r.risks)
        else:
            assert share <= 200 + 1e-6


def test_lodging_capacity():
    res = run_search(_with([hc("lodging_capacity", "8")]), None)
    assert res.rejections.get("lodging_capacity", 0) > 0
    assert {r.skeleton.lodging["listing_id"] for r in res.feasible} <= {"acc_pinecrest_3br", "acc_zephyr_lakefront"}


def test_max_travel_time():
    res = run_search(_with([hc("max_travel_hours", "3.3")]), None)   # 198 min
    assert res.rejections.get("travel_time_exceeded", 0) > 0
    assert all(r.skeleton.lodging["drive_minutes_from_origin"] <= 198 for r in res.feasible)


def test_required_participant_rules_out_windows_without_them():
    res = run_search(_with([hc("required_participant", "", ["usr_sam"])]), None)
    assert res.rejections.get("required_participant_unavailable", 0) > 0
    assert all("usr_sam" in r.skeleton.people for r in res.feasible)


def test_min_participants():
    res = run_search(_with([hc("min_participants", "6")]), None)
    assert res.rejections.get("min_participants", 0) > 0
    assert all(len(r.skeleton.people) >= 6 for r in res.feasible)


def test_blackout_date():
    res = run_search(_with([hc("date_blackout", "2027-01-16")]), None)
    assert res.rejections.get("date_blackout", 0) > 0
    assert all(r.skeleton.window.window_id == "win_8846e4e9eb08" for r in res.feasible)


def test_departure_before_window_is_rejected(demo):
    _, res, _ = demo
    assert res.rejections["departs_before_availability"] > 0
    assert all(r.skeleton.depart >= r.skeleton.window.start for r in res.feasible)
    assert all(r.skeleton.ret <= r.skeleton.window.end for r in res.feasible)


def test_impossible_constraint_returns_revision_request():
    plan = core.run(_with([hc("accessibility", "step_free_entry")]))
    assert plan.recommendations == []
    assert plan.simulation.feasible == 0 and plan.simulation.generated > 0
    assert plan.revision_request is not None and plan.revision_request.rejected_window_ids


def test_no_schedule_derives_windows_and_says_so():
    plan = core.run(core.demo_input(with_schedule=False))
    assert any("No schedule from Ordinal" in n for n in plan.provenance.notes)
    assert plan.simulation.generated >= 1000
