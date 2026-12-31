"""Draw the patterns over the garment photos: one see-through layer per garment and pattern, laid between the
cloth and its folds by the app. Free: everything is drawn here, no model is asked.

    python -m evals.build_patterns [--sheet preview.jpg] [--only shirt-tartan,coat-leopard]     (needs numpy)

mobile/assets/garments/<type>-<pattern>.webp
  pinstripe, dots   white shapes; the app tints them (light on dark cloth, dark on light cloth)
  tartan            dark bands and pale lines that work on any cloth colour
  argyle            dark and pale diamonds crossed by a thin line, any cloth colour
  breton            white horizontal stripes, tinted like the pinstripes
  leopard           the whole print in its own colours
The print follows the folds (it is shifted by the light layer's slope), and stripes and checks turn with the sleeves.
"""

from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image

from app.patterns import TYPES
from evals.build_garments import OUT, preview, to_server

MAP = OUT.parents[1] / "src/lib/garmentPatterns.ts"
N = 880  # drawn at twice the app's size
SCALE = {"scarf": 1.15, "silk_scarf": 1.25, "skirt": 1.1, "mini_skirt": 1.35, "coat": 0.85, "dress": 0.8, "slip_dress": 0.8, "mini_dress": 1.0,
         "maxi_skirt": 0.85, "shirt_dress": 0.8}


def rgb(h: str) -> np.ndarray:
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255


