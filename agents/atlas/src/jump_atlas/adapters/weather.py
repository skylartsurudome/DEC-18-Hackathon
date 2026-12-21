"""Weather for the trip days.

Order of preference, each labeled honestly:
1. Open-Meteo forecast (live, no key) when every trip day is inside the 16-day forecast horizon.
2. Otherwise the catalog's weather (the Tahoe fixture is SAMPLE weather) for the deterministic plan, plus
   Open-Meteo *historical archive* climatology (live, real past observations) for the same calendar days,
   which sets the storm probabilities used by the Monte Carlo resilience simulation.
3. No network / ATLAS_OFFLINE=1: catalog weather + fixed priors, labeled.

Every call has a 3 s timeout and never raises.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from typing import Optional

log = logging.getLogger("jump.atlas.weather")

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
TIMEOUT_S = 3.0
FORECAST_HORIZON_DAYS = 15
STORM_IN = 6.0      # >= 6 in of snow in a day = storm day (chain control likely)
LIGHT_IN = 1.0

_cache: dict[str, object] = {}


def offline() -> bool:
    return os.getenv("ATLAS_OFFLINE", "").lower() in ("1", "true", "yes")


def _get(url: str, params: dict) -> Optional[dict]:
    key = url + "?" + urllib.parse.urlencode(params)
    if key in _cache:
        return _cache[key]  # type: ignore[return-value]
    try:
        req = urllib.request.Request(key, headers={"User-Agent": "jump-atlas/1.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            data = json.loads(resp.read().decode())
    except Exception as exc:  # network down, proxy, timeout: fall back, never raise
        log.info("open-meteo unavailable (%s): %s", url, type(exc).__name__)
        data = None
    _cache[key] = data
    return data


def _summary(code: Optional[int], snow: float) -> str:
    if snow >= STORM_IN:
        return "Snow storm"
    if snow >= LIGHT_IN:
        return "Light snow"
    if code is None:
        return "Dry"
    if code <= 1:
        return "Sunny"
    if code <= 3:
        return "Partly cloudy"
    if code in (45, 48):
        return "Fog"
    return "Unsettled"


def _daily(params_extra: dict, url: str, lat: float, lon: float) -> dict[str, dict]:
    params = {"latitude": round(lat, 4), "longitude": round(lon, 4),
              "daily": "temperature_2m_max,temperature_2m_min,snowfall_sum,weather_code",
              "temperature_unit": "fahrenheit", "precipitation_unit": "inch",
              "timezone": "America/Los_Angeles", **params_extra}
    data = _get(url, params)
    out: dict[str, dict] = {}
    if not data or "daily" not in data:
        return out
    d = data["daily"]
    for i, day in enumerate(d.get("time", [])):
        snow = d["snowfall_sum"][i]
        if snow is None:
            continue
        code = d.get("weather_code", [None] * (i + 1))[i]
        out[day] = {"date": day, "summary": _summary(code, snow), "high_f": d["temperature_2m_max"][i],
                    "low_f": d["temperature_2m_min"][i], "snow_in": round(float(snow), 2)}
    return out


class WeatherInfo:
    """Deterministic per-day weather + per-day storm probability for the simulation."""

    def __init__(self, days: dict[str, dict], source: str, is_mock: bool, storm_prob: dict[str, float],
                 prior_source: str, prior_is_mock: bool, notes: list[str], retrieved_at: Optional[datetime]):
        self.days = days
        self.source = source
        self.is_mock = is_mock
        self.storm_prob = storm_prob
        self.prior_source = prior_source
        self.prior_is_mock = prior_is_mock
        self.notes = notes
        self.retrieved_at = retrieved_at

    def get(self, d: date) -> Optional[dict]:
        return self.days.get(d.isoformat())

    def p_storm(self, d: date) -> float:
        return self.storm_prob.get(d.isoformat(), _prior_from_day(self.get(d)))


def _prior_from_day(w: Optional[dict]) -> float:
    if not w:
        return 0.0     # no forecast: unknown, not a made-up storm chance
    s = w.get("snow_in") or 0
    return 0.75 if s >= STORM_IN else 0.35 if s >= LIGHT_IN else 0.1


def load(catalog: dict, trip_days: list[date], lat: Optional[float], lon: Optional[float],
         today: Optional[date] = None) -> WeatherInfo:
    cat_days = {w["date"]: dict(w) for w in catalog.get("weather", []) if "date" in w}
    cat_label = str(catalog.get("weather_source") or "catalog weather")
    cat_mock = "mock" in cat_label.lower() or "sample" in cat_label.lower() or not cat_days
    notes: list[str] = []
    if not trip_days:
        return WeatherInfo(cat_days, cat_label, cat_mock, {}, "fixed priors", True, notes, None)
    today = today or datetime.now(timezone.utc).date()
    first, last = min(trip_days), max(trip_days)
    storm_prob = {d.isoformat(): _prior_from_day(cat_days.get(d.isoformat())) for d in trip_days}
    if offline() or lat is None or lon is None:
        notes.append("Weather: catalog values (offline mode); storm odds from fixed priors.")
        return WeatherInfo(cat_days, cat_label, cat_mock, storm_prob, "fixed priors", True, notes, None)

    now = datetime.now(timezone.utc)
    # 1. live forecast when the whole trip is within the horizon
    if first >= today and last <= today + timedelta(days=FORECAST_HORIZON_DAYS):
        live = _daily({"start_date": first.isoformat(), "end_date": last.isoformat()}, FORECAST_URL, lat, lon)
        if all(d.isoformat() in live for d in trip_days):
            days = {**cat_days, **live}
            sp = {d.isoformat(): _prior_from_day(live[d.isoformat()]) for d in trip_days}
            notes.append(f"Weather: live Open-Meteo forecast for {first:%b %d}-{last:%b %d}.")
            return WeatherInfo(days, "Open-Meteo forecast", False, sp, "Open-Meteo forecast", False, notes, now)

    # 2. climatology from real past observations for the same calendar days (last 5 winters)
    years = [first.year - k for k in range(1, 6)]
    spans = []
    for y in years:
        try:
            spans.append((y, first.replace(year=y) - timedelta(days=3), last.replace(year=y) + timedelta(days=3)))
        except ValueError:
            continue
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=len(spans) or 1) as pool:   # parallel: worst case one 3 s timeout
        results = list(pool.map(lambda sp: (sp[0], _daily({"start_date": sp[1].isoformat(),
                                                             "end_date": sp[2].isoformat()}, ARCHIVE_URL, lat, lon)),
                                spans))
    hist: dict[str, list[float]] = {}
    for y, obs in results:
        for d in trip_days:
            for k in range(-3, 4):
                dd = (d + timedelta(days=k)).replace(year=y).isoformat()
                if dd in obs:
                    hist.setdefault(d.isoformat(), []).append(obs[dd]["snow_in"])
    if hist:
        for d in trip_days:
            vals = hist.get(d.isoformat(), [])
            if not vals:
                continue
            clim = sum(1 for v in vals if v >= LIGHT_IN) / len(vals)   # share of comparable days with snow
            # blend: half the catalog forecast prior, half real climatology
            storm_prob[d.isoformat()] = round(0.5 * storm_prob[d.isoformat()] + 0.5 * clim, 3)
        n = sum(len(v) for v in hist.values())
        notes.append(f"Storm odds blend the catalog forecast with {n} real daily observations from Open-Meteo's "
                     f"archive ({years[-1]}-{years[0]}, same calendar days). Trip is beyond the 16-day forecast horizon.")
        return WeatherInfo(cat_days, cat_label, cat_mock, storm_prob,
                           "Open-Meteo historical archive (climatology)", False, notes, now)
    notes.append("Weather: catalog values; Open-Meteo unreachable, storm odds from fixed priors.")
    return WeatherInfo(cat_days, cat_label, cat_mock, storm_prob, "fixed priors", True, notes, None)
