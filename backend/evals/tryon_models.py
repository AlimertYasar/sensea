"""The model photos of "try on a model" and a dress-up trial on them.

    python -m evals.tryon_models --env .env                          # makes the missing app/assets/tryon/<fit>.jpg
    python -m evals.tryon_models --env .env --dress pieces.json --out ../../deneme-manken
    python -m evals.tryon_models --env .env --fit menswear --shirt-over-tee tee.jpg shirt.jpg sweater.jpg --out ../../deneme-gomlek
    python -m evals.tryon_models --env .env --tuck shirt.jpg trousers.jpg tee.jpg jeans.jpg blouse.jpg skirt.jpg --out ../../deneme-icinde

Needs FAL_KEY (and ANTHROPIC_API_KEY for --dress). Costs real money: about $0.03 a model photo and $0.03-0.08 a look. An
existing model photo is never made again. pieces.json: {"fit": "menswear", "looks": [[{"photo", "slot", "type",
"color_hex"}, ...], ...]}; every look is drawn on the bare model, exactly as in the app. Every drawing is kept, the rejected
ones too (<name>-cizim-<n>.jpg), with the check's reports in <name>.json; --name keeps runs apart.

--shirt-over-tee draws three looks: the shirt open over the T-shirt, buttoned over it, and buttoned under the sweater.
--tuck draws six: shirt and trousers (inside, outside), T-shirt and jeans (inside, outside), the T-shirt inside under the open
shirt with the trousers, and on the woman model the blouse inside the skirt (left out without those two photos).
--layers SHIRT SWEATER JACKET TROUSERS SHOES [TEE] draws one look with all of them; --repeat draws it that many times.
--waist reads drawings you already have with the waist check, for less than 1 cent each.
Claude reads each piece's colour and type from its photo, as when it is added in the app. --only draws some of the looks.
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
        for fit in ("menswear", "womenswear"):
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


def layer_looks(shirt: dict, sweater: dict, jacket: dict, trousers: dict, shoes: dict, tee: dict | None = None) -> list[list[dict]]:
    """Shirt, sweater and jacket on top of each other. A type read wrong doesn't stop the trial."""
    from app.schemas import tryon_layer

    def on(layer: str, p: dict, slot: str, otherwise: str) -> dict:
        return p if tryon_layer(p["slot"], p["type"]) == layer else {**p, "slot": slot, "type": otherwise}

    look = [on("shirt", shirt, "top", "shirt"), on("mid", sweater, "top", "knit"), on("outer", jacket, "outer", "jacket"),
            on("bottom", trousers, "bottom", "trousers"), on("shoes", shoes, "shoes", "sneakers")]
    return [([{**tee, "slot": "top", "type": "tshirt"}] if tee else []) + look]


def tuck_looks(shirt: dict, trousers: dict, tee: dict, jeans: dict, blouse: dict | None = None,
               skirt: dict | None = None) -> list[dict]:
    """The looks of --tuck, each with its model and choice. A type read wrong doesn't stop the trial."""
    from app.schemas import SHIRTS, TUCK_BOTTOMS, UNDER_SHIRT

    def as_type(p: dict, slot: str, allowed: set[str], otherwise: str) -> dict:
        return {**p, "slot": slot, "type": p["type"] if p["type"] in allowed else otherwise}

    shirt = as_type(shirt, "top", SHIRTS, "shirt")
    trousers = as_type(trousers, "bottom", TUCK_BOTTOMS, "trousers")
    tee = as_type(tee, "top", UNDER_SHIRT - {"crop_tee", "bodysuit"}, "tshirt")
    jeans = as_type(jeans, "bottom", {"jeans", "slim_jeans", "baggy_jeans", "flared_jeans"}, "jeans")
    looks = [{"pieces": pieces, "tuck": tuck} for pieces in ([shirt, trousers], [tee, jeans]) for tuck in ("in", "out")]
    looks.append({"pieces": [tee, {**shirt, "worn_open": True}, trousers], "tuck": "in"})
    if blouse and skirt:
        blouse = as_type(blouse, "top", {"blouse", "ruffle_blouse", "camisole"}, "blouse")
        looks.append({"pieces": [blouse, as_type(skirt, "bottom", TUCK_BOTTOMS, "skirt")], "tuck": "in", "fit": "womenswear"})
    return looks


async def read_piece(path: Path) -> dict:
    from app import llm
    from app.garment_types import BATCHES

    tag = await llm.tag_with_llm(photo_b64(path), "tr", max(BATCHES))  # every type
    if tag is None:
        raise SystemExit(f"{path.name}: no garment seen in this photo")
    print(f"{path.name}: {tag.name} ({tag.type}, {tag.color_hex})")
    return {"photo": str(path.resolve()), "slot": tag.slot, "type": tag.type, "color_hex": tag.color_hex}


