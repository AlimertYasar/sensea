"""The model photos of the style quiz ("Bunu giyer miydin?"), also shown in "Senin stilin" and the style picker.

    python -m evals.look_photos --env .env --out ../../stil-fotolari                    # shoots every missing photo
    python -m evals.look_photos --env .env --out ../../stil-fotolari --only w-old-knit  # one or more keys
    python -m evals.look_photos --build ../../stil-fotolari                             # webp files for the app, free

Needs FAL_KEY. Costs real money (prices in evals/shot_models.py): ask the owner first; --ledger adds up every shot of both
shoots and stops at the budget. A photo that exists is never shot again: delete it (or rename it) to retake it. `--max` caps
the shots of one run. Keys are
"<w|m>-<card id>", the cards of mobile/src/lib/styleQuiz.ts; a new card needs a look here and a line in lookPhotos.ts.
The raw shots stay out of git.
"""

from __future__ import annotations

import argparse
import asyncio
import io
from pathlib import Path

from evals.shot_models import MODELS, Ledger, draw

APP_DIR = Path(__file__).resolve().parents[2] / "mobile" / "assets" / "looks"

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
    # ---- the styles of December 2026: women
    "w-clean-white": "a fitted plain white T-shirt tucked into stone-beige straight pressed trousers, plain white leather sneakers, a slim steel watch",
    "w-clean-knit": "a cream fine-knit half-zip sweater, straight clean mid-blue jeans, plain white leather sneakers",
    "w-stockholm-coat": "a long charcoal wool coat worn open over a grey crew-neck knit, straight mid-blue jeans, cream suede sneakers, a large stone-grey wool scarf",
    "w-stockholm-wide": "an oversized stone-beige trench coat worn open over a white T-shirt, wide black pleated trousers, chunky black leather loafers",
    "w-downtown-leather": "a black leather biker jacket worn open over a white T-shirt, washed charcoal straight jeans, black leather Chelsea boots, narrow black sunglasses",
    "w-downtown-bomber": "a black nylon bomber jacket worn open over a grey ribbed tank top, loose mid-blue jeans, slim white leather sneakers",
    "w-coastal-linen": "a loose white linen shirt, wide cream linen trousers, camel canvas espadrilles, a woven straw-coloured tote bag",
    "w-coastal-cable": "a cream cotton cable-knit sweater, relaxed mid-blue jeans rolled at the ankle, tan leather sandals, a stone-beige linen bucket hat",
    "w-tomboy-waistcoat": "a charcoal tailored waistcoat over a white shirt with a loosely knotted black tie, matching wide charcoal trousers, chunky black loafers",
    "w-tomboy-blazer": "an oversized grey double-breasted blazer worn open over a boxy white T-shirt, loose mid-blue jeans, black leather oxford shoes",
    "w-boho-fringe": "a tan suede jacket with long fringes worn open over a cream top, high-waist flared mid-blue jeans with a wide brown leather belt, tan slouchy suede boots",
    "w-boho-ruffle": "a cream tiered ruffled midi dress with long sleeves, brown slouchy suede boots, a tan suede crossbody bag",
    "w-chic-tweed": "a short cream tweed jacket over a white T-shirt, dark indigo straight jeans, black ballet flats, a black quilted shoulder bag",
    "w-chic-pencil": "a black fine turtleneck, a grey wool knee-length pencil skirt, black slingback kitten heels, a cream silk scarf tied at the neck",
    "w-mob-fur": "a long dark brown faux-fur coat worn open over a black long-sleeve mini dress with opaque black tights, black knee-high boots, oversized black sunglasses",
    "w-mob-leather": "a black faux-fur coat worn open over a fitted black long-sleeve top, slim black jeans, black pointed heels, large gold hoop earrings",
    "w-frugal-trench": "a camel trench coat worn open over a white T-shirt, straight mid-blue jeans, plain black ballet flats, a cream canvas tote bag",
    "w-frugal-shirt": "a crisp white shirt tucked into a plain black A-line midi skirt with a black leather belt, plain black ballet flats",
    "w-romantic-slip": "a cream fitted cardigan over a stone-beige satin midi slip dress, cream ballet flats, a cream velvet headband",
    "w-romantic-ruffle": "a white blouse with a ruffled collar, a flowing stone-beige pleated midi skirt, cream satin kitten heels",
    "w-academia-vest": "a brown knitted sweater vest over a white shirt, a charcoal pleated wool skirt with opaque dark tights, brown leather oxford shoes, a brown wool beret",
    "w-academia-tweed": "a brown tweed blazer over a black turtleneck, brown pleated wool trousers, black leather oxford shoes, a tan leather satchel",
    # ---- men
    "m-clean-white": "a fitted plain white crew-neck T-shirt tucked into stone-beige straight pressed trousers, plain white leather sneakers, a slim steel watch",
    "m-clean-knit": "a cream fine-knit half-zip sweater, straight clean mid-blue jeans, plain white leather sneakers",
    "m-stockholm-coat": "a long charcoal wool coat worn open over a grey crew-neck knit, straight mid-blue jeans, cream suede sneakers, a large stone-grey wool scarf",
    "m-stockholm-wide": "an oversized stone-beige trench coat worn open over a white T-shirt, wide black pleated trousers, chunky black leather loafers",
    "m-downtown-leather": "a black leather biker jacket worn open over a white T-shirt, washed charcoal straight jeans, black leather Chelsea boots, narrow black sunglasses",
    "m-downtown-bomber": "a black nylon bomber jacket worn open over a grey ribbed tank top, loose mid-blue jeans, slim white leather sneakers",
    "m-vintage-camp": "a cream textured camp-collar short-sleeve shirt, high-waist brown pleated trousers with a tan leather belt, dark brown penny loafers",
    "m-vintage-work": "a tan canvas chore jacket worn open over a cream waffle henley, dark indigo straight jeans, worn brown leather work boots",
    "m-starboy-varsity": "a black wool varsity jacket with black leather sleeves and no letters or patches, worn open over a fitted white T-shirt, baggy charcoal jeans, chunky white sneakers, black sunglasses",
    "m-starboy-tank": "a cropped dark brown leather jacket worn open over a white ribbed tank top, baggy mid-blue jeans, black leather high-top sneakers, a silver chain bracelet",
    "m-techwear-shell": "a black hooded waterproof shell jacket worn open over a charcoal zip hoodie, tapered black cargo trousers, black trail running shoes, a black messenger bag across the chest",
    "m-techwear-gilet": "a black padded gilet over a charcoal long-sleeve technical top, olive-green cargo trousers, black lace-up boots, a plain black cap",
    "m-y2k-jersey": "an oversized blank grey mesh jersey without numbers, baggy mid-blue denim shorts below the knee, chunky white skate sneakers with white socks, a plain black cap",
    "m-y2k-track": "a navy retro zip-up track jacket worn open over a white T-shirt, very baggy mid-blue jeans, chunky grey sneakers",
    "m-elegant-db": "a navy double-breasted blazer over a cream fine turtleneck, grey pleated wool trousers, polished black oxford shoes",
    "m-elegant-waistcoat": "a long black wool overcoat worn open over a charcoal waistcoat, white shirt and black silk tie, matching charcoal pleated trousers, polished black oxford shoes",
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
        "with a little space above the head and below the feet. Styled with taste like a premium fashion lookbook. Plain seamless light warm beige-grey studio backdrop, soft even "
        "lighting, sharp focus, realistic skin, fabric and proportions. No watermark."
    )


