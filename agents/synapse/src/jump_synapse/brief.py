"""Assemble the ExperienceBrief (+ SchedulingRequest) from extraction, utilities and consensus.

Every sentence here is built from computed facts. Nothing is special-cased on fixture IDs or names.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from jump_shared.contracts import (
    BudgetBounds, Contract, DateRange, DestinationCandidate, DurationSpec, Evidence, ExperienceBrief,
    ExperienceIntent, GroupConsensus, GroupMember, HardConstraint, MemberInclusion, MemberPreferenceSummary,
    MemberStance, Provenance, SchedulingConstraint, SchedulingRequest, ScoredOption, SourceRef, SynapseInput,
)
from jump_shared.ids import stable_id
from pydantic import Field

from . import VERSION
from . import consensus as cs
from . import forgotten as fg
from . import lexicon as lx
from . import utility as ut
from .extract import Extraction, extract

MAX_MESSAGES = 2000
STANCE_WINDOW_DAYS = 14
# Rough one-way drive times from the SF Bay Area (estimates, flagged in provenance notes).
TRAVEL_MINUTES_FROM_BAY_AREA = {"Lake Tahoe": 210, "Yosemite": 240, "Big Sur": 150, "Mammoth Lakes": 330,
                                "Napa Valley": 75, "Santa Cruz": 75, "San Francisco": 30, "Los Angeles": 360,
                                "Joshua Tree": 480, "Las Vegas": 540, "San Diego": 480}
OVERNIGHT = {"cozy_cabin", "camping", "skiing", "road_trip", "snowshoeing"}


# ---------------------------------------------------------------------------
# Rich analysis for the standalone UI (Synapse-local contract; not part of the shared set)
# ---------------------------------------------------------------------------

class SignalChip(Contract):
    key: str
    label: str
    value: float = Field(description="Utility -1..1 (or USD for budgets).")
    kind: str = Field(description="preference | budget | blocker | logistics | stance")
    corrected: bool = False
    evidence: list[Evidence] = Field(default_factory=list)


class MemberAnalysis(Contract):
    user_id: str
    display_name: str
    stance: str
    conditions: list[str] = Field(default_factory=list)
    messages: int = 0
    satisfaction: float = 0
    chips: list[SignalChip] = Field(default_factory=list)


class MessageInsight(Contract):
    message_id: str
    sender_id: str = ""
    sent_at: Optional[datetime] = None
    text: str = ""
    reactions: list[str] = Field(default_factory=list)
    inspiration: Optional[str] = Field(None, description="Caption of a post shared with this message, if any.")
    intent: str
    options: dict[str, float] = Field(default_factory=dict)
    destinations: list[str] = Field(default_factory=list)
    is_trigger: bool = False


class BundleOption(Contract):
    label: str
    core: list[str]
    optional: list[str]
    score: float
    mean_satisfaction: float
    min_satisfaction: float


class SynapseAnalysis(Contract):
    """Returned for contract 'SynapseAnalyze': the brief plus everything the UI needs to show its work."""

    experience_id: str
    brief: ExperienceBrief
    members: list[MemberAnalysis]
    messages: list[MessageInsight]
    alternatives: list[BundleOption]
    plan_history: list[str] = Field(default_factory=list)
    nash_welfare: float = 0
    evaluated_bundles: int = 0
    filtered_bundles: int = 0
    provenance: Provenance


# ---------------------------------------------------------------------------


def _first(name: str) -> str:
    return name.split()[0] if name else name


def _fmt_list(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _tz(inp: SynapseInput) -> ZoneInfo:
    try:
        return ZoneInfo(inp.profiles[0].timezone if inp.profiles else "America/Los_Angeles")
    except Exception:
        return ZoneInfo("America/Los_Angeles")


def analyze(inp: SynapseInput, is_sample: bool = False, use_llm: bool = True) -> SynapseAnalysis:
    notes: list[str] = []
    msgs = sorted(inp.messages, key=lambda m: m.sent_at)
    if len(msgs) > MAX_MESSAGES:
        notes.append(f"Input had {len(msgs)} messages; analyzed the most recent {MAX_MESSAGES}.")
        msgs = msgs[-MAX_MESSAGES:]

    # members: the group, plus placeholders for unknown senders (never crash)
    members: list[GroupMember] = list(inp.group.members)
    known = {m.user_id for m in members}
    for m in msgs:
        if m.sender_id not in known:
            known.add(m.sender_id)
            members.append(GroupMember(user_id=m.sender_id, display_name=m.sender_id.removeprefix("usr_").title()))
            notes.append(f"Added placeholder member for unknown sender {m.sender_id}.")
    member_ids = [m.user_id for m in members]
    names = {m.user_id: _first(m.display_name) for m in members}

    trigger = next((m for m in msgs if m.message_id == inp.trigger_message_id), None)
    if trigger is None:
        trigger = next((m for m in reversed(msgs) if lx.TRIGGER.search(m.text)), msgs[-1] if msgs else None)
    now = max([m.sent_at for m in msgs] + [i.shared_at for i in inp.inspirations]
              or [datetime.now(timezone.utc)])
    experience_id = inp.experience_id or stable_id("experience", inp.group.group_id,
                                                   trigger.message_id if trigger else "none")

    if inp.search_range:
        search = inp.search_range
    else:  # default planning window: 3 weeks of lead time, ~2.5 weeks to choose from
        start = now.date() + timedelta(days=21)
        search = DateRange(start=start, end=start + timedelta(days=16))
        notes.append("No search range given: defaulted to a window starting 3 weeks after the latest message.")

    ex: Extraction = extract(msgs, inp.inspirations, inp.profiles, (search.start, search.end), use_llm=use_llm)
    notes += ex.notes
    M = ut.build(member_ids, ex, now)

    # ---- stances ---------------------------------------------------------
    window_start = (trigger.sent_at if trigger else now) - timedelta(days=STANCE_WINDOW_DAYS)
    stances, conditions_by = _stances(ex, member_ids, window_start, msgs)
    declined = {u for u, s in stances.items() if s.stance == "declined"}

    res = cs.solve(M, ex.budget_sensitive, inp.group.history, inp.priorities, declined)

    # ---- budgets ---------------------------------------------------------
    prof = {p.user_id: p for p in inp.profiles}
    hard: dict[str, float] = {}
    soft: dict[str, float] = {}
    budget_ev: dict[str, Evidence] = {}
    for u in member_ids:
        p = prof.get(u)
        if p and p.budget_hard_max_usd:
            hard[u] = p.budget_hard_max_usd
        if p and p.budget_soft_max_usd:
            soft[u] = p.budget_soft_max_usd
    for b in sorted(ex.budgets, key=lambda b: b.at):  # stated in chat = newer + explicit: overrides profile
        if b.user_id not in member_ids:
            continue
        if b.hard is not None:
            hard[b.user_id] = b.hard
        if b.soft is not None:
            soft[b.user_id] = b.soft
            if b.hard is None and b.user_id in hard and hard[b.user_id] < b.soft:
                hard.pop(b.user_id)
        budget_ev[b.user_id] = Evidence(source_type="chat_message", source_id=b.source_id, quote=b.quote,
                                        timestamp=b.at)
    strictest = min(hard.values()) if hard else None
    soft_min = min(soft.values()) if soft else None

    # ---- destinations ----------------------------------------------------
    dest_cands = _destinations(ex, member_ids, trigger, now)
    top_dest = dest_cands[0].name if dest_cands else None

    # ---- categories ------------------------------------------------------
    best = res.best if res else None
    comp_keys = list(best.components) if best else []
    categories = []
    for o in sorted(M.options, key=lambda o: -M.support(o)):
        if not lx.OPTION_BY_KEY[o].component:
            continue
        vals = [M.get(u, o) for u in member_ids if u not in declined]
        if not vals:
            continue
        sup = [u for u in member_ids if M.get(u, o) > 0.2]
        det = [u for u in member_ids if M.get(u, o) < -0.2]
        role = "core" if best and o in best.core else "optional" if best and o in best.optional else None
        why = f"{len(sup)} supporter(s), {len(det)} against"
        if role:
            why = f"{role} in the recommended bundle; " + why
        ev = [s.evidence() for u in sup[:3] for s in M.evidence.get(u, {}).get(o, [])[:1]]
        categories.append(ScoredOption(option_id=f"cat_{o}", label=o, score=round((sum(vals) / len(vals) + 1) / 2, 3),
                                       supporters=sup, detractors=det, evidence=ev, why=why))
    categories.sort(key=lambda c: (c.label not in comp_keys,
                                   comp_keys.index(c.label) if c.label in comp_keys else 0, -c.score))
    recommended = [c for c in categories if c.label in comp_keys] or categories[:3]

    # ---- activity type, duration ----------------------------------------
    keys = set(comp_keys)
    if "skiing" in keys:
        activity_type = "ski_trip"
    elif "camping" in keys:
        activity_type = "camping_trip"
    elif "cozy_cabin" in keys:
        activity_type = "cabin_trip"
    elif keys & {"road_trip", "hiking", "beach"} or top_dest:
        activity_type = "day_trip" if not keys & OVERNIGHT and not top_dest else "trip"
    else:
        activity_type = comp_keys[0] if comp_keys else "hangout"
    overnight = bool(keys & OVERNIGHT) or activity_type.endswith("trip") and activity_type != "day_trip"
    duration = (DurationSpec(min_nights=1, max_nights=3, preferred_nights=2) if overnight
                else DurationSpec(min_hours=2, max_hours=8))

    # ---- scheduling constraints (public reasons only) --------------------
    tz = _tz(inp)
    sched_constraints, blackout_constraints, member_notes = _scheduling(ex, member_ids, search, tz, names)

    travel = TRAVEL_MINUTES_FROM_BAY_AREA.get(top_dest or "")
    homes = {(p.home_location.region or "").lower() for p in inp.profiles if p.home_location}
    if travel and not (homes and homes <= {"bay area"}):
        travel = None
    if travel:
        notes.append(f"Travel time to {top_dest} ({travel} min each way) is an estimate from the SF Bay Area.")
    sched = SchedulingRequest(
        experience_id=experience_id, group_id=inp.group.group_id,
        participants=[u for u in member_ids if u not in declined], activity_type=activity_type,
        location_hint=top_dest, duration=duration, search_range=search,
        min_participants=max(2, len(member_ids) - len(declined) - 1), travel_minutes_each_way=travel,
        constraints=sched_constraints, preferred_days=["fri", "sat", "sun"] if overnight else [],
    )

    # ---- hard constraints ------------------------------------------------
    hcs: list[HardConstraint] = []
    if strictest is not None:
        who = [u for u, v in hard.items() if v == strictest]
        hcs.append(HardConstraint(constraint_id="con_budget", type="max_budget_per_person", value=f"{strictest:.0f}",
                                  applies_to=who, source=budget_ev.get(who[0])))
    if overnight:
        hcs.append(HardConstraint(constraint_id="con_capacity", type="lodging_capacity",
                                  value=str(len(member_ids) - len(declined))))
    for u in member_ids:
        p = prof.get(u)
        for d in (p.dietary if p else []):
            hcs.append(HardConstraint(constraint_id=stable_id("con", u, "diet", d), type="dietary", value=d, applies_to=[u]))
        for a in (p.accessibility if p else []):
            hcs.append(HardConstraint(constraint_id=stable_id("con", u, "access", a), type="accessibility", value=a,
                                      applies_to=[u]))
    hcs += blackout_constraints

    # ---- member summaries -----------------------------------------------
    summaries = []
    for u in member_ids:
        row = dict(M.U.get(u, {}))
        n = list(member_notes.get(u, []))
        # Budget-sensitive people with only mild interest in an expensive extra are assumed to opt out
        # (so planners don't buy them a lift ticket off a thumbs-up). They can always opt back in.
        if u in ex.budget_sensitive:
            for k, v in list(row.items()):
                opt = lx.OPTION_BY_KEY.get(k)
                if opt and opt.cost_tier >= 0.6 and 0 < v < 0.4:
                    row[k] = 0.05
                    n.append(f"{opt.label}: mild interest but budget-sensitive, assumed opt-in only if they confirm")
        if "skiing" in row:
            row.setdefault("snowboarding", row["skiing"])
        likes = sorted([k for k, v in row.items() if v > 0.3 and k in lx.OPTION_BY_KEY], key=lambda k: -row[k])
        dislikes = sorted([k for k, v in row.items() if v < -0.2 and k in lx.OPTION_BY_KEY], key=lambda k: row[k])
        if u in soft or u in hard:
            n.append(f"budget: soft ${soft[u]:.0f}" if u in soft else "budget:")
            if u in hard:
                n[-1] += f", hard ${hard[u]:.0f}" if u in soft else f" hard ${hard[u]:.0f}"
        n += [f"condition: {c}" for c in conditions_by.get(u, [])]
        summaries.append(MemberPreferenceSummary(user_id=u, top_likes=likes[:6], dislikes=dislikes[:4],
                                                 weights={k: round(v, 3) for k, v in sorted(row.items())},
                                                 budget_hard_max=hard.get(u), notes=n))

    # ---- inclusion + explanation ----------------------------------------
    inclusion = []
    if best:
        for u in member_ids:
            if u in declined:
                inclusion.append(MemberInclusion(user_id=u, satisfaction=0.0,
                                                 how_included=f"{names[u]} said they can't make it; the plan doesn't depend on them."))
                continue
            inclusion.append(MemberInclusion(user_id=u, satisfaction=best.sat(u),
                                             how_included=_how_included(u, names[u], best, M, hard.get(u), strictest,
                                                                        ex.budget_sensitive, member_notes.get(u, []))))
        sats = [i.satisfaction for i in inclusion if i.user_id not in declined]
        mean_sat, min_sat = round(sum(sats) / len(sats), 3), min(sats)
    else:
        for u in member_ids:
            inclusion.append(MemberInclusion(user_id=u, satisfaction=0.5,
                                             how_included=f"{names[u]}: not enough signal yet to tailor the plan."))
        mean_sat = min_sat = 0.5

    forgotten = fg.forgotten_plans(ex, now, top_dest, names)
    history_notes = fg.abandoned_attempts(ex, now)
    explanation = _explain(best, res, M, member_ids, names, top_dest, strictest, hard, history_notes)

    quality_n = sum(1 for s in ex.signals if s.kind != "reaction")
    signal_quality = quality_n / max(1, len(ex.signals))
    conf = cs.confidence(M, res, signal_quality) if res else 0.15
    if len(msgs) < 5:
        conf = min(conf, 0.35)

    # ---- intent ----------------------------------------------------------
    recent = [m for m in ex.messages if m.sent_at >= window_start]
    committed = {m.sender_id for m in recent if m.commit}
    engaged = {m.sender_id for m in recent if m.intent in ("strong", "committed", "tentative")}
    if len(committed) > len(member_ids) / 2:
        strength = "committed"
    elif trigger and lx.classify(trigger.text).intent == "joke" and not committed:
        strength = "joke"
    elif engaged and (committed or any(m.intent == "strong" for m in recent)):
        strength = "strong"
    elif engaged:
        strength = "tentative"
    else:
        strength = "casual"
    actionable = strength in ("strong", "committed") and len(engaged | committed) >= 2 and best is not None
    intent = ExperienceIntent(
        intent_id=stable_id("intent", experience_id), experience_id=experience_id, group_id=inp.group.group_id,
        trigger_message_id=trigger.message_id if trigger else None, raw_text=trigger.text if trigger else "",
        activity_type=activity_type, destination_hint=top_dest, intent_strength=strength,
        confidence=round(min(0.95, 0.4 + 0.1 * len(engaged | committed)), 3) if engaged else 0.3,
        is_actionable=actionable)

    unresolved = _questions(ex, member_ids, names, stances, top_dest, strictest, overnight, prof, declined)

    title_core = best.label().split(" · ")[0] if best else "Group hangout"
    title = f"{top_dest}: {title_core.lower()}" if top_dest else title_core
    if overnight and top_dest:
        title += " weekend"

    llm_name = "Claude via jump_shared.llm" if ex.llm_used else None
    sources = [SourceRef(name="group chat + shared inspiration (input payload)", kind="fixture" if is_sample else "user",
                         is_mock=is_sample),
               SourceRef(name="synapse lexicon + consensus engine", kind="computed")]
    if llm_name:
        sources.append(SourceRef(name=llm_name, kind="llm"))
    if is_sample:
        mode = "mock"
        notes.insert(0, "Sample data: fictional people and illustrative prices.")
    else:
        mode = "mixed" if (ex.llm_used or travel) else "live"
    provenance = Provenance(mode=mode, generated_by=f"synapse@{VERSION}", sources=sources, notes=notes)

    consensus = GroupConsensus(
        experience_id=experience_id,
        method="bundle search: weighted utilitarian + maximin + enthusiasm - dissent + turn-taking fairness",
        recommended_categories=recommended,
        ranked_destinations=[ScoredOption(option_id=stable_id("dest", d.name), label=d.name, score=d.score, why=d.why,
                                          evidence=d.evidence[:3]) for d in dest_cands],
        member_stances=list(stances.values()), inclusion=inclusion, mean_satisfaction=mean_sat,
        min_satisfaction=min_sat, explanation=explanation, priorities=res.priorities if res else cs.normalize_priorities(None),
        confidence=conf)

    brief = ExperienceBrief(
        experience_id=experience_id, group_id=inp.group.group_id, title=title, intent=intent,
        participants=[u for u in member_ids if u not in declined], activity_categories=recommended,
        destination_candidates=dest_cands,
        budget=BudgetBounds(per_person_soft_max=soft_min, per_person_hard_max=strictest, per_member_hard_max=hard),
        preferred_dates=search, duration=duration, hard_constraints=hcs, member_preferences=summaries,
        consensus=consensus, scheduling_request=sched, unresolved_questions=unresolved,
        forgotten_plans=[t for _, t in forgotten], confidence=conf, provenance=provenance)

    return SynapseAnalysis(
        experience_id=experience_id, brief=brief,
        members=[_member_analysis(u, names[u], stances[u], M, best, ex, hard.get(u), soft.get(u), budget_ev.get(u),
                                  member_notes.get(u, [])) for u in member_ids],
        messages=[MessageInsight(message_id=m.message_id, sender_id=raw.sender_id, sent_at=raw.sent_at, text=raw.text,
                                 reactions=[r.emoji for r in raw.reactions],
                                 inspiration=next((f"{i.platform}: {i.caption or i.url}" for i in inp.inspirations
                                                   if i.item_id in raw.inspiration_ids), None),
                                 intent=m.intent, options=m.options, destinations=m.destinations,
                                 is_trigger=bool(trigger and m.message_id == trigger.message_id))
                  for m, raw in zip(ex.messages, msgs)],
        alternatives=_alternatives(res),
        plan_history=history_notes,
        nash_welfare=res.nash if res else 0.0,
        evaluated_bundles=res.evaluated if res else 0, filtered_bundles=res.filtered if res else 0,
        provenance=provenance)


# ---------------------------------------------------------------------------
# pieces
# ---------------------------------------------------------------------------

def _stances(ex: Extraction, member_ids, window_start, msgs):
    by_user = defaultdict(list)
    for m in ex.messages:
        if m.sent_at >= window_start:
            by_user[m.sender_id].append(m)
    reacted = defaultdict(int)
    for m in msgs:
        if m.sent_at >= window_start:
            for r in m.reactions:
                if lx.reaction_value(r.emoji) > 0:
                    reacted[r.user_id] += 1
    out: dict[str, MemberStance] = {}
    conds: dict[str, list[str]] = {}
    for u in member_ids:
        ms = by_user.get(u, [])
        ev = [Evidence(source_type="chat_message", source_id=m.message_id, timestamp=m.sent_at) for m in ms
              if m.intent != "casual" or m.commit or m.decline][:4]
        c = [_public_condition(x) for m in ms for x in m.conditions]
        drives = any(lg.user_id == u and lg.drives for lg in ex.logistics)
        if any(m.decline for m in ms):
            stance = "declined"
        elif any(m.commit for m in ms):
            stance = "interested" if c else "enthusiastic"
        elif any(m.intent == "strong" and m.hype >= 0.3 or m.intent == "strong" and m.options for m in ms):
            stance = "enthusiastic" if not c else "interested"
        elif any(m.down for m in ms) or any(m.intent == "tentative" for m in ms):
            stance = "tentative" if c else "interested"
        elif any(m.intent == "strong" for m in ms) or drives:
            stance = "interested"
        elif ms or reacted[u]:
            stance = "neutral"           # a reaction emoji is never a commitment
        else:
            stance = "unknown"
        out[u] = MemberStance(user_id=u, stance=stance, conditions=c, evidence=ev)
        conds[u] = c
    return out, conds


def _public_condition(text: str) -> str:
    """Conditions travel to other agents: replace private details (course names, exams) with public reasons."""
    if lx.EXAM.search(text):
        return "has an exam coming up" + ("; prefers a shorter trip" if lx.LONG_WEEKEND_LIMIT.search(text) else "")
    if lx.WORK.search(text):
        return "has a work shift"
    return text


def _destinations(ex: Extraction, member_ids, trigger, now) -> list[DestinationCandidate]:
    rows = defaultdict(list)
    for dest, uid, sid, at, stype, quote in ex.destination_mentions:
        rows[dest].append((uid, sid, at, stype, quote))
    if not rows:
        return []
    max_mentions = max(len(v) for v in rows.values())
    strong_ids = {m.message_id for m in ex.messages if m.intent in ("strong", "committed")}
    out = []
    for dest, r in rows.items():
        people = {x[0] for x in r if x[0] in member_ids}
        recent = [x for x in r if (now - x[2]) <= timedelta(days=30)]
        trig = bool(trigger and any(x[1] == trigger.message_id for x in r))
        strong = sum(1 for x in r if x[1] in strong_ids)
        score = (0.30 * len(people) / max(1, len(member_ids)) + 0.20 * len(r) / max_mentions
                 + 0.25 * min(1.0, len(recent) / 3) + 0.15 * (1.0 if trig else 0.0) + 0.10 * min(1.0, strong / 2))
        insp = sum(1 for x in r if x[3] == "inspiration")
        why = (f"{len(r)} mentions from {len(people)} people ({insp} shared posts), {len(recent)} in the last 30 days"
               + ("; named in the message that restarted planning" if trig else ""))
        ev = [Evidence(source_type=x[3], source_id=x[1], quote=x[4], timestamp=x[2])
              for x in sorted(r, key=lambda x: x[2], reverse=True)[:5]]
        region = lx.DESTINATIONS.get(dest, (None,))[0]
        out.append(DestinationCandidate(name=dest, region=region, score=round(min(1.0, score), 3), why=why, evidence=ev))
    out.sort(key=lambda d: (-d.score, d.name))
    return out


def _scheduling(ex: Extraction, member_ids, search: DateRange, tz: ZoneInfo, names):
    sc: list[SchedulingConstraint] = []
    hc: list[HardConstraint] = []
    notes: dict[str, list[str]] = defaultdict(list)
    seen = set()
    for b in ex.blockers:
        u, bl = b.user_id, b.blocker
        if u not in member_ids:
            continue
        if bl.kind == "exam" and bl.on_date:
            key = (u, "exam", bl.on_date)
            if key in seen:
                continue
            seen.add(key)
            d = bl.on_date
            sc.append(SchedulingConstraint(constraint_id=stable_id("sc", u, "exam", d.isoformat()), user_id=u,
                                           kind="deadline", start=datetime.combine(d, time(8, 0), tz),
                                           end=datetime.combine(d, time(18, 0), tz), hard=True, public_reason="exam"))
            sc.append(SchedulingConstraint(constraint_id=stable_id("sc", u, "study", d.isoformat()), user_id=u,
                                           kind="protected", start=datetime.combine(d - timedelta(days=1), time(9, 0), tz),
                                           end=datetime.combine(d - timedelta(days=1), time(23, 0), tz), hard=False,
                                           public_reason="study time before an exam"))
            hc.append(HardConstraint(constraint_id=stable_id("con", u, "exam", d.isoformat()), type="date_blackout",
                                     value=d.isoformat(), applies_to=[u],
                                     source=Evidence(source_type="chat_message", source_id=b.source_id)))
            notes[u].append(f"exam on {d.strftime('%b %-d')} (study time protected the day before)")
            if bl.soft_note:
                sc.append(SchedulingConstraint(constraint_id=stable_id("sc", u, "away", d.isoformat()), user_id=u,
                                               kind="preference", start=datetime.combine(d - timedelta(days=3), time(0, 0), tz),
                                               end=datetime.combine(d, time(0, 0), tz), hard=False,
                                               public_reason="prefers a shorter trip before an exam"))
                notes[u].append(bl.soft_note)
        elif bl.kind == "work" and bl.weekday is not None:
            key = (u, "work", bl.weekday)
            if key in seen:
                continue
            seen.add(key)
            until = bl.until or time(17, 0)
            for d in lx.next_weekdays(bl.weekday, search.start, search.end):
                sc.append(SchedulingConstraint(constraint_id=stable_id("sc", u, "work", d.isoformat()), user_id=u,
                                               kind="busy", start=datetime.combine(d, time(8, 0), tz),
                                               end=datetime.combine(d, until, tz), hard=True, public_reason="work shift"))
            day = ["Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays"][bl.weekday]
            notes[u].append(f"works {day} until {until.strftime('%-I:%M %p').replace(':00', '')}")
        elif bl.on_date:
            sc.append(SchedulingConstraint(constraint_id=stable_id("sc", u, bl.kind, bl.on_date.isoformat()), user_id=u,
                                           kind="busy", start=datetime.combine(bl.on_date, time(0, 0), tz),
                                           end=datetime.combine(bl.on_date, time(23, 59), tz), hard=True,
                                           public_reason=bl.public_reason))
    for lg in ex.logistics:
        if lg.user_id in member_ids:
            if lg.drives:
                notes[lg.user_id].append(f"can drive ({lg.seats} seats)" if lg.seats else "can drive")
            elif lg.seats:
                notes[lg.user_id].append(f"car fits {lg.seats}")
    return sc, hc, notes


def _how_included(u, name, best: cs.Bundle, M: ut.UtilityMatrix, hard, strictest, sensitive, notes) -> str:
    lab = lambda k: lx.OPTION_BY_KEY[k].label  # noqa: E731
    liked_core = [c for c in best.core if M.get(u, c) > 0.3]
    liked_opt = [o for o in best.optional if M.get(u, o) > 0.3]
    disliked_opt = [o for o in best.optional if M.get(u, o) < -0.2]
    parts = []
    if liked_core:
        parts.append(f"gets {_fmt_list([lab(c) for c in liked_core])} as the core of the trip")
    if liked_opt:
        parts.append(f"{_fmt_list([lab(o) for o in liked_opt])} {'is' if len(liked_opt) == 1 else 'are'} built in as "
                     f"{'an option' if len(liked_opt) == 1 else 'options'} for them")
    if disliked_opt:
        parts.append(f"{_fmt_list([lab(o) for o in disliked_opt])} stays optional so they can skip it")
    if u in sensitive and hard:
        parts.append(f"everything is planned under their ${hard:.0f} hard cap" if hard == strictest
                     else f"the plan stays under ${hard:.0f}")
    if any("exam" in n for n in notes):
        parts.append("their exam is forwarded to scheduling so study time is protected")
    if any(n.startswith("works") for n in notes):
        parts.append("their work shift is passed on so departure waits for them")
    if not parts:
        top = max(best.components, key=lambda k: M.get(u, k))
        parts.append(f"no strong preferences yet; {lab(top)} is the closest match and nothing in the plan is something they dislike")
    s = f"{name}: " + "; ".join(parts) + f" (satisfaction {best.sat(u):.2f})."
    return s[0].upper() + s[1:]


def _explain(best, res, M, member_ids, names, top_dest, strictest, hard, history_notes) -> str:
    if not best:
        return "Not enough signal yet to recommend a plan. Share a few more messages or links about what you want to do."
    lab = lambda k: lx.OPTION_BY_KEY[k].label  # noqa: E731
    bits = []
    core_sup = {c: [names[u] for u in member_ids if M.get(u, c) > 0.3] for c in best.core}
    bits.append("The core is " + _fmt_list([f"{lab(c)} ({len(v)} of {len(member_ids)} people want it)"
                                            for c, v in core_sup.items()]) + ".")
    for o in best.optional:
        sup = [names[u] for u in member_ids if M.get(u, o) > 0.3]
        det = [names[u] for u in member_ids if M.get(u, o) < -0.2]
        s = f"{lab(o).capitalize()} is optional: {_fmt_list(sup)} want{'s' if len(sup) == 1 else ''} it"
        if det:
            s += f", while {_fmt_list(det)} would rather not, so nobody is forced into it"
        bits.append(s + ".")
    us = list(best.member_u.values())
    bits.append(f"Average satisfaction {sum((u + 1) / 2 for u in us) / len(us):.2f}, lowest {min((u + 1) / 2 for u in us):.2f}; "
                f"{res.evaluated} bundles evaluated, {res.filtered} ruled out (a strong dislike forced on "
                f"someone, a core almost nobody wants, or an option nobody wants).")
    if strictest:
        who = _fmt_list([names[u] for u, v in hard.items() if v == strictest])
        bits.append(f"Budget is capped at ${strictest:.0f} per person because of {who}'s hard limit.")
    if top_dest:
        bits.append(f"{top_dest} is the destination the group keeps coming back to.")
    if res.owed and res.recent_choosers:
        bits.append(f"Turn-taking: {_fmt_list([names[u] for u in res.recent_choosers if u in names])} picked recent "
                    f"plans, so quieter or overdue preferences get a small boost.")
    bits += history_notes[:1]
    return " ".join(bits)


def _questions(ex, member_ids, names, stances, top_dest, strictest, overnight, prof, declined) -> list[str]:
    qs = []
    going = len(member_ids) - len(declined)
    seats = [(lg.user_id, lg.seats) for lg in ex.logistics if lg.seats]
    seats += [(p.user_id, p.car_seats) for p in prof.values() if p.has_car and p.car_seats
              and all(p.user_id != s[0] for s in seats)]
    total = sum(s for _, s in seats)
    if seats and total < going:
        drivers = _fmt_list([f"{names.get(u, u)}'s car fits {s}" for u, s in seats])
        qs.append(f"{drivers}, but {going} people are going: who can drive a second car, or should we price a rental?")
    elif not seats and overnight:
        qs.append("Who can drive, and how many seats do we have?")
    if not top_dest:
        qs.append("Where should we go? Nobody has named a destination yet.")
    if strictest is None:
        qs.append("What's everyone's budget? Nobody has shared a number yet.")
    quiet = [names[u] for u, s in stances.items() if s.stance in ("unknown", "neutral")]
    if quiet:
        qs.append(f"We haven't heard a clear yes or no from {_fmt_list(quiet)} recently: are they in?")
    if not any(m.timing for m in ex.messages) and not ex.blockers:
        qs.append("When works? No dates or timing came up in the chat.")
    return qs


def _member_analysis(u, name, stance: MemberStance, M: ut.UtilityMatrix, best, ex: Extraction, hard, soft, bev, notes):
    chips = []
    for o, val in sorted(M.U.get(u, {}).items(), key=lambda kv: -abs(kv[1])):
        if abs(val) < 0.2:
            continue
        ev = [s.evidence() for s in sorted(M.evidence.get(u, {}).get(o, []), key=lambda s: -s.weight)[:3]]
        chips.append(SignalChip(key=o, label=lx.OPTION_BY_KEY[o].label, value=round(val, 3), kind="preference",
                                corrected=o in M.corrected.get(u, set()), evidence=ev))
    if hard or soft:
        label = (f"budget ${soft:.0f} soft / ${hard:.0f} hard" if hard and soft else
                 f"budget hard ${hard:.0f}" if hard else f"budget ~${soft:.0f}")
        chips.append(SignalChip(key="budget", label=label, value=hard or soft, kind="budget",
                                evidence=[bev] if bev else []))
    for b in ex.blockers:
        if b.user_id == u:
            bl = b.blocker
            lab = (f"{bl.public_reason} {bl.on_date.strftime('%-m/%-d')}" if bl.on_date else
                   f"{bl.public_reason} {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][bl.weekday]}s"
                   if bl.weekday is not None else bl.public_reason)
            chips.append(SignalChip(key=f"blocker_{b.source_id}", label=lab, value=0, kind="blocker",
                                    evidence=[Evidence(source_type="chat_message", source_id=b.source_id)]))
    for lg in ex.logistics:
        if lg.user_id == u:
            chips.append(SignalChip(key=f"logistics_{lg.source_id}",
                                    label=f"can drive · {lg.seats} seats" if lg.drives and lg.seats else
                                    "can drive" if lg.drives else f"car fits {lg.seats}",
                                    value=lg.seats or 0, kind="logistics",
                                    evidence=[Evidence(source_type="chat_message", source_id=lg.source_id, quote=lg.quote)]))
    return MemberAnalysis(user_id=u, display_name=name, stance=stance.stance, conditions=stance.conditions,
                          messages=M.n_messages.get(u, 0), satisfaction=best.sat(u) if best and u in best.member_u else 0,
                          chips=chips)


def _alternatives(res) -> list[BundleOption]:
    if not res:
        return []
    out, seen = [], set()
    for b in res.ranked:
        key = frozenset(b.core)
        if key in seen:
            continue
        seen.add(key)
        sats = [(u + 1) / 2 for u in b.member_u.values()]
        out.append(BundleOption(label=b.label(), core=list(b.core), optional=list(b.optional), score=round(b.score, 4),
                                mean_satisfaction=round(sum(sats) / len(sats), 3), min_satisfaction=round(min(sats), 3)))
        if len(out) == 4:
            break
    return out


def build(inp: SynapseInput, is_sample: bool = False, use_llm: bool = True) -> ExperienceBrief:
    return analyze(inp, is_sample=is_sample, use_llm=use_llm).brief
