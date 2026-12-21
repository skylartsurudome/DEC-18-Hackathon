"""Group consensus engine: experience bundles, fair aggregation, adjustable priorities.

A bundle is 1-4 options, each ``core`` (everyone does it) or ``optional`` (opt in).
Member utility of a bundle:
    u_i(b) = 0.6 * max(core U) + 0.4 * mean(positive optional U)
             - 0.5 * max(0, -min(core U)) - budget_penalty_i(b)
Optional parts can't hurt you; core parts can. Budget-sensitive members are penalized
for expensive *core* components (they can always skip optional ones).

Aggregation (default priorities, adjustable through ``SynapseInput.priorities``):
    score(b) = 0.45*mean u + 0.30*min u + 0.10*enthusiasm - 0.10*dissent + 0.05*history_fairness
             - 0.015 * (components - 1)                       # simplicity tie-break
Hard filters: a core component that someone strongly dislikes (U <= -0.5) is never forced
on them; optional components need at least one real supporter.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Optional

from . import lexicon as lx
from .utility import UtilityMatrix

DEFAULT_PRIORITIES = {"majority": 0.45, "fairness": 0.30, "enthusiasm": 0.10, "dissent": 0.10, "history": 0.05}
PRIORITY_ALIASES = {"mean": "majority", "mean_satisfaction": "majority", "utilitarian": "majority",
                    "min": "fairness", "maximin": "fairness", "min_satisfaction": "fairness",
                    "equality": "fairness", "excitement": "enthusiasm", "hype": "enthusiasm",
                    "conflict": "dissent", "past_fairness": "history", "turn_taking": "history"}
HARD_DISLIKE = -0.5
MAX_CORE = 2
TOP_K = 7


def normalize_priorities(raw: Optional[dict[str, float]]) -> dict[str, float]:
    pr = dict(DEFAULT_PRIORITIES)
    for k, v in (raw or {}).items():
        key = PRIORITY_ALIASES.get(k.lower(), k.lower())
        if key in pr:
            try:
                pr[key] = max(0.0, float(v))
            except (TypeError, ValueError):
                continue
    total = sum(pr.values()) or 1.0
    return {k: round(v / total, 4) for k, v in pr.items()}


@dataclass
class Bundle:
    core: tuple[str, ...]
    optional: tuple[str, ...]
    member_u: dict[str, float] = field(default_factory=dict)
    score: float = 0.0
    parts: dict[str, float] = field(default_factory=dict)

    @property
    def components(self) -> tuple[str, ...]:
        return self.core + self.optional

    def sat(self, uid: str) -> float:
        return round((self.member_u[uid] + 1) / 2, 3)

    def label(self) -> str:
        core = " + ".join(lx.OPTION_BY_KEY[c].label for c in self.core)
        core = core[0].upper() + core[1:]
        if not self.optional:
            return core
        return core + " · optional " + " · ".join(lx.OPTION_BY_KEY[o].label for o in self.optional)


@dataclass
class ConsensusResult:
    best: Bundle
    ranked: list[Bundle]
    priorities: dict[str, float]
    owed: list[str]
    recent_choosers: list[str]
    filtered: int
    evaluated: int

    @property
    def nash(self) -> float:
        n = len(self.best.member_u)
        prod = 1.0
        for u in self.best.member_u.values():
            prod *= max(1e-6, (u + 1) / 2)
        return round(prod ** (1 / n), 3) if n else 0.0


def member_utility(M: UtilityMatrix, uid: str, core: tuple[str, ...], optional: tuple[str, ...],
                   budget_sensitive: set[str]) -> float:
    cu = [M.get(uid, c) for c in core]
    ou = [M.get(uid, o) for o in optional if M.get(uid, o) > 0]
    u = 0.6 * max(cu) + (0.4 * sum(ou) / len(ou) if ou else 0.0) - 0.5 * max(0.0, -min(cu))
    if uid in budget_sensitive:
        u -= 0.35 * max(0.0, max(lx.OPTION_BY_KEY[c].cost_tier for c in core) - 0.4)
    return max(-1.0, min(1.0, u))


def history_sets(history, members: list[str], n_msgs: dict[str, int]) -> tuple[list[str], list[str]]:
    happened = [h for h in history if h.happened and h.who_chose]
    happened.sort(key=lambda h: (h.on_date.isoformat() if h.on_date else ""), reverse=True)
    recent = [h.who_chose for h in happened[:2] if h.who_chose in members]
    ever = {h.who_chose for h in happened}
    owed = [u for u in members if u not in ever]
    if members:
        counts = sorted(n_msgs.get(u, 0) for u in members)
        median = counts[len(counts) // 2]
        owed += [u for u in members if n_msgs.get(u, 0) <= median / 2 and u not in owed]
    return owed, recent


def solve(M: UtilityMatrix, budget_sensitive: set[str], history=(), priorities: Optional[dict] = None,
          declined: Optional[set[str]] = None) -> Optional[ConsensusResult]:
    pr = normalize_priorities(priorities)
    members = [u for u in M.members if u not in (declined or set())] or list(M.members)
    comps = [o for o in M.options if lx.OPTION_BY_KEY[o].component and M.support(o) > 0]
    comps.sort(key=lambda o: (-M.support(o), o))
    comps = comps[:TOP_K]
    if not comps:
        return None
    owed, recent = history_sets(history, members, M.n_messages)

    min_core_support = max(1, math.ceil(len(members) / 3))   # core = something a real share of the group wants
    bundles: list[Bundle] = []
    filtered = evaluated = 0
    for size in range(1, min(4, len(comps)) + 1):
        for combo in itertools.combinations(comps, size):
            for mask in itertools.product((True, False), repeat=size):
                core = tuple(c for c, is_core in zip(combo, mask) if is_core)
                optional = tuple(c for c, is_core in zip(combo, mask) if not is_core)
                if not core or len(core) > MAX_CORE:
                    continue
                evaluated += 1
                if any(M.get(u, c) <= HARD_DISLIKE for c in core for u in members):
                    filtered += 1
                    continue
                if any(sum(1 for u in members if M.get(u, c) > 0.3) < min_core_support for c in core):
                    filtered += 1
                    continue
                if any(max(M.get(u, o) for u in members) < 0.3 for o in optional):
                    filtered += 1
                    continue
                b = Bundle(core=core, optional=optional)
                b.member_u = {u: member_utility(M, u, core, optional, budget_sensitive) for u in members}
                _score(b, pr, owed, recent)
                bundles.append(b)
    if not bundles:  # everything violated a hard dislike: fall back to the least-bad single options
        for c in comps:
            b = Bundle(core=(c,), optional=())
            b.member_u = {u: member_utility(M, u, (c,), (), budget_sensitive) for u in members}
            _score(b, pr, owed, recent)
            bundles.append(b)
    bundles.sort(key=lambda b: (-b.score, len(b.components), b.components))
    return ConsensusResult(best=bundles[0], ranked=bundles, priorities=pr, owed=owed, recent_choosers=recent,
                           filtered=filtered, evaluated=evaluated)


def _score(b: Bundle, pr: dict[str, float], owed: list[str], recent: list[str]) -> None:
    us = list(b.member_u.values())
    n = len(us)
    mean = sum(us) / n
    mn = min(us)
    enth = sum(1 for u in us if u > 0.5) / n
    dissent = sum(1 for u in us if u < 0) / n
    hist = 0.0
    if owed and recent:
        hist = (sum(b.member_u[u] for u in owed if u in b.member_u) / max(1, len(owed))
                - sum(b.member_u[u] for u in recent if u in b.member_u) / max(1, len(recent)))
    elif owed:
        hist = sum(b.member_u[u] for u in owed if u in b.member_u) / len(owed) - mean
    b.parts = {"mean": round(mean, 4), "min": round(mn, 4), "enthusiasm": round(enth, 4),
               "dissent": round(dissent, 4), "history": round(hist, 4)}
    b.score = round(pr["majority"] * mean + pr["fairness"] * mn + pr["enthusiasm"] * enth
                    - pr["dissent"] * dissent + pr["history"] * hist - 0.015 * (len(b.components) - 1), 5)


def confidence(M: UtilityMatrix, res: ConsensusResult, signal_quality: float) -> float:
    coverage = sum(1 for u in M.members if M.n_evidence.get(u, 0) >= 2) / max(1, len(M.members))
    margin = 0.0
    if len(res.ranked) > 1:
        # gap to the best bundle with a *different* core (variants of one plan are not rivals)
        rival = next((b for b in res.ranked[1:] if set(b.core) != set(res.best.core)), res.ranked[1])
        margin = min(1.0, max(0.0, (res.best.score - rival.score) * 8))
    else:
        margin = 0.5
    return round(max(0.05, min(0.97, 0.4 * coverage + 0.3 * margin + 0.3 * signal_quality)), 3)


def sigmoid01(x: float) -> float:
    return 1 / (1 + math.exp(-x))
