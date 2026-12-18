#!/usr/bin/env python3
"""Run the full Jump pipeline in-process (no network, no agents) on the Tahoe fixture.

    python scripts/pipeline_offline.py            # print a summary
    python scripts/pipeline_offline.py --write    # also refresh shared/events/*.json examples

Uses each agent's ``core.run`` (falls back to ``baseline.run``), so it keeps working
as owners replace the baselines with their real engines.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared"))
for a in ("synapse", "ordinal", "atlas", "nostalgia"):
    sys.path.insert(0, str(ROOT / "agents" / a / "src"))

from jump_shared import fixtures as fx  # noqa: E402
from jump_shared.contracts import (  # noqa: E402
    AtlasInput, AvailabilityRevisionRequest, ExperienceFeedback, NostalgiaInput, OrdinalInput, SynapseInput,
)
from jump_shared.envelope import to_payload  # noqa: E402


def engine(agent: str):
    for mod in ("core", "baseline"):
        try:
            return importlib.import_module(f"jump_{agent}.{mod}")
        except ModuleNotFoundError:
            continue
    raise SystemExit(f"no engine for {agent}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    syn_in = SynapseInput(experience_id=fx.EXPERIENCE_ID, group=fx.group(), profiles=fx.profiles(),
                          messages=fx.messages(), inspirations=fx.inspirations(), trigger_message_id="msg_025")
    brief = engine("synapse").run(syn_in)
    ord_in = OrdinalInput(request=brief.scheduling_request, calendars=fx.calendars(), workloads=fx.workloads(),
                          prefs=fx.scheduling_prefs())
    sched = engine("ordinal").run(ord_in)
    atlas_mod = engine("atlas")
    atlas_in = AtlasInput(brief=brief, schedule=sched)
    plan = atlas_mod.run(atlas_in, fx.catalog()) if "catalog" in atlas_mod.run.__code__.co_varnames else atlas_mod.run(atlas_in)
    memory = fx.completed_trip()
    recap = engine("nostalgia").run(NostalgiaInput(memory=memory))

    print(f"SYNAPSE  {brief.title}: categories={[c.label for c in brief.activity_categories]} "
          f"budget_hard_max={brief.budget.per_person_hard_max} mean_sat={brief.consensus.mean_satisfaction}")
    for w in sched.windows:
        print(f"ORDINAL  #{w.rank} {w.start:%a %b %d %H:%M} -> {w.end:%a %b %d %H:%M} score={w.feasibility_score} "
              f"available={len(w.participants_available)} conflicts={[c.public_reason for c in w.participants_unavailable]}")
    s = plan.simulation
    print(f"ATLAS    generated={s.generated} rejected={s.rejected} feasible={s.feasible} shortlisted={s.shortlisted} "
          f"reasons={s.rejection_reasons} {s.duration_ms}ms")
    for r in plan.recommendations:
        print(f"ATLAS    {r.label:15s} {r.candidate.accommodation.name:32s} ${r.score.cost_per_person:.2f} max share  "
              f"{r.candidate.start:%a %b %d} {r.computed_comparisons}")
    print(f"NOSTALGIA {recap.title}: {len(recap.slides)} slides -> {[sl.kind for sl in recap.slides]}")

    if args.write:
        out = ROOT / "shared" / "events"
        out.mkdir(exist_ok=True)
        examples = {
            "01_synapse_input.json": syn_in,
            "02_synapse_to_ordinal.SchedulingRequest.json": brief.scheduling_request,
            "03_synapse_to_atlas.ExperienceBrief.json": brief,
            "04_ordinal_input.json": ord_in,
            "05_ordinal_to_atlas.SchedulingResult.json": sched,
            "06_atlas_output.AtlasPlan.json": plan,
            "07_atlas_to_ordinal.AvailabilityRevisionRequest.json": AvailabilityRevisionRequest(
                experience_id=brief.experience_id, reason="All shortlisted windows exceed Sam's $200 cap with 2 nights.",
                required_duration=brief.duration, rejected_window_ids=[w.window_id for w in sched.windows[:1]]),
            "08_atlas_to_nostalgia.ExperienceMemory.json": memory,
            "09_nostalgia_output.ExperienceRecap.json": recap,
            "10_nostalgia_to_synapse.ExperienceFeedback.json": ExperienceFeedback(
                experience_id=brief.experience_id, user_id="usr_priya", loved=["sledding", "cabin night"],
                disliked=["5 hour drive"], approved_by_user=True),
        }
        for name, obj in examples.items():
            data = to_payload(obj)
            if name.startswith("06_"):
                data["simulation"]["scores"] = data["simulation"]["scores"][:25]
                data["simulation"]["_note"] = "scores truncated to 25 entries in this example file"
            (out / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {len(examples)} example payloads to shared/events/")


if __name__ == "__main__":
    main()
