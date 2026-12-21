"""Assemble the contract ``AtlasPlan`` from a search: recommendations, simulation, provenance."""

from __future__ import annotations

from datetime import datetime, timezone

from jump_shared.contracts import (
    AtlasInput, AtlasPlan, AvailabilityRevisionRequest, CandidateScore, Provenance, RankedExperience,
    SimulationResult, SourceRef,
)
from jump_shared.ids import stable_id

from . import VERSION, explain, itinerary
from . import catalog as catalog_mod
from .engine import fmt_time
from .search import Record, SearchResult, run_search
from .select import pick

WHY = {
    "best_overall": "Highest weighted score across preference, value, fairness, logistics, availability, weather, "
                    "convenience and resilience, after every hard constraint passed.",
    "best_value": "Most group satisfaction per dollar of the highest individual share, among options that keep "
                  "satisfaction close to Best Overall and differ from it in lodging and at least one more choice.",
    "most_memorable": "Most distinctive combination (lodging, signature activities, scenery, the group's own "
                      "inspiration) that still passes every hard constraint and differs from the other two picks.",
}
COMPONENTS = ("preference", "value", "fairness", "logistics", "availability", "weather", "convenience", "resilience")


def run(inp: AtlasInput, catalog: dict | None = None) -> AtlasPlan:
    res = run_search(inp, catalog)
    return build_plan(inp, res)


def _sources(res: SearchResult) -> list[SourceRef]:
    ctx = res.ctx
    now = datetime.now(timezone.utc)
    sample = catalog_mod.is_sample(ctx.cat)
    srcs = [SourceRef(name="Tahoe sample catalog (illustrative prices)" if sample else "options catalog",
                      kind="fixture" if sample else "user", is_mock=sample, retrieved_at=now)]
    srcs.append(SourceRef(name=f"weather: {ctx.weather.source}", kind="fixture" if ctx.weather.is_mock else "api",
                          url=None if ctx.weather.is_mock else "https://open-meteo.com", is_mock=ctx.weather.is_mock,
                          retrieved_at=ctx.weather.retrieved_at))
    if ctx.weather.prior_source not in (ctx.weather.source, "fixed priors"):
        srcs.append(SourceRef(name=f"storm odds: {ctx.weather.prior_source}", kind="api",
                              url="https://open-meteo.com/en/docs/historical-weather-api", is_mock=False,
                              retrieved_at=ctx.weather.retrieved_at))
    srcs.append(SourceRef(name="Atlas simulation engine", kind="computed", retrieved_at=now))
    return srcs


def _mode(srcs: list[SourceRef]) -> str:
    data = [s for s in srcs if s.kind != "computed"]
    if all(s.is_mock for s in data):
        return "mock"
    if not any(s.is_mock for s in data):
        return "live"
    return "mixed"


def _score(r: Record) -> CandidateScore:
    if r.ev is None:
        return CandidateScore.model_construct(candidate_id=r.cid, feasible=False, rejected_reason=r.reason, total=0,
                                              components={}, cost_per_person=0, satisfaction=0)
    if r.reason:
        return CandidateScore.model_construct(candidate_id=r.cid, feasible=False, rejected_reason=r.reason, total=0,
                                              components={}, cost_per_person=r.max_share, satisfaction=0)
    c = r.ev.components
    comps = {k: round(c[k], 3) for k in COMPONENTS}
    comps["memorability"] = round(r.ev.memorability, 3)
    return CandidateScore.model_construct(candidate_id=r.cid, feasible=True, rejected_reason=None, total=r.total,
                                          components=comps, cost_per_person=r.max_share,
                                          satisfaction=round(r.mean_sat, 4))


