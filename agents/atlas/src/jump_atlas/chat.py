"""Chat UX (ASI:One / Agentverse): free text -> run on labeled sample data with the user's tweaks; JSON -> real run.

Free text is parsed deterministically (regex) for: budget cap, number of people, nights, departure city is NOT
supported (sample catalog is Berkeley -> Tahoe), and emphasis (value / memorable / weather / cooking). An LLM is
never asked to invent numbers; every number in a reply comes from the engine.
"""

from __future__ import annotations

import asyncio
import json
import re

from jump_shared.contracts import AtlasInput, AtlasPlan, DurationSpec

from . import search
from .catalog import CatalogError
from .engine import fmt_time

MAX_REPLY = 3400
LABEL = {"best_overall": "Best Overall", "best_value": "Best Value", "most_memorable": "Most Memorable"}


def parse_request(text: str, inp: AtlasInput) -> tuple[AtlasInput, list[str]]:
    """Apply what we can read from free text to the sample input. Returns (input, list of applied tweaks)."""
    t = text.lower()
    applied: list[str] = []
    brief = inp.brief
    weights = dict(inp.weights)
    m = re.search(r"(?:max|under|below|cap|budget|at most|<)\s*(?:of\s*)?\$\s?(\d{2,5})", t) or \
        re.search(r"\$\s?(\d{2,5})\s*(?:per person|/person|pp|each|a head|max)", t)
    if m:
        cap = float(m.group(1))
        caps = {u: min(v, cap) for u, v in brief.budget.per_member_hard_max.items()} \
            if "one of us" not in t and "someone" not in t else dict(brief.budget.per_member_hard_max)
        budget = brief.budget.model_copy(update={"per_person_hard_max": min(cap, brief.budget.per_person_hard_max or cap),
                                                 "per_member_hard_max": caps})
        brief = brief.model_copy(update={"budget": budget})
        applied.append(f"hard cap ${cap:.0f}" + (" for everyone" if "one of us" not in t and "someone" not in t
                                                  else " for the strictest member (already in the sample)"))
    m = re.search(r"(\d)\s*(?:people|friends|of us|person|ppl)", t)
    if m:
        n = int(m.group(1))
        if 2 <= n <= len(brief.participants):
            keep = brief.participants[:n]
            brief = brief.model_copy(update={
                "participants": keep,
                "member_preferences": [p for p in brief.member_preferences if p.user_id in keep]})
            if inp.schedule:
                inp = inp.model_copy(update={"schedule": None})
            applied.append(f"{n} people (first {n} sample friends)")
        elif n > len(brief.participants):
            applied.append(f"the sample group has {len(brief.participants)} people, not {n}")
    m = re.search(r"(\d)\s*-?\s*nights?", t)
    if m:
        n = int(m.group(1))
        brief = brief.model_copy(update={"duration": DurationSpec(min_nights=n, max_nights=n, preferred_nights=n)})
        applied.append(f"{n} night{'s' * (n != 1)}")
    if re.search(r"\b(cheap|budget|value|save|afford)", t):
        weights["value"] = 0.4
        applied.append("more weight on value")
    if re.search(r"\b(fair|everyone|nobody left out)", t):
        weights["fairness"] = 0.3
        applied.append("more weight on fairness")
    if re.search(r"\b(weather|storm|snow|safe|backup)", t):
        weights["resilience"] = 0.15
        weights["weather"] = 0.15
        applied.append("more weight on weather + resilience")
    return inp.model_copy(update={"brief": brief, "weights": weights}), applied


def _rec_lines(r) -> list[str]:
    c = r.candidate
    acc = c.accommodation.name if c.accommodation else c.destination.name
    ski = [a for a in c.activities if a.category == "skiing"]
    lines = [f"**{LABEL[r.label]}: {acc}** · {c.transport.depart_at:%a %b %-d} {fmt_time(c.transport.depart_at)} → "
             f"{c.transport.return_at:%a %b %-d} · **${c.expenses.per_person:.0f}/person avg** "
             f"(highest share ${r.score.cost_per_person:.0f})"]
    bits = [", ".join(c.transport.vehicles)]
    if ski:
        bits.append(f"{len(ski)} ski day{'s' * (len(ski) > 1)} ({len(ski[0].participants)} skiers)")
    others = sorted({a.name for a in c.activities if a.category not in ("travel", "skiing")})
    if others:
        bits.append(", ".join(others[:3]))
    lines.append("  " + " · ".join(bits))
    for x in r.computed_comparisons[:3]:
        lines.append(f"  - {x}")
    return lines


