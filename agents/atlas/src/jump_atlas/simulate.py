"""Seeded Monte Carlo resilience simulation for the top-N candidates.

Per draw: a storm (or not) on each trip day from the per-day storm probability (forecast/climatology),
chain control on a stormy driving day (+45-120 min), and traffic (+0-60 min). The plan stays as booked;
reality changes what people get (storm on the photo day -> backup: sledding + cabin night).
Resilience = mean group satisfaction across draws / planned satisfaction (capped at 1).
"""

from __future__ import annotations

import random
from datetime import date

from .engine import EXPECTED_CHAIN_DELAY_MIN, Evaluation, RunContext, Skeleton, evaluate

DRAWS = 200
TOP_N = 50


def resilience(ctx: RunContext, sk: Skeleton, ev: Evaluation, seed: int, draws: int = DRAWS) -> dict:
    rng = random.Random(f"{seed}:{ev.cid}")
    days: list[date] = sk.trip_days
    base = sum(ev.sats.values()) / len(ev.sats)
    d = ev.detail
    total, worst, storm_hits, chain_hits = 0.0, 1.0, 0, 0
    for _ in range(draws):
        storms = {day for day in days if rng.random() < ctx.weather.p_storm(day)}
        delay = rng.uniform(0, 60)  # traffic
        if sk.depart.date() in storms and rng.random() < 0.9:
            delay += rng.uniform(45, 120)
            chain_hits += 1
        if sk.depart.date() in ctx.chain_days:
            delay -= EXPECTED_CHAIN_DELAY_MIN  # already in the planned arrival
        r = evaluate(ctx, sk, (ev.key[5], d["resort"], d["k"]), d["meals"], d["plan"],
                     draw={"storm": storms, "delay_out": max(0.0, delay)})
        m = sum(r.sats.values()) / len(r.sats)
        total += m
        worst = min(worst, m)
        storm_hits += bool(storms)
    mean = total / draws
    return {"resilience": round(min(1.0, mean / base) if base else 0.0, 4), "mean_sat": round(mean, 4),
            "worst_sat": round(worst, 4), "draws": draws, "draws_with_storm": storm_hits,
            "draws_with_chain_control": chain_hits}
