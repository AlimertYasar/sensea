"""Turn garment shots (evals.garment_photos) into the two layers the app stacks to show a piece in any colour.

    python -m evals.build_garments --shots ../garment-shots --pick tshirt=1,jacket=2   (needs numpy)

mobile/assets/garments/<type>-cloth.webp  the cloth's silhouette: the app tints it with the piece's colour
mobile/assets/garments/<type>-light.webp  laid over it: folds as transparent black, highlights as transparent white,
                                          and parts that keep their own colour (soles, metal, lenses) as they are
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from evals.garment_photos import GREEN, SHOTS

SIZE = 440
FILL = 0.94  # how much of the square the piece takes
OUT = Path(__file__).resolve().parents[2] / "mobile/assets/garments"
SERVER = Path(__file__).resolve().parents[1] / "app/assets/garments"  # the same files for the server (app/fabric_photos.py)


def to_server() -> None:
    for f in OUT.glob("*.webp"):
        shutil.copyfile(f, SERVER / f.name)


EVEN = {"jeans", "slim_jeans", "baggy_jeans", "flared_jeans", "denim_shorts", "long_denim_shorts", "denim_skirt", "denim_mini"}  # denim comes back with faded thighs: level its broad light and dark areas
SUEDE = {"shearling_boots", "platform_shearling", "shearling_slippers", "suede_loafers"}  # cloudy suede looks dirty in white: level smaller areas too

CLEAR = {"eyeglasses"}  # the glass is see-through: only a faint sheen stays


def blur(x: np.ndarray, radius: float) -> np.ndarray:
    im = Image.fromarray((np.clip(x, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(im).astype(np.float32) / 255


def layers(cut: Image.Image, keyed: bool, even: float = 0, clear: bool = False) -> tuple[Image.Image, Image.Image]:
    a = cut.convert("RGBA")
    box = a.getchannel("A").point(lambda v: 255 if v >= 40 else 0).getbbox()
    a = a.crop(box)
    k = SIZE * FILL / max(a.size)
    a = a.resize((round(a.width * k), round(a.height * k)), Image.LANCZOS)
    sq = Image.new("RGBA", (SIZE, SIZE))
    sq.paste(a, ((SIZE - a.width) // 2, (SIZE - a.height) // 2))
    px = np.asarray(sq).astype(np.float32) / 255
    rgb, alpha = px[..., :3], px[..., 3]
    # tighten the matte: a pale fringe from the white backdrop would show around dark colours
    alpha = np.clip((alpha - 0.25) / 0.7, 0, 1)
    hi, lo = rgb.max(-1), rgb.min(-1)
    if keyed:
        # cloth = green; everything else keeps its own colour
        g = rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])
        cloth = np.clip((g / np.maximum(hi, 0.05) - 0.02) / 0.08, 0, 1)
        im = Image.fromarray((cloth * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(0.7))
        cloth = np.asarray(im).astype(np.float32) / 255
        tone = rgb[..., 1]
        rgb = rgb.copy()  # kept parts: no green spill
        rgb[..., 1] = np.minimum(rgb[..., 1], np.maximum(rgb[..., 0], rgb[..., 2]))
    else:
        cloth, tone = np.ones_like(alpha), rgb @ np.array([0.3, 0.59, 0.11], np.float32)
    if clear:
        alpha = alpha * (1 - 0.9 * (1 - cloth) * np.clip((lo - 0.75) / 0.15, 0, 1))
    if even:
        own = alpha * cloth  # without the parts that keep their colour
        broad = np.where(own > 0.02, blur(tone * own, even) / np.maximum(blur(own, even), 0.05), 1)
        tone = tone / np.maximum(broad, 0.05) ** 0.85
    mid = np.median(tone[(alpha > 0.95) & (cloth > 0.95)])
    rel = tone / mid
    # a soft darker rim, so white pieces keep their outline on the light tray
    rim = np.clip((1 - blur(alpha, 2.2)) * 2, 0, 1) * 0.22
    rel = np.where(rel < 1, rel * (1 - rim), rel - rim)
    dark = np.clip(1 - rel, 0, 0.85)
    light = np.clip((rel - 1) * 0.55, 0, 0.45)
    shade_a = np.where(rel < 1, dark, light)
    shade_v = np.where(rel < 1, 0.0, 1.0)
    out_a = cloth * shade_a + (1 - cloth)
    # premultiplied mix of the shading and the kept parts
    col = (cloth * shade_a * shade_v)[..., None] + (1 - cloth)[..., None] * rgb
    col = col / np.maximum(out_a, 1e-4)[..., None]
    light_im = np.dstack([np.clip(col, 0, 1), out_a * alpha])
    cloth_im = np.dstack([np.ones_like(rgb), alpha])
    to = lambda x: Image.fromarray((x * 255 + 0.5).astype(np.uint8), "RGBA")  # noqa: E731
    return to(cloth_im), to(light_im)


def preview(cloth: Image.Image, light: Image.Image, colour: str, bg: str) -> Image.Image:
    im = Image.new("RGBA", cloth.size, bg)
    im.alpha_composite(Image.composite(Image.new("RGBA", cloth.size, colour), Image.new("RGBA", cloth.size), cloth.getchannel("A")))
    im.alpha_composite(light)
    return im.convert("RGB")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", required=True)
    ap.add_argument("--pick", required=True, help="type=take, comma separated")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--sheet", default="", help="also write a preview sheet here")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for pair in args.pick.split(","):
        kind, take = pair.split("=")
        cloth, light = layers(Image.open(Path(args.shots) / f"{kind}-{take}-cut.webp"), SHOTS[kind][2] == GREEN, 14 if kind in EVEN else 4 if kind in SUEDE else 0, kind in CLEAR)
        cloth.save(out / f"{kind}-cloth.webp", quality=88, alpha_quality=90, method=6)
        light.save(out / f"{kind}-light.webp", quality=80, alpha_quality=80, method=6, exact=True)
        print(kind, *(f"{p.stat().st_size // 1024} KB" for p in (out / f"{kind}-cloth.webp", out / f"{kind}-light.webp")))
        rows.append([preview(cloth, light, c, b) for b, c in (
            ("#EFEAE1", "#26262A"), ("#EFEAE1", "#F4F1EA"), ("#EFEAE1", "#C8553D"), ("#EFEAE1", "#2F4468"),
            ("#141C28", "#33343A"), ("#141C28", "#F4F1EA"), ("#141C28", "#8FB4CC"))])
    if out == OUT:
        to_server()
    if args.sheet:
        s = Image.new("RGB", (240 * len(rows[0]), 240 * len(rows)))
        for r, row in enumerate(rows):
            for c, im in enumerate(row):
                s.paste(im.resize((240, 240), Image.LANCZOS), (c * 240, r * 240))
        s.save(args.sheet, quality=90)


if __name__ == "__main__":
    main()
