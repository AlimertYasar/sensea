"""The app's own photo of a suggested piece, in the piece's colour, made on the server.

The pieces view builds it on the phone from two layers (mobile/src/components/garments.tsx): the cloth's silhouette in the
piece's colour, then folds, highlights and fixed parts on top. Here the same layers give the same picture (only near-black cloth stays as dark as it is: the phone lifts it for
the dark tray, and this page is white), so the realistic
photo can be drawn from exactly what the user sees. The layers are a copy of mobile/assets/garments, because only backend/ is
on the server; evals/build_garments.py and build_patterns.py write both.
"""

from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image, ImageColor

from .garment_types import basic

LAYERS = Path(__file__).parent / "assets" / "garments"
SIZE = 640
MARGIN = 0.1  # of white around the piece, as on the app's gallery page
_TINTED = {"pinstripe", "dots", "breton"}  # white shapes the app colours; the others come in their own colours


def _luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in (c / 255 for c in rgb))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _ink(pattern: str, hx: str) -> tuple[int, int, int]:
    dark = {"pinstripe": "#4A6284", "breton": "#1F2C4A"}.get(pattern, "#26262B")
    return ImageColor.getrgb("#F3EEE3" if _luminance(ImageColor.getrgb(hx)) < 0.35 else dark)


def _layer(name: str) -> Image.Image:
    with Image.open(LAYERS / f"{name}.webp") as im:
        return im.convert("RGBA")


def _filled(shape: Image.Image, rgb: tuple[int, int, int]) -> Image.Image:
    out = Image.new("RGBA", shape.size, (*rgb, 255))
    out.putalpha(shape.getchannel("A"))
    return out


def fabric_photo(gtype: str, color_hex: str, pattern: str | None = None) -> str:
    """JPEG data URI on white. A type without a photo is shown as the app shows it: its basic type, else a T-shirt."""
    kind = next((k for k in (gtype, basic(gtype)) if k.isidentifier() and (LAYERS / f"{k}-cloth.webp").exists()), "tshirt")
    im = _filled(_layer(f"{kind}-cloth"), ImageColor.getrgb(color_hex))
    if pattern and (LAYERS / f"{kind}-{pattern}.webp").exists():
        print_ = _layer(f"{kind}-{pattern}")
        im.alpha_composite(_filled(print_, _ink(pattern, color_hex)) if pattern in _TINTED else print_)
    im.alpha_composite(_layer(f"{kind}-light"))
    side = round(SIZE * (1 - 2 * MARGIN))
    im = im.resize((side, side), Image.LANCZOS)
    page = Image.new("RGB", (SIZE, SIZE), "#FFFFFF")
    page.paste(im, ((SIZE - side) // 2,) * 2, im)
    buf = io.BytesIO()
    page.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
