"""Atlas simulation engine: generate -> prune -> cost -> constrain -> score every candidate.

Two-stage generation (every generated configuration is counted and scored, including pruned ones):

* Stage 1, logistics skeletons: window x departure time x return time x lodging x transport plan.
  Cheap hard constraints (availability, duration, capacity, seats, transit coverage, drive limits) prune here.
  A pruned skeleton is ONE rejected candidate; its experience variants are never enumerated.
* Stage 2, experience variants of each surviving skeleton: ski plan (resort x ski days, or none) x meal
  strategy x day plan for non-skiers. Full per-member costs, budget caps, satisfaction and score components.

Code does all of the math. No LLM touches a number.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Optional
from zoneinfo import ZoneInfo

from jump_shared.contracts import AtlasInput, ExpenseItem
from jump_shared.ids import stable_id

from . import people
from .adapters import weather as wx

PT = ZoneInfo("America/Los_Angeles")

DEFAULT_WEIGHTS = {"preference": 0.25, "value": 0.20, "fairness": 0.15, "logistics": 0.15,
                   "availability": 0.10, "weather": 0.05, "convenience": 0.05, "resilience": 0.05}

DEPART_OFFSETS_H = (-2, 0, 2)          # relative to the window opening
RETURN_OFFSETS_H = (-2, 0, 3)          # relative to the latest departure from the destination (window end)
SKI_START, SKI_END = time(9, 0), time(15, 0)
EXPECTED_CHAIN_DELAY_MIN = 80          # mean of the 45-120 min chain-control delay used by the Monte Carlo
MEALS = ("groceries", "mixed", "restaurants")
FOOD_LEVEL = {"groceries": 0.35, "mixed": 0.7, "restaurants": 1.0}

DIMENSIONS = ("window", "depart", "return", "lodging", "transport", "ski", "meals", "plan")


# ---------------------------------------------------------------------------------------------- data shapes


@dataclass
class Window:
    window_id: str
    start: datetime
    end: datetime
    participants: list[str]
    unavailable: list[tuple[str, str]]
    feasibility: float
    rank: int
    derived: bool = False


@dataclass
class Transport:
    transport_id: str
    label: str
    cars: list[dict]                       # {name, seats, mpg, price_per_day, owned}
    transit: Optional[dict] = None         # catalog transit option for overflow riders
    transit_riders: int = 0


@dataclass
class DayPlan:
    plan_id: str
    label: str
    activities: list[dict]                 # catalog activities done during the day
    evening: list[dict] = field(default_factory=list)   # evening activities for everyone (cabin night)


@dataclass
class Skeleton:
    key: tuple
    window: Window
    depart: datetime
    ret: datetime
    lodging: dict
    transport: Transport
    people: list[str]
    reason: Optional[str] = None
    # computed when feasible
    nights: int = 0
    drive_minutes: int = 0
    arrival: Optional[datetime] = None
    home: Optional[datetime] = None
    chain_risk_travel: bool = False
    car_riders: list[str] = field(default_factory=list)
    transit_riders: list[str] = field(default_factory=list)
    fuel_total: float = 0.0
    rental_total: float = 0.0
    lodging_total: float = 0.0
    ski_days: list[date] = field(default_factory=list)       # ski-able dates, best weather first
    usable_days: list[date] = field(default_factory=list)    # dates with time for a day activity
    trip_days: list[date] = field(default_factory=list)


# ------------------------------------------------------------------------------------------------ context


class RunContext:
    """Everything derived once per run from the input + catalog."""

    def __init__(self, inp: AtlasInput, cat: dict):
        self.inp = inp
        self.brief = inp.brief
        self.cat = cat
        self.weights = normalize_weights(inp.weights)
        self.cons = people.Constraints(inp.brief)
        self.prefs = people.preference_weights(inp.brief)
        self.skiers = people.skiers(self.prefs) if cat["resorts"] else set()
        self.names = {**people.display_names(inp.brief.participants), **{u: n for u, n in inp.names.items() if n}}
        self.notes: list[str] = []
        self.windows = self._windows()
        self._transport_cache: dict[frozenset, list[Transport]] = {}
        self.transports = self.transports_for(inp.brief.participants)
        self.plans = self._day_plans()
        trip_days = sorted({w.start.date() + timedelta(days=i)
                            for w in self.windows for i in range((w.end.date() - w.start.date()).days + 1)})
        lat, lon = _center(cat)
        self.weather = wx.load(cat, trip_days, lat, lon)
        self.notes += self.weather.notes
        t = cat["transport"]
        if t.get("gas_price_per_gallon") is None and (t["owned_vehicles"] or t["rentals"]):
            self.notes.append("Gas isn't included: no gas price was set.")
        if cat.get("groceries_per_person_per_day") is None:
            self.notes.append("Food isn't included: no food budget was set.")
        self.chain_days = {date.fromisoformat(d) for d in cat["transport"].get("chain_control_risk_days", [])}
        self.resorts_by_area: dict[str, list[dict]] = {}
        for r in cat["resorts"]:
            self.resorts_by_area.setdefault(r.get("area", "main"), []).append(r)
        self.restaurants_by_area: dict[str, list[dict]] = {}
        for r in cat["restaurants"]:
            self.restaurants_by_area.setdefault(r.get("area", "main"), []).append(r)
        self.inspiration_ids = {e.source_id for d in self.brief.destination_candidates for e in d.evidence
                                if e.source_type == "inspiration"}

    # windows ------------------------------------------------------------------------------------------
    def _windows(self) -> list[Window]:
        brief, sched = self.brief, self.inp.schedule
        allp = brief.participants
        if sched and sched.windows:
            ws = sorted(sched.windows, key=lambda w: w.rank)[:3]
            out = []
            for w in ws:
                ppl = [u for u in allp if u in set(w.participants_available)] or list(allp)
                out.append(Window(w.window_id, w.start, w.end, ppl,
                                  [(c.user_id, c.public_reason) for c in w.participants_unavailable],
                                  float(w.feasibility_score), w.rank))
            return out
        # No schedule: derive Fri-evening windows from preferred dates + duration (and say so).
        start_d = brief.preferred_dates.start if brief.preferred_dates else datetime.now(PT).date() + timedelta(days=14)
        end_d = brief.preferred_dates.end if brief.preferred_dates else start_d + timedelta(days=21)
        nights = brief.duration.preferred_nights or brief.duration.min_nights or 2
        out, d = [], start_d
        while d <= end_d and len(out) < 3:
            if d.weekday() == 4:
                s = datetime.combine(d, time(16), PT)
                e = datetime.combine(d + timedelta(days=nights), time(15), PT)
                out.append(Window(stable_id("window", brief.experience_id, s.isoformat()), s, e, list(allp), [],
                                  0.5, len(out) + 1, derived=True))
            d += timedelta(days=1)
        if not out:
            s = datetime.combine(start_d, time(16), PT)
            out.append(Window(stable_id("window", brief.experience_id, s.isoformat()), s,
                              s + timedelta(days=nights, hours=-1), list(allp), [], 0.5, 1, derived=True))
        self.notes.append("No schedule from Ordinal: derived Friday-evening windows from the preferred dates "
                          "(availability not verified).")
        return out

    # transport ----------------------------------------------------------------------------------------
    def transports_for(self, people) -> list[Transport]:
        """Ways to get the people on one trip there. A car comes only with its owner, and the group's own cars are
        sized to the people actually coming."""
        key = frozenset(people)
        if key not in self._transport_cache:
            self._transport_cache[key] = self._transports(key)
        return self._transport_cache[key]

    def _transports(self, people: frozenset) -> list[Transport]:
        t = self.cat["transport"]
        n = len(people)
        owned = [dict(name=v["name"], seats=int(v["seats"]), mpg=float(v["mpg"]), price_per_day=0.0, owned=True,
                      owner=v.get("owner"), mpg_estimated=bool(v.get("mpg_estimated"))) for v in t["owned_vehicles"]
                 if v.get("owner") is None or v["owner"] in people]
        rentals = [dict(name=r["name"], seats=int(r["seats"]), mpg=float(r["mpg"]),
                        price_per_day=float(r["price_per_day"]), owned=False, rid=r["id"],
                        mpg_estimated=bool(r.get("mpg_estimated"))) for r in t["rentals"]]
        opts: list[Transport] = []
        for r in sorted(rentals, key=lambda r: -r["seats"]):
            opts.append(Transport(f"rent:{r['rid']}", r["name"], [r]))
        if owned:
            # The group's own cars, biggest first, until everyone has a seat (or the cars run out).
            fleet, seats = [], 0
            for v in sorted(owned, key=lambda v: -v["seats"]):
                fleet.append(v)
                seats += v["seats"]
                if seats >= n:
                    break
            label = " + ".join(v["name"] for v in fleet)
            if seats >= n:
                opts.append(Transport("own" if len(fleet) == 1 else f"own{len(fleet)}", label, fleet))
            else:
                fits = [r for r in rentals if seats + r["seats"] >= n]
                if fits:  # cheapest rental that covers the overflow
                    r = min(fits, key=lambda r: (r["price_per_day"], r["rid"]))
                    opts.append(Transport(f"own+{r['rid']}", f"{label} + {r['name']}", [*fleet, r]))
                for tr in t["transit"][:1]:
                    over = n - seats
                    opts.append(Transport("own+transit", f"{label} + {tr['name']} for {over}",
                                          fleet, transit=tr, transit_riders=over))
        return opts

    # day plans ----------------------------------------------------------------------------------------
    def _day_plans(self) -> list[DayPlan]:
        acts = self.cat["activities"]
        if "day_plans" in self.cat:   # catalogs may define their own plans explicitly
            byid = {a["id"]: a for a in acts}
            return [DayPlan(p["id"], p["label"], [byid[i] for i in p.get("activities", []) if i in byid],
                            [byid[i] for i in p.get("evening", []) if i in byid]) for p in self.cat["day_plans"]]

        def tagged(tag):
            return [a for a in acts if tag in a.get("tags", []) and not a.get("uses_resort")]
        plans = []
        photo_spots = [a for a in tagged("photography") if {"sunrise", "sunset"} & set(a.get("tags", []))]
        snowshoe = [a for a in acts if a.get("category") == "snowshoeing"]
        if photo_spots or snowshoe:
            plans.append(DayPlan("photo", "Snowshoe + photo walk", photo_spots + snowshoe[:1]))
        sled = [a for a in acts if a.get("category") == "sledding"]
        cabin = tagged("cozy_cabin")
        if sled or cabin:
            plans.append(DayPlan("cozy", "Sledding + cabin night", sled[:1], cabin[:1]))
        if self.cat.get("day_plan_mode") == "per_activity" or not plans:
            # One day plan per activity (organizer-entered catalogs): each person's interests decide what they do.
            plans = [DayPlan(f"act:{a['id']}", a.get("name", a["id"]), [a])
                     for a in acts if not a.get("uses_resort")][:4]
        if not plans:
            plans.append(DayPlan("free", "Free time", []))
        return plans

    def plan_activities(self, plan: DayPlan, area: str) -> list[dict]:
        """Resolve area-specific activities (e.g. Emerald Bay sunrise only from the south shore)."""
        out, spot_done = [], False
        for a in plan.activities:
            is_spot = {"sunrise", "sunset"} & set(a.get("tags", []))
            if a.get("area") not in (None, area):
                continue
            if is_spot:
                if spot_done:
                    continue
                spot_done = True
            out.append(a)
        return out


def _center(cat: dict) -> tuple[Optional[float], Optional[float]]:
    pts = [(a["lat"], a["lon"]) for a in cat["accommodations"] if a.get("lat") is not None and a.get("lon") is not None]
    if not pts:
        return None, None
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def normalize_weights(user: dict[str, float]) -> dict[str, float]:
    w = dict(DEFAULT_WEIGHTS)
    for k, v in (user or {}).items():
        if k in w:
            try:
                w[k] = max(0.0, float(v))
            except (TypeError, ValueError):
                continue
    s = sum(w.values()) or 1.0
    return {k: round(v / s, 4) for k, v in w.items()}


# ----------------------------------------------------------------------------------------------- helpers


def hhmm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def fmt_time(dt: datetime) -> str:
    return dt.strftime("%-I:%M %p").replace(":00 ", " ")


def ski_factor(ctx: RunContext, d: date) -> float:
    w = ctx.weather.get(d)
    if not w:
        return 0.95
    if (w.get("snow_in") or 0) >= wx.STORM_IN:
        return 0.75                                 # skiing in a storm: lifts on hold, low visibility
    prev = ctx.weather.get(d - timedelta(days=1))
    if prev and (prev.get("snow_in") or 0) >= wx.STORM_IN:
        return 1.08                                 # powder day after the storm
    return 1.0


def photo_factor(ctx: RunContext, d: date) -> float:
    w = ctx.weather.get(d)
    if not w:
        return 0.8
    s = w.get("snow_in") or 0
    if s >= wx.STORM_IN:
        return 0.25
    if s >= wx.LIGHT_IN:
        return 0.6
    return 0.75 if "cloud" in str(w.get("summary", "")).lower() else 1.0


def lodging_features(acc: dict) -> tuple[float, float, bool]:
    f = set(acc.get("features", []))
    cozy = 0.35 * ("hot_tub" in f) + 0.35 * ("fireplace" in f) + 0.15 * ("sauna" in f) \
        + 0.1 * ("full_kitchen" in f) + 0.15 * ("glass_wall" in f) - 0.25 * ("shared_bath" in f)
    view = 1.0 if {"lake_view", "lakefront", "glass_wall"} & f else 0.0
    return max(0.0, min(1.0, cozy)), view, bool({"hot_tub", "fireplace"} & f)


EVENING_START, EVENING_END = time(18, 30), time(23, 0)


def day_bounds(sk: "Skeleton", d: date, late: bool = False) -> tuple[datetime, datetime]:
    """When people are free at the destination on day d (arrival -> 9 PM, or 11 PM for evening plans;
    6 AM -> 30 min before leaving)."""
    tz = sk.depart.tzinfo
    start = datetime.combine(d, time(6, 0), tz)
    end = datetime.combine(d, EVENING_END if late else time(21, 0), tz)
    if d == sk.trip_days[0]:
        start = max(start, sk.arrival)
    if d == sk.trip_days[-1]:
        end = min(end, sk.ret - timedelta(minutes=30))
    return start, end


def is_evening(a: dict) -> bool:
    return a.get("time_of_day") == "evening"


def daylight_end(d: date) -> time:
    """Rough end of usable daylight for outdoor plans, by season (winter ~5 PM, spring/fall ~7 PM, summer ~8 PM)."""
    return time(17, 0) if d.month in (11, 12, 1, 2) else time(19, 0) if d.month in (3, 4, 9, 10) else time(20, 0)


def activity_window(a: dict, d: date, tz, earliest: Optional[datetime] = None) -> tuple[datetime, datetime]:
    """Planned time of an activity on day d: fixed start (sunrise), sunset at 4 PM, evening plans from 6:30 PM,
    else from 10 AM."""
    if a.get("starts"):
        h, m = (int(x) for x in a["starts"].split(":"))
        s = datetime.combine(d, time(h, m), tz)
    elif "sunset" in a.get("tags", []):
        s = datetime.combine(d, time(16, 0), tz)
    else:
        s = datetime.combine(d, EVENING_START if is_evening(a) else time(10, 0), tz)
        if earliest and earliest > s:
            s = earliest + timedelta(minutes=30)
    return s, s + timedelta(hours=float(a.get("hours", 2)))


def fits(sk: "Skeleton", a: dict, d: date) -> bool:
    """Same rules as ``place`` on an empty day, so a day is only chosen for an activity that can happen on it."""
    return place(sk, a, d, []) is not None


def place(sk: "Skeleton", a: dict, d: date, taken: list[tuple[datetime, datetime]]):
    """Time slot for activity a on day d that fits the day and doesn't overlap ``taken``; None if impossible."""
    lo, hi = day_bounds(sk, d, late=is_evening(a))
    tz = sk.depart.tzinfo
    s, e = activity_window(a, d, tz, lo)
    fixed = bool(a.get("starts")) or "sunset" in a.get("tags", [])
    for _ in range(4):
        clash = [t for t in taken if s < t[1] and t[0] < e]
        if not clash:
            break
        if fixed:
            return None
        s, e = activity_window(a, d, tz, max(t[1] for t in clash))
    else:
        return None
    if not fixed and not is_evening(a) and a.get("daylight", True):   # outdoor plans happen in daylight
        hi = min(hi, datetime.combine(d, daylight_end(d), tz))
    if s < lo or e > hi:
        return None
    return s, e


