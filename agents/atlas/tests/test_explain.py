"""Every number in an explanation comes from computed candidate data."""

import re

from jump_atlas import explain
from jump_atlas.select import pick

NUM = re.compile(r"\d+(?:[.,]\d+)*")


def nums(s):
    return {n.replace(",", "") for n in NUM.findall(s)}


def test_every_number_is_backed_by_fact_values(demo):
    _, res, _ = demo
    picks, _ = pick(res)
    best = picks[0][1]
    for label, rec in picks:
        facts = explain.counterfactuals(res, rec, limit=8) + [explain.budget_fact(res, rec)]
        if label != "best_overall":
            facts += explain.compare(res, rec, best, label)
        for f in facts:
            allowed = set().union(*(nums(v) for v in f.values))
            assert nums(f.text) <= allowed, (f.text, f.values)


def test_counterfactual_numbers_match_the_neighbor(demo):
    _, res, _ = demo
    rec = pick(res)[0][0][1]
    for dim, alt in explain._neighbors(res, rec):
        if dim == "meals" and alt.feasible:
            f = explain.fact_for(res, rec, dim, alt)
            diff = explain.avg_share(alt) - explain.avg_share(rec)
            assert explain.money(diff) in f.text
            assert explain.pct(alt.mean_sat) in f.text
            return
    raise AssertionError("no feasible meals neighbor found")


def test_plan_comparisons_present(demo):
    _, _, plan = demo
    for r in plan.recommendations:
        assert r.computed_comparisons and r.reservation_requirements and r.backup_plans and r.weather
        assert any("Nothing is booked" in x for x in r.reservation_requirements)
