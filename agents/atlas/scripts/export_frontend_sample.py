#!/usr/bin/env python3
"""Record a REAL Atlas run for the /atlas page's offline fallback (labeled "recorded run" in the UI).

    python agents/atlas/scripts/export_frontend_sample.py

Writes frontend/src/app/demo/atlas/recorded-run.json: the plan (without the 11k-row scores list), compact scatter
points from the same run, and an EventProposal for the event card. Nothing here is invented.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "src"), str(ROOT / "shared")]
os.environ.setdefault("ATLAS_OFFLINE", "1")   # reproducible: catalog weather + fixed storm priors

from jump_shared.contracts import to_payload  # noqa: E402
from jump_atlas import commit, core  # noqa: E402
from jump_atlas.compact import compact_plan  # noqa: E402


def main() -> None:
    plan = core.run(core.demo_input())
    proposal = commit.propose(plan, "best_overall", group_id="grp_the_group_chat")
    out = compact_plan(to_payload(plan))
    out["proposal"] = to_payload(proposal)
    out["recorded"] = True
    dest = ROOT / "frontend" / "src" / "app" / "demo" / "atlas" / "recorded-run.json"
    dest.write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote {dest} ({dest.stat().st_size // 1024} KB): {plan.simulation.generated} configurations")


if __name__ == "__main__":
    main()