def anchored_first(a: dict) -> bool:
    """Fixed-time and evening plans are placed first, so the group shares them; day plans fit around them."""
    return bool(a.get("starts") or "sunset" in a.get("tags", []) or is_evening(a))


def placeable(sk: "Skeleton", acts: list[dict], d: date) -> int:
    """How many of ``acts`` fit on day d together, placed in the same order ``evaluate`` uses."""
    taken: list = []
    for a in sorted(acts, key=lambda a: not anchored_first(a)):
        slot = place(sk, a, d, taken)
        if slot is not None:
            taken.append(slot)
    return len(taken)


def sigmoid_sat(raw: float) -> float:
    return 1.0 / (1.0 + math.exp(-6.0 * (raw - 0.45)))


# ------------------------------------------------------------------------------------------- stage 1


def build_skeletons(ctx: RunContext) -> list[Skeleton]:
    out: list[Skeleton] = []
    t = ctx.cat["transport"]
    dur = ctx.brief.duration
    for w in ctx.windows:
        for dh in DEPART_OFFSETS_H:
            depart = w.start + timedelta(hours=dh)
            for rh in RETURN_OFFSETS_H:
                ret = w.end + timedelta(hours=rh)
                for acc in ctx.cat["accommodations"]:
                    for tr in ctx.transports_for(w.participants):
                        key = (w.window_id, hhmm(depart), hhmm(ret), acc["listing_id"], tr.transport_id)
                        sk = Skeleton(key, w, depart, ret, acc, tr, list(w.participants))
                        sk.reason = _stage1_reason(ctx, sk, dur)
                        if sk.reason is None:
                            _fill_skeleton(ctx, sk, t)
                            if sk.arrival > datetime.combine(depart.date() + timedelta(days=1), time(0, 30),
                                                             sk.arrival.tzinfo):
                                sk.reason = "arrives_after_midnight"
                        out.append(sk)
    return out


