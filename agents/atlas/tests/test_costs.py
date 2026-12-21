"""Hand-computed cost for one candidate, plus internal consistency of every itemized breakdown."""

from jump_shared import fixtures as fx
from jump_atlas import itinerary

KEY = ("win_4fd6462706e2", "16:00", "15:00", "acc_meyers_cabin", "rent:rent_minivan", "sierra:1", "groceries", "cozy")


def test_hand_computed_candidate(demo):
    inp, res, _ = demo
    rec = res.by_key[KEY]
    cat = fx.catalog()
    nights, days = 2, 3
    lodging_pp = (189 * nights + 95) / 6
    fuel = round(190 * 2 / 24 * cat["transport"]["gas_price_per_gallon"], 2)   # minivan 24 mpg
    car_pp = (fuel + 129 * days) / 6
    food_pp = 14 * days
    lift = 89 + 45                    # Sierra-at-Tahoe lift + rental, 1 day
    sled = 5
    d = rec.ev.detail
    assert set(d["skiers"]) == {"usr_maya", "usr_theo", "usr_jordan"}
    assert all(any(a["id"] == "act_sledding" for a in acts) for acts in d["member_acts"].values())
    expect_nonskier = round(lodging_pp + car_pp + food_pp + sled, 2)
    expect_skier = round(expect_nonskier + lift, 2)
    for u, share in rec.ev.per_member.items():
        assert abs(share - (expect_skier if u in d["skiers"] else expect_nonskier)) < 0.011, u


def test_breakdowns_add_up(demo):
    _, res, plan = demo
    for r in plan.recommendations:
        e = r.candidate.expenses
        assert abs(sum(i.total for i in e.items) - e.total) < 0.05
        for u, share in e.per_member.items():
            assert abs(sum(i.per_person for i in e.items if u in i.split_among) - share) < 0.05
        assert abs(e.per_person - e.total / len(e.per_member)) < 0.01
        assert abs(r.score.cost_per_person - max(e.per_member.values())) < 0.01


def test_full_evaluation_matches_search(demo):
    _, res, plan = demo
    for r in plan.recommendations:
        rec = next(x for x in res.records if x.cid == r.candidate.candidate_id)
        ev = itinerary.full_evaluation(res.ctx, rec)
        assert ev.per_member == rec.ev.per_member
