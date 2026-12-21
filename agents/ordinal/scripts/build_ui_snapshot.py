#!/usr/bin/env python3
"""Record a real in-process Ordinal run for the /ordinal demo's offline fallback (labeled "recorded" in the UI).

    python agents/ordinal/scripts/build_ui_snapshot.py

Same inputs the page sends live: the sample SchedulingRequest and an empty insights request.
"""

from __future__ import annotations

import json
from pathlib import Path

from jump_shared.contracts import SchedulingRequest, to_payload
from jump_ordinal import core, engine

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "frontend" / "src" / "components" / "ordinal" / "snapshot.json"


def main() -> None:
    old = json.loads(OUT.read_text())
    request = SchedulingRequest.model_validate(old["request"])
    inp, notes = core.input_for_request(request)
    result = engine.solve_sync(inp, extra_notes=notes)
    insights = core.insights_contract({})
    snap = {
        "_note": "Recorded in-process run of the Ordinal engine on the fictional Tahoe sample; shown only when the "
                 "backend is offline.",
        "request": to_payload(request),
        "result": to_payload(result),
        "insights": to_payload(insights),
    }
    OUT.write_text(json.dumps(snap, indent=1) + "\n")
    print(f"wrote {OUT} ({len(result.windows)} windows, {len(result.negotiation_log)} negotiation steps)")


if __name__ == "__main__":
    main()
