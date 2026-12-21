"""Catalog loading + validation.

The engine is catalog-driven: swap ``AtlasInput.options_catalog`` to plan a different destination.
The shared Tahoe fixture is SAMPLE DATA (illustrative prices), so anything built from it is labeled mock.

Minimal catalog::

    {"origin": {"name": "Berkeley, CA"},
     "accommodations": [{"listing_id", "name", "price_per_night", "capacity", "drive_minutes_from_origin",
                          "area"?, "fees"?, "features"?, "memorability"?, "lat"?, "lon"?, "location"?}],
     "transport": {"owned_vehicles": [...], "rentals": [...], "transit": [...],
                   "gas_price_per_gallon": 4.89, "one_way_miles": {"<area>": 190}},
     "resorts": [...]?, "activities": [...]?, "restaurants": [...]?, "weather": [...]?,
     "groceries_per_person_per_day": 14?}
"""

from __future__ import annotations

from typing import Any

from jump_shared import fixtures as fx


class CatalogError(ValueError):
    """Raised with a human-readable message when a catalog cannot be planned with."""


def load(catalog: dict | None) -> dict:
    cat = dict(catalog if catalog is not None else fx.catalog())
    problems: list[str] = []
    accs = cat.get("accommodations")
    if not isinstance(accs, list) or not accs:
        problems.append("`accommodations` must be a non-empty list")
        accs = []
    for i, a in enumerate(accs):
        for k in ("listing_id", "name", "price_per_night", "capacity"):
            if k not in a:
                problems.append(f"accommodations[{i}] is missing `{k}`")
    t = cat.get("transport")
    if not isinstance(t, dict):
        problems.append("`transport` must be an object with owned_vehicles / rentals / gas_price_per_gallon")
    elif not (t.get("owned_vehicles") or t.get("rentals") or t.get("transit")):
        problems.append("`transport` needs at least one owned vehicle, rental or transit option")
    if problems:
        raise CatalogError("Catalog problems: " + "; ".join(problems[:6]))

    t = dict(t)
    t.setdefault("owned_vehicles", [])
    t.setdefault("rentals", [])
    t.setdefault("transit", [])
    t.setdefault("gas_price_per_gallon", None)      # unknown -> gas is left out, never guessed
    t.setdefault("one_way_miles", {})
    t.setdefault("chain_control_risk_days", [])
    t.setdefault("parking_per_day", {})
    cat["transport"] = t
    cat["accommodations"] = [{"area": "main", "fees": 0, "features": [], "memorability": 0.5,
                              "drive_minutes_from_origin": 120, **a} for a in accs]
    cat.setdefault("resorts", [])
    cat.setdefault("activities", [])
    cat.setdefault("restaurants", [])
    cat.setdefault("weather", [])
    cat.setdefault("groceries_per_person_per_day", None)   # unknown -> food is left out, never guessed
    cat.setdefault("origin", {"name": "origin"})
    cat.setdefault("destination", "destination")
    return cat


def is_sample(catalog: dict) -> bool:
    notice = str(catalog.get("_notice", "")).lower()
    return "sample" in notice or "illustrative" in notice


def by_id(items: list[dict[str, Any]], key: str = "id") -> dict[str, dict]:
    return {i[key]: i for i in items if key in i}