def _stage1_reason(ctx: RunContext, sk: Skeleton, dur) -> Optional[str]:
    w, cons, acc, tr = sk.window, ctx.cons, sk.lodging, sk.transport
    if sk.depart < w.start:
        return "departs_before_availability"
    if sk.ret > w.end:
        return "returns_after_window"
    nights = (sk.ret.date() - sk.depart.date()).days
    if nights < 1 or (dur.min_nights and nights < dur.min_nights) or (dur.max_nights and nights > dur.max_nights):
        return "duration_out_of_range"
    days = {sk.depart.date() + timedelta(days=i) for i in range(nights + 1)}
    if cons.blackouts & days:
        return "date_blackout"
    if cons.required - set(sk.people):
        return "required_participant_unavailable"
    if len(sk.people) < cons.min_participants:
        return "min_participants"
    n = len(sk.people)
    if int(acc["capacity"]) < max(n, cons.min_capacity):
        return "lodging_capacity"
    if cons.accessibility and not cons.accessibility <= set(acc.get("features", [])):
        return "accessibility"
    seats = sum(c["seats"] for c in tr.cars)
    if seats + tr.transit_riders < n:
        return "not_enough_seats"
    if tr.transit is not None and tr.transit.get("area") not in (None, acc.get("area")):
        return "no_transit_to_area"
    drive = int(acc.get("drive_minutes_from_origin", 120))
    if cons.max_drive_minutes is not None and drive > cons.max_drive_minutes:
        return "travel_time_exceeded"
    return None


