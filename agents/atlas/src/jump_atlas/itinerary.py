"""Turn a chosen candidate into the full contract object: day-by-day schedule, meals, transport, costs."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from jump_shared.contracts import (
    Accommodation, ActivitySlot, ExpenseBreakdown, ExperienceCandidate, Location, MealPlan, TransportPlan,
    WeatherSummary,
)

from .engine import RunContext, evaluate, fmt_time
from .search import Record


def _at(d, hm: str, tz) -> datetime:
    h, m = (int(x) for x in hm.split(":"))
    return datetime.combine(d, time(h, m), tz)


def full_evaluation(ctx: RunContext, rec: Record):
    d = rec.ev.detail
    return evaluate(ctx, rec.skeleton, (rec.key[5], d["resort"], d["k"]), d["meals"], d["plan"], with_items=True)


def build_candidate(ctx: RunContext, rec: Record) -> ExperienceCandidate:
    sk = rec.skeleton
    ev = full_evaluation(ctx, rec)
    d = ev.detail
    tz = sk.depart.tzinfo
    acc = sk.lodging
    loc = Location(name=acc.get("location", acc["name"]), region=str(ctx.cat.get("destination", "")) or None,
                   lat=acc.get("lat"), lon=acc.get("lon"))
    n = len(sk.people)
    expenses = ExpenseBreakdown(items=ev.items, total=ev.total, per_person=round(ev.total / n, 2),
                                per_member=ev.per_member)

    tr = sk.transport
    owners = [c.get("owner") for c in tr.cars if c.get("owned") and c.get("owner")]
    mode = "mixed" if sk.transit_riders else ("multi_car" if len(tr.cars) > 1 else
                                               ("car" if tr.cars[0].get("owned") else "rental"))
    tnotes = []
    if sk.chain_risk_travel:
        tnotes.append("Chain-control risk on a driving day: carry chains or AWD; planned arrival includes "
                      "an expected 80 min delay.")
    if sk.transit_riders:
        tnotes.append(f"{', '.join(ctx.names[u] for u in sk.transit_riders)} rides {tr.transit['name']} "
                      f"(~{tr.transit['minutes_each_way']} min each way).")
    transport = TransportPlan(
        mode=mode, vehicles=[f"{c['name']} ({c['seats']} seats)" for c in tr.cars], drivers=owners,
        depart_at=sk.depart, return_at=sk.ret, travel_minutes_each_way=sk.drive_minutes, notes=tnotes)
    accommodation = Accommodation(
        listing_id=acc["listing_id"], name=acc["name"], location=loc, nights=sk.nights,
        capacity=int(acc["capacity"]), bedrooms=acc.get("bedrooms"), price_per_night=float(acc["price_per_night"]),
        fees=float(acc.get("fees", 0)), image_url=acc.get("image"), url=acc.get("url"),
        features=list(acc.get("features", [])))

    slots: list[ActivitySlot] = []
    cid = rec.cid
    slots.append(ActivitySlot(activity_id=f"{cid}_drive_out", name=f"Drive to {loc.name}", category="travel",
                              start=sk.depart, end=sk.arrival, participants=list(sk.car_riders)))
    resort = d["resort"]
    for i, day in enumerate(d["ski_dates"]):
        slots.append(ActivitySlot(
            activity_id=f"{cid}_ski_{i}", name=f"Ski / snowboard at {resort['name']}", category="skiing",
            start=_at(day, "09:00", tz), end=_at(day, "15:00", tz), location=Location(name=resort["name"]),
            cost_per_person=round(float(resort["lift_ticket"]) + float(resort.get("rental", 0)), 2),
            weather_sensitive=True, participants=list(d["skiers"])))
    # day plan: each person's activities at the times the engine placed them (no overlaps)
    groups: dict = {}
    for u, placed in d["slots_by_member"].items():
        for a, start, end in placed:
            groups.setdefault((start, a["id"]), (a, start, end, []))[3].append(u)
    for (_, aid), (a, start, end, who) in sorted(groups.items(), key=lambda x: x[0]):
        slots.append(ActivitySlot(activity_id=f"{cid}_{aid}_{start:%m%d%H%M}", name=a["name"],
                                  category=a.get("category", "activity"), start=start, end=end,
                                  cost_per_person=float(a.get("cost_per_person", 0)),
                                  weather_sensitive=bool(a.get("weather_sensitive")), participants=sorted(who)))
    if d["evening_people"]:
        night = sk.trip_days[-2] if len(sk.trip_days) >= 2 else sk.trip_days[0]
        for a in d["plan"].evening:
            slots.append(ActivitySlot(activity_id=f"{cid}_{a['id']}", name=a["name"], category=a.get("category", "evening"),
                                      start=_at(night, "19:30", tz),
                                      end=_at(night, "19:30", tz) + timedelta(hours=float(a.get("hours", 3))),
                                      cost_per_person=float(a.get("cost_per_person", 0)),
                                      participants=list(d["evening_people"])))
    slots.append(ActivitySlot(activity_id=f"{cid}_drive_home", name="Drive home", category="travel",
                              start=sk.ret, end=sk.home, participants=list(sk.car_riders)))
    slots.sort(key=lambda s: s.start)

    meals: list[MealPlan] = []
    rest = d["restaurant"]
    g_raw = ctx.cat.get("groceries_per_person_per_day")
    g = float(g_raw) if g_raw is not None else 0.0     # unknown grocery budget: no cost shown, never guessed
    # nights with a dinner plan on the schedule (an evening food activity): no separate "cook dinner" that night
    dinner_days = {start.date() for placed in d["slots_by_member"].values() for a, start, _ in placed
                   if a.get("time_of_day") == "evening" and "food" in a.get("tags", [])}
    for i, day in enumerate(sk.trip_days):
        if i > 0:
            meals.append(MealPlan(meal_id=f"{cid}_bf_{i}", label=f"Breakfast at {acc['name']}", at=_at(day, "08:00", tz),
                                  style="groceries", cost_per_person=round(g / 3, 2)))
        if i < len(sk.trip_days) - 1 and day not in dinner_days:
            out = rest is not None and (d["meals"] == "restaurants" or (d["meals"] == "mixed" and i == len(sk.trip_days) - 2))
            meals.append(MealPlan(
                meal_id=f"{cid}_dn_{i}", label=f"Dinner at {rest['name']}" if out else "Cook dinner together",
                at=_at(day, "20:00" if i == 0 and sk.arrival.hour >= 19 else "19:00", tz),
                style="restaurant" if out else "groceries", venue=rest["name"] if out else None,
                cost_per_person=float(rest["cost_per_person"]) if out else round(g / 3, 2)))

    feats = {
        "nights": sk.nights, "drive_minutes_each_way": sk.drive_minutes,
        "arrival_hour": round(sk.arrival.hour + sk.arrival.minute / 60, 2), "cars": len(tr.cars),
        "transit_riders": len(sk.transit_riders), "ski_days": d["k"], "memorability": rec.ev.memorability,
        "mean_satisfaction": round(rec.mean_sat, 4), "min_satisfaction": rec.ev.components["fairness"],
        "max_share": rec.max_share, "avg_share": round(ev.total / n, 2),
        "lodging_memorability": float(acc.get("memorability", 0.5)), "chain_risk_travel": float(sk.chain_risk_travel),
    }
    if rec.mc:
        feats.update({f"mc_{k}": float(v) for k, v in rec.mc.items()})
    for u, s in rec.ev.sats.items():
        feats[f"sat:{u}"] = s
    return ExperienceCandidate(
        candidate_id=cid, experience_id=ctx.brief.experience_id, destination=loc, window_id=sk.window.window_id,
        start=sk.depart, end=sk.home, participants=list(sk.people), transport=transport,
        accommodation=accommodation, activities=slots, meals=meals, expenses=expenses, features=feats)


def weather_for(ctx: RunContext, rec: Record) -> list[WeatherSummary]:
    out = []
    for day in rec.skeleton.trip_days:
        w = ctx.weather.get(day)
        src = ctx.weather.source + (" (sample)" if ctx.weather.is_mock and "sample" not in ctx.weather.source else "")
        p = ctx.weather.p_storm(day)
        if w:
            out.append(WeatherSummary(day=day, summary=f"{w.get('summary', '')}, storm odds {p:.0%}",
                                      high_f=w.get("high_f"), low_f=w.get("low_f"), snow_in=w.get("snow_in"),
                                      source=src))
        else:
            out.append(WeatherSummary(day=day, summary="No forecast available", source=ctx.weather.prior_source))
    return out


def arrival_text(rec: Record) -> str:
    return fmt_time(rec.skeleton.arrival)
