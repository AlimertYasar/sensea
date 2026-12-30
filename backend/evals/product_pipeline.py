"""Run the real wardrobe photo -> product shot pipeline (tag, model cascade, Claude check) several times per photo.

Use it to see how often a photo ends without a product shot, and why the check rejected a shot.

    python -m evals.product_pipeline --photos ../../deneme-fotolar --only pantolon --repeat 4 --out ../../pipeline [--env .env]

Needs FAL_KEY and ANTHROPIC_API_KEY. Costs real money (~$0.02-0.06 a run).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import logging
import os
import sys
import time
from pathlib import Path

from evals.product_compare import grid, load_env


def app_photo(path: Path, size: str) -> str:
    """The JPEG the app sends: "w768" = 768 px wide, "l1024" = 1024 px on the long side."""
    from PIL import Image, ImageOps

    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    px = int(size[1:])
    k = px / (im.width if size[0] == "w" else max(im.size))
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", required=True)
    ap.add_argument("--only", default="", help="comma separated parts of file names")
    ap.add_argument("--out", required=True)
    ap.add_argument("--env", default=".env")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--size", default="l1024", choices=["w768", "l1024"])
    ap.add_argument("--tag-only", action="store_true", help="only the tag and its colour, no product shot (almost free)")
    ap.add_argument("--read-lines", nargs="+", default=[], metavar="SHOT", help="only read the stripes of these finished shots (almost free)")
    args = ap.parse_args()
    load_env(args.env)
    if not os.getenv("FAL_KEY") or not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("FAL_KEY and ANTHROPIC_API_KEY are needed")
    logging.basicConfig(level=logging.WARNING, format="    %(message)s", stream=sys.stdout)
    logging.getLogger("sensea").setLevel(logging.INFO)  # shows the check's reason for every rejected shot

    from app import images
    from app.llm import check_product, shot_lines, tag_with_llm

    if args.read_lines:
        for name in args.read_lines:
            for n in range(args.repeat):
                print(f"{name} #{n + 1}: {await shot_lines(app_photo(Path(name), args.size))}")
        return

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    only = [x.strip().lower() for x in args.only.split(",") if x.strip()]
    photos = sorted(p for p in Path(args.photos).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
    made = runs = 0
    for p in photos:
        if only and not any(x in p.name.lower() for x in only):
            continue
        before = app_photo(p, args.size)
        shots = []
        for n in range(args.repeat):
            tag = await tag_with_llm(before, "tr")  # as in the app: the tag differs a little each time
            if tag is None:
                print(f"{p.name} #{n + 1}: not a garment")
                continue
            print(f"{p.name} #{n + 1}: {tag.type} / {tag.color_name} {tag.color_hex} / {tag.details}")
            if args.tag_only:
                continue
            t0 = time.monotonic()

            async def check(original, shot, *rest, n=n):
                verdict, problem = await check_product(original, shot, *rest)
                if verdict in ("wrong", "lines"):
                    shots.append((f"#{n + 1} {verdict}", shot, "wrong"))
                return verdict, problem

            shot, idx = await images.product_photo(before, tag.type, tag.color_hex, tag.color_name, tag.details, tag.slot,
                                                   check)
            runs += 1
            made += shot is not None
            label = "FAILED" if shot is None else f"model {idx}"
            print(f"  -> {label} in {time.monotonic() - t0:.1f}s")
            shots.append((f"#{n + 1} {label}", shot, "wrong" if shot is None else "ok"))
        if shots:
            grid(before, shots, out / f"{p.stem}-runs.jpg")
    print(f"\n{made}/{runs} runs ended with a product shot")


if __name__ == "__main__":
    asyncio.run(main())