def _fill_skeleton(ctx: RunContext, sk: Skeleton, t: dict) -> None:
    acc, tr = sk.lodging, sk.transport
    n = len(sk.people)
    sk.nights = (sk.ret.date() - sk.depart.date()).days
    sk.trip_days = [sk.depart.date() + timedelta(days=i) for i in range(sk.nights + 1)]
    drive = int(acc.get("drive_minutes_from_origin", 120))
    chain_out = sk.depart.date() in ctx.chain_days
    chain_back = sk.ret.date() in ctx.chain_days
    sk.chain_risk_travel = chain_out or chain_back
    sk.drive_minutes = drive
    sk.arrival = sk.depart + timedelta(minutes=drive + (EXPECTED_CHAIN_DELAY_MIN if chain_out else 0))
    sk.home = sk.ret + timedelta(minutes=drive + (EXPECTED_CHAIN_DELAY_MIN if chain_back else 0))
    # riders: fill cars in order; overflow rides transit
    car_seats = sum(c["seats"] for c in tr.cars)
    sk.car_riders = sk.people[:min(n, car_seats)] if not tr.transit else sk.people[:n - tr.transit_riders]
    sk.transit_riders = [u for u in sk.people if u not in sk.car_riders]
    miles = float(t["one_way_miles"].get(acc.get("area"), acc.get("one_way_miles", 0)) or 0) * 2
    gas = t.get("gas_price_per_gallon")
    sk.fuel_total = round(sum(miles / c["mpg"] * float(gas) for c in tr.cars), 2) if gas is not None else 0.0
    sk.rental_total = round(sum(c["price_per_day"] for c in tr.cars) * (sk.nights + 1), 2)
    sk.lodging_total = round(float(acc["price_per_night"]) * sk.nights + float(acc.get("fees", 0)), 2)
    # days with time for skiing (09:00-15:00 on the slopes) and for a day activity (>= 4 h of daylight)
    for d in sk.trip_days:
        first, last = d == sk.trip_days[0], d == sk.trip_days[-1]
        arrive_ok_ski = (not first) or sk.arrival <= datetime.combine(d, time(9, 30), sk.arrival.tzinfo)
        leave_ok_ski = (not last) or sk.ret >= datetime.combine(d, SKI_END, sk.ret.tzinfo)
        if arrive_ok_ski and leave_ok_ski:
            sk.ski_days.append(d)
        lo, hi = day_bounds(sk, d)
        if (hi - lo) >= timedelta(hours=1, minutes=30):   # enough free daylight for at least one activity
            sk.usable_days.append(d)
    sk.ski_days.sort(key=lambda d: (-ski_factor(ctx, d), d))