def step(a: float, b: float, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def band(v: np.ndarray, period: float, start: float, end: float) -> np.ndarray:
    """1 where v lies between start and end of every period, with soft edges."""
    x = v % period
    return step(start - 0.8, start + 0.8, x) * step(end + 0.8, end - 0.8, x)


def pinstripe(u, v, s):
    a = band(u, 24 * s, 10, 12.6)
    return np.ones((*u.shape, 3)), a * 0.78


def dots(u, v, s):
    p = 46 * s
    r = v / (p / 2)
    row = np.round(r)
    x = (u + (row % 2) * p / 2) / p
    d = np.hypot((x - np.round(x)) * p, (r - row) * p / 2)
    return np.ones((*u.shape, 3)), step(7.6 * s, 6.2 * s, d) * 0.95


def tartan(u, v, s):
    p = 128 * s
    dark = 1 - (1 - 0.42 * band(u, p, 18 * s, 62 * s)) * (1 - 0.42 * band(v, p, 18 * s, 62 * s))
    thin = 1 - (1 - 0.5 * band(u, p, 70 * s, 74 * s)) * (1 - 0.5 * band(v, p, 70 * s, 74 * s))
    dark = 1 - (1 - dark) * (1 - thin)
    pale = 1 - (1 - 0.7 * band(u, p, 97 * s, 100.5 * s)) * (1 - 0.7 * band(v, p, 97 * s, 100.5 * s))
    twill = 0.05 * (((u + v) % 5) < 2.5)  # the slant of woven wool
    a = pale + dark * (1 - pale)
    colour = (pale[..., None] * rgb("#F0E2C0") + (dark * (1 - pale))[..., None] * rgb("#14181A")) / np.maximum(a, 1e-4)[..., None]
    return colour, np.clip(a + twill * (1 - a), 0, 1)


def argyle(u, v, s):
    """Knitted diamonds, one row dark and the next one pale, with a thin line crossing them."""
    w, h = 118 * s, 168 * s
    a_, b_ = u / w + v / h, u / w - v / h
    i, j = np.floor(a_), np.floor(b_)
    inside = lambda x: step(0, 0.03, x % 1) * step(1, 0.97, x % 1)
    solid = ((i + j) % 2 == 0) * inside(a_) * inside(b_)
    row = (i - j) % 4 < 2
    line = np.maximum(band(a_ * 100 + 50, 100, 48.9, 51.1), band(b_ * 100 + 50, 100, 48.9, 51.1))
    knit = 0.9 + 0.1 * ((v % 4) < 2)
    dark, pale = solid * row * 0.62 * knit, solid * ~row * 0.5 * knit
    a = np.maximum(dark + pale, line * 0.75)
    white = pale * (1 - line)
    colour = np.where((white > 0.02)[..., None], rgb("#F0E2C0"), rgb("#14181A"))
    return colour, a


def breton(u, v, s):
    """Even horizontal sailor stripes."""
    return np.ones((*u.shape, 3)), band(v, 34 * s, 10, 21) * 0.92


def leopard_print(s: float) -> np.ndarray:
    rng, nrg = random.Random(5), np.random.default_rng(21)

    def noise(cell: float, cellx: float | None = None) -> np.ndarray:
        size = (max(2, int(N / (cellx or cell)) + 2), max(2, int(N / cell) + 2))
        im = Image.fromarray((nrg.random(size[::-1]) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC)
        a = np.asarray(im).astype(float) / 255
        return (a - a.mean()) / a.std()

    yy, xx = np.mgrid[0:N, 0:N].astype(float)
    wx, wy = (g + noise(26) * 3.2 * s + noise(9) * 1.3 for g in (xx, yy))
    pts: list[tuple[float, float]] = []
    gap = 37 * s
    for _ in range(26000):
        p = (rng.uniform(-30, N + 30), rng.uniform(-30, N + 30))
        if all((p[0] - q[0]) ** 2 + ((p[1] - q[1]) * 0.86) ** 2 > gap * gap for q in pts):
            pts.append(p)
    ring, inner, cover = np.zeros((N, N)), np.zeros((N, N)), np.zeros((N, N))
    for px, py in pts:  # broken rosettes
        w = int(34 * s)
        box = np.s_[max(0, int(py - w)):max(0, int(py + w)), max(0, int(px - w)):max(0, int(px + w))]
        if not ring[box].size:
            continue
        dx, dy = wx[box] - px, wy[box] - py
        t, e = rng.uniform(0, 6.28), rng.uniform(0.72, 0.98)
        a_, b_ = dx * math.cos(t) + dy * math.sin(t), (-dx * math.sin(t) + dy * math.cos(t)) / e
        r, ang, ph = np.hypot(a_, b_), np.arctan2(b_, a_), [rng.uniform(0, 6.28) for _ in range(4)]
        rad = rng.uniform(10.5, 14.5) * s * (1 + 0.13 * np.sin(2 * ang + ph[0]) + 0.09 * np.sin(3 * ang + ph[1]))
        thick = rng.uniform(3.1, 4.3) * s * (1 + 0.45 * np.sin(rng.choice([2, 3, 3, 4]) * ang + ph[2]) + 0.25 * np.sin(5 * ang + ph[3]))
        open_ = np.ones_like(r)
        for g in range(rng.choice([1, 2, 2, 3])):
            at = ph[0] + g * 2.2 + rng.uniform(-0.5, 0.5)
            open_ *= step(0.12, 0.42, np.abs((ang - at + math.pi) % (2 * math.pi) - math.pi))
        ring[box] = np.maximum(ring[box], step(1.1, -1.1, np.abs(r - rad) - thick * open_) * (open_ > 0.02))
        inner[box] = np.maximum(inner[box], step(2.5, -3, r - rad))
        cover[box] = np.maximum(cover[box], step(4, 0, r - rad - thick))
    for _ in range(9000):  # small flecks where there is room
        px, py, rr = rng.uniform(4, N - 5), rng.uniform(4, N - 5), rng.uniform(2.6, 4.8) * s
        q = int(rr + 4)
        box = np.s_[max(0, int(py) - q):int(py) + q, max(0, int(px) - q):int(px) + q]
        if cover[box].max() > 0.05:
            continue
        d = np.hypot(wx[box] - px, (wy[box] - py) * rng.uniform(0.8, 1.3))
        ring[box] = np.maximum(ring[box], step(1, -1, d - rr))
        cover[box] = np.maximum(cover[box], step(4, 0, d - rr - 3))
    hair = noise(14, 2.2) * 0.6 + noise(6, 1.6) * 0.4
    tone = np.clip(0.45 + 0.13 * noise(170) + 0.06 * noise(50), 0, 1)[..., None]
    im = rgb("#DDB987") * (1 - tone) + rgb("#B98548") * tone
    core = (inner * 0.72)[..., None]
    im = im * (1 - core) + rgb("#8F5D2C") * core
    edge = np.clip(ring + hair * 0.10 * (ring > 0.03) * (ring < 0.97), 0, 1)[..., None] * 0.96
    im = im * (1 - edge) + rgb("#1E140E") * (1 + 0.25 * np.clip(noise(30), -1, 1))[..., None] * edge
    return np.clip(im * (1 + hair * 0.045)[..., None], 0, 1)


def sleeves(solid: np.ndarray) -> list[tuple[np.ndarray, float]]:
    """The sleeves of a garment lying flat with its arms out: (their pixels, how far they lean in radians)."""
    out = []
    for side in (1, -1):
        m = solid[:, ::side]  # the right sleeve is found as a left one in the mirrored picture
        rows = [y for y in range(N) if m[y].any()]
        armpit = None
        for y in rows[: int(len(rows) * 0.75)]:
            xs = np.flatnonzero(m[y])
            gaps = np.flatnonzero(np.diff(xs) > 5)
            if len(gaps) and xs[gaps[0]] < N / 2 and (armpit is not None or xs[gaps[0]] - xs[0] > 12) and xs[gaps[0]] < N * 0.42:
                armpit = (y, int(xs[gaps[0] + 1]))
                break
        if armpit is None or armpit[0] < rows[0] + 60:
            continue
        y0, x0 = armpit
        yy, xx = np.mgrid[0:N, 0:N]
        part = m & (yy < y0) & (xx < x0 + (y0 - yy) * 0.12)
        for y in range(y0, N):
            xs = np.flatnonzero(m[y])
            if not len(xs):
                continue
            gaps = np.flatnonzero(np.diff(xs) > 5)
            if len(gaps) and xs[gaps[0]] < N / 2:
                part[y, : xs[gaps[0]] + 1] = m[y, : xs[gaps[0]] + 1]
        ys, xs = np.nonzero(part)
        if len(ys) < 4000:
            continue
        dx, dy = xs - xs.mean(), ys - ys.mean()
        lean = 0.5 * math.atan2(2 * (dx * dy).mean(), (dy * dy).mean() - (dx * dx).mean())  # away from straight down
        if abs(lean) > 0.08:
            out.append((part[:, ::side], lean * side))
    return out


def smooth(x: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian blur in floats: in 8 bits the slope comes out in steps and thin stripes look torn."""
    r = int(sigma * 3)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        x = np.apply_along_axis(np.convolve, axis, x, k, "same")
    return x


def layer(kind: str, pattern: str) -> Image.Image:
    cloth = Image.open(OUT / f"{kind}-cloth.webp").convert("RGBA").resize((N, N), Image.LANCZOS)
    light = np.asarray(Image.open(OUT / f"{kind}-light.webp").convert("RGBA").resize((N, N), Image.LANCZOS)).astype(float) / 255
    alpha = np.asarray(cloth.getchannel("A")).astype(float) / 255
    # folds: where the light layer gets darker or lighter, the cloth tilts and the print shifts
    tone = (light[..., :3].mean(-1) - 0.5) * light[..., 3]
    soft = smooth(tone, 9)
    gy, gx = np.gradient(soft)
    yy, xx = np.mgrid[0:N, 0:N].astype(float)
    u, v = xx - N / 2 + gx * 420, yy - N / 2 + gy * 420
    s = SCALE.get(kind, 1.0)
    if pattern == "leopard":
        tex = leopard_print(s)
        colour, a = tex[(v + N / 2).astype(int).clip(0, N - 1), (u + N / 2).astype(int).clip(0, N - 1)], np.ones((N, N))
    else:
        if pattern != "dots":
            for part, lean in sleeves(alpha > 0.5):
                c, sn = math.cos(lean), math.sin(lean)
                turned = (u * c - v * sn, u * sn + v * c)
                u, v = np.where(part, turned[0], u), np.where(part, turned[1], v)
        colour, a = {"pinstripe": pinstripe, "dots": dots, "tartan": tartan, "argyle": argyle, "breton": breton}[pattern](u, v, s)
    if pattern == "argyle":  # the ribbed hem and cuffs of a knit stay plain
        solid = alpha > 0.5
        rows = np.flatnonzero(solid[:, N // 2])
        plain = yy > rows[-1] - 0.085 * (rows[-1] - rows[0])
        for part, lean in sleeves(solid):
            along = -xx * math.sin(lean) + yy * math.cos(lean)
            plain = np.where(part, along > along[part].max() - 0.1 * np.ptp(along[part]), plain)
        a = a * ~plain.astype(bool)
    px = np.dstack([colour, a * alpha])
    im = Image.fromarray((px.clip(0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    return im.resize((N // 2, N // 2), Image.LANCZOS)


def ink(pattern: str, colour: str) -> str:
    """Twin of patternInk in the app (components/garments.tsx)."""
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb(colour))
    if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.35:
        return "#F3EEE3"
    return {"pinstripe": "#4A6284", "breton": "#1F2C4A"}.get(pattern, "#26262B")


def shown(kind: str, pattern: str, over: Image.Image, colour: str) -> Image.Image:
    cloth, light = (Image.open(OUT / f"{kind}-{x}.webp").convert("RGBA") for x in ("cloth", "light"))
    if pattern in ("pinstripe", "dots", "breton"):
        over = Image.merge("RGBA", (*Image.new("RGB", over.size, ink(pattern, colour)).split(), over.getchannel("A")))
    over = over.copy()
    over.alpha_composite(light)
    return preview(cloth, over, colour, "#EFEAE1")


def write_map() -> None:
    keys = [f"{k}-{p}" for p, kinds in TYPES.items() for k in sorted(kinds) if (OUT / f"{k}-{p}.webp").exists()]
    lines = "".join(f"  '{k}': require('../../assets/garments/{k}.webp'),\n" for k in keys)
    MAP.write_text("// Pattern layers over the garment photos: '<type>-<pattern>'. Written by backend/evals/build_patterns.py.\n"
                   f"export const GARMENT_PATTERNS: Record<string, number> = {{\n{lines}}};\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="type-pattern, comma separated")
    ap.add_argument("--sheet", default="", help="also write a preview sheet here")
    args = ap.parse_args()
    only = set(filter(None, args.only.split(",")))
    cells = []
    for pattern, kinds in TYPES.items():
        for kind in sorted(kinds):
            if only and f"{kind}-{pattern}" not in only:
                continue
            if not (OUT / f"{kind}-cloth.webp").exists():
                print(f"{kind}-{pattern}: no photo of this garment yet")
                continue
            over = layer(kind, pattern)
            path = OUT / f"{kind}-{pattern}.webp"
            over.save(path, quality=78, alpha_quality=82, method=6)
            print(path.name, path.stat().st_size // 1024, "KB")
            cells += [shown(kind, pattern, over, c) for c in (("#C99C61",) if pattern == "leopard" else ("#7C2F2C", "#EFE8DA", "#1F2A44"))]
    write_map()
    to_server()
    if args.sheet and cells:
        cols = 9
        sheet = Image.new("RGB", (cols * 240, -(-len(cells) // cols) * 240), "#EFEAE1")
        for n, im in enumerate(cells):
            sheet.paste(im.resize((240, 240), Image.LANCZOS), (n % cols * 240, n // cols * 240))
        sheet.save(args.sheet, quality=90)


if __name__ == "__main__":
    main()
