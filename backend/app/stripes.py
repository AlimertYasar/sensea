"""Are the stripes of a drawn product shot straight? Measured, not asked: Claude let a sweater pass whose stripes waved only
in the middle (Dec 2026 trial). Free, and sure only about two-tone stripes; anything else gives None."""

from __future__ import annotations

import base64
import io

from PIL import Image

from . import pictures

SIZE = 384
MIDDLE = (0.33, 0.67)  # the part of the garment's width between the sleeves
MIN_CONTRAST = 40
MIN_LINES = 3
WAVY = 0.028  # height of the wave as a part of the measured width; in the trials the worst stripe had 0.023 at most in good shots, 0.032 or more in bad ones


def _split(px: list[int]) -> int | None:
    """The grey between the two tones (Otsu), None when there aren't two clearly different ones."""
    hist = [0] * 256
    for v in px:
        hist[v] += 1
    total, whole = len(px), sum(i * n for i, n in enumerate(hist))
    best, cut, gap, n0, s0 = 0.0, 0, 0.0, 0, 0
    for i, n in enumerate(hist):
        n0, s0 = n0 + n, s0 + i * n
        if not n0 or n0 == total:
            continue
        diff = (whole - s0) / (total - n0) - s0 / n0
        if n0 * (total - n0) * diff * diff > best:
            best, cut, gap = n0 * (total - n0) * diff * diff, i, diff
    return round(cut + gap / 4) if gap >= MIN_CONTRAST else None


def _bends(im: Image.Image) -> list[float] | None:
    """How far each level stripe leaves its own best straight line, for the stripes that cross the whole middle."""
    px = im.load()
    dark = [(x, y) for y in range(im.height) for x in range(im.width) if px[x, y] < 200]  # the backdrop is white
    if len(dark) < 500:
        return None
    xs, ys = sorted(x for x, _ in dark), sorted(y for _, y in dark)
    trim = len(dark) // 200
    x0, x1, y0, y1 = xs[trim], xs[-1 - trim], ys[trim], ys[-1 - trim]
    left, right = round(x0 + MIDDLE[0] * (x1 - x0)), round(x0 + MIDDLE[1] * (x1 - x0))
    if right - left < 30 or y1 - y0 < 30:
        return None
    cut = _split([px[x, y] for x in range(left, right) for y in range(y0, y1 + 1)])
    if cut is None:
        return None
    columns = []
    for x in range(left, right):
        runs, start = [], None
        for y in range(y0, y1 + 1):
            if px[x, y] > cut:
                start = y if start is None else start
            elif start is not None:
                if y - start >= 2:
                    runs.append((start, y))
                start = None
        columns.append(runs)
    out = []
    for first in columns[0]:
        line = [first]
        for runs in columns[1:]:
            near = [r for r in runs if r[0] < line[-1][1] and r[1] > line[-1][0]]
            if len(near) != 1:  # it ends, forks, or was a zip or a logo
                break
            line.append(near[0])
        if len(line) < len(columns):
            continue
        mid = [(a + b) / 2 for a, b in line]
        n, mx, my = len(mid), (len(mid) - 1) / 2, sum(mid) / len(mid)
        slope = sum((i - mx) * (v - my) for i, v in enumerate(mid)) / sum((i - mx) ** 2 for i in range(n))
        off = [v - my - slope * (i - mx) for i, v in enumerate(mid)]
        out.append((max(off) - min(off)) / n)
    return out


def worst_bend(shot_uri: str) -> float | None:
    """The bend of the most crooked stripe across or along the middle of the garment (WAVY and up is wavy), None when the
    stripes can't be measured."""
    im = pictures.load(base64.b64decode(shot_uri.split(",", 1)[1])).convert("RGBA")
    paper = Image.new("RGBA", im.size, "white")
    paper.alpha_composite(im)
    grey = paper.convert("L")
    grey.thumbnail((SIZE, SIZE), Image.LANCZOS)
    found = [b for turned in (grey, grey.transpose(Image.Transpose.ROTATE_90)) if (b := _bends(turned)) and len(b) >= MIN_LINES]
    if not found:
        return None
    return max(max(found, key=len))
