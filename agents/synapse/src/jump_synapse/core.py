"""Synapse core: the entry points used by agent.py, the REST API and tests.

``run`` is the engine. It currently delegates to ``baseline.run``; replace that
with the full engine while keeping the signature and the output contract.
"""

from __future__ import annotations

import json

from jump_shared import fixtures as fx
from jump_shared.contracts import SynapseInput, ExperienceBrief

from .baseline import run as _baseline_run


def run(inp: SynapseInput, *args, **kwargs) -> ExperienceBrief:
    return _baseline_run(inp, *args, **kwargs)


def run_payload(payload: dict) -> ExperienceBrief:
    inp = SynapseInput.model_validate(payload)
    return run(inp)


def demo_input() -> SynapseInput:
    """The shared Tahoe sample input (fictional people, illustrative prices)."""
    return SynapseInput(experience_id=fx.EXPERIENCE_ID, group=fx.group(), profiles=fx.profiles(),
                        messages=fx.messages(), inspirations=fx.inspirations(), trigger_message_id="msg_025")


def summarize(result: ExperienceBrief) -> str:
    b = result
    lines = [f"**{b.title}** (confidence {b.confidence:.0%})",
             "Group wants: " + ", ".join(f"{c.label} ({c.score:.2f})" for c in b.activity_categories),
             "Top destination: " + (b.destination_candidates[0].name if b.destination_candidates else "undecided"),
             f"Budget hard cap per person: ${b.budget.per_person_hard_max or 0:.0f}",
             f"Consensus: mean satisfaction {b.consensus.mean_satisfaction:.2f}, lowest {b.consensus.min_satisfaction:.2f}"]
    lines += [f"- {i.how_included}" for i in b.consensus.inclusion]
    if b.forgotten_plans:
        lines.append("Forgotten plans: " + "; ".join(b.forgotten_plans))
    if result.provenance.mode != "live":
        lines.append(f"_Data mode: {result.provenance.mode} ({'; '.join(result.provenance.notes) or 'sample data'})_")
    return "\n".join(lines)


async def handle_chat(text: str) -> str:
    """ASI:One chat entry point.

    * a JSON object matching SynapseInput -> run on it
    * anything else -> run the labeled Tahoe sample so people see value in 30 seconds
    """
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            result = run_payload(json.loads(stripped))
            return summarize(result)
        except Exception as exc:  # validation errors become a helpful reply
            return f"I couldn't read that as SynapseInput: {str(exc)[:400]}"
    inp = demo_input()
    result = run(inp)
    return "Here's what I do, on a sample friend group (fictional data):\n\n" + summarize(result) + (
        "\n\nSend me a SynapseInput JSON object to run on your own data.")
