"""Compact an AtlasPlan payload for browsers: scores -> [x, y, feasible, reason, total] rows."""

from __future__ import annotations


def compact_plan(plan: dict) -> dict:
    sim = dict(plan["simulation"])
    scores = sim.pop("scores", [])
    reasons: list[str] = []
    idx: dict[str, int] = {}
    pick_ids = {r["candidate"]["candidate_id"]: r["label"] for r in plan.get("recommendations", [])}
    points, picks = [], {}
    for i, s in enumerate(scores):
        r = s.get("rejected_reason") or ""
        if r and r not in idx:
            idx[r] = len(reasons)
            reasons.append(r)
        points.append([round(s.get("cost_per_person") or 0, 1), round(s.get("satisfaction") or 0, 3),
                       1 if s["feasible"] else 0, idx[r] if r else -1, round(s.get("total") or 0, 3)])
        if s["candidate_id"] in pick_ids:
            picks[pick_ids[s["candidate_id"]]] = i
    return {"plan": {**plan, "simulation": sim}, "points": points, "reasons": reasons, "picks": picks}