def photo_b64(path: Path) -> str:
    """As the app sends it."""
    import io

    from PIL import Image, ImageOps

    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((1024, 1024))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return base64.b64encode(buf.getvalue()).decode()


async def read_waists(top: str, bottom: str, pictures: list[str]) -> None:
    """How the waist check reads pictures drawn earlier, three times each: the enlarged waist, then the whole picture."""
    from app import llm

    for name in pictures:
        uri = "data:image/jpeg;base64," + base64.b64encode(Path(name).read_bytes()).decode()
        looks = await asyncio.gather(*[llm._look_at_waist(u, top, bottom) for u in (llm._waist_crop(uri), uri) for _ in range(3)])
        print(Path(name).name, "waist:", [llm._tucked(r) or "?" for r in looks[:3]], "whole:", [llm._tucked(r) or "?" for r in looks[3:]])
        for r in (looks[0], looks[3]):
            print("   ", json.dumps(r, ensure_ascii=False))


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
        more = look if isinstance(look, dict) else {"pieces": look}  # with its own model and "tuck"
        look, fit, pieces = more["pieces"], more.get("fit", plan["fit"]), []
        for i, p in enumerate(look):
            pieces.append({"id": f"{i}", "slot": p["slot"], "type": p["type"], "color_hex": p["color_hex"],
                           "worn_open": p.get("worn_open", False), "image_b64": photo_b64(photos / p["photo"])})
        reports.clear()
        steps.clear()
        t = time.monotonic()
        req = TryOnRequest(pieces=pieces, fit=fit, locale="tr", tuck=more.get("tuck"))
        try:
            image, verdicts, drawn = await tryon.try_on(req.pieces, req.fit, req.locale, timed("describe", llm.describe_tryon), check)
        except Exception as exc:
            print(f"look {n}: FAILED {type(exc).__name__}")
            continue
        row = {"look": n, "tuck": req.tuck, "seconds": round(time.monotonic() - t, 1), "steps": list(steps), "drawings": drawn, "checks": list(reports),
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
    a.add_argument("--tuck", nargs="+", metavar="PHOTO", help="SHIRT TROUSERS TEE JEANS [BLOUSE SKIRT], photo names in --photos")
    a.add_argument("--layers", nargs="+", metavar="PHOTO", help="SHIRT SWEATER JACKET TROUSERS SHOES [TEE], photo names in --photos")
    a.add_argument("--repeat", type=int, default=1, help="draw the look of --layers this many times")
    a.add_argument("--waist", nargs="+", metavar="X", help="TOP-TYPE BOTTOM-TYPE PICTURE...: only reads the waist, draws nothing")
    a.add_argument("--only", type=int, nargs="+", help="some looks of --shirt-over-tee (1 open, 2 buttoned, 3 under the sweater) or --tuck")
    a.add_argument("--photos", default="../../deneme-fotolar")
    a.add_argument("--out", default="../../deneme-manken")
    a.add_argument("--name", default="gorunum")
    args = a.parse_args()
    load_env(args.env)
    from app import images, tryon

    if args.waist:
        return await read_waists(args.waist[0], args.waist[1], args.waist[2:])
    if not images.FAL_KEY:
        raise SystemExit("FAL_KEY missing")
    if args.tuck and len(args.tuck) not in (4, 6):
        raise SystemExit("--tuck takes 4 photos, or 6 with the blouse and the skirt")
    if args.layers and len(args.layers) not in (5, 6):
        raise SystemExit("--layers takes 5 photos, or 6 with the T-shirt")
    if names := args.shirt_over_tee or args.tuck or args.layers:
        import os
        paths = [Path(args.photos) / name for name in names]
        if gone := [str(p.resolve()) for p in paths if not p.exists()]:
            raise SystemExit("photo missing: " + ", ".join(gone))
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY missing")
        looks = (tuck_looks if args.tuck else layer_looks if args.layers else shirt_looks)(*[await read_piece(p) for p in paths])
        looks *= args.repeat if args.layers else 1
        looks = [look for n, look in enumerate(looks, 1) if not args.only or n in args.only]
        return await dress(tryon, {"fit": args.fit, "looks": looks}, Path(args.photos), Path(args.out), args.name)
    await make_models(tryon, images)
    if args.dress:
        await dress(tryon, json.loads(Path(args.dress).read_text(encoding="utf-8")), Path(args.photos), Path(args.out), args.name)


if __name__ == "__main__":
    asyncio.run(main())
