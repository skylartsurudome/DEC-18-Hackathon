"""Synapse core: the entry points used by agent.py, the REST API, the conductor and tests.

    run(inp: SynapseInput) -> ExperienceBrief          (the engine; deterministic without API keys)
    run_payload(payload: dict) -> ExperienceBrief
    analyze_payload(payload: dict) -> SynapseAnalysis  (brief + per-person signals for the UI)
    demo_input() -> SynapseInput                       (the shared Tahoe sample)
    summarize(brief) -> str                            (chat-sized markdown)
    handle_chat(text) -> str                           (ASI:One / Agent Chat Protocol)
"""

from __future__ import annotations

import json
from typing import Any, Optional

from jump_shared import fixtures as fx
from jump_shared.contracts import (
    DateRange, ExperienceBrief, ExperienceFeedback, GroupProfile, Preference, SynapseInput, UserProfile,
)

from . import lexicon as lx
from . import profiles as pf
from .brief import SynapseAnalysis, analyze
from .connectors import enrich_inspirations
from .parsing import looks_like_chat, parse_chat

CHAT_LIMIT = 3500


def _is_sample(inp: SynapseInput) -> bool:
    return inp.group.group_id == fx.GROUP_ID


def _prepare(inp: SynapseInput) -> tuple[SynapseInput, list[str]]:
    items, notes = enrich_inspirations(inp.inspirations)
    if items is not inp.inspirations:
        inp = inp.model_copy(update={"inspirations": items})
    return inp, notes


def run(inp: SynapseInput) -> ExperienceBrief:
    return run_analysis(inp).brief


def run_analysis(inp: SynapseInput) -> SynapseAnalysis:
    inp, notes = _prepare(inp)
    res = analyze(inp, is_sample=_is_sample(inp))
    if notes:
        res.brief.provenance.notes.extend(notes)
    return res


def run_payload(payload: dict) -> ExperienceBrief:
    return run(SynapseInput.model_validate(payload))


def analyze_payload(payload: dict) -> SynapseAnalysis:
    """UI contract 'SynapseAnalyze'. Payload keys (all optional):

    input: SynapseInput (default: the Tahoe sample) · chat_text: pasted chat (replaces messages)
    priorities: {majority, fairness, enthusiasm, dissent, history}
    corrections: [{user_id, value, sentiment, strength?}]   (user edits; override inference)
    """
    payload = payload or {}
    if payload.get("chat_text"):
        group, msgs = parse_chat(str(payload["chat_text"]), payload.get("group_name") or "pasted group chat")
        inp = SynapseInput(group=group, messages=msgs)
    elif payload.get("input"):
        inp = SynapseInput.model_validate(payload["input"])
    else:
        inp = demo_input()
    if payload.get("priorities"):
        inp = inp.model_copy(update={"priorities": {k: float(v) for k, v in payload["priorities"].items()}})
    corr = [pf.correction(c["user_id"], c["value"], float(c.get("sentiment", 0)), float(c.get("strength", 0.9)))
            for c in payload.get("corrections") or [] if c.get("user_id") and c.get("value")]
    if corr:
        inp = inp.model_copy(update={"profiles": pf.merge(inp.profiles, corr)})
    return run_analysis(inp)


def apply_feedback(profiles: list[UserProfile], fb: ExperienceFeedback) -> list[UserProfile]:
    return pf.merge(profiles, pf.from_feedback(fb))


def demo_input() -> SynapseInput:
    """The shared Tahoe sample input (fictional people, illustrative prices)."""
    return SynapseInput(experience_id=fx.EXPERIENCE_ID, group=fx.group(), profiles=fx.profiles(),
                        messages=fx.messages(), inspirations=fx.inspirations(), trigger_message_id="msg_025")


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

