"""The model photos of "try on a model" and a dress-up trial on them.

    python -m evals.tryon_models --env .env                          # makes the missing app/assets/tryon/<fit>.jpg
    python -m evals.tryon_models --env .env --dress pieces.json --out ../../deneme-manken

Needs FAL_KEY (and ANTHROPIC_API_KEY for --dress). Costs real money: about $0.03 a model photo and $0.03-0.08 a look. An
existing model photo is never made again. pieces.json: {"fit": "menswear", "looks": [[{"photo", "slot", "type",
"color_hex"}, ...], ...]}; every look is drawn on the bare model, exactly as in the app. Every drawing is kept, the rejected
ones too (<name>-cizim-<n>.jpg), with the check's reports in <name>.json; --name keeps runs apart.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import time
from pathlib import Path

from evals.product_compare import load_env


async def make_models(tryon, images) -> None:
    import httpx

    tryon.ASSETS.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=120) as client:
        for fit in ("menswear", "womenswear", "unisex"):
            dest = tryon.ASSETS / f"{fit}.jpg"
            if dest.exists():
                print(dest.name, "exists, skipped")
                continue
            r = await client.post("https://fal.run/fal-ai/flux-2-pro", headers={"Authorization": f"Key {images.FAL_KEY}"},
                                  json={"prompt": tryon.stock_prompt(fit), "image_size": {"width": 768, "height": 1024},
                                        "output_format": "jpeg", "sync_mode": True, "safety_tolerance": "2"})
            if r.status_code >= 300:
                print(dest.name, "FAILED", r.status_code, r.text[:200])
                continue
            dest.write_bytes(base64.b64decode(r.json()["images"][0]["url"].split(",", 1)[1]))
            print(dest.name, "made")


async def dress(tryon, plan: dict, photos: Path, out: Path, name: str) -> None:
    import io

    from PIL import Image, ImageOps

    from app import llm
    from app.schemas import TryOnRequest

    out.mkdir(parents=True, exist_ok=True)
    log, drawn_files, reports = [], 0, []

    async def check(photo_uris, image, *rest):
        nonlocal drawn_files
        drawn_files += 1
        (out / f"{name}-cizim-{drawn_files}.jpg").write_bytes(base64.b64decode(image.split(",", 1)[1]))
        reports.append(await llm.check_tryon(photo_uris, image, *rest))
        return reports[-1]

    for n, look in enumerate(plan["looks"], 1):
        pieces = []
        for i, p in enumerate(look):
            im = ImageOps.exif_transpose(Image.open(photos / p["photo"])).convert("RGB")
            im.thumbnail((1024, 1024))  # as the app sends it
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=82)
            pieces.append({"id": f"{i}", "slot": p["slot"], "type": p["type"], "color_hex": p["color_hex"],
                           "image_b64": base64.b64encode(buf.getvalue()).decode()})
        reports.clear()
        t = time.monotonic()
        req = TryOnRequest(pieces=pieces, fit=plan["fit"], locale="tr")
        try:
            image, verdicts, drawn = await tryon.try_on(req.pieces, req.fit, req.locale, llm.describe_tryon, check)
        except Exception as exc:
            print(f"look {n}: FAILED {type(exc).__name__}")
            continue
        row = {"look": n, "seconds": round(time.monotonic() - t, 1), "drawings": drawn, "checks": list(reports),
               "verdicts": [[p["type"], v.verdict, v.note] for p, v in zip(look, verdicts)]}
        log.append(row)
        print(json.dumps(row, ensure_ascii=False))
        (out / f"{name}.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
        if image:
            (out / f"{name}-{n}.jpg").write_bytes(base64.b64decode(image.split(",", 1)[1]))


async def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--env")
    a.add_argument("--dress")
    a.add_argument("--photos", default="../../deneme-fotolar")
    a.add_argument("--out", default="../../deneme-manken")
    a.add_argument("--name", default="gorunum")
    args = a.parse_args()
    load_env(args.env)
    from app import images, tryon

    if not images.FAL_KEY:
        raise SystemExit("FAL_KEY missing")
    await make_models(tryon, images)
    if args.dress:
        await dress(tryon, json.loads(Path(args.dress).read_text(encoding="utf-8")), Path(args.photos), Path(args.out), args.name)


if __name__ == "__main__":
    asyncio.run(main())
