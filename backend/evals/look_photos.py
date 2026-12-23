"""The model photos of the style quiz ("Bunu giyer miydin?"), also shown in "Senin stilin" and the style picker.

    python -m evals.look_photos --env .env --out ../../stil-fotolari                    # shoots every missing photo
    python -m evals.look_photos --env .env --out ../../stil-fotolari --only w-old-knit  # one or more keys
    python -m evals.look_photos --build ../../stil-fotolari                             # webp files for the app, free

Needs FAL_KEY. Costs real money: $0.03 a photo (FLUX.2 pro, under one megapixel); ask the owner first. A photo that exists
is never shot again: delete it (or rename it) to retake it. `--max` caps the shots of one run. Keys are
"<w|m>-<card id>", the cards of mobile/src/lib/styleQuiz.ts; a new card needs a look here and a line in lookPhotos.ts.
The raw shots stay out of git.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[2] / "mobile" / "assets" / "looks"
MODEL = "fal-ai/flux-2-pro"
SIZE = {"width": 768, "height": 1024}

WHO = {
    "w": "woman in her late twenties with shoulder-length dark brown hair",
    "m": "man in his late twenties with short dark brown hair and light stubble",
}

# Neutral colours only: people should answer the look, not the colour.
LOOKS: dict[str, str] = {
    # ---- women
    "w-casual-tee": "a plain white crew-neck T-shirt, straight mid-blue jeans, plain white low-top sneakers, holding a small stone-grey handbag",
    "w-casual-cardigan": "an open stone-beige knit cardigan over a plain white T-shirt, straight mid-blue jeans, tan leather ankle boots",
    "w-casual-skirt": "a plain grey T-shirt tucked into a knee-length A-line mid-blue denim skirt, plain white low-top sneakers, holding a tan leather handbag",
    "w-sporty-track": "a charcoal zip-up track jacket worn open over a white athletic tank top, matching charcoal track pants, white running shoes",
    "w-sporty-run": "a grey technical running T-shirt, black mid-thigh running shorts, grey running shoes, a black sports watch",
    "w-sporty-studio": "a black high-neck athletic tank top, light grey sweatpants, white trainers, a black gym bag over the shoulder",
    "w-old-knit": "a long camel wool coat worn open over a cream fine-knit sweater, cream tailored wide-leg trousers, dark brown leather loafers",
    "w-old-skirt": "a cream cable-knit sweater, a camel pleated midi skirt, dark brown leather loafers, a thin gold necklace",
    "w-old-blouse": "a cream cardigan draped over the shoulders of a white silk blouse, camel tailored trousers, tan leather loafers",
    "w-classic-heels": "a fitted navy blazer over a white blouse, matching navy tailored trousers, black pointed heels",
    "w-classic-dress": "a knee-length navy sheath dress with a charcoal blazer over it, black pointed heels, a slim wristwatch",
    "w-classic-trench": "a belted stone-beige trench coat over a crisp white shirt, dark indigo straight jeans, black pointed heels",
    "w-minimal-black": "a plain black fine-knit sweater, black straight tailored trousers, plain black leather ankle boots, no accessories",
    "w-minimal-white": "a plain white boxy T-shirt, black straight tailored trousers, plain white minimalist sneakers, no accessories",
    "w-minimal-dress": "a long plain black collarless coat worn open over a simple black column midi dress, black ankle boots, no accessories",
    "w-street-hoodie": "an oversized grey hoodie, baggy black jeans, chunky black sneakers, a black baseball cap",
    "w-street-puffer": "a cropped black puffer jacket worn open over an oversized beige hoodie, olive-green cargo pants, chunky black boots",
    "w-street-shades": "an oversized black bomber jacket worn open over a white ribbed tank top, baggy olive-green cargo pants, chunky white sneakers, black sunglasses",
    # ---- men
    "m-casual-denim": "a plain white crew-neck T-shirt, straight mid-blue jeans with a tan leather belt, plain white low-top sneakers",
    "m-casual-shirt": "a mid-blue denim trucker jacket worn open over a cream long-sleeve T-shirt, stone-beige chinos, plain white low-top sneakers",
    "m-casual-shorts": "a light denim shirt with rolled-up sleeves, stone-beige chino shorts, plain white low-top sneakers, a plain navy baseball cap",
    "m-sporty-track": "a charcoal zip-up track jacket worn open over a white athletic tank top, matching charcoal track pants, white running shoes",
    "m-sporty-run": "a grey technical running T-shirt, black knee-length running shorts, grey running shoes, a black sports watch",
    "m-sporty-gym": "a light navy quilted sports jacket worn open over a grey long-sleeve training top, black tapered joggers, white trainers",
    "m-old-polo": "a cream knitted polo shirt tucked into camel pleated trousers, a tan leather belt, tan leather loafers",
    "m-old-knit": "a long camel wool coat worn open over a cream cable-knit sweater, cream tailored trousers, dark brown leather loafers",
    "m-old-cardigan": "a navy fine-knit cardigan over a white button-down shirt, cream tailored trousers, tan leather loafers",
    "m-classic-suit": "a tailored navy two-piece suit with a crisp white shirt, no tie, black leather loafers",
    "m-classic-coat": "a charcoal wool overcoat worn open over a crisp white shirt, grey tailored trousers, black leather ankle boots",
    "m-classic-grey": "a grey tailored blazer over a crisp white shirt, dark indigo straight jeans, dark brown leather loafers",
    "m-minimal-black": "a plain black fine-knit crew-neck sweater, black straight tailored trousers, plain black leather ankle boots, no accessories",
    "m-minimal-white": "a plain white boxy T-shirt, black straight tailored trousers, plain white minimalist sneakers, no accessories",
    "m-minimal-grey": "a plain grey collarless wool coat worn open over a grey fine long-sleeve top, charcoal straight trousers, plain white minimalist sneakers, no accessories",
    "m-street-hoodie": "an oversized grey hoodie, baggy black jeans, chunky black sneakers, a black baseball cap",
    "m-street-puffer": "a black puffer jacket worn open over an oversized beige hoodie, olive-green cargo pants, chunky black boots",
    "m-street-varsity": "an oversized olive-green bomber jacket worn open over a black hoodie, baggy dark indigo jeans, chunky black sneakers, a black beanie",
}


# Small brand-like marks the model drew anyway, painted over in the app's 660x880 files: (x, y, half width, half height[, dx, dy]);
# next to an edge the cloth dx, dy away is copied over instead of blending.
# They belong to the shots of 23 December 2026: drop a line when its photo is retaken.
RETOUCH: dict[str, list[tuple[int, ...]]] = {
    "m-sporty-gym": [(411, 195, 10, 7)],
    "w-sporty-run": [(400, 424, 3, 4, -10, 0)],
    "m-casual-shirt": [(372, 219, 4, 6)],
    "w-sporty-studio": [(185, 375, 4, 10)],
    "m-sporty-run": [(417, 533, 5, 7, 0, -17)],
    "w-street-hoodie": [(380, 60, 2, 4, -5, 0)],
    "w-street-puffer": [(403, 209, 14, 9)],
}


def prompt(key: str) -> str:
    return (
        f"Full-body e-commerce catalogue photograph of an adult {WHO[key[0]]}, a professional fashion model, wearing "
        f"{LOOKS[key]}. Every garment, cap and shoe is unbranded and blank: no logos, no small marks or tags, no prints, no text. No rings. Calm friendly expression, relaxed "
        "natural standing pose facing the camera. The whole body is visible from the top of the head to the shoes, centred, "
        "with a little space above the head and below the feet. Plain seamless light warm-grey studio backdrop, soft even "
        "lighting, sharp focus, realistic skin, fabric and proportions. No watermark."
    )


async def shoot(keys: list[str], out: Path, limit: int) -> None:
    import httpx

    out.mkdir(parents=True, exist_ok=True)
    todo = [k for k in keys if not (out / f"{k}.jpg").exists()][:limit]
    gate = asyncio.Semaphore(4)
    made = 0
    async with httpx.AsyncClient(timeout=120) as client:

        async def one(key: str) -> None:
            nonlocal made
            async with gate:
                try:
                    r = await client.post(
                        f"https://fal.run/{MODEL}",
                        headers={"Authorization": f"Key {os.environ['FAL_KEY']}"},
                        json={"prompt": prompt(key), "image_size": SIZE, "output_format": "jpeg", "sync_mode": True, "safety_tolerance": "2"},
                    )
                except httpx.HTTPError as exc:
                    return print(key, "FAILED", type(exc).__name__)
            if r.status_code >= 300:
                return print(key, "FAILED", r.status_code, r.text[:200])
            (out / f"{key}.jpg").write_bytes(base64.b64decode(r.json()["images"][0]["url"].split(",", 1)[1]))
            made += 1
            print(key, "made")

        await asyncio.gather(*(one(k) for k in todo))
    print(f"{made} made, about ${made * 0.03:.2f}")


def retouch(im, spots: list[tuple[int, ...]]):
    import cv2  # pip install opencv-python-headless
    import numpy as np
    from PIL import Image

    a = np.array(im)
    mask = np.zeros(a.shape[:2], np.uint8)
    for x, y, w, h, *shift in spots:
        if shift:
            dx, dy = shift
            a[y - h : y + h + 1, x - w : x + w + 1] = a[y + dy - h : y + dy + h + 1, x + dx - w : x + dx + w + 1].copy()
            continue
        mask[y - h : y + h + 1, x - w : x + w + 1] = 255
    return Image.fromarray(cv2.inpaint(a, mask, 4, cv2.INPAINT_TELEA))


def build(src: Path) -> None:
    from PIL import Image

    APP_DIR.mkdir(parents=True, exist_ok=True)
    for key in LOOKS:
        photo = src / f"{key}.jpg"
        if not photo.exists():
            print(key, "missing")
            continue
        im = Image.open(photo).convert("RGB").resize((660, 880), Image.LANCZOS)
        if key in RETOUCH:
            im = retouch(im, RETOUCH[key])
        im.save(APP_DIR / f"{key}.webp", "WEBP", quality=80, method=6)
    print(f"{sum(f.stat().st_size for f in APP_DIR.glob('*.webp')) // 1024} KB in {APP_DIR}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--only", nargs="*", choices=sorted(LOOKS))
    ap.add_argument("--max", type=int, default=len(LOOKS))
    ap.add_argument("--build", type=Path)
    a = ap.parse_args()
    if a.build:
        return build(a.build)
    if not a.out:
        ap.error("--out or --build is needed")
    if a.env:
        from evals.product_compare import load_env

        load_env(a.env)
    asyncio.run(shoot(a.only or list(LOOKS), a.out, a.max))


if __name__ == "__main__":
    main()
