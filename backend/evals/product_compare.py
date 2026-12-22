"""Compare image-edit models for wardrobe photo -> shop product shot.

Every photo in --photos is tagged (Claude), uploaded to fal once, then sent to each model on its own (no cascade);
Claude's fidelity check judges each shot. Prints a pass-rate / time table and writes before/after grids to --out.

    python -m evals.product_compare --photos ../../deneme-fotolar --out ../../karsilastirma [--env .env]

Needs FAL_KEY and ANTHROPIC_API_KEY (read from the environment or the --env file). Costs real money (~$0.10 a photo
for the four default models).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import os
import statistics
import sys
import time
from pathlib import Path

DEFAULT_MODELS = ["fal-ai/flux-2/flash/edit", "fal-ai/flux-2/turbo/edit", "fal-ai/flux-2/edit", "fal-ai/nano-banana/edit"]
PRICE = {"fal-ai/flux-2/flash/edit": 0.010, "fal-ai/flux-2/turbo/edit": 0.016, "fal-ai/flux-2/edit": 0.024,
         "fal-ai/nano-banana/edit": 0.039}


def load_env(path: str | None) -> None:
    if not path or not Path(path).exists():
        return
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def photo_b64(path: Path) -> str:
    from PIL import Image, ImageOps

    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((768, 768))  # the app sends 768 px JPEGs
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def grid(before: str, shots: list[tuple[str, str | None, str]], dest: Path) -> None:
    from PIL import Image, ImageDraw

    def load(uri: str) -> Image.Image:
        return Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))).convert("RGB")

    cell, pad, label = 360, 12, 34
    w = pad + (cell + pad) * (1 + len(shots))
    out = Image.new("RGB", (w, cell + label + 2 * pad), "#F2F0EC")
    d = ImageDraw.Draw(out)
    items = [("original", before, "")] + shots
    for i, (name, uri, verdict) in enumerate(items):
        x = pad + i * (cell + pad)
        tile = Image.new("RGB", (cell, cell), "#FFFFFF")
        if uri:
            im = load(uri)
            im.thumbnail((cell, cell))
            tile.paste(im, ((cell - im.width) // 2, (cell - im.height) // 2))
        out.paste(tile, (x, pad))
        colour = {"ok": "#1E7B4A", "minor": "#8A6A12", "wrong": "#B3261E"}.get(verdict, "#333333")
        d.text((x, pad + cell + 8), f"{name.replace('fal-ai/', '')}  {verdict}", fill=colour)
    out.save(dest, "JPEG", quality=86)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--env", default=".env")
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS))
    args = ap.parse_args()
    load_env(args.env)
    if not os.getenv("FAL_KEY") or not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("FAL_KEY and ANTHROPIC_API_KEY are needed")

    from app import images  # imported after the env is loaded
    from app.llm import check_product, tag_with_llm

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    photos = sorted(p for p in Path(args.photos).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
    results: list[dict] = []
    async with images._product_client() as client:
        for p in photos:
            before = photo_b64(p)
            tag = await tag_with_llm(before, "en")
            if tag is None:
                print(f"{p.name}: not a garment, skipped")
                continue
            prompt = images.product_prompt(tag.type, tag.color_hex, tag.color_name, tag.details, tag.slot)
            raw = base64.b64decode(before.split(",", 1)[1])
            url = await images._fal_upload(client, raw, "image/jpeg")
            shots = []
            for m in models:
                t0 = time.monotonic()
                shot, verdict, err = None, "error", ""
                try:
                    shot = images._shrink(await images._one_product(client, m, url, prompt), images.PRODUCT_KEEP)
                    gen_s = time.monotonic() - t0
                    verdict, _ = await check_product(before, shot, images._garment(tag.type), tag.color_name, tag.details)
                except Exception as exc:  # noqa: BLE001
                    gen_s = time.monotonic() - t0
                    err = f"{type(exc).__name__} {getattr(exc, 'status', '')} {images._snippet(getattr(exc, 'text', ''))[:120]}"
                total_s = time.monotonic() - t0
                results.append({"photo": p.name, "type": tag.type, "color": tag.color_name, "details": tag.details,
                                "model": m, "verdict": verdict, "gen_s": round(gen_s, 1), "total_s": round(total_s, 1),
                                "error": err})
                shots.append((m, shot, verdict))
                print(f"{p.name:28} {m:28} {verdict:6} {gen_s:5.1f}s {err}")
            grid(before, shots, out / f"{p.stem}-grid.jpg")

    (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    lines = ["| Model | ~$/shot | Pass (ok+minor) | ok | minor | wrong | error | avg time (s) |",
             "|---|---|---|---|---|---|---|---|"]
    for m in models:
        rs = [r for r in results if r["model"] == m]
        if not rs:
            continue
        c = {v: sum(r["verdict"] == v for r in rs) for v in ("ok", "minor", "wrong", "error")}
        passed = c["ok"] + c["minor"]
        avg = statistics.mean(r["gen_s"] for r in rs if r["verdict"] != "error") if passed + c["wrong"] else 0
        lines.append(f"| {m} | {PRICE.get(m, 0):.3f} | {passed}/{len(rs)} ({100 * passed // len(rs)}%) | {c['ok']} | "
                     f"{c['minor']} | {c['wrong']} | {c['error']} | {avg:.1f} |")
    table = "\n".join(lines)
    (out / "table.md").write_text(table + "\n", encoding="utf-8")
    print("\n" + table)


if __name__ == "__main__":
    asyncio.run(main())
