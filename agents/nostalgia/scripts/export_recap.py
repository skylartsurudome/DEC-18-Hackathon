#!/usr/bin/env python3
"""Export a recap locally: PNG story cards (1080x1920), recap JSON and a vertical story video (ffmpeg).

    python agents/nostalgia/scripts/export_recap.py                    # Tahoe sample (private preview)
    python agents/nostalgia/scripts/export_recap.py --sample hackathon
    python agents/nostalgia/scripts/export_recap.py --input my_input.json --approve-all

Outputs go to agents/nostalgia/output/<recap_id>/ (gitignored). Nothing is uploaded or published.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parents[2] / "shared"))

from jump_nostalgia import core, samples  # noqa: E402
from jump_nostalgia.export import export_all  # noqa: E402
from jump_nostalgia.models import Approvals, NostalgiaRequest  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", choices=["tahoe", "hackathon"], default="tahoe")
    ap.add_argument("--input", type=Path, help="NostalgiaInput JSON file")
    ap.add_argument("--viewer", help="viewer_user_id for a personalized cut")
    ap.add_argument("--approve-all", action="store_true", help="mark every slide approved (you reviewed them)")
    ap.add_argument("--no-video", action="store_true")
    args = ap.parse_args()
    if args.input:
        inp = NostalgiaRequest.model_validate(json.loads(args.input.read_text()))
    else:
        inp = samples.hackathon_input() if args.sample == "hackathon" else core.demo_input()
        inp = NostalgiaRequest.model_validate(inp.model_dump(mode="json"))
    if args.viewer:
        inp.viewer_user_id = args.viewer
    recap = core.run(inp)
    if args.approve_all:
        recap = core.run(inp.model_copy(update={"approvals": Approvals(approved_slide_ids=[s.slide_id for s in recap.slides])}))
    out = export_all(recap, video=not args.no_video, allow_unapproved=True)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
