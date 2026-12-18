"""Atlas core: the entry points used by agent.py, the REST API and tests.

``run`` is the engine. It currently delegates to ``baseline.run``; replace that
with the full engine while keeping the signature and the output contract.
"""

from __future__ import annotations

import json

from jump_shared import fixtures as fx
from jump_shared.contracts import AtlasInput, AtlasPlan

from .baseline import run as _baseline_run


def run(inp: AtlasInput, catalog: dict | None = None) -> AtlasPlan:
    """Plan an experience. Catalog precedence: explicit arg > inp.options_catalog > shared sample catalog."""
    if catalog is None:
        catalog = inp.options_catalog if inp.options_catalog is not None else fx.catalog()
    return _baseline_run(inp, catalog)


def run_payload(payload: dict) -> AtlasPlan:
    inp = AtlasInput.model_validate(payload)
    return run(inp)


def demo_input() -> AtlasInput:
    """The shared Tahoe sample input (fictional people, illustrative prices)."""
    return AtlasInput(brief=_demo_brief())


def _demo_brief():
    """Load the example ExperienceBrief produced by Synapse (shared/events)."""
    import json
    from jump_shared.config import SHARED_DIR
    from jump_shared.contracts import ExperienceBrief
    path = SHARED_DIR / "events" / "03_synapse_to_atlas.ExperienceBrief.json"
    return ExperienceBrief.model_validate(json.loads(path.read_text()))


def summarize(result: AtlasPlan) -> str:
    p = result
    s = p.simulation
    lines = [f"Evaluated {s.generated} configurations: {s.rejected} rejected, {s.feasible} feasible, {s.shortlisted} shortlisted."]
    for r in p.recommendations:
        c = r.candidate
        lines.append(f"**{r.label.replace('_', ' ').title()}**: {c.accommodation.name if c.accommodation else c.destination.name}, "
                     f"{c.start:%a %b %d} -> {c.end:%a %b %d}, ${c.expenses.per_person:.0f}/person avg. {r.why_selected}")
        lines += [f"  - {x}" for x in r.computed_comparisons]
    if result.provenance.mode != "live":
        lines.append(f"_Data mode: {result.provenance.mode} ({'; '.join(result.provenance.notes) or 'sample data'})_")
    return "\n".join(lines)


async def handle_chat(text: str) -> str:
    """ASI:One chat entry point.

    * a JSON object matching AtlasInput -> run on it
    * anything else -> run the labeled Tahoe sample so people see value in 30 seconds
    """
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            result = run_payload(json.loads(stripped))
            return summarize(result)
        except Exception as exc:  # validation errors become a helpful reply
            return f"I couldn't read that as AtlasInput: {str(exc)[:400]}"
    inp = demo_input()
    result = run(inp)
    return "Here's what I do, on a sample friend group (fictional data):\n\n" + summarize(result) + (
        "\n\nSend me a AtlasInput JSON object to run on your own data.")
