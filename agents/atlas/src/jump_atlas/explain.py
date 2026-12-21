"""Explainable optimization: counterfactual diffs between computed candidates -> facts -> sentences.

Every number in a sentence comes from a ``Fact`` whose values are read from evaluated candidates
(``Fact.values``); tests check that no sentence contains a number that isn't in its values.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .engine import DIMENSIONS, fmt_time
from .search import Record, SearchResult

REASON_TEXT = {
    "departs_before_availability": "leaves before the availability window opens",
    "returns_after_window": "gets people home after their availability window",
    "duration_out_of_range": "is outside the requested trip length",
    "lodging_capacity": "lodging doesn't sleep everyone",
    "not_enough_seats": "not enough seats for everyone",
    "no_transit_to_area": "no transit to that side of the lake",
    "over_budget": "someone would pay more than their hard cap",
    "not_enough_ski_days": "not enough full ski days in that window",
    "travel_time_exceeded": "drive exceeds the max travel time",
    "arrives_after_midnight": "arrives after midnight",
    "required_participant_unavailable": "a required person can't come",
    "min_participants": "too few people available",
    "accessibility": "lodging misses a required accessibility feature",
    "date_blackout": "overlaps a blackout date",
    "dietary": "no restaurant meets the group's dietary needs",
}


@dataclass
class Fact:
    dim: str
    text: str
    values: list[str] = field(default_factory=list)
    weight: float = 0.0


def money(x: float) -> str:
    return f"${abs(x):,.2f}" if abs(x) < 10 else f"${abs(x):,.0f}"


def pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def avg_share(r: Record) -> float:
    return round(r.ev.total / len(r.ev.per_member), 2)


def label_for(res: SearchResult, rec: Record, dim: str) -> str:
    ctx, k, sk = res.ctx, rec.key, rec.skeleton
    if dim == "window":
        w = sk.window
        return f"{w.start:%a %b %-d}-{w.end:%a %b %-d}"
    if dim == "depart":
        return f"leaving at {fmt_time(sk.depart)}"
    if dim == "return":
        return f"heading home at {fmt_time(sk.ret)}"
    if dim == "lodging":
        return sk.lodging["name"]
    if dim == "transport":
        return sk.transport.label
    if dim == "ski":
        if k[5] == "none":
            return "no ski day"
        rid, n = k[5].split(":")
        name = next((r["name"] for r in ctx.cat["resorts"] if r["id"] == rid), rid)
        return f"{n} ski day{'s' * (n != '1')} at {name}"
    if dim == "meals":
        return {"groceries": "cooking every meal", "mixed": "one dinner out", "restaurants": "dinners out"}[k[6]]
    if dim == "plan":
        return next((p.label for p in ctx.plans if p.plan_id == k[7]), k[7]).lower()
    return "?"


def _neighbors(res: SearchResult, rec: Record) -> list[tuple[str, Record]]:
    """Candidates that differ from ``rec`` in exactly one dimension (stage-1 rejections included)."""
    out = []
    k = rec.key
    for r in res.records:
        rk = r.key
        if r is rec:
            continue
        if len(rk) == len(k):
            diff = [i for i in range(len(k)) if rk[i] != k[i]]
        elif len(rk) == 5:  # pruned skeleton: compare the logistics dimensions only
            diff = [i for i in range(5) if rk[i] != k[i]]
        else:
            continue
        if len(diff) == 1:
            out.append((DIMENSIONS[diff[0]], r))
    return out


def fact_for(res: SearchResult, rec: Record, dim: str, alt: Record) -> Fact | None:
    names = res.ctx.names
    a_lbl, c_lbl = label_for(res, alt, dim), label_for(res, rec, dim)
    for prefix in ("leaving at ", "heading home at "):
        if a_lbl.startswith(prefix) and c_lbl.startswith(prefix):
            c_lbl = c_lbl.removeprefix(prefix)
    if dim == "window" and alt.reason in ("departs_before_availability", "returns_after_window"):
        return None   # other dates at the same clock time: a search-grid artifact, not a reason those dates fail
    if alt.reason and alt.reason != "over_budget":
        why = REASON_TEXT.get(alt.reason, alt.reason.replace("_", " "))
        if alt.reason == "departs_before_availability":
            t = fmt_time(alt.skeleton.window.start)
            return Fact(dim, f"{a_lbl[0].upper() + a_lbl[1:]} isn't possible: the trip window opens at {t}.",
                        [a_lbl, t], 0.35)   # an edge of the search grid: only worth saying when nothing else is
        if alt.reason == "returns_after_window":
            t = fmt_time(alt.skeleton.window.end)
            return Fact(dim, f"{a_lbl[0].upper() + a_lbl[1:]} isn't possible: the trip window ends at {t}.",
                        [a_lbl, t], 0.3)
        if alt.reason == "not_enough_ski_days":
            n = len(rec.skeleton.ski_days)
            return Fact(dim, f"{a_lbl.capitalize()} doesn't fit: only {n} day{'s' * (n != 1)} in this window "
                             f"leave 9 AM-3 PM free for the slopes.", [a_lbl, str(n), "9", "3"], 1.1)
        return Fact(dim, f"{a_lbl} was ruled out: {why}.", [a_lbl], 0.4)
    if alt.reason == "over_budget":
        if res.ctx.inp.hide_budgets:   # real groups: never reveal whose budget or by how much
            return Fact(dim, f"{a_lbl[0].upper() + a_lbl[1:]} instead of {c_lbl} would put someone over their budget.",
                        [a_lbl, c_lbl], 1.3)
        u, over = max(alt.ev.detail["over"].items(), key=lambda x: x[1])
        share, cap = alt.ev.per_member[u], res.ctx.cons.cap(u)
        return Fact(dim, f"{a_lbl[0].upper() + a_lbl[1:]} instead of {c_lbl} would put {names[u]} at {money(share)}, "
                         f"{money(over)} over their {money(cap)} cap.",
                    [a_lbl, c_lbl, money(share), money(over), money(cap)], 1.3 + min(1.0, abs(over) / 60))
    # feasible alternative: quantify the trade
    d_cost = round(avg_share(alt) - avg_share(rec), 2)
    s0, s1 = rec.mean_sat, alt.mean_sat
    vals = [a_lbl, c_lbl, money(d_cost), pct(s0), pct(s1)]
    cost_txt = "the same cost" if abs(d_cost) < 0.5 else f"{'+' if d_cost > 0 else '-'}{money(d_cost)} per person"
    sat_txt = f"group satisfaction {pct(s1)} instead of {pct(s0)}" if pct(s0) != pct(s1) else "same satisfaction"
    extra, ev = "", []
    if dim == "depart":
        a0, a1 = fmt_time(rec.skeleton.arrival), fmt_time(alt.skeleton.arrival)
        extra, ev = f"; arrive {a1} instead of {a0}", [a0, a1]
    elif dim == "return":
        h0, h1 = fmt_time(rec.skeleton.home), fmt_time(alt.skeleton.home)
        extra, ev = f"; home by {h1} instead of {h0}", [h0, h1]
    elif dim == "window":
        n0, n1 = rec.skeleton.nights, alt.skeleton.nights
        p0, p1 = len(rec.skeleton.people), len(alt.skeleton.people)
        if n0 != n1:
            extra = f"; {n1} night{'s' * (n1 != 1)} instead of {n0}"
            ev = [str(n0), str(n1)]
        if p0 != p1:
            extra += f", {p1} of {len(res.ctx.brief.participants)} can come"
            ev += [str(p1), str(len(res.ctx.brief.participants))]
    elif dim == "transport" and alt.skeleton.transit_riders:
        extra = f"; {', '.join(names[u] for u in alt.skeleton.transit_riders)} would ride transit separately"
    if abs(d_cost) < 0.5 and pct(s0) == pct(s1) and not extra:
        return None   # no difference worth reading
    text = f"{a_lbl[0].upper() + a_lbl[1:]} instead of {c_lbl}: {cost_txt}, {sat_txt}{extra}."
    weight = abs(d_cost) / 25 + abs(s1 - s0) / 0.03 + (0.3 if ev else 0)
    return Fact(dim, text, vals + ev, weight)


def counterfactuals(res: SearchResult, rec: Record, limit: int = 3) -> list[Fact]:
    by_dim: dict[str, Fact] = {}
    for dim, alt in _neighbors(res, rec):
        f = fact_for(res, rec, dim, alt)
        if f and (dim not in by_dim or f.weight > by_dim[dim].weight):
            by_dim[dim] = f
    return sorted(by_dim.values(), key=lambda f: (-f.weight, f.dim))[:limit]


def budget_fact(res: SearchResult, rec: Record) -> Fact | None:
    margins = [(res.ctx.cons.cap(u) - s, u) for u, s in rec.ev.per_member.items() if res.ctx.cons.cap(u) is not None]
    if not margins:
        return None
    if res.ctx.inp.hide_budgets:
        return Fact("budget", "Fits everyone's budget.", [], 0)
    m, u = min(margins)
    s, cap = rec.ev.per_member[u], res.ctx.cons.cap(u)
    return Fact("budget", f"Tightest budget: {res.ctx.names[u]} pays {money(s)}, {money(m)} under their "
                          f"{money(cap)} hard cap.", [money(s), money(m), money(cap)], 0)


def compare(res: SearchResult, rec: Record, best: Record, label: str) -> list[Fact]:
    out = []
    d_avg = round(avg_share(rec) - avg_share(best), 2)
    d_max = round(rec.max_share - best.max_share, 2)
    s0, s1 = pct(best.mean_sat), pct(rec.mean_sat)
    if label == "best_value":
        word = "Saves" if d_avg < 0 else "Costs"
        out.append(Fact("compare", f"{word} {money(d_avg)} per person on average vs Best Overall "
                                   f"({money(avg_share(rec))} vs {money(avg_share(best))}); group satisfaction "
                                   f"{s1} vs {s0}.", [money(d_avg), money(avg_share(rec)), money(avg_share(best)), s1, s0]))
        if abs(d_max) >= 1:
            out.append(Fact("compare", f"The highest individual share is {money(rec.max_share)} instead of "
                                       f"{money(best.max_share)}.", [money(rec.max_share), money(best.max_share)]))
    else:
        m0, m1 = f"{best.ev.memorability:.2f}", f"{rec.ev.memorability:.2f}"
        sign = "+" if d_avg >= 0 else "-"
        if rec.ev.memorability >= best.ev.memorability:
            out.append(Fact("compare", f"Memorability score {m1} vs {m0} for Best Overall, at {sign}{money(d_avg)} "
                                       f"per person; group satisfaction {s1} vs {s0}.",
                            [m1, m0, money(d_avg), s1, s0]))
        else:
            lodg = best.skeleton.lodging["name"]
            out.append(Fact("compare", f"Highest memorability score ({m1}) of any feasible plan that doesn't repeat "
                                       f"the other picks' lodging (Best Overall's {lodg} scores {m0}); "
                                       f"{sign}{money(d_avg)} per person vs Best Overall, group satisfaction {s1} vs {s0}.",
                            [m1, m0, money(d_avg), s1, s0, lodg]))
    return out


def binding_constraint(res: SearchResult) -> Fact | None:
    """When nothing is feasible: the closest any candidate got, and who it broke."""
    over = [r for r in res.records if r.reason == "over_budget"]
    if not over:
        top = max(res.rejections.items(), key=lambda x: x[1]) if res.rejections else None
        if not top:
            return None
        return Fact("binding", f"Most common blocker: {REASON_TEXT.get(top[0], top[0])} "
                               f"({top[1]} of {len(res.records)} configurations).", [str(top[1]), str(len(res.records))])
    if res.ctx.inp.hide_budgets:
        return Fact("binding", "Every option is over at least one person's budget.", [])
    closest = min(over, key=lambda r: max(r.ev.detail["over"].values()))
    u, amt = max(closest.ev.detail["over"].items(), key=lambda x: x[1])
    cap = res.ctx.cons.cap(u)
    return Fact("binding", f"Every option breaks a hard budget cap; the closest still puts {res.ctx.names[u]} "
                           f"{money(amt)} over their {money(cap)} cap ({label_for(res, closest, 'lodging')}, "
                           f"{label_for(res, closest, 'window')}).", [money(amt), money(cap),
                                                                       label_for(res, closest, 'window')])


def window_dates(start: datetime, end: datetime) -> str:
    return f"{start:%a %b %-d} -> {end:%a %b %-d}"
