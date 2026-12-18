"""Run the full search: every candidate generated, evaluated, scored; top-N stress-tested."""

from __future__ import annotations

import time as _time
import zlib
from dataclasses import dataclass, field

from jump_shared.contracts import AtlasInput

from . import catalog as catalog_mod
from . import simulate
from .engine import Evaluation, RunContext, Skeleton, build_skeletons, evaluate, variants


@dataclass
class Record:
    """Compact per-candidate record kept for selection, explanations and the scatterplot."""

    cid: str
    key: tuple
    skeleton: Skeleton
    ev: Evaluation | None          # None for a stage-1 (skeleton) rejection
    reason: str | None
    stage: int
    total: float = 0.0
    max_share: float = 0.0
    mean_sat: float = 0.0
    mc: dict | None = None

    @property
    def feasible(self) -> bool:
        return self.reason is None


@dataclass
class SearchResult:
    ctx: RunContext
    records: list[Record]
    by_key: dict[tuple, Record]
    skeleton_by_key: dict[tuple, Record]
    rejections: dict[str, int]
    seed: int
    duration_ms: int
    stage1: int
    stage2: int
    mc_count: int
    notes: list[str] = field(default_factory=list)

    @property
    def feasible(self) -> list[Record]:
        return [r for r in self.records if r.feasible]


def seed_for(inp: AtlasInput) -> int:
    return zlib.crc32(inp.brief.experience_id.encode()) % 100_000


def run_search(inp: AtlasInput, catalog: dict | None, external: dict | None = None) -> SearchResult:
    t0 = _time.perf_counter()
    cat = catalog_mod.load(catalog)
    ctx = RunContext(inp, cat, external)
    records: list[Record] = []
    by_key: dict[tuple, Record] = {}
    sk_by_key: dict[tuple, Record] = {}
    rejections: dict[str, int] = {}
    stage1 = stage2 = 0
    from jump_shared.ids import stable_id
    for sk in build_skeletons(ctx):
        stage1 += 1
        if sk.reason:
            rec = Record(stable_id("candidate", *sk.key), sk.key, sk, None, sk.reason, 1)
            records.append(rec)
            sk_by_key[sk.key] = rec
            rejections[sk.reason] = rejections.get(sk.reason, 0) + 1
            continue
        for ski, meals, plan in variants(ctx, sk):
            stage2 += 1
            ev = evaluate(ctx, sk, ski, meals, plan)
            rec = Record(ev.cid, ev.key, sk, ev, ev.reason, 2, max_share=max(ev.per_member.values()),
                         mean_sat=(sum(ev.sats.values()) / len(ev.sats)) if ev.sats else 0.0)
            records.append(rec)
            by_key[ev.key] = rec
            if ev.reason:
                rejections[ev.reason] = rejections.get(ev.reason, 0) + 1

    feas = [r for r in records if r.feasible]
    # value: satisfaction per dollar of the binding (max) share, min-max normalized over the feasible set
    if feas:
        vr = [r.ev.components["value_raw"] for r in feas]
        lo, hi = min(vr), max(vr)
        for r in feas:
            r.ev.components["value"] = round((r.ev.components["value_raw"] - lo) / (hi - lo), 4) if hi > lo else 1.0
    w = ctx.weights

    def score(r: Record) -> float:
        c = r.ev.components
        return round(sum(w[k] * c[k] for k in w), 4)
    for r in feas:
        r.total = score(r)
    # Monte Carlo for the top-N by planned score, then re-score them with the simulated resilience
    seed = seed_for(inp)
    top = sorted(feas, key=lambda r: (-r.total, r.cid))[:simulate.TOP_N]
    for r in top:
        r.mc = simulate.resilience(ctx, r.skeleton, r.ev, seed)
        r.ev.components["resilience"] = r.mc["resilience"]
        r.total = score(r)
    return SearchResult(ctx, records, by_key, sk_by_key, rejections, seed,
                        int((_time.perf_counter() - t0) * 1000), stage1, stage2, len(top))
