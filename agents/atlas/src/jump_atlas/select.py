"""Pick three genuinely different recommendations: Best Overall, Best Value, Most Memorable.

Distance = Jaccard distance over the configuration's dimension values
{window, lodging, transport, resort, ski days, meals}. Each slot must differ in lodging AND be at least
MIN_DISTANCE away from the earlier picks. When a slot has no candidate, thresholds are relaxed step by step
and every relaxation is recorded (never silently).
"""

from __future__ import annotations

from .search import Record, SearchResult

MIN_DISTANCE = 0.35
VALUE_SAT_STEPS = (0.85, 0.8, 0.75, 0.7, 0.6)
MEMORABLE_SAT_STEPS = (0.75, 0.7, 0.65, 0.6)
DISTANCE_STEPS = (MIN_DISTANCE, 0.25)


def facets(r: Record) -> set[tuple[str, str]]:
    k = r.key
    resort, _, days = (k[5] + ":0").partition(":") if len(k) > 5 else ("-", "", "0")
    return {("window", k[0]), ("lodging", k[3]), ("transport", k[4]),
            ("resort", resort), ("ski_days", days.split(":")[0]), ("meals", k[6] if len(k) > 6 else "-")}


def distance(a: Record, b: Record) -> float:
    fa, fb = facets(a), facets(b)
    return 1.0 - len(fa & fb) / len(fa | fb)


def pick(res: SearchResult) -> tuple[list[tuple[str, Record]], list[str]]:
    feas = sorted(res.feasible, key=lambda r: (-r.total, r.cid))
    notes: list[str] = []
    if not feas:
        return [], notes
    best = feas[0]
    picks: list[tuple[str, Record]] = [("best_overall", best)]

    def search(label, pool_filter, sat_steps, key):
        for dmin in DISTANCE_STEPS:
            for sat in sat_steps:
                pool = [r for r in feas if pool_filter(r, dmin) and r.mean_sat >= sat * best.mean_sat]
                if pool:
                    if sat != sat_steps[0] or dmin != DISTANCE_STEPS[0]:
                        notes.append(f"{label}: relaxed to satisfaction >= {sat:.0%} of Best Overall and "
                                     f"distance >= {dmin} (no candidate met the default thresholds).")
                    return max(pool, key=key)
        notes.append(f"{label}: no feasible candidate is different enough from the other picks; slot left empty.")
        return None

    used_lodging = {best.key[3]}
    best_avg = best.ev.total / len(best.ev.per_member)
    # Best Value has to actually cost less than Best Overall; Most Memorable has to be more memorable.
    value = search("Best Value",
                   lambda r, d: r.key[3] not in used_lodging and distance(r, best) >= d
                   and r.ev.total / len(r.ev.per_member) < best_avg - 0.5,
                   VALUE_SAT_STEPS, key=lambda r: (r.ev.components["value_raw"], r.total, r.cid))
    if value:
        picks.append(("best_value", value))
        used_lodging.add(value.key[3])
    elif not any(r.key[3] not in used_lodging and r.ev.total / len(r.ev.per_member) < best_avg - 0.5 for r in feas):
        notes[-1] = "Best Value: nothing at another place costs less than Best Overall; slot left empty."
    others = [p for _, p in picks]
    memorable = search("Most Memorable",
                       lambda r, d: r.key[3] not in used_lodging and all(distance(r, o) >= d for o in others)
                       and r.ev.memorability > best.ev.memorability,
                       MEMORABLE_SAT_STEPS, key=lambda r: (r.ev.memorability, r.total, r.cid))
    if memorable:
        picks.append(("most_memorable", memorable))
    elif not any(r.key[3] not in used_lodging and r.ev.memorability > best.ev.memorability for r in feas):
        notes[-1] = "Most Memorable: Best Overall is already the most memorable option; slot left empty."
    return picks, notes
