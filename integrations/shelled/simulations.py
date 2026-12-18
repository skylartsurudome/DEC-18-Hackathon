"""Client for Shelled's free, keyless Simulations MCP (https://app.shelled.ai/api/simulations/mcp).

Tools (verified live, Dec 18 2026): monte_carlo, economic_modeling, optimization. Each takes {"model": {...}}.
Equation language: + - * / % **, comparisons, abs/min/max/sqrt/log/exp, `a if c else b`;
<=256 chars per expression, <=16 inputs, <=8 constraints, <=20,000 trials / grid evaluations.

Jump uses it in Atlas for trip-risk simulation (cost and arrival-time uncertainty), which also earns the
Shelled Winterhack "use a Shelled MCP" bonus. Every result returned here is real, computed by the server.

    from integrations.shelled.simulations import monte_carlo, trip_cost_risk
    risk = trip_cost_risk(base_per_person=196.0, gas_share=21.0, drive_minutes=210, chain_control_prob=0.35)
"""

from __future__ import annotations

import itertools
import json
import re
from typing import Any, Optional

import httpx

URL = "https://app.shelled.ai/api/simulations/mcp"
_HEADERS = {"content-type": "application/json", "accept": "application/json, text/event-stream"}
_ids = itertools.count(1)


class SimulationError(RuntimeError):
    pass


def _rpc(client: httpx.Client, method: str, params: Optional[dict] = None, session: Optional[str] = None,
         notify: bool = False) -> tuple[Any, Optional[str]]:
    body: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        body["params"] = params
    if not notify:
        body["id"] = next(_ids)
    headers = dict(_HEADERS)
    if session:
        headers["mcp-session-id"] = session
    r = client.post(URL, json=body, headers=headers)
    r.raise_for_status()
    sid = r.headers.get("mcp-session-id") or session
    if notify:
        return None, sid
    text = r.text
    if "text/event-stream" in r.headers.get("content-type", ""):
        datas = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")]
        text = datas[-1] if datas else "{}"
    msg = json.loads(text)
    if "error" in msg:
        raise SimulationError(str(msg["error"])[:300])
    return msg.get("result"), sid


def call_tool(name: str, model: dict[str, Any], timeout: float = 30.0) -> dict[str, Any]:
    """Call one Simulations tool and return its parsed JSON result."""
    with httpx.Client(timeout=timeout) as c:
        _, sid = _rpc(c, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "jump", "version": "0.1.0"}})
        _rpc(c, "notifications/initialized", session=sid, notify=True)
        result, _ = _rpc(c, "tools/call", {"name": name, "arguments": {"model": model}}, session=sid)
    if result.get("isError"):
        raise SimulationError(" ".join(b.get("text", "") for b in result.get("content", []))[:300])
    if isinstance(result.get("structuredContent"), dict):
        return result["structuredContent"]
    for block in result.get("content", []):
        if block.get("type") == "text":
            try:
                return json.loads(block["text"])
            except json.JSONDecodeError:
                m = re.search(r"\{.*\}", block["text"], re.S)
                if m:
                    return json.loads(m.group(0))
    raise SimulationError("no parseable result")


def monte_carlo(model: dict[str, Any]) -> dict[str, Any]:
    return call_tool("monte_carlo", model)


def optimization(model: dict[str, Any]) -> dict[str, Any]:
    return call_tool("optimization", model)


def economic_modeling(model: dict[str, Any]) -> dict[str, Any]:
    return call_tool("economic_modeling", model)


def trip_cost_risk(base_per_person: float, gas_share: float, drive_minutes: int,
                   chain_control_prob: float = 0.3, trials: int = 5000, seed: int = 7) -> dict[str, Any]:
    """Distribution of per-person cost and one-way travel time under gas-price, traffic and chain-control uncertainty.

    Two Monte Carlo runs (cost, minutes). Returns p5/p50/p95 straight from the Shelled server.
    """
    cost = monte_carlo({
        "inputs": {
            "base": base_per_person - gas_share,
            "gas": gas_share,
            "gas_mult": {"kind": "normal", "mean": 1.0, "sd": 0.08},
            "chains": {"kind": "uniform", "low": 0, "high": 1},
        },
        "equation": f"base + gas * gas_mult + (12 if chains < {chain_control_prob} else 0)",
        "trials": trials, "seed": seed,
    })
    minutes = monte_carlo({
        "inputs": {
            "drive": drive_minutes,
            "traffic": {"kind": "uniform", "low": 0, "high": 60},
            "chains": {"kind": "uniform", "low": 0, "high": 1},
            "chain_delay": {"kind": "uniform", "low": 45, "high": 120},
        },
        "equation": f"drive + traffic + (chain_delay if chains < {chain_control_prob} else 0)",
        "trials": trials, "seed": seed,
    })
    return {"cost_per_person": cost, "travel_minutes": minutes, "source": URL, "trials": trials, "seed": seed}
