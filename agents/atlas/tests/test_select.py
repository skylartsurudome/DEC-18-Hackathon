from jump_atlas.select import MIN_DISTANCE, distance, pick


def test_distinct_picks_that_earn_their_labels(demo):
    _, res, plan = demo
    by = {r.label: r for r in plan.recommendations}
    assert list(by)[:2] == ["best_overall", "best_value"]
    lodgings = [r.candidate.accommodation.listing_id for r in plan.recommendations]
    assert len(set(lodgings)) == len(lodgings)
    best = by["best_overall"].candidate
    assert by["best_value"].candidate.expenses.per_person < best.expenses.per_person
    if "most_memorable" in by:
        assert by["most_memorable"].candidate.features["memorability"] > best.features["memorability"]


def test_best_overall_is_argmax_and_diversity_holds(demo):
    _, res, plan = demo
    picks, notes = pick(res)
    best = max(res.feasible, key=lambda r: (r.total, r.cid))
    assert picks[0][1].total == best.total
    recs = [r for _, r in picks]
    for i in range(len(recs)):
        for j in range(i):
            d = distance(recs[i], recs[j])
            assert d >= MIN_DISTANCE or any("relaxed" in n for n in notes), d


def test_value_pick_is_cheaper_per_satisfaction(demo):
    _, res, _ = demo
    picks = dict(pick(res)[0])
    b, v = picks["best_overall"], picks["best_value"]
    assert v.ev.components["value_raw"] >= b.ev.components["value_raw"]
    assert v.mean_sat >= 0.7 * b.mean_sat
