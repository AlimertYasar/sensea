"""Perceptual colour features for outfit validation.

Uses OKLab / OKLCH (Ottosson, 2020): a perceptual space where Euclidean distance and hue angles behave far
better than in RGB or HSL. This is separate from color_science.color_distance() (weighted RGB "redmean"),
which stays as it is for its existing callers; the validator only uses that one for the emotion-palette
closeness check, where its existing threshold is already calibrated (see CLOSE below).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Thresholds (engineering heuristics, documented in docs/research/color-validation-spec.md)
NEUTRAL_CHROMA = 0.045       # below this any colour reads as grey/black/white
EARTH_CHROMA = 0.115         # warm earth tones (cream, beige, camel, brown) up to this chroma read as neutral
EARTH_HUE = (35.0, 95.0)     # OKLCH hue range of those earth tones
DENIM_CHROMA = 0.11          # muted mid blues (denim) read as neutral
DENIM_HUE = (225.0, 275.0)
DENIM_L = (0.35, 0.68)
NAVY_L = 0.40                # dark blues below this lightness read as navy (neutral)
VIVID_CHROMA = 0.10          # non-neutral colours from here up count as vivid
LOW_SAT_CHROMA = 0.15        # a vivid colour below this is "low saturation" for complementary pairs
SAME_HUE = 25.0
ANALOGOUS_HUE = 45.0
COMPLEMENT = (150.0, 210.0)
DARK_L = 0.38                # "dark tone" (OKLab L) for the similar-dark conflict: black, charcoal, navy
DARK_SAME = 0.02             # closer than this: the same colour on purpose (tonal), not a clash
DARK_NEAR = 0.16             # closer than this (but not the same): an awkward near-match
LIGHT_L = 0.83               # white, ivory, cream, oat: one light colour to the eye
CREAM_HUE = (50.0, 110.0)    # hues of cream and ivory; a pale pink is a pink
GREY_CHROMA = 0.02           # below this a colour is black or grey, not a brown or a blue
RUST = (47.0, 0.085)         # redder and stronger than these: rust, a colour, not a brown
SLATE = (0.5, 0.03)          # darker than the first and duller than the second: a slate reads as a grey too
BLACK_L = 0.42               # greys darker than this read with black


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def oklab(hx: str) -> tuple[float, float, float]:
    hx = hx.lstrip("#")
    r, g, b = (_lin(int(hx[i:i + 2], 16) / 255) for i in (0, 2, 4))
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = (math.copysign(abs(v) ** (1 / 3), v) for v in (l, m, s))
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def oklch(hx: str) -> tuple[float, float, float]:
    L, a, b = oklab(hx)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def delta_e(a: str, b: str) -> float:
    """Perceptual difference in OKLab (about 0.02 = just noticeable, 0.1+ = clearly different)."""
    return math.dist(oklab(a), oklab(b))


def hue_distance(h1: float, h2: float) -> float:
    """Circular hue distance in degrees (0..180): 350° and 10° are 20° apart, not 340°."""
    d = abs(h1 - h2) % 360
    return 360 - d if d > 180 else d


@dataclass(frozen=True)
class ColorInfo:
    hex: str
    L: float
    C: float
    h: float
    neutral: bool
    vivid: bool


def info(hx: str) -> ColorInfo:
    L, C, h = oklch(hx)
    neutral = (C < NEUTRAL_CHROMA                                   # black, white, greys
               or (C < EARTH_CHROMA and EARTH_HUE[0] <= h <= EARTH_HUE[1])  # cream, beige, camel, brown
               or (C < DENIM_CHROMA and DENIM_HUE[0] <= h <= DENIM_HUE[1] and DENIM_L[0] <= L <= DENIM_L[1])  # denim
               or (L < NAVY_L and DENIM_HUE[0] - 15 <= h <= DENIM_HUE[1]))  # navy
    return ColorInfo(hx.upper(), L, C, h, neutral, not neutral and C >= VIVID_CHROMA)


def tone(c: ColorInfo) -> str:
    """The colour a person would count: light, black, grey, brown, blue (navy, denim), or a hue of its own."""
    if c.L >= LIGHT_L and (c.C < GREY_CHROMA or c.C < NEUTRAL_CHROMA and CREAM_HUE[0] <= c.h <= CREAM_HUE[1]):
        return "light"
    if c.C < GREY_CHROMA or c.L < SLATE[0] and c.C < SLATE[1] and c.h > 180:
        return "black" if c.L < BLACK_L else "grey"
    if DENIM_HUE[0] - 15 <= c.h <= DENIM_HUE[1] + 5:
        return "blue"
    if c.C >= RUST[1] and c.h < RUST[0]:
        return f"hue{round(c.h / 30) % 12}"
    if c.L < LIGHT_L and EARTH_HUE[0] - 15 <= c.h <= EARTH_HUE[1] and (c.neutral or c.L < 0.5) and c.C < EARTH_CHROMA:
        return "brown"
    return f"hue{round(c.h / 30) % 12}"


def relation(a: ColorInfo, b: ColorInfo) -> str | None:
    """How two vivid colours relate: 'same', 'analogous', 'complementary', or None (unrelated)."""
    d = hue_distance(a.h, b.h)
    if d <= SAME_HUE:
        return "same"
    if d <= ANALOGOUS_HUE:
        return "analogous"
    if d >= COMPLEMENT[0]:  # 150..210 degrees apart; the circular distance is at most 180
        return "complementary"
    return None


def vivid_pair_ok(a: ColorInfo, b: ColorInfo) -> bool:
    rel = relation(a, b)
    if rel in ("same", "analogous"):
        return True
    if rel == "complementary":
        return min(a.C, b.C) < LOW_SAT_CHROMA  # balanced: one side muted
    return False


def dark_clash(a: ColorInfo, b: ColorInfo) -> bool:
    """Two dark tones that are nearly, but not quite, the same (black + charcoal, navy + black)."""
    if a.L >= DARK_L or b.L >= DARK_L:
        return False
    d = delta_e(a.hex, b.hex)
    return DARK_SAME < d < DARK_NEAR
