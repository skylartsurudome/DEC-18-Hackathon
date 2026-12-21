"""Member x option utility matrix (all code, no LLM).

raw_io = sum_e w(e) * s(e) * decay(e)
  w: explicit 1.0, own inspiration 0.6, profile sentiment*strength, reactions 0.15 (capped 0.45 total),
     LLM 0.5*confidence
  decay = 0.5 ** (age_days / 60), floored at 0.35 when the group mentioned the option >= 3 times
Chat-derived evidence is normalized by sqrt(messages_i / 3) (never inflated) so talkative people do
not dominate. A user-confirmed correction replaces every inferred signal for that member+option.
U_io = tanh(raw_io).
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from . import lexicon as lx
from .extract import REACTION_CAP, Extraction, Signal


@dataclass
class UtilityMatrix:
    members: list[str]
    options: list[str]
    U: dict[str, dict[str, float]]
    evidence: dict[str, dict[str, list[Signal]]] = field(default_factory=dict)
    corrected: dict[str, set[str]] = field(default_factory=dict)
    n_evidence: dict[str, int] = field(default_factory=dict)
    n_messages: dict[str, int] = field(default_factory=dict)

    def get(self, uid: str, opt: str) -> float:
        return self.U.get(uid, {}).get(opt, 0.0)

    def support(self, opt: str) -> float:
        return sum(max(0.0, self.get(u, opt)) for u in self.members)


def build(members: list[str], ex: Extraction, now: datetime) -> UtilityMatrix:
    n_msgs = defaultdict(int)
    for m in ex.messages:
        n_msgs[m.sender_id] += 1
    group_mentions = defaultdict(set)
    for s in ex.signals:
        if s.kind in ("explicit", "inspiration", "llm"):
            group_mentions[s.option].add(s.source_id)

    corrected: dict[str, set[str]] = defaultdict(set)
    for s in ex.signals:
        if s.kind == "correction":
            corrected[s.user_id].add(s.option)

    chat = defaultdict(lambda: defaultdict(float))
    other = defaultdict(lambda: defaultdict(float))
    react = defaultdict(lambda: defaultdict(float))
    evidence: dict[str, dict[str, list[Signal]]] = defaultdict(lambda: defaultdict(list))
    for s in ex.signals:
        if s.user_id not in members:
            continue
        if s.option in corrected[s.user_id] and s.kind != "correction":
            continue
        decay = 1.0
        if s.at is not None:
            age = max(0.0, (now - s.at).total_seconds() / 86400)
            decay = 0.5 ** (age / 60)
            if len(group_mentions[s.option]) >= 3:
                decay = max(decay, 0.35)
        contrib = s.weight * s.polarity * decay
        if s.kind == "reaction":
            react[s.user_id][s.option] += contrib
        elif s.kind in ("explicit", "llm"):
            chat[s.user_id][s.option] += contrib
        else:
            other[s.user_id][s.option] += contrib
        evidence[s.user_id][s.option].append(s)

    options = sorted({s.option for s in ex.signals} & set(lx.OPTION_BY_KEY))
    U: dict[str, dict[str, float]] = {}
    for u in members:
        norm = max(1.0, math.sqrt(n_msgs[u] / 3))
        row = {}
        for o in options:
            r = max(-REACTION_CAP, min(REACTION_CAP, react[u][o]))
            raw = chat[u][o] / norm + other[u][o] + r
            row[o] = round(math.tanh(raw), 4)
        U[u] = row
    return UtilityMatrix(members=members, options=options, U=U,
                         evidence={u: dict(v) for u, v in evidence.items()},
                         corrected=dict(corrected),
                         n_evidence={u: sum(len(v) for v in evidence.get(u, {}).values()) for u in members},
                         n_messages=dict(n_msgs))