# ------------------------------------------------------------------------------------------- stage 2


def variants(ctx: RunContext, sk: Skeleton):
    area = sk.lodging.get("area", "main")
    skis: list[tuple[str, Optional[dict], int]] = [("none", None, 0)]
    if ctx.skiers & set(sk.people):
        for r in sorted(ctx.resorts_by_area.get(area, []), key=lambda r: r["id"]):
            for k in (1, 2):
                if k <= max(1, len(sk.ski_days)):   # variants needing more ski days than exist aren't generated
                    skis.append((f"{r['id']}:{k}", r, k))
    for ski in skis:
        for meals in (MEALS if ctx.cat["restaurants"] else ("groceries",)):
            for plan in ctx.plans:
                yield ski, meals, plan


@dataclass
class Evaluation:
    """One fully evaluated stage-2 candidate. Everything the UI/explanations quote comes from here."""

    key: tuple
    cid: str
    reason: Optional[str]
    per_member: dict[str, float]
    items: list[ExpenseItem]
    total: float
    sats: dict[str, float]
    detail: dict[str, Any]
    components: dict[str, float]
    memorability: float


def evaluate(ctx: RunContext, sk: Skeleton, ski: tuple, meals: str, plan: DayPlan,
             with_items: bool = False, draw: Optional[dict] = None) -> Evaluation:
    """Cost + constraints + satisfaction for one candidate. Pure function of (ctx, skeleton, variant).

    ``draw`` (Monte Carlo only): {"storm": set[date], "delay_out": minutes}. Choices (ski days, plan day)
    stay as planned from the forecast; the draw decides what actually happens, and storm backups apply.
    """
    ski_id, resort, k = ski
    key = sk.key + (ski_id, meals, plan.plan_id)
    cid = stable_id("candidate", *key)
    ppl = sk.people
    n = len(ppl)
    area = sk.lodging.get("area", "main")
    reason: Optional[str] = None

    # who skis which days
    skiers = [u for u in ppl if u in ctx.skiers] if k else []
    ski_dates = sorted(sk.ski_days[:k]) if k else []
    if k and len(sk.ski_days) < k:
        reason = "not_enough_ski_days"
    nonski = [u for u in ppl if u not in skiers]
    # the day plan: non-skiers on the best-weather usable day; skiers too if they have a free usable day
    acts = ctx.plan_activities(plan, area)
    weather_sensitive = any(a.get("weather_sensitive") for a in acts)
    pf = (lambda d: photo_factor(ctx, d)) if weather_sensitive else (lambda d: 1.0)
    def day_key(d):
        return (placeable(sk, acts, d), pf(d), -d.toordinal())
    plan_day_nonski = max(sk.usable_days, key=day_key) if sk.usable_days else None
    free_for_skiers = [d for d in sk.usable_days if d not in ski_dates]
    plan_day_skiers = max(free_for_skiers, key=day_key) if free_for_skiers else None
    plan_people = ([u for u in nonski] if plan_day_nonski else []) + (list(skiers) if plan_day_skiers else [])
    if not skiers and plan_day_nonski:
        plan_people = list(ppl)
    evening_people = list(ppl) if plan.evening and sk.nights >= 1 else []

    # restaurants
    rest_opts = ctx.restaurants_by_area.get(area, [])
    if ctx.cons.dietary:
        rest_opts = [r for r in rest_opts if all(r.get(dt) for dt in ctx.cons.dietary)]
        if meals != "groceries" and not rest_opts and ctx.restaurants_by_area.get(area):
            reason = reason or "dietary"
    rest = None
    if rest_opts:
        insp = [r for r in rest_opts if set(r.get("inspiration_ids", [])) & ctx.inspiration_ids]
        rest = (insp or sorted(rest_opts, key=lambda r: (r["cost_per_person"], r["id"])))[0]

    # ---------------------------------------------------------------- costs (per member)
    days = sk.nights + 1
    g_raw = ctx.cat.get("groceries_per_person_per_day")
    g = float(g_raw) if g_raw is not None else 0.0     # unknown grocery budget -> left out, never guessed
    rest_pp = float(rest["cost_per_person"]) if rest else 0.0
    # groceries cover 3 meals/day at g per day; a restaurant dinner replaces one cooked dinner (g / 3)
    if meals == "groceries" or not rest:
        food_pp = g * days
    elif meals == "mixed":
        food_pp = g * days + (rest_pp - g / 3)                    # one dinner out
    else:
        food_pp = g * days + (rest_pp - g / 3) * sk.nights        # dinner out every night
    food_pp = round(food_pp, 2)
    lift_pp = (float(resort["lift_ticket"]) + float(resort.get("rental", 0))) * k if k else 0.0
    park_rate = float(ctx.cat["transport"]["parking_per_day"].get(resort["id"], 0)) if k else 0.0
    cars_to_slope = math.ceil(len(skiers) / max(c["seats"] for c in sk.transport.cars)) if skiers else 0
    parking_total = round(park_rate * cars_to_slope * k, 2)
    eve_cost_pp = round(sum(float(a.get("cost_per_person", 0)) for a in plan.evening), 2)
    transit_fare = float(sk.transport.transit["price_per_person_round_trip"]) if sk.transport.transit else 0.0

    lodging_pp = sk.lodging_total / n
    car_pp = (sk.fuel_total + sk.rental_total) / max(1, len(sk.car_riders))
    per_member: dict[str, float] = {}
    member_acts: dict[str, list[dict]] = {}
    slots_by_member: dict[str, list] = {}
    dropped: dict[str, list[str]] = {}
    for u in ppl:
        v = lodging_pp + food_pp
        v += car_pp if u in sk.car_riders else transit_fare
        if u in skiers:
            v += lift_pp + (parking_total / len(skiers) if parking_total else 0)
        if u in evening_people:
            v += eve_cost_pp
        # per-person activity choice: most relevant first, cheapest on ties; skip what would break their cap
        mine: list[dict] = []
        if u in plan_people:
            w = ctx.prefs.get(u, {})
            cap = ctx.cons.cap(u)
            ranked = sorted(acts, key=lambda a: (-sum(max(0.0, w.get(t, 0)) for t in a.get("tags", [])),
                                                 float(a.get("cost_per_person", 0)), a["id"]))
            pday = plan_day_skiers if u in skiers else plan_day_nonski
            taken: list = []
            # fixed-time and evening activities are placed first (shared by the group), flexible ones around them
            for a in sorted(ranked, key=lambda a: not anchored_first(a)):
                slot = place(sk, a, pday, taken) if pday is not None else None
                if slot is None:
                    continue
                c = float(a.get("cost_per_person", 0))
                if cap is not None and c > 0 and v + c > cap + 1e-9:
                    dropped.setdefault(u, []).append(a["name"])
                    continue
                v += c
                taken.append(slot)
                mine.append(a)
                slots_by_member.setdefault(u, []).append((a, slot[0], slot[1]))
        member_acts[u] = mine
        per_member[u] = round(v, 2)
    plan_people = [u for u in plan_people if member_acts.get(u)]
    total = round(sum(per_member.values()), 2)
    over = {u: round(s - ctx.cons.cap(u), 2) for u, s in per_member.items()
            if ctx.cons.cap(u) is not None and s > ctx.cons.cap(u) + 1e-9}
    if reason is None and over:
        reason = "over_budget"

    items: list[ExpenseItem] = []
    if with_items:
        items = _items(ctx, sk, resort, k, skiers, lift_pp, parking_total, acts, plan, member_acts,
                       evening_people, eve_cost_pp, food_pp, meals, rest, transit_fare)

    detail: dict[str, Any] = dict(
        skiers=skiers, ski_dates=ski_dates, resort=resort, k=k, plan=plan, acts=acts,
        plan_day_nonski=plan_day_nonski, plan_day_skiers=plan_day_skiers, plan_people=plan_people,
        member_acts=member_acts, dropped=dropped, slots_by_member=slots_by_member,
        evening_people=evening_people, restaurant=rest, food_pp=food_pp, over=over, meals=meals,
    )
    if reason is not None:
        return Evaluation(key, cid, reason, per_member, items, total, {}, detail, {}, 0.0)

    # ---------------------------------------------------------------- satisfaction (per member)
    cozy_base, view, cozy_ok = lodging_features(sk.lodging)
    if draw is not None:
        storms = draw["storm"]
        sf = lambda d: 0.75 if d in storms else (1.08 if (d - timedelta(days=1)) in storms else 1.0)  # noqa: E731
        phf = lambda d: 0.25 if d in storms else 1.0  # noqa: E731
    else:
        sf = lambda d: ski_factor(ctx, d)  # noqa: E731
        phf = lambda d: photo_factor(ctx, d)  # noqa: E731
    ski_w = [sf(d) for d in ski_dates]
    ski_q = (0.75 + 0.25 * float(resort.get("memorability", 0.5))) * (sum(ski_w) / len(ski_w)) if k else 0.0

    def tags_of(lst: list[dict]) -> set[str]:
        out: set[str] = set()
        for a in lst:
            out |= set(a.get("tags", [])) | {a.get("category", "")}
        return out
    eve_tags = set().union(*[set(a.get("tags", [])) for a in plan.evening]) if plan.evening else set()
    lodge_f = set(sk.lodging.get("features", []))
    insp_rest = bool(rest and set(rest.get("inspiration_ids", [])) & ctx.inspiration_ids)
    food_f = FOOD_LEVEL[meals] if rest else FOOD_LEVEL["groceries"]
    if meals != "groceries" and insp_rest:
        food_f = min(1.0, food_f + 0.15)
    pref_n = ctx.brief.duration.preferred_nights
    dur_fit = 1.0 - 0.12 * abs(sk.nights - pref_n) if pref_n else 1.0   # the group asked for this trip length
    sats: dict[str, float] = {}
    for u in ppl:
        w = ctx.prefs.get(u, {})
        did_plan = u in plan_people
        plan_tags = tags_of(member_acts.get(u, []))
        pday = (plan_day_skiers if u in skiers else plan_day_nonski) if did_plan else None
        f: dict[str, float] = {}
        f["skiing"] = min(1.0, (0.7 if k == 1 else 1.0) * ski_q) if u in skiers else 0.0
        cozy = cozy_base + ((0.25 if cozy_ok else 0.1) if u in evening_people else 0.0)
        f["cozy_cabin"] = min(1.0, cozy)
        photo_act = did_plan and "photography" in plan_tags
        backup = draw is not None and photo_act and pday in draw["storm"]   # storm -> sledding + cabin night
        f["photography"] = min(1.0, 0.4 * view + 0.6 * (phf(pday) if photo_act and pday and not backup else 0.0)
                               + (0.1 if u in skiers and resort and resort.get("memorability", 0) >= 0.8 else 0.0))
        f["sledding"] = 1.0 if (did_plan and "sledding" in plan_tags) or backup else 0.0
        if backup:
            f["cozy_cabin"] = min(1.0, f["cozy_cabin"] + 0.15)
        f["food"] = food_f
        for key_ in ("skiing", "food", "cozy_cabin"):     # an activity tagged with the interest counts too
            if key_ in plan_tags:
                f[key_] = max(f[key_], 0.9)
        raw, pos = 0.0, 0.0
        for key_, wt in w.items():
            if wt > 0:
                pos += wt
            if key_ in f:
                val = f[key_]
            else:  # generic preference keys: matched against what this person actually does
                val = 1.0 if key_ in (plan_tags if did_plan else set()) | eve_tags | lodge_f else 0.0
            raw += wt * val
        base = (raw / pos) if pos > 0 else 0.45
        if u in sk.transit_riders:
            base -= 0.1                      # travels separately on a long transit leg
        sats[u] = round(sigmoid_sat(base) * dur_fit, 4)
    if draw is not None and draw.get("delay_out"):
        if sk.arrival + timedelta(minutes=draw["delay_out"]) >= datetime.combine(
                sk.depart.date(), time(23, 0), sk.arrival.tzinfo):
            sats = {u: round(v * 0.95, 4) for u, v in sats.items()}   # late, exhausted arrival
    if draw is not None:
        return Evaluation(key, cid, None, per_member, items, total, sats, detail, {}, 0.0)

    # ---------------------------------------------------------------- components (value + resilience later)
    mean_s = sum(sats.values()) / n
    min_s = min(sats.values()) if n <= 8 else sorted(sats.values())[max(0, int(0.1 * n) - 1)]
    late = sk.arrival.hour >= 22 or sk.arrival.date() > sk.depart.date()
    ski_on_return = bool(ski_dates) and ski_dates[-1] == sk.trip_days[-1]
    logistics = 1.0 - 0.35 * max(0.0, min(1.0, (sk.drive_minutes - 120) / 240)) \
        - 0.15 * (len(sk.transport.cars) - 1) - 0.15 * bool(sk.transit_riders) - 0.2 * late \
        - 0.15 * ski_on_return - 0.1 * sk.chain_risk_travel
    availability = sk.window.feasibility * n / len(ctx.brief.participants)
    sens = [ski_factor(ctx, d) for d in ski_dates] if k else []
    if weather_sensitive and plan_people:
        for d in {plan_day_nonski, plan_day_skiers} - {None}:
            sens.append(photo_factor(ctx, d))
    weather_c = min(1.0, sum(sens) / len(sens)) if sens else 1.0
    convenience = 1.0 - 0.3 * (sk.arrival.hour >= 21 or late) - 0.2 * (len(sk.transport.cars) > 1) \
        - 0.2 * bool(sk.transit_riders) - 0.15 * (meals == "groceries")
    p_storm = [ctx.weather.p_storm(d) for d in ski_dates]
    if weather_sensitive and plan_people and plan_day_nonski:
        p_storm.append(ctx.weather.p_storm(plan_day_nonski))
    resilience_est = 1.0 - 0.4 * (sum(p_storm) / len(p_storm) if p_storm else 0.0) - 0.1 * sk.chain_risk_travel
    max_share = max(per_member.values())
    comps = {
        "preference": round(mean_s, 4), "value": 0.0, "fairness": round(min_s, 4),
        "logistics": round(max(0.0, min(1.0, logistics)), 4), "availability": round(availability, 4),
        "weather": round(weather_c, 4), "convenience": round(max(0.0, convenience), 4),
        "resilience": round(max(0.0, resilience_est), 4),
        "value_raw": round(mean_s / max_share, 6) if max_share > 0 else 0.0,
    }
    done = {a["id"]: a for lst in member_acts.values() for a in lst}
    spot_mem = max((float(a.get("memorability", 0.5)) for a in done.values()), default=0.0)
    insp_lodging = 1.0 if set(sk.lodging.get("inspiration_ids", [])) else 0.0
    memorability = 0.45 * float(sk.lodging.get("memorability", 0.5)) \
        + 0.25 * (float(resort.get("memorability", 0.5)) if k else 0.0) + 0.2 * spot_mem + 0.1 * insp_lodging
    return Evaluation(key, cid, None, per_member, items, total, sats, detail, comps, round(memorability, 4))