def _risks(res: SearchResult, rec: Record) -> tuple[list[str], list[str]]:
    ctx, sk, d = res.ctx, rec.skeleton, rec.ev.detail
    risks, backups = [], []
    for u, why in sk.window.unavailable:
        if u in ctx.names:
            risks.append(f"{ctx.names[u]} can't make these dates ({why}).")
    storm_days = [day for day in sk.trip_days if ctx.weather.p_storm(day) >= 0.5]
    if sk.chain_risk_travel:
        risks.append("Chain controls possible on a driving day (+45-120 min in the simulation).")
        backups.append("Leave 2 hours earlier or carry chains; the Monte Carlo already prices in the delay.")
    for day in storm_days:
        sens = [a["name"] for lst in d["member_acts"].values() for a in lst if a.get("weather_sensitive")]
        if day in d["ski_dates"] or sens:
            risks.append(f"{day:%a %b %-d}: storm odds {ctx.weather.p_storm(day):.0%}.")
    outdoor = sorted({a["name"] for lst in d["member_acts"].values() for a in lst if a.get("weather_sensitive")})
    if d["ski_dates"] or outdoor:
        if any(p.plan_id == "cozy" for p in ctx.plans):
            backups.append("Storm day backup: sledding + cabin night (no extra cost); photo walk moves to the "
                           "clearer day.")
        else:
            backups.append(f"If the weather turns, move {', '.join(outdoor) or 'outdoor plans'} to another day or "
                           "swap in something indoors.")
    if rec.mc:
        forecast = any(ctx.weather.get(day) for day in sk.trip_days)
        what = "weather/traffic scenarios" if forecast else "traffic scenarios (no weather forecast for these dates yet)"
        risks.append(f"Simulated {rec.mc['draws']} {what}: average satisfaction "
                     f"{rec.mc['mean_sat']:.0%}, worst case {rec.mc['worst_sat']:.0%}.")
    margins = sorted((ctx.cons.cap(u) - s, u) for u, s in rec.ev.per_member.items() if ctx.cons.cap(u) is not None)
    if margins and margins[0][0] < 15 and not ctx.inp.hide_budgets:
        risks.append(f"{ctx.names[margins[0][1]]}'s share is within ${margins[0][0]:.2f} of their cap: "
                     "price changes could break it.")
    if sk.transit_riders:
        risks.append(f"{', '.join(ctx.names[u] for u in sk.transit_riders)} travels separately by transit.")
    if not ctx.inp.hide_budgets:   # with private budgets, who skipped what for money stays private
        for u, acts in d["dropped"].items():
            risks.append(f"{ctx.names[u]} skips {', '.join(acts)} to stay under their cap.")
    backups.append("If someone cancels, Jump re-runs the plan with the new group and re-splits the costs.")
    return risks, backups


def _reservations(res: SearchResult, rec: Record) -> list[str]:
    sk, d = rec.skeleton, rec.ev.detail
    out = [f"Book {sk.lodging['name']} ({sk.nights} night{'s' * (sk.nights > 1)}, sleeps {sk.lodging['capacity']})."]
    for c in sk.transport.cars:
        if not c["owned"]:
            out.append(f"Reserve {c['name']} for {sk.nights + 1} days.")
    if sk.transit_riders:
        out.append(f"Buy {sk.transport.transit['name']} tickets.")
    if d["k"]:
        out.append(f"Buy {d['resort']['name']} lift tickets + rentals in advance for {len(d['skiers'])} "
                   f"({d['k']} day{'s' * (d['k'] > 1)}).")
    if d["restaurant"] and d["meals"] != "groceries":
        out.append(f"Reserve a table for {len(sk.people)} at {d['restaurant']['name']}.")
    out.append("Nothing is booked or paid automatically: each reservation needs a person's explicit approval.")
    return out


