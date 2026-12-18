"""Nostalgia core: the entry points used by agent.py, the REST API and tests.

``run`` is the engine. It currently delegates to ``baseline.run``; replace that
with the full engine while keeping the signature and the output contract.
"""

from __future__ import annotations

import json

from jump_shared import fixtures as fx
from jump_shared.contracts import NostalgiaInput, ExperienceRecap

from .baseline import run as _baseline_run


def run(inp: NostalgiaInput, *args, **kwargs) -> ExperienceRecap:
    return _baseline_run(inp, *args, **kwargs)


def run_payload(payload: dict) -> ExperienceRecap:
    inp = NostalgiaInput.model_validate(payload)
    return run(inp)


def demo_input() -> NostalgiaInput:
    """The shared Tahoe sample input (fictional people, illustrative prices)."""
    return NostalgiaInput(memory=fx.completed_trip())


def summarize(result: ExperienceRecap) -> str:
    r = result
    lines = [f"**{r.title}**: {len(r.slides)} slides (private preview)"]
    for s in r.slides:
        lines.append(f"{s.order + 1}. [{s.kind}] {s.title}" + (f": {s.subtitle}" if s.subtitle else ""))
    if result.provenance.mode != "live":
        lines.append(f"_Data mode: {result.provenance.mode} ({'; '.join(result.provenance.notes) or 'sample data'})_")
    return "\n".join(lines)


async def handle_chat(text: str) -> str:
    """ASI:One chat entry point.

    * a JSON object matching NostalgiaInput -> run on it
    * anything else -> run the labeled Tahoe sample so people see value in 30 seconds
    """
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            result = run_payload(json.loads(stripped))
            return summarize(result)
        except Exception as exc:  # validation errors become a helpful reply
            return f"I couldn't read that as NostalgiaInput: {str(exc)[:400]}"
    inp = demo_input()
    result = run(inp)
    return "Here's what I do, on a sample friend group (fictional data):\n\n" + summarize(result) + (
        "\n\nSend me a NostalgiaInput JSON object to run on your own data.")
