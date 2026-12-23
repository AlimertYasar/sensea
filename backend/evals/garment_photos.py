"""Shoot the neutral garment photos the app recolours instead of drawings (one per garment type).

    python -m evals.garment_photos --only tshirt,jacket --out ../garment-shots [--env .env] [--take 2]

Every piece is shot once in one plain colour: grey cloth, or green where some parts must keep their own colour
(white soles, metal, lenses), so evals/build_garments.py can tell those parts from the cloth.
Needs FAL_KEY. Costs real money (~$0.03 a shot): ledger.json in --out counts every shot and stops at MAX_SHOTS.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import os
import sys
from pathlib import Path

import httpx

from evals.product_compare import load_env

MAX_SHOTS = 96
MODEL = "fal-ai/flux-2-pro"

GREY = "plain solid mid-light grey (#A8A8A8)"
GREEN = "plain solid bright green (#3FAE5A)"
FLAT = "laid flat, perfectly symmetrical, seen straight from above"
TOP = FLAT + ", both sleeves straight and spread slightly away from the body"
LEGS = FLAT + ", both legs straight and slightly apart, no belt"
SHOE = "a single shoe (just ONE, not a pair) in clean side profile, toe pointing left"

# type: (what it is, pose, cloth colour)
SHOTS: dict[str, tuple[str, str, str]] = {
    "tshirt": ("heavyweight cotton crew-neck t-shirt, relaxed boxy fit", TOP, GREY),
    "longsleeve": ("long-sleeve cotton crew-neck top, regular fit, ribbed cuffs", TOP, GREY),
    "knit": ("fine merino wool crew-neck sweater, ribbed collar, cuffs and hem, visible knit texture", TOP, GREY),
    "shirt": ("long-sleeve cotton poplin button-up shirt, classic collar, tone-on-tone buttons, fully buttoned", TOP, GREY),
    "polo": ("short-sleeve cotton pique polo shirt, two tone-on-tone buttons", TOP, GREY),
    "blouse": ("women's silk crepe blouse with a V neckline, soft gathers and long sleeves with narrow cuffs", TOP, GREY),
    "tank": ("ribbed cotton tank top, sleeveless", FLAT, GREY),
    "hoodie": ("heavyweight cotton pullover hoodie, tonal drawstrings, kangaroo pocket", TOP, GREY),
    "cardigan": ("fine wool V-neck cardigan, tone-on-tone buttons, fully buttoned, two patch pockets", TOP, GREY),
    "jacket": ("short Harrington jacket with a collar, closed zip, side pockets, ribbed hem and cuffs", TOP, GREY),
    "blazer": ("single-breasted wool blazer, notch lapels, two tone-on-tone buttons, buttoned", TOP, GREY),
    "coat": ("long wool overcoat reaching the knee, notch lapels, single-breasted, buttoned", TOP, GREY),
    "puffer": ("short quilted down puffer jacket, stand collar, closed zip", TOP, GREY),
    "jeans": ("straight-leg raw denim jeans, five pockets, unwashed, the same even tone from waist to hem, no fading, no whiskers, no rips", LEGS, GREY),
    "trousers": ("tailored wool trousers with a pressed crease, straight leg", LEGS, GREY),
    "joggers": ("cotton jersey joggers, elastic waist with drawstring, ribbed ankle cuffs", LEGS, GREY),
    "shorts": ("cotton chino shorts, above the knee", LEGS, GREY),
    "skirt": ("A-line midi skirt with a narrow waistband and soft folds", FLAT, GREY),
    "dress": ("simple sleeveless midi dress, round neckline, defined waist", FLAT, GREY),
    "sneakers": ("low-top matte leather sneaker, green upper and green laces, white rubber sole", SHOE, GREEN),
    "boots": ("matte leather lace-up ankle boot, green leather upper, dark brown rubber sole", SHOE, GREEN),
    "loafers": ("matte leather penny loafer, green leather upper, thin dark brown sole", SHOE, GREEN),
    "heels": ("pointed-toe pump with a mid stiletto heel, all matte green leather", SHOE, GREEN),
    "sandals": ("flat leather sandal with two straps, green straps, tan leather sole", SHOE, GREEN),
    "bag": ("structured matte green leather top-handle handbag, front view, standing upright, small gold metal clasp", "front view", GREEN),
    "cap": ("cotton baseball cap, curved brim, three-quarter front view", "front view", GREY),
    "beanie": ("ribbed wool beanie with a folded cuff", "front view", GREY),
    "scarf": ("wool scarf with short fringes, neatly folded once lengthwise and draped in a loop", FLAT, GREY),
    "watch": ("small wristwatch with a green matte leather strap, round gold metal case, white dial with thin hands; both ends of "
              "the strap are visible, with the gold buckle at the top end and the pointed tip at the bottom end",
              "strap laid straight and vertical, seen straight from above, wide empty margin above and below the strap", GREEN),
    "sunglasses": ("sunglasses with a thick green acetate frame and black lenses", "front view, arms folded open behind", GREEN),
    "belt": ("green leather belt with a gold metal buckle", "rolled into one neat coil, buckle in front, three-quarter view", GREEN),
    "necklace": ("fine gold chain necklace with one small round green stone pendant", "laid in a neat U shape, seen from above", GREEN),
}


def prompt_for(kind: str) -> str:
    what, pose, colour = SHOTS[kind]
    return (
        f"E-commerce product photo of one {what}. Colour of the material: {colour}, one single even colour. {pose}. "
        "The whole item is in frame and fills about 85% of it; it is the only object in the image. "
        "Seamless pure white #FFFFFF background, flat shadowless studio light, no cast shadow, "
        "realistic material texture with natural folds, freshly pressed, premium fashion e-shop packshot, sharp focus. "
        "No person, no mannequin, no hanger, no brand label, no text, no logo, no print, no pattern, no watermark."
    )


async def shoot(client: httpx.AsyncClient, kind: str, take: int, out: Path) -> None:
    from PIL import Image

    from app import images

    body = {"prompt": prompt_for(kind), "image_size": "square_hd", "seed": 4100 + take, "output_format": "png",
            "sync_mode": True}
    r = await client.post(f"https://fal.run/{MODEL}", json=body, headers={"Authorization": f"Key {images.FAL_KEY}"})
    if r.status_code >= 300:
        print(f"{kind}: failed {r.status_code} {images._snippet(r.text)}")
        return
    url = r.json()["images"][0]["url"]
    data = base64.b64decode(url.split(",", 1)[1]) if url.startswith("data:") else (await client.get(url)).content
    raw = Image.open(io.BytesIO(data)).convert("RGB")
    raw.save(out / f"{kind}-{take}.webp", quality=95)
    cut = await images.remove_background("data:image/png;base64," + base64.b64encode(data).decode())
    if not cut:
        print(f"{kind}: shot ok, background not removed")
        return
    im = Image.open(io.BytesIO(base64.b64decode(cut.split(",", 1)[1])))
    im.save(out / f"{kind}-{take}-cut.webp", quality=95, exact=True)
    print(f"{kind}: ok {im.size}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", required=True, help="comma separated garment types")
    ap.add_argument("--out", required=True)
    ap.add_argument("--take", type=int, default=1, help="another number gives another photo")
    ap.add_argument("--env", default=".env")
    args = ap.parse_args()
    load_env(args.env)
    if not os.getenv("FAL_KEY"):
        sys.exit("FAL_KEY is needed")
    kinds = [k.strip() for k in args.only.split(",") if k.strip()]
    if unknown := [k for k in kinds if k not in SHOTS]:
        sys.exit(f"unknown types: {unknown}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ledger = out / "ledger.json"
    done = json.loads(ledger.read_text()) if ledger.exists() else []
    if len(done) + len(kinds) > MAX_SHOTS:
        sys.exit(f"budget: {len(done)} of {MAX_SHOTS} shots used")
    ledger.write_text(json.dumps(done + [f"{k}-{args.take}" for k in kinds]))  # before paying, so a crash still counts
    limit = asyncio.Semaphore(3)

    async with httpx.AsyncClient(timeout=180) as client:
        async def one(k: str) -> None:
            async with limit:
                try:
                    await shoot(client, k, args.take, out)
                except Exception as exc:
                    print(f"{k}: failed {type(exc).__name__}")

        await asyncio.gather(*(one(k) for k in kinds))
    print(f"shots used so far: {len(done) + len(kinds)} of {MAX_SHOTS}")


if __name__ == "__main__":
    asyncio.run(main())
