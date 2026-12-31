"""Brings a garment on the drawn model to the exact shade of its picture in the pieces view.

The image model keeps the garment but drifts in brightness: light jeans came out mid blue twice, however they were asked for
(Dec 2026). Nothing is drawn again: the garment is found from the points Claude gave on it, and only those pixels are shifted, so
folds and washes stay. When it can't be told apart safely the picture stays as it was drawn.
"""

from __future__ import annotations

import base64
import io
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .garment_color import LIGHT, SHOT_DRIFT, _median, _open, _rgb, black_or_white
from .color_validation.harmony import delta_e, hue_distance, oklch

SLOTS = ("top", "bottom", "outer", "one_piece")  # shoes and accessories are small and of several colours
WIDTH = 192              # the garment is looked for in a small copy
MAX_SHIFT = 0.22         # further off than this it is another garment or a wrong reading, not another shade
MAX_TURN = 40            # degrees of hue
COLOURED = 0.022         # chroma below which cloth can't be told from a studio wall by its colour
SHOWN_NEAR = 0.10        # the picture's own shade counts when it is this close to the piece's colour
SHARE = (0.015, 0.40)    # of the whole picture that a garment covers


def _median_point(im: Image.Image, x: int, y: int) -> str:
    r = max(2, round(max(im.size) * 0.009))
    return _median(im.crop((max(0, x - r), max(0, y - r), min(im.width, x + r + 1), min(im.height, y + r + 1))))


def _places(points) -> list[tuple[float, float]]:
    found = []
    for p in points if isinstance(points, list) else []:
        try:
            x, y = float(p["x"]) / 1000, float(p["y"]) / 1000
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= x <= 1 and 0 <= y <= 1:
            found.append((x, y))
    return found


def _skin(hx: str) -> bool:
    L, c, h = oklch(hx)
    return L > 0.5 and c > 0.03 and 30 <= h <= 85


def _garment(im: Image.Image, places, others) -> Image.Image | None:
    """Where the garment is, as a small mask; None when its colour doesn't tell it from the wall, skin or another garment."""
    seeds = sorted((_median_point(im, round(x * (im.width - 1)), round(y * (im.height - 1))) for x, y in places),
                   key=lambda h: oklch(h)[0])
    if len(seeds) < 3:
        return None
    main = seeds[len(seeds) // 2]
    ml, mc, mh = oklch(main)
    if mc < COLOURED or _skin(main):
        return None
    w, h = WIDTH, round(im.height * WIDTH / im.width)
    px = im.resize((w, h), Image.BOX).load()
    known: dict[tuple, bool] = {}

    def cloth(x: int, y: int) -> bool:
        key = tuple(v >> 2 for v in px[x, y])
        if key not in known:
            L, c, hue = oklch("#%02X%02X%02X" % tuple(v * 4 + 2 for v in key))
            turn = hue_distance(hue, mh)
            known[key] = -0.5 < L - ml < 0.34 and ((c >= mc * 0.45 and turn <= 30) or (L < ml - 0.1 and c >= 0.012 and turn <= 60))
        return known[key]

    def small(x: float, y: float) -> tuple[int, int]:
        return round(x * (w - 1)), round(y * (h - 1))

    mask = Image.new("L", (w, h), 0)
    at, spots = mask.load(), [small(*p) for p in places]
    todo = [p for p in spots if cloth(*p)]
    if len(todo) * 3 < len(spots) * 2:
        return None
    for p in todo:
        at[p] = 255
    while todo:
        x, y = todo.pop()
        for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= a < w and 0 <= b < h and not at[a, b] and cloth(a, b):
                at[a, b] = 255
                todo.append((a, b))
    edge = Image.new("L", (w, h), 0)
    ImageDraw.Draw(edge).rectangle([0, 0, w - 1, h - 1], outline=255)
    size = mask.histogram()[255]
    if ImageChops.multiply(mask, edge).getbbox() or not SHARE[0] * w * h <= size <= SHARE[1] * w * h:
        return None
    if any(at[small(*p)] for p in others):
        return None
    mask = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    return _without_holes(mask, size)


def _without_holes(mask: Image.Image, size: int) -> Image.Image:
    """Dark folds and seams inside the garment go along with it; a large gap (a shirt inside an open jacket) doesn't."""
    w, h = mask.size
    at, seen = mask.load(), set()
    for start in ((x, y) for y in range(h) for x in range(w)):
        if at[start] or start in seen:
            continue
        seen.add(start)
        gap, todo = [start], [start]
        while todo:
            x, y = todo.pop()
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= q[0] < w and 0 <= q[1] < h and not at[q] and q not in seen:
                    seen.add(q)
                    gap.append(q)
                    todo.append(q)
        if len(gap) <= 0.02 * size:
            for q in gap:
                at[q] = 255
    return mask


def shown(photo: str, named: str) -> str:
    """The shade of a piece as the pieces view shows it: its picture on white, else the colour it is known by."""
    im = _open(photo)
    im.thumbnail((400, 400))
    cloth = Image.merge("RGB", [c.point(lambda v: 255 if v < 232 else 0) for c in im.split()]).convert("L").point(
        lambda v: 255 if v else 0)
    if cloth.histogram()[255] < 0.03 * im.width * im.height:
        return named
    seen = _median(im, cloth)
    return seen if delta_e(seen, named) <= SHOWN_NEAR else named


def retint(image: str, pieces: list[tuple[str, str, str, list]]) -> str:
    """The drawing (data URI) with each garment in the shade of its picture. `pieces`: (slot, colour, picture, points on it in the
    drawing in thousandths). The same string comes back when nothing had to change."""
    im, done = _open(image), 0
    first = im
    places = [_places(points) for *_, points in pieces]
    for n, (slot, colour, photo, _) in enumerate(pieces):
        if slot not in SLOTS or oklch(colour)[0] > LIGHT or black_or_white(colour):
            continue
        others = [p for k, found in enumerate(places) if k != n for p in found]
        mask = _garment(first, places[n], others)
        if mask is None:
            continue
        mask = mask.resize(im.size, Image.BICUBIC)
        have, want = _median(first, mask.point(lambda v: 255 if v > 127 else 0)), shown(photo, colour)
        (_, hc, hh), (_, wc, wh) = oklch(have), oklch(want)
        if not SHOT_DRIFT < delta_e(have, want) <= MAX_SHIFT or (min(hc, wc) >= 0.03 and hue_distance(hh, wh) > MAX_TURN):
            continue
        channels = []
        for c, a, b in zip(im.split(), _rgb(have), _rgb(want)):
            a, b = min(max(a, 6), 249) / 255, min(max(b, 6), 249) / 255
            gamma = min(1.8, max(0.5, math.log(b) / math.log(a)))
            channels.append(c.point([round(255 * (v / 255) ** gamma) for v in range(256)]))
        im = Image.composite(Image.merge("RGB", channels), im, mask.filter(ImageFilter.GaussianBlur(1.5)))
        done += 1
    if not done:
        return image
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