def summarize(result: ExperienceBrief, names: Optional[dict[str, str]] = None) -> str:
    b = result
    c = b.consensus
    names = names or {}
    nm = lambda u: names.get(u, u.removeprefix("usr_").title())  # noqa: E731
    bundle = " · ".join(
        ("**" + lx.OPTION_BY_KEY[o.label].label + "**") if o.why and o.why.startswith("core")
        else ("optional " + lx.OPTION_BY_KEY[o.label].label if o.label in lx.OPTION_BY_KEY else o.label)
        for o in b.activity_categories if o.label in lx.OPTION_BY_KEY)
    lines = [f"### {b.title}",
             f"{bundle}" if bundle else "",
             f"Satisfaction: average **{c.mean_satisfaction:.2f}**, lowest **{c.min_satisfaction:.2f}** · "
             f"confidence {b.confidence:.0%} · intent: {b.intent.intent_strength}"]
    if b.destination_candidates:
        lines.append("Destinations: " + ", ".join(f"{d.name} ({d.score:.2f})" for d in b.destination_candidates[:3]))
    if b.budget.per_person_hard_max:
        soft = f"soft ${b.budget.per_person_soft_max:.0f}, " if b.budget.per_person_soft_max else ""
        lines.append(f"Budget: {soft}hard cap **${b.budget.per_person_hard_max:.0f}**/person")
    lines.append("\n**How everyone is included**")
    lines += [f"- {i.how_included}" for i in c.inclusion]
    if b.scheduling_request and b.scheduling_request.constraints:
        reasons = sorted({f"{nm(x.user_id)}: {x.public_reason}" for x in b.scheduling_request.constraints if x.user_id})
        lines.append("\n**Sent to scheduling (public reasons only):** " + "; ".join(reasons))
    if b.forgotten_plans:
        lines.append("\n**Forgotten plans:** " + " ".join(b.forgotten_plans))
    if b.unresolved_questions:
        lines.append("\n**Open questions:**")
        lines += [f"- {q}" for q in b.unresolved_questions[:4]]
    if b.provenance.mode != "live":
        lines.append(f"\n_Data mode: {b.provenance.mode}. {b.provenance.notes[0] if b.provenance.notes else ''}_")
    text = "\n".join(ln for ln in lines if ln is not None)
    if len(text) > CHAT_LIMIT - 300:
        text = text[: CHAT_LIMIT - 320].rsplit("\n", 1)[0] + "\n…"
    return text


HOW_TO = ("\n\n**Use your own chat:** paste it as `Name: message` lines (WhatsApp/iMessage exports work), "
          "or send a `SynapseInput` JSON object. Add `fairness` or `majority` to tilt the priorities.")


def _priorities_from_text(text: str) -> dict[str, float]:
    low = text.lower()
    if "fair" in low:
        return {"fairness": 0.6, "majority": 0.25}
    if "majority" in low or "popular" in low:
        return {"majority": 0.7, "fairness": 0.1}
    if "hype" in low or "enthusias" in low:
        return {"enthusiasm": 0.4}
    return {}


async def handle_chat(text: str) -> str:
    """ASI:One chat entry point.

    * a JSON object matching SynapseInput -> run on it
    * a pasted chat log ("Name: message" lines) -> run on it
    * anything else -> the labeled Tahoe sample + how to send your own data
    """
    stripped = (text or "").strip()
    pri = _priorities_from_text(stripped)
    try:
        if stripped.startswith("{"):
            try:
                data: Any = json.loads(stripped)
            except json.JSONDecodeError as exc:
                return f"That looks like JSON but I couldn't parse it ({exc.msg} at line {exc.lineno})." + HOW_TO
            if "group" not in data:
                return ("I need a `SynapseInput` object: at least `group` ({group_id, name, members}) and "
                        "`messages` ([{message_id, group_id, sender_id, sent_at, text}])." + HOW_TO)
            try:
                inp = SynapseInput.model_validate(data)
            except Exception as exc:
                first = str(exc).splitlines()
                return "That JSON didn't match `SynapseInput`: " + " ".join(first[:3])[:300] + HOW_TO
            res = run_analysis(inp)
            return summarize(res.brief, {m.user_id: m.display_name for m in res.members})
        if looks_like_chat(stripped):
            group, msgs = parse_chat(stripped)
            res = run_analysis(SynapseInput(group=group, messages=msgs, priorities=pri))
            names = {m.user_id: m.display_name for m in group.members}
            head = f"Read {len(msgs)} messages from {len(group.members)} people. Here's what the group actually wants:\n\n"
            return head + summarize(res.brief, names)
        inp = demo_input()
        if pri:
            inp = inp.model_copy(update={"priorities": pri})
        res = run_analysis(inp)
        names = {m.user_id: m.display_name.split()[0] for m in inp.group.members}
        head = ("Here's Synapse on a sample friend group (fictional people, 35 messages, 7 shared TikToks/links)"
                + (f" with priorities tilted toward {', '.join(pri)}" if pri else "") + ":\n\n")
        return head + summarize(res.brief, names) + HOW_TO
    except Exception as exc:  # never a stack trace in chat
        return f"Synapse couldn't process that ({type(exc).__name__})." + HOW_TO


__all__ = ["run", "run_payload", "run_analysis", "analyze_payload", "apply_feedback", "demo_input", "summarize",
           "handle_chat", "SynapseAnalysis", "DateRange", "GroupProfile", "Preference"]
