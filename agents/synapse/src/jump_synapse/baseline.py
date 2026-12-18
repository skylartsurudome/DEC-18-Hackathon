"""BASELINE Synapse engine: deterministic keyword + preference aggregation.

This is the starting point created by the lead session so the whole Jump
pipeline works on day one. The Synapse owner session replaces/extends it with
the real engine (LLM extraction, stance detection, consensus optimizer).
Keep the function signature ``run(inp: SynapseInput) -> ExperienceBrief``.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date

from jump_shared.contracts import (
    BudgetBounds, DateRange, DestinationCandidate, DurationSpec, Evidence, ExperienceBrief,
    ExperienceIntent, GroupConsensus, HardConstraint, MemberInclusion, MemberPreferenceSummary,
    Provenance, SchedulingRequest, ScoredOption, SourceRef, SynapseInput,
)
from jump_shared.ids import stable_id

from . import VERSION

CATEGORY_KEYWORDS = {
    "skiing": ["ski", "skiing", "snowboard", "boarding", "first chair", "powder", "lift"],
    "cozy_cabin": ["cabin", "cozy", "hot tub", "fireplace", "a-frame", "board games"],
    "photography": ["camera", "photo", "sunrise", "sunset", "shot"],
    "sledding": ["sled", "sledding"],
    "food": ["pizza", "restaurant", "chili", "cook", "eat"],
}
DESTINATION_KEYWORDS = {"Lake Tahoe": ["tahoe", "kings beach", "heavenly", "emerald bay", "south lake"],
                        "Yosemite": ["yosemite"]}
TRIGGER = re.compile(r"\b(actually|need to|let'?s|we should|are we ever)\b.*\b(go|going|do|make)\b", re.I)


def run(inp: SynapseInput) -> ExperienceBrief:
    members = [m.user_id for m in inp.group.members]
    msgs = sorted(inp.messages, key=lambda m: m.sent_at)
    trigger = next((m for m in msgs if m.message_id == inp.trigger_message_id), None)
    if trigger is None:
        trigger = next((m for m in reversed(msgs) if TRIGGER.search(m.text)), msgs[-1] if msgs else None)
    experience_id = inp.experience_id or stable_id("experience", inp.group.group_id, trigger.message_id if trigger else "")

    # --- category + destination signal from chat, inspiration and profiles ---
    cat_support: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    dest_mentions: dict[str, list[Evidence]] = defaultdict(list)
    corpus = [(m.sender_id, m.text, m.message_id, "chat_message") for m in msgs]
    corpus += [(i.shared_by, f"{i.caption or ''} {' '.join(i.tags)}", i.item_id, "inspiration") for i in inp.inspirations]
    for uid, text, sid, stype in corpus:
        low = text.lower()
        for cat, kws in CATEGORY_KEYWORDS.items():
            if any(k in low for k in kws):
                cat_support[cat][uid] += 0.5
        for dest, kws in DESTINATION_KEYWORDS.items():
            if any(k in low for k in kws):
                dest_mentions[dest].append(Evidence(source_type=stype, source_id=sid, quote=text[:140]))
    for p in inp.profiles:
        for pref in p.preferences:
            key = {"snowboarding": "skiing", "hot_tub": "cozy_cabin", "unique_cabin": "cozy_cabin",
                   "board_games": "cozy_cabin", "emerald_bay": "photography", "cook_together": "food"}.get(pref.value, pref.value)
            if key in CATEGORY_KEYWORDS:
                cat_support[key][p.user_id] += pref.sentiment * pref.strength * 2

    utilities = {uid: {cat: max(-1.0, min(1.0, cat_support[cat].get(uid, 0.0) / 2)) for cat in CATEGORY_KEYWORDS}
                 for uid in members}
    categories = []
    for cat in CATEGORY_KEYWORDS:
        vals = [utilities[u][cat] for u in members]
        score = max(0.0, min(1.0, 0.5 + sum(vals) / (2 * len(members))))
        categories.append(ScoredOption(option_id=f"cat_{cat}", label=cat, score=round(score, 3),
                                       supporters=[u for u in members if utilities[u][cat] > 0.2],
                                       detractors=[u for u in members if utilities[u][cat] < -0.2]))
    categories.sort(key=lambda o: o.score, reverse=True)
    chosen = [c for c in categories if c.score >= 0.55][:3] or categories[:2]

    def member_sat(uid: str) -> float:
        vals = [max(0.0, utilities[uid][c.label]) for c in chosen]
        return round(min(1.0, 0.35 + sum(vals) / max(1, len(vals))), 3)

    sats = {u: member_sat(u) for u in members}
    names = {m.user_id: m.display_name.split()[0] for m in inp.group.members}
    inclusion = []
    for u in members:
        liked = [c.label for c in chosen if utilities[u][c.label] > 0.2]
        how = f"Includes {', '.join(liked)}" if liked else "Low-cost, optional activities so they can opt in"
        inclusion.append(MemberInclusion(user_id=u, satisfaction=sats[u], how_included=f"{names[u]}: {how}."))

    dests = sorted(dest_mentions.items(), key=lambda kv: len(kv[1]), reverse=True)
    dest_candidates = [DestinationCandidate(name=d, region="California", score=round(min(1.0, len(ev) / 12), 3),
                                            why=f"Mentioned {len(ev)} times in chat and shared inspiration.", evidence=ev[:5])
                       for d, ev in dests]
    ranked_dest = [ScoredOption(option_id=f"dest_{i}", label=d.name, score=d.score, why=d.why) for i, d in enumerate(dest_candidates)]

    hard_caps = {p.user_id: p.budget_hard_max_usd for p in inp.profiles if p.budget_hard_max_usd}
    strictest = min(hard_caps.values()) if hard_caps else None
    constraints = []
    if strictest:
        who = [u for u, v in hard_caps.items() if v == strictest]
        constraints.append(HardConstraint(constraint_id="con_budget", type="max_budget_per_person",
                                          value=f"{strictest:.0f}", applies_to=who))
    constraints.append(HardConstraint(constraint_id="con_capacity", type="lodging_capacity", value=str(len(members))))

    search = inp.search_range or DateRange(start=date(2027, 1, 8), end=date(2027, 1, 24))
    duration = DurationSpec(min_nights=1, max_nights=3, preferred_nights=2)
    sched = SchedulingRequest(experience_id=experience_id, group_id=inp.group.group_id, participants=members,
                              activity_type="ski_trip", location_hint=dest_candidates[0].name if dest_candidates else None,
                              duration=duration, search_range=search, min_participants=max(2, len(members) - 1),
                              travel_minutes_each_way=210, preferred_days=["fri", "sat", "sun"])

    forgotten = [f"{d}: discussed {len(ev)} times, never booked" for d, ev in dests[1:] if len(ev) >= 3]
    intent = ExperienceIntent(intent_id=stable_id("intent", experience_id), experience_id=experience_id,
                              group_id=inp.group.group_id, trigger_message_id=trigger.message_id if trigger else None,
                              raw_text=trigger.text if trigger else "", activity_type="ski_trip",
                              destination_hint=dest_candidates[0].name if dest_candidates else None,
                              intent_strength="strong", confidence=0.7, is_actionable=True)
    consensus = GroupConsensus(
        experience_id=experience_id, method="baseline: mean utility over keyword+profile signals",
        recommended_categories=chosen, ranked_destinations=ranked_dest, inclusion=inclusion,
        mean_satisfaction=round(sum(sats.values()) / len(sats), 3), min_satisfaction=min(sats.values()),
        explanation="Baseline consensus: combines chat keywords, shared inspiration and profile preferences.",
        confidence=0.5,
    )
    return ExperienceBrief(
        experience_id=experience_id, group_id=inp.group.group_id,
        title=f"{dest_candidates[0].name if dest_candidates else 'Group'} trip",
        intent=intent, participants=members, activity_categories=chosen, destination_candidates=dest_candidates,
        budget=BudgetBounds(per_person_hard_max=strictest, per_member_hard_max=hard_caps),
        preferred_dates=search, duration=duration, hard_constraints=constraints,
        member_preferences=[MemberPreferenceSummary(user_id=u, weights=utilities[u], budget_hard_max=hard_caps.get(u),
                                                    top_likes=[c for c, v in utilities[u].items() if v > 0.2],
                                                    dislikes=[c for c, v in utilities[u].items() if v < -0.2])
                            for u in members],
        consensus=consensus, scheduling_request=sched, forgotten_plans=forgotten,
        unresolved_questions=["Who can drive a second car?"], confidence=0.5,
        provenance=Provenance(mode="mock", generated_by=f"synapse-baseline@{VERSION}",
                              sources=[SourceRef(name="input payload", kind="user")],
                              notes=["Baseline heuristic engine; replace with the full Synapse engine."]),
    )
