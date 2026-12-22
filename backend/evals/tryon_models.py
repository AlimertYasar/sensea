"""The model photos of "try on a model" and a dress-up trial on them.

    python -m evals.tryon_models --env .env                          # makes the missing app/assets/tryon/<fit>.jpg
    python -m evals.tryon_models --env .env --dress pieces.json --out ../../deneme-manken

Needs FAL_KEY (and ANTHROPIC_API_KEY for --dress). Costs real money: about $0.03 a model photo and $0.02-0.06 a step. An
existing model photo is never made again. pieces.json: {"fit": "menswear", "steps": [[{"photo", "slot", "type",
"color_hex"}, ...], ...]}; every step goes on over the one before, exactly as in the app.
To go on from an earlier run add "start": {"image": "adim-1.jpg", "worn": [{"slot", "type", "color_hex"}]} (image in --out).
Every drawing is kept, the rejected ones too (cizim-<step>-<n>.jpg), with the check's report in sonuc.json.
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


async def dress(tryon, plan: dict, photos: Path, out: Path) -> None:
    import io

    from PIL import Image, ImageOps

    from app import llm
    from app.schemas import TryOnRequest

    out.mkdir(parents=True, exist_ok=True)
    start = plan.get("start") or {}
    base, worn, log = None, list(start.get("worn", [])), []
    if start:
        base = "data:image/jpeg;base64," + base64.b64encode((out / start["image"]).read_bytes()).decode()
    reports: list[dict] = []

    async def check(photo_uris, image, *rest):
        (out / f"cizim-{n}-{len(reports) + 1}.jpg").write_bytes(base64.b64decode(image.split(",", 1)[1]))
        reports.append(await llm.check_tryon(photo_uris, image, *rest))
        return reports[-1]

    for n, step in enumerate(plan["steps"], len(start.get("worn", [])) + 1):
        reports.clear()
        pieces = []
        for i, p in enumerate(step):
            im = ImageOps.exif_transpose(Image.open(photos / p["photo"])).convert("RGB")
            im.thumbnail((1024, 1024))  # as the app sends it
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=82)
            pieces.append({"id": f"{n}-{i}", "slot": p["slot"], "type": p["type"], "color_hex": p["color_hex"],
                           "image_b64": base64.b64encode(buf.getvalue()).decode()})
        t = time.monotonic()
        req = TryOnRequest(pieces=pieces, base_b64=base, worn=worn, fit=plan["fit"], locale="tr")
        try:
            image, verdicts, drawn = await tryon.try_on(req, llm.describe_tryon, check)
        except Exception as exc:
            print(f"step {n}: FAILED {type(exc).__name__}")
            break
        row = {"step": n, "seconds": round(time.monotonic() - t, 1), "drawings": drawn, "checks": list(reports),
               "verdicts": [[p["type"], v.verdict, v.note] for p, v in zip(sorted(step, key=lambda x: tryon.INNER_FIRST.index(
                   tryon.tryon_layer(x["slot"], x["type"]))), verdicts)]}
        log.append(row)
        print(json.dumps(row, ensure_ascii=False))
        (out / "sonuc.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
        if not image:
            break
        (out / f"adim-{n}.jpg").write_bytes(base64.b64decode(image.split(",", 1)[1]))
        base = image
        worn += [{k: p[k] for k in ("slot", "type", "color_hex")} for p in step]


async def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--env")
    a.add_argument("--dress")
    a.add_argument("--photos", default="../../deneme-fotolar")
    a.add_argument("--out", default="../../deneme-manken")
    args = a.parse_args()
    load_env(args.env)
    from app import images, tryon

    if not images.FAL_KEY:
        raise SystemExit("FAL_KEY missing")
    await make_models(tryon, images)
    if args.dress:
        await dress(tryon, json.loads(Path(args.dress).read_text(encoding="utf-8")), Path(args.photos), Path(args.out))


if __name__ == "__main__":
    asyncio.run(main())
