"""The realistic photo of an outfit with real keys: does the model wear the very pieces of the pieces view?

    python -m evals.outfit_photo --env .env --look look.json --out ../../deneme-kombin [--repeat 2] [--models a,b]

look.json: {"fit": "menswear", "items": [{"slot", "type", "color_hex", "photo"?}, ...]}. `photo` (a file beside look.json) makes it
the user's own piece; without one it is a suggestion, drawn from the app's fabric photo. Costs about $0.03 a photo with
FLUX.2 flash and $0.06 more when it is drawn again; at most two drawings per photo. Every drawing is kept, with the check's report.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import time
from pathlib import Path

from evals.product_compare import load_env


async def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--env")
    a.add_argument("--look", required=True)
    a.add_argument("--out", default="../../deneme-kombin")
    a.add_argument("--name", default="kombin")
    a.add_argument("--repeat", type=int, default=1)
    a.add_argument("--models", help="fal models, cheap first (default: as on the server)")
    args = a.parse_args()
    load_env(args.env)
    from app import images, llm, tryon
    from app.fabric_photos import fabric_photo
    from app.schemas import OutfitItem

    if not images.FAL_KEY or not llm.llm_enabled():
        raise SystemExit("FAL_KEY or ANTHROPIC_API_KEY missing")
    if args.models:
        tryon.LOOK_MODELS[:] = args.models.split(",")
    look, out = json.loads(Path(args.look).read_text(encoding="utf-8")), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    items = [OutfitItem(slot=i["slot"], type=i["type"], name=i["type"], color_hex=i["color_hex"], color_name="",
                        wardrobe_id=f"w{n}" if i.get("photo") else None) for n, i in enumerate(look["items"])]
    photos = [images.as_reference(base64.b64encode((Path(args.look).parent / i["photo"]).read_bytes()).decode()) if i.get("photo")
              else fabric_photo(i["type"], i["color_hex"]) for i in look["items"]]
    for run in range(1, args.repeat + 1):
        reports: list[dict] = []

        async def check(uris, image, *rest):
            (out / f"{args.name}-{run}-cizim-{len(reports) + 1}.jpg").write_bytes(base64.b64decode(image.split(",", 1)[1]))
            reports.append(await llm.check_tryon(uris, image, *rest))
            return reports[-1]

        t = time.monotonic()
        image, drawn = await tryon.outfit_photo(items, photos, look["fit"], "tr", llm.describe_tryon, check, llm.check_sleeves,
                                                llm.check_worn, llm.check_build)
        (out / f"{args.name}-{run}.jpg").write_bytes(base64.b64decode(image.split(",", 1)[1]))
        row = {"run": run, "models": tryon.LOOK_MODELS, "seconds": round(time.monotonic() - t, 1), "drawings": drawn, "checks": reports}
        (out / f"{args.name}-{run}.json").write_text(json.dumps(row, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