async def shoot(keys: list[str], out: Path, limit: int, model: str, ledger: Ledger) -> None:
    import httpx
    from PIL import Image

    out.mkdir(parents=True, exist_ok=True)
    todo = [k for k in keys if not (out / f"{k}.jpg").exists()][:limit]
    gate = asyncio.Semaphore(4)
    async with httpx.AsyncClient(timeout=300) as client:

        async def one(key: str) -> None:
            async with gate:
                if not ledger.book(key, model, MODELS[model][2]):
                    return print(key, "not shot, the budget is used up")
                try:
                    data = await draw(client, model, prompt(key), True, 7100)
                    Image.open(io.BytesIO(data)).convert("RGB").save(out / f"{key}.jpg", quality=95)
                except Exception as exc:
                    return print(key, "FAILED", type(exc).__name__, str(exc)[:220])
            print(key, "made")

        await asyncio.gather(*(one(k) for k in todo))
    print(f"spent so far: ${ledger.spent():.2f} of ${ledger.budget:.2f}")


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
    ap.add_argument("--model", choices=sorted(MODELS), default="flux2pro")
    ap.add_argument("--ledger", type=Path, help="the shared money ledger (default: ledger.json in --out)")
    ap.add_argument("--build", type=Path)
    a = ap.parse_args()
    if a.build:
        return build(a.build)
    if not a.out:
        ap.error("--out or --build is needed")
    if a.env:
        from evals.product_compare import load_env

        load_env(a.env)
    asyncio.run(shoot(a.only or list(LOOKS), a.out, a.max, a.model, Ledger(a.ledger or a.out / "ledger.json")))


if __name__ == "__main__":
    main()
