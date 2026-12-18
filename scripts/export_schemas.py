#!/usr/bin/env python3
"""Export JSON Schemas for every shared contract to shared/contracts/ (for the frontend and external devs)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared"))

from jump_shared.contracts import CONTRACT_VERSION, CONTRACTS  # noqa: E402

out = ROOT / "shared" / "contracts"
out.mkdir(exist_ok=True)
index = {}
for name, cls in sorted(CONTRACTS.items()):
    (out / f"{name}.schema.json").write_text(json.dumps(cls.model_json_schema(), indent=2) + "\n")
    index[name] = f"{name}.schema.json"
(out / "index.json").write_text(json.dumps({"contract_version": CONTRACT_VERSION, "schemas": index}, indent=2) + "\n")
print(f"exported {len(index)} schemas to shared/contracts/")
