#!/usr/bin/env python3
"""Generate Jump's AI artwork with Runware and save it under frontend/public/generated/.

    python integrations/runware/generate_assets.py --dry-run     # show the plan + estimated cost
    python integrations/runware/generate_assets.py               # generate missing assets only
    python integrations/runware/generate_assets.py --only atlas  # one group
    python integrations/runware/generate_assets.py --video       # also the Nostalgia intro video (costs more)

Every asset is recorded in frontend/public/generated/manifest.json with prompt, model, cost and
"ai_generated": true so the UI can label it. Re-running skips assets that already exist.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from jump_shared.config import load_env  # noqa: E402
from runware_client import DEFAULT_IMAGE_MODEL, DEFAULT_VIDEO_MODEL, Runware, RunwareError  # noqa: E402

OUT = ROOT / "frontend" / "public" / "generated"
STYLE = ("bold modern travel poster illustration, flat shapes, grain texture, warm orange #FF5A36 accents, "
         "deep navy night tones, no text, no logos, no people's faces")
CATALOG = json.loads((ROOT / "shared" / "fixtures" / "tahoe" / "catalog.json").read_text())

SCENES = {
    "acc_pinecrest_3br": "a snowy pine forest cabin with warm glowing windows and a steaming hot tub",
    "acc_glasshouse_aframe": "a glass-walled A-frame cabin in the snow facing a lake at blue hour",
    "acc_lakeview_condo": "a cozy lakeside condo balcony overlooking an alpine lake in winter",
    "acc_donner_condo": "a compact mountain condo by a frozen lake under snowy peaks",
    "acc_meyers_cabin": "a small rustic cabin with a fireplace chimney in deep snow",
    "acc_zephyr_lakefront": "a lakefront log cabin with a private dock and sauna on a winter lake",
    "acc_hostel_bunks": "a friendly mountain hostel with bunk beds and skis by the door",
    "acc_incline_chalet": "an alpine chalet with a hot tub on a deck above a lake",
}


def plan(video: bool) -> list[dict]:
    items = []
    for acc in CATALOG["accommodations"]:
        items.append({"group": "atlas", "id": acc["listing_id"], "w": 1024, "h": 640,
                      "prompt": f"{SCENES.get(acc['listing_id'], acc['name'])}, Lake Tahoe, {STYLE}"})
    items.append({"group": "atlas", "id": "tahoe_hero", "w": 1344, "h": 768,
                  "prompt": f"panoramic Lake Tahoe winter landscape with ski slopes, two cars on a mountain road, {STYLE}"})
    for slide, scene in {
        "opening": "sunrise over snowy mountains and a lake, cinematic, hopeful",
        "how_it_started": "abstract chat bubbles floating into a mountain sky",
        "made_it_out": "a car driving out of a giant phone screen onto a snowy mountain road",
        "numbers": "abstract geometric snowflakes and mountain contour lines",
        "awards": "abstract trophy shapes made of snow and pine branches",
        "expectations_vs_reality": "split composition, left a tidy plan with sunrise, right a cozy messy cabin morning",
        "friendship": "six pairs of boots by a fireplace, warm cozy light",
        "next_adventure": "a winding road leading to many glowing destinations on a world map",
    }.items():
        items.append({"group": "nostalgia", "id": f"bg_{slide}", "w": 720, "h": 1280, "prompt": f"{scene}, {STYLE}"})
    for award, symbol in {
        "photographer": "a vintage camera", "navigator": "a compass and mountain road", "chef": "a steaming pot of chili",
        "alarm_clock": "a ringing alarm clock in snow", "planner": "a rolled map with a star",
        "made_it_happen": "a rocket made of a phone launching into the sky",
    }.items():
        items.append({"group": "nostalgia", "id": f"award_{award}", "w": 768, "h": 768,
                      "prompt": f"circular badge emblem of {symbol}, sticker style, {STYLE}"})
    items.append({"group": "brand", "id": "jump_hero", "w": 1344, "h": 768,
                  "prompt": f"friends' silhouettes jumping out of a giant group chat bubble onto a mountain trail, {STYLE}"})
    if video:
        items.append({"group": "nostalgia", "id": "intro_video", "kind": "video", "w": 720, "h": 1280, "duration": 6,
                      "prompt": "slow cinematic push-in over a snowy lake at sunrise, pine trees, gentle snowfall, warm light"})
    return items


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", choices=["atlas", "nostalgia", "brand"])
    ap.add_argument("--video", action="store_true")
    ap.add_argument("--max-usd", type=float, default=5.0, help="stop once this much has been spent in this run")
    args = ap.parse_args()
    load_env()

    items = [i for i in plan(args.video) if not args.only or i["group"] == args.only]
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    todo = [i for i in items if i["id"] not in manifest]
    est = sum(0.0024 if i.get("kind") != "video" else 0.5 for i in todo)
    print(f"{len(items)} assets planned, {len(todo)} missing, est. ${est:.2f} (image model {DEFAULT_IMAGE_MODEL})")
    if args.dry_run:
        for i in todo:
            print(f"  {i['group']:9s} {i['id']:28s} {i['w']}x{i['h']}")
        return

    rw = Runware()
    for i in todo:
        if rw.spent_usd >= args.max_usd:
            print(f"budget cap ${args.max_usd} reached; stopping")
            break
        try:
            if i.get("kind") == "video":
                res = rw.video(i["prompt"], i["w"], i["h"], i["duration"])
                dest = OUT / i["group"] / f"{i['id']}.mp4"
                Runware.download(res["videoURL"], dest)
                model = DEFAULT_VIDEO_MODEL
            else:
                res = rw.image(i["prompt"], i["w"], i["h"])
                dest = OUT / i["group"] / f"{i['id']}.webp"
                Runware.download(res["imageURL"], dest)
                model = DEFAULT_IMAGE_MODEL
        except RunwareError as exc:
            print(f"  FAILED {i['id']}: {exc}")
            continue
        manifest[i["id"]] = {"path": f"/generated/{i['group']}/{dest.name}", "group": i["group"], "prompt": i["prompt"],
                             "model": model, "cost_usd": res.get("cost"), "ai_generated": True,
                             "provider": "Runware", "created_at": datetime.now(timezone.utc).isoformat()}
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        print(f"  ok {i['id']:28s} ${res.get('cost') or 0:.4f}")
    print(f"spent this run: ${rw.spent_usd:.4f}")


if __name__ == "__main__":
    main()
