"""The model photos of "try on a model" and a dress-up trial on them.

    python -m evals.tryon_models --env .env                          # makes the missing app/assets/tryon/<fit>.jpg
    python -m evals.tryon_models --env .env --dress pieces.json --out ../../deneme-manken
    python -m evals.tryon_models --env .env --fit menswear --shirt-over-tee tee.jpg shirt.jpg sweater.jpg --out ../../deneme-gomlek

Needs FAL_KEY (and ANTHROPIC_API_KEY for --dress). Costs real money: about $0.03 a model photo and $0.03-0.08 a look. An
existing model photo is never made again. pieces.json: {"fit": "menswear", "looks": [[{"photo", "slot", "type",
"color_hex"}, ...], ...]}; every look is drawn on the bare model, exactly as in the app. Every drawing is kept, the rejected
ones too (<name>-cizim-<n>.jpg), with the check's reports in <name>.json; --name keeps runs apart.

--shirt-over-tee draws three looks: the shirt open over the T-shirt, buttoned over it, and buttoned under the sweater.
Claude reads each piece's colour and type from its photo, as when it is added in the app.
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


def shirt_looks(tee: dict, shirt: dict, sweater: dict) -> list[list[dict]]:
    """Open, buttoned, and with a sweater over it (always buttoned). A type read wrong doesn't stop the trial."""
    from app.schemas import SHIRTS, UNDER_SHIRT, tryon_layer

    tee = {**tee, "slot": "top", "type": tee["type"] if tee["type"] in UNDER_SHIRT else "tshirt"}
    shirt = {**shirt, "slot": "top", "type": shirt["type"] if shirt["type"] in SHIRTS else "shirt"}
    if tryon_layer(sweater["slot"], sweater["type"]) != "mid":
        sweater = {**sweater, "slot": "top", "type": "knit"}
    return [[tee, {**shirt, "worn_open": True}], [tee, shirt], [tee, shirt, sweater]]


async def read_piece(path: Path) -> dict:
    from app import llm
    from app.garment_types import BATCHES

    tag = await llm.tag_with_llm(photo_b64(path), "tr", max(BATCHES))  # every type
    if tag is None:
        raise SystemExit(f"{path.name}: no garment seen in this photo")
    print(f"{path.name}: {tag.name} ({tag.type}, {tag.color_hex})")
    return {"photo": path.name, "slot": tag.slot, "type": tag.type, "color_hex": tag.color_hex}


def photo_b64(path: Path) -> str:
    """As the app sends it."""
    import io

    from PIL import Image, ImageOps

    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((1024, 1024))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return base64.b64encode(buf.getvalue()).decode()


async def dress(tryon, plan: dict, photos: Path, out: Path, name: str) -> None:
    from app import llm
    from app.schemas import TryOnRequest

    out.mkdir(parents=True, exist_ok=True)
    log, drawn_files, reports, steps = [], 0, [], []

    def timed(step: str, call):
        async def run(*args):
            t = time.monotonic()
            try:
                return await call(*args)
            finally:
                steps.append([step, round(time.monotonic() - t, 1)])
        return run

    tryon._draw = timed("draw", tryon._draw)

    async def check(photo_uris, image, *rest):
        nonlocal drawn_files
        drawn_files += 1
        (out / f"{name}-cizim-{drawn_files}.jpg").write_bytes(base64.b64decode(image.split(",", 1)[1]))
        reports.append(await timed("check", llm.check_tryon)(photo_uris, image, *rest))
        return reports[-1]

    for n, look in enumerate(plan["looks"], 1):
        pieces = []
        for i, p in enumerate(look):
            pieces.append({"id": f"{i}", "slot": p["slot"], "type": p["type"], "color_hex": p["color_hex"],
                           "worn_open": p.get("worn_open", False), "image_b64": photo_b64(photos / p["photo"])})
        reports.clear()
        steps.clear()
        t = time.monotonic()
        req = TryOnRequest(pieces=pieces, fit=plan["fit"], locale="tr")
        try:
            image, verdicts, drawn = await tryon.try_on(req.pieces, req.fit, req.locale, timed("describe", llm.describe_tryon), check)
        except Exception as exc:
            print(f"look {n}: FAILED {type(exc).__name__}")
            continue
        row = {"look": n, "seconds": round(time.monotonic() - t, 1), "steps": list(steps), "drawings": drawn, "checks": list(reports),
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
    a.add_argument("--shirt-over-tee", nargs=3, metavar=("TEE", "SHIRT", "SWEATER"), help="photo names in --photos")
    a.add_argument("--fit", choices=["menswear", "womenswear", "unisex"], default="menswear")
    a.add_argument("--only", type=int, choices=[1, 2, 3], help="one look of --shirt-over-tee: 1 open, 2 buttoned, 3 under the sweater")
    a.add_argument("--photos", default="../../deneme-fotolar")
    a.add_argument("--out", default="../../deneme-manken")
    a.add_argument("--name", default="gorunum")
    args = a.parse_args()
    load_env(args.env)
    from app import images, tryon

    if not images.FAL_KEY:
        raise SystemExit("FAL_KEY missing")
    if args.shirt_over_tee:
        import os
        paths = [Path(args.photos) / name for name in args.shirt_over_tee]
        if gone := [str(p.resolve()) for p in paths if not p.exists()]:
            raise SystemExit("photo missing: " + ", ".join(gone))
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY missing")
        looks = shirt_looks(*[await read_piece(p) for p in paths])
        looks = looks[args.only - 1:args.only] if args.only else looks
        return await dress(tryon, {"fit": args.fit, "looks": looks}, Path(args.photos), Path(args.out), args.name)
    await make_models(tryon, images)
    if args.dress:
        await dress(tryon, json.loads(Path(args.dress).read_text(encoding="utf-8")), Path(args.photos), Path(args.out), args.name)


if __name__ == "__main__":
    asyncio.run(main())