def build_plan(inp: AtlasInput, res: SearchResult) -> AtlasPlan:
    ctx = res.ctx
    srcs = _sources(res)
    mode = _mode(srcs)
    picks, sel_notes = pick(res)
    best = picks[0][1] if picks else None
    recs: list[RankedExperience] = []
    for rank, (label, rec) in enumerate(picks, 1):
        cand = itinerary.build_candidate(ctx, rec)
        facts = []
        if label != "best_overall":
            facts += explain.compare(res, rec, best, label)
        facts += explain.counterfactuals(res, rec, limit=3)
        bf = explain.budget_fact(res, rec)
        if bf:
            facts.append(bf)
        risks, backups = _risks(res, rec)
        sk = rec.skeleton
        tradeoffs = []
        if label != "best_overall":
            tradeoffs.append(f"Different from Best Overall in: "
                             f"{', '.join(sorted({f for f, _ in pick_facets_diff(best, rec)}))}.")
        tradeoffs += [f.text for f in explain.counterfactuals(res, rec, limit=6)[3:5]]
        insp = sk.lodging.get("inspiration_ids") or []
        headline = (f"{sk.lodging['name']} · {sk.depart:%a %b %-d}-{sk.ret:%a %b %-d} · "
                    f"${cand.expenses.per_person:.0f}/person avg (max ${rec.max_share:.0f})")
        why = WHY[label] + (" The lodging comes from the group's own shared inspiration." if insp else "")
        recs.append(RankedExperience(
            label=label, rank=rank, candidate=cand, score=_score(rec), headline=headline, why_selected=why,
            computed_comparisons=[f.text for f in facts], tradeoffs=tradeoffs, risks=risks, backup_plans=backups,
            reservation_requirements=_reservations(res, rec), weather=itinerary.weather_for(ctx, rec),
            sources=srcs))

    notes = ["Sample data: fictional people and illustrative prices (not live quotes)."] \
        if catalog_mod.is_sample(ctx.cat) else []
    notes += ctx.notes + sel_notes
    notes.append(f"Generated {len(res.records)} configurations: {res.stage1} logistics skeletons "
                 f"(pruned ones count as one rejected candidate each) and {res.stage2} full experience variants.")
    notes.append(f"Shortlisted = top {res.mc_count} by planned score, each stress-tested with "
                 f"200 seeded Monte Carlo draws (seed {res.seed}); other candidates use an analytic resilience estimate.")
    notes.append("cost_per_person in scores = the highest individual share (the budget-binding number); "
                 "ExpenseBreakdown.per_person = average.")

    revision = None
    if not recs:
        bf = explain.binding_constraint(res)
        reason = bf.text if bf else "No configuration passed the hard constraints."
        notes.append(reason)
        revision = AvailabilityRevisionRequest(
            experience_id=ctx.brief.experience_id, reason=reason, required_duration=ctx.brief.duration,
            rejected_window_ids=[w.window_id for w in ctx.windows],
            earliest_start=min(w.start for w in ctx.windows) if ctx.windows else None,
            latest_end=max(w.end for w in ctx.windows) if ctx.windows else None,
            must_include=sorted(ctx.cons.required))
    prov = Provenance(mode=mode, sources=srcs, generated_by=f"atlas@{VERSION}", notes=notes)
    feasible = len(res.feasible)
    sim = SimulationResult(
        experience_id=ctx.brief.experience_id,
        run_id=stable_id("run", ctx.brief.experience_id, len(res.records), res.seed, sorted(ctx.weights.items())),
        generated=len(res.records), rejected=len(res.records) - feasible, feasible=feasible,
        shortlisted=res.mc_count, rejection_reasons=dict(sorted(res.rejections.items(), key=lambda x: -x[1])),
        weights=ctx.weights, scores=[_score(r) for r in res.records], duration_ms=res.duration_ms,
        random_seed=res.seed, provenance=prov)
    return AtlasPlan(experience_id=ctx.brief.experience_id, recommendations=recs, simulation=sim,
                     revision_request=revision, provenance=prov)


def pick_facets_diff(a: Record, b: Record):
    from .select import facets
    return facets(b) - facets(a)


__all__ = ["run", "build_plan", "fmt_time"]
