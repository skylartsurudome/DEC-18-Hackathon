#!/usr/bin/env python3
"""Write engine-generated recaps for the /nostalgia UI's offline fallback (used only when the agent is unreachable).

    python agents/nostalgia/scripts/build_ui_cache.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(ROOT / "shared"))

from jump_nostalgia import core, samples  # noqa: E402

OUT = ROOT / "frontend" / "src" / "components" / "nostalgia" / "cached"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, inp in [("tahoe", core.demo_input()), ("hackathon", samples.hackathon_input())]:
        recap = core.run(inp)
        (OUT / f"{name}.recap.json").write_text(json.dumps(json.loads(recap.model_dump_json()), indent=1,
                                                           ensure_ascii=False) + "\n")
        print("wrote", (OUT / f"{name}.recap.json").relative_to(ROOT))


if __name__ == "__main__":
    main()