def _items(ctx, sk, resort, k, skiers, lift_pp, parking_total, acts, plan, member_acts, evening_people,
           eve_cost_pp, food_pp, meals, rest, transit_fare) -> list[ExpenseItem]:
    ppl = sk.people
    src = "sample catalog (illustrative)" if ctx.cat.get("_notice") else "catalog"
    acc = sk.lodging

    def it(cat, label, total, among, per=None):
        return ExpenseItem(category=cat, label=label, total=round(total, 2), split_among=list(among),
                           per_person=round(per if per is not None else total / max(1, len(among)), 2),
                           estimated=True, source=src)
    out = [it("lodging", f"{acc['name']}: {sk.nights} night{'s' * (sk.nights > 1)} x ${acc['price_per_night']:.0f} "
                         f"+ ${float(acc.get('fees', 0)):.0f} fees", sk.lodging_total, ppl)]
    gas = ctx.cat["transport"].get("gas_price_per_gallon")
    if gas is not None:
        guessed = sorted({f"{c['mpg']:g} mpg" for c in sk.transport.cars if c.get("mpg_estimated")})
        mileage = f"; mileage estimated at {', '.join(guessed)}" if guessed else ""
        out.append(it("fuel", f"Gas, round trip ({len(sk.transport.cars)} car{'s' * (len(sk.transport.cars) > 1)}, "
                              f"${float(gas):.2f}/gal{mileage})", sk.fuel_total, sk.car_riders))
    if sk.rental_total:
        rented = [c["name"] for c in sk.transport.cars if not c["owned"]]
        out.append(it("transport", f"{', '.join(rented)} x {sk.nights + 1} days", sk.rental_total, sk.car_riders))
    if sk.transit_riders:
        tr = sk.transport.transit
        out.append(it("transport", f"{tr['name']} (round trip, per rider)", transit_fare * len(sk.transit_riders),
                      sk.transit_riders, transit_fare))
    if k:
        out.append(it("tickets", f"{resort['name']} lift ticket + rental x {k} day{'s' * (k > 1)}",
                      lift_pp * len(skiers), skiers, lift_pp))
        if parking_total:
            out.append(it("parking", f"{resort['name']} parking", parking_total, skiers))
    for a in acts:
        who = [u for u in sk.people if any(x["id"] == a["id"] for x in member_acts.get(u, []))]
        c = float(a.get("cost_per_person", 0))
        if who and c:
            out.append(it("activities", a["name"], c * len(who), who, c))
    if plan.evening and evening_people and eve_cost_pp:
        out.append(it("activities", " + ".join(a["name"] for a in plan.evening), eve_cost_pp * len(evening_people),
                      evening_people, eve_cost_pp))
    food_label = {"groceries": "Groceries, cook every meal",
                  "mixed": f"Groceries + one dinner at {rest['name'] if rest else 'a restaurant'}",
                  "restaurants": f"Dinners out ({rest['name'] if rest else 'restaurants'}) + groceries"}[meals]
    if food_pp > 0:
        out.append(it("food", food_label, food_pp * len(ppl), ppl, food_pp))
    return out
