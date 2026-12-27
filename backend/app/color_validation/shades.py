"""The shades a feeling's colour is worn in.

A palette's accent is a screen colour; clothes come in deep or pale versions of it. These are the ones people really wear
as the single coloured piece of an outfit (burgundy, forest, olive, pale blue, blush...), noted from about 900 outfits
(seen_outfits.py). Wearing one of them counts as wearing the feeling's colour when it is of the same hue.
"""

from __future__ import annotations

from ..color_science import family_of
from .harmony import delta_e, hue_distance, info

SHADES: dict[str, tuple[str, str]] = {
    "#EADDB0": ("Tereyağı", "Butter"), "#CDB290": ("Açık deve tüyü", "Tan"), "#A48A66": ("Koyu bej", "Dark beige"),
    "#8E4A2F": ("Kiremit", "Rust"), "#D3A596": ("Soluk mercan", "Faded coral"), "#6E2839": ("Bordo", "Burgundy"),
    "#B07A80": ("Gül kurusu", "Dusty rose"), "#D3A3A8": ("Eski gül", "Old rose"), "#E6CBCC": ("Pudra pembesi", "Powder pink"),
    "#B7C9DB": ("Pudra mavisi", "Powder blue"), "#8AA3BB": ("Dumanlı mavi", "Smoky blue"), "#465D82": ("Denim mavisi", "Denim blue"),
    "#A3AE95": ("Adaçayı", "Sage"), "#8FA898": ("Okaliptüs yeşili", "Eucalyptus green"), "#2F4034": ("Orman yeşili", "Forest green"),
    "#C6C0D6": ("Lila", "Lilac"), "#9690AE": ("Lavanta", "Lavender"), "#4C3550": ("Mürdüm moru", "Plum purple"),
}
SHADE_HUE = 34.0  # a shade of another hue is another colour, not a calmer one
CALM_CHROMA = 0.035  # a colour at or below this is already calm enough to wear as it is


def shades_of(hx: str) -> list[str]:
    """The shades this colour can be worn in; empty when it is calm enough itself."""
    c = info(hx)
    if c.C <= CALM_CHROMA:
        return []
    return [s for s in SHADES if hue_distance(info(s).h, c.h) <= SHADE_HUE]


def shade_near(hx: str, like: str | None = None, avoid: set[str] = frozenset()) -> str:
    """The shade of this colour closest to it, or the one as deep or as pale as the colour it takes the place of."""
    options = [s for s in shades_of(hx) if family_of(s) not in avoid]
    if not options:
        return hx.upper()
    c, L = info(hx), info(like).L if like else info(hx).L

    def cost(s: str) -> float:
        return abs(info(s).L - L) + hue_distance(info(s).h, c.h) / 150 + 0.3 * delta_e(s, hx)

    return min(options, key=cost)


def is_shade_of(hx: str, accent: str) -> bool:
    return any(delta_e(hx, s) < 0.02 for s in shades_of(accent))
