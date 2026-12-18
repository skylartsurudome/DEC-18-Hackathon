"""Turn a real BAND group chat into a Jump plan.

Pure function, no BAND dependency, so it is testable offline:

    reply = plan_from_chat([{"sender_name": "Maya", "content": "we should go to tahoe"}, ...])

Pipeline: chat -> Synapse (consensus) -> Ordinal (windows) -> Atlas (3 options).
Mode JUMP_BAND_USE_AGENTS=true calls the running Jump uAgents over their REST endpoints
(so every hop is a real agent call); otherwise the agents' engines run in-process.
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared"))
for _a in ("synapse", "ordinal", "atlas"):
    sys.path.insert(0, str(ROOT / "agents" / _a / "src"))

from jump_shared import fixtures as fx  # noqa: E402
from jump_shared.contracts import (  # noqa: E402
    AtlasInput, AtlasPlan, DateRange, ExperienceBrief, GroupChatMessage, GroupMember, GroupProfile,
    SchedulingResult, SynapseInput,
)
from jump_shared.ids import stable_id  # noqa: E402

_LINE = re.compile(r"^([A-Z][\w .'-]{0,30}):\s+(.+)$")
AGENT_PORTS = {"synapse": 8101, "ordinal": 8102, "atlas": 8103}


def _uid(name: str) -> str:
    return "usr_" + (re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "anon")


def build_synapse_input(history: Iterable[dict[str, Any]], room_id: str, today: date | None = None) -> SynapseInput:
    """Map BAND history dicts (role, content, sender_name, sender_type, message_type) to Jump contracts."""
    msgs, members = [], {}
    now = datetime.now(timezone.utc)
    rows = []
    for h in history:
        content = (h.get("content") or "").strip()
        if not content or h.get("message_type", "text") not in ("text", "message", None) \
                or (h.get("sender_type") or "").lower() == "agent":
            continue
        # A pasted chat log ("Maya: ...\nSam: ...") becomes one message per line and speaker.
        pasted = [m for m in (_LINE.match(line.strip()) for line in content.splitlines()) if m]
        if len(pasted) >= 2:
            first = content.splitlines()[0].strip()
            if not _LINE.match(first):
                rows.append({**h, "content": re.sub(r"@\S+\s*", "", first)})
            rows += [{"sender_name": m.group(1), "content": m.group(2), "sender_type": "user"} for m in pasted]
        else:
            rows.append(h)
    group_id = stable_id("group", room_id)
    for i, h in enumerate(rows):
        name = h.get("sender_name") or h.get("role") or "Someone"
        uid = _uid(name)
        members.setdefault(uid, GroupMember(user_id=uid, display_name=name))
        msgs.append(GroupChatMessage(message_id=f"band_{i:04d}", group_id=group_id, sender_id=uid,
                                     sent_at=now - timedelta(minutes=len(rows) - i), text=h["content"].strip()))
    if not members:
        members["usr_you"] = GroupMember(user_id="usr_you", display_name="You")
    today = today or date.today()
    return SynapseInput(
        experience_id=stable_id("experience", room_id, len(msgs)),
        group=GroupProfile(group_id=group_id, name="BAND room", members=list(members.values())),
        messages=msgs,
        trigger_message_id=msgs[-1].message_id if msgs else None,
        search_range=DateRange(start=today + timedelta(days=3), end=today + timedelta(days=24)),
    )


def _call(agent: str, contract: str, payload: Any, out_cls):
    import httpx

    body = {"request_id": stable_id("request", agent, contract), "contract": contract,
            "payload": json.loads(payload.model_dump_json())}
    r = httpx.post(f"http://127.0.0.1:{AGENT_PORTS[agent]}/{agent}/run", json=body, timeout=120)
    r.raise_for_status()
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"{agent}: {data.get('error')}")
    return out_cls.model_validate(data["payload"])


def run_pipeline(syn_in: SynapseInput) -> tuple[ExperienceBrief, SchedulingResult, AtlasPlan]:
    use_agents = os.getenv("JUMP_BAND_USE_AGENTS", "false").lower() in ("1", "true", "yes")
    if use_agents:
        brief = _call("synapse", "SynapseInput", syn_in, ExperienceBrief)
        sched = _call("ordinal", "SchedulingRequest", brief.scheduling_request, SchedulingResult)
        plan = _call("atlas", "AtlasInput", AtlasInput(brief=brief, schedule=sched), AtlasPlan)
        return brief, sched, plan
    from jump_atlas import core as atlas
    from jump_ordinal import core as ordinal
    from jump_synapse import core as synapse
    from jump_shared.contracts import OrdinalInput

    brief = synapse.run(syn_in)
    # Real BAND members have no connected calendars yet: Ordinal sees no conflicts (stated in the reply).
    sched = ordinal.run(OrdinalInput(request=brief.scheduling_request))
    plan = atlas.run(AtlasInput(brief=brief, schedule=sched), fx.catalog())
    return brief, sched, plan


def format_reply(brief: ExperienceBrief, sched: SchedulingResult, plan: AtlasPlan) -> str:
    lines = [f"**{brief.title}**: here's how this makes it out of the group chat."]
    if brief.activity_categories:
        lines.append("What the group wants: " + ", ".join(c.label.replace("_", " ") for c in brief.activity_categories))
    if brief.budget.per_person_hard_max:
        lines.append(f"Budget cap: ${brief.budget.per_person_hard_max:.0f}/person")
    if sched.windows:
        w = sched.windows[0]
        lines.append(f"Best window: {w.start:%a %b %d %I:%M %p} -> {w.end:%a %b %d %I:%M %p} "
                     f"({len(w.participants_available)} available)")
    s = plan.simulation
    lines.append(f"Atlas evaluated {s.generated} trip configurations ({s.feasible} feasible).")
    for r in plan.recommendations:
        c = r.candidate
        stay = c.accommodation.name if c.accommodation else c.destination.name
        lines.append(f"- **{r.label.replace('_', ' ').title()}**: {stay}, ${c.expenses.per_person:.0f}/person avg")
    if not plan.recommendations:
        lines.append("No option fits everyone's constraints yet. Tell me what can flex (dates, budget, group size).")
    lines.append("Reply 'I'm in' to commit. _Sample catalog prices; no calendars connected yet._")
    return "\n".join(lines)


def plan_from_chat(history: Iterable[dict[str, Any]], room_id: str = "local") -> str:
    syn_in = build_synapse_input(history, room_id)
    return format_reply(*run_pipeline(syn_in))