def summarize(plan: AtlasPlan, applied: list[str] | None = None) -> str:
    s = plan.simulation
    lines = [f"I simulated **{s.generated:,} trip configurations** in {s.duration_ms / 1000:.1f} s: "
             f"{s.rejected:,} rejected, {s.feasible:,} feasible, top {s.shortlisted} stress-tested with "
             f"weather/traffic Monte Carlo (seed {s.random_seed})."]
    if s.rejection_reasons:
        top = ", ".join(f"{k.replace('_', ' ')} {v:,}" for k, v in list(s.rejection_reasons.items())[:3])
        lines.append(f"Top rejection reasons: {top}.")
    if applied:
        lines.append(f"Applied: {'; '.join(applied)}.")
    lines.append("")
    if not plan.recommendations:
        lines.append("**No configuration passed every hard constraint.**")
        if plan.revision_request:
            lines.append(plan.revision_request.reason)
            lines.append("I asked the scheduler for different dates (AvailabilityRevisionRequest).")
    for r in plan.recommendations:
        lines += _rec_lines(r) + [""]
    mode = plan.provenance.mode
    lines.append(f"_Data: {mode}. Sample catalog with fictional people and illustrative prices; nothing is booked._"
                 if mode != "live" else "_Data: live._")
    return "\n".join(lines)


def cooking_answer(res: search.SearchResult, plan: AtlasPlan) -> str | None:
    """'How much do we save if we cook?': compare Best Overall with the same plan at each meal strategy."""
    if not plan.recommendations:
        return None
    best = plan.recommendations[0]
    rec = next((r for r in res.records if r.cid == best.candidate.candidate_id), None)
    if rec is None:
        return None
    out = [f"For **{best.candidate.accommodation.name if best.candidate.accommodation else best.headline}** "
           f"(Best Overall), same everything except meals:"]
    for meals in ("groceries", "mixed", "restaurants"):
        alt = res.by_key.get(rec.key[:6] + (meals,) + rec.key[7:])
        if alt is None:
            continue
        name = {"groceries": "Cook every meal", "mixed": "One dinner out", "restaurants": "Dinners out"}[meals]
        if alt.reason:
            out.append(f"- {name}: not feasible ({alt.reason.replace('_', ' ')})")
        else:
            avg = alt.ev.total / len(alt.ev.per_member)
            out.append(f"- {name}: ${avg:.2f}/person avg, group satisfaction {alt.mean_sat:.0%}"
                       + (" ← chosen" if alt is rec else ""))
    return "\n".join(out)


async def handle(text: str, demo_input, run_search_and_plan) -> str:
    stripped = (text or "").strip()
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError as exc:
            return (f"That looks like JSON but doesn't parse ({exc.msg} at char {exc.pos}). Send an AtlasInput object: "
                    '`{"brief": {...ExperienceBrief...}, "schedule": {...}?, "weights": {...}?, "options_catalog": {...}?}`.')
        if not isinstance(data, dict) or "brief" not in data:
            return ("I need an AtlasInput object with a `brief` (ExperienceBrief from Synapse or your own). "
                    "Schema: shared/contracts/AtlasInput.schema.json. Or just tell me about your trip in words.")
        try:
            inp = AtlasInput.model_validate(data)
            res, plan = await asyncio.to_thread(run_search_and_plan, inp)
        except CatalogError as exc:
            return f"Your options_catalog needs a fix: {exc}"
        except Exception as exc:  # validation errors become a helpful reply, never a stack trace
            return f"I couldn't read that as AtlasInput: {str(exc)[:500]}"
        return summarize(plan)[:MAX_REPLY]

    inp, applied = parse_request(stripped, demo_input())
    res, plan = await asyncio.to_thread(run_search_and_plan, inp)
    head = "Running on a **sample friend group** (6 fictional Berkeley students, Tahoe, illustrative prices).\n\n"
    body = summarize(plan, applied)
    if re.search(r"\b(cook|groceries|eat(ing)? out|restaurant)", stripped.lower()):
        ans = cooking_answer(res, plan)
        if ans:
            body = ans + "\n\n" + body
    tail = ("\n\nSend an `AtlasInput` JSON (brief + optional schedule, weights, options_catalog) to plan "
            "your own trip, or ask e.g. \"3 nights, max $300\".")
    return (head + body)[:MAX_REPLY - len(tail)] + tail
