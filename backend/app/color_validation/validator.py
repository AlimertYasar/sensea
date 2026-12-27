"""Deterministic colour validation of one outfit against its emotion palette.

Rules (see docs/research/color-validation-spec.md):
  1. Emotion colour: at least one piece close to one of the palette's three accent colours (same redmean
     distance threshold the eval already uses) or in a shade that colour is worn in (shades.py), unless the palette itself is neutral-led and the outfit is
     entirely neutral.
  2. At most two vivid colours; neutrals and muted tones are free.
  3. Two vivid colours must be the same hue family, analogous, or a complementary pair with one side muted.
  4. Two major garments in nearly-but-not-quite identical dark tones (black + charcoal, navy + black) clash.
  5. Avoided colour families never appear on suggested pieces.
  6. A colour name must describe its hex.
  7. At most three colours in the whole outfit, neutrals included, counted the way a person would (`tones`).
The user's own wardrobe pieces are judged too, but correction never recolours them (they are real clothes).
"""

from __future__ import annotations

from itertools import combinations

from ..catalog import family
from ..color_science import color_distance, family_of, name_fits
from ..schemas import OutfitItem
from .harmony import SAME_HUE, ColorInfo, dark_clash, hue_distance, info, tone, vivid_pair_ok
from .models import Issue, ValidationResult
from .shades import is_shade_of

# Same threshold as evals/run.py CLOSE ("this palette colour"); redmean distance from color_science.
ACCENT_CLOSE = 80
MAJOR = {"top", "bottom", "outer"}
MAX_TONES = 3
# Jewellery and eyewear are too small to count as a colour of the outfit
UNCOUNTED = family({"necklace", "watch", "sunglasses"}) | {"eyeglasses"}
# vivid pieces in the same hue family (shades and tints of one hue) count as one colour, not several


def accents(palette: list[str]) -> list[str]:
    """The palette's three accent colours (the last two swatches are the light and dark neutrals)."""
    return palette[:3] if len(palette) >= 5 else palette[: max(1, len(palette) - 2)] if len(palette) > 2 else palette


def neutral_dominant(palette: list[str]) -> bool:
    """A neutral-led palette (e.g. sad / anxious / tired 'in tune'): its lead accent and most accents are neutral."""
    acc = accents(palette)
    if not acc:
        return True
    neutral = [info(h).neutral for h in acc]
    return neutral[0] and sum(neutral) >= 2


def carries_emotion(hx: str, palette: list[str]) -> bool:
    """The accent itself, or the deep or pale shade that colour is worn in."""
    return any(color_distance(hx, a) < ACCENT_CLOSE or is_shade_of(hx, a) for a in accents(palette))


def tones(items: list[OutfitItem]) -> set[str]:
    """The colours a person would count in the outfit; a leopard print is a brown."""
    return {"brown" if i.pattern == "leopard" else tone(info(i.color_hex)) for i in items if i.type not in UNCOUNTED}


def vivid_groups(infos: list[ColorInfo]) -> list[list[int]]:
    """Indexes of vivid pieces, grouped by hue family (a monochrome look is one colour)."""
    groups: list[list[int]] = []
    for n, c in enumerate(infos):
        if not c.vivid:
            continue
        for g in groups:
            if hue_distance(infos[g[0]].h, c.h) <= SAME_HUE:
                g.append(n)
                break
        else:
            groups.append([n])
    return groups


def validate(items: list[OutfitItem], palette: list[str], avoid: set[str] = frozenset(),
             check_emotion: bool = True) -> ValidationResult:
    infos = [info(i.color_hex) for i in items]
    res = ValidationResult(neutral_dominant=neutral_dominant(palette))
    issues = res.issues

    if check_emotion and palette:
        res.emotion_ok = any(carries_emotion(i.color_hex, palette) for i in items) or (
            res.neutral_dominant and all(c.neutral for c in infos))
        if not res.emotion_ok:
            issues.append(Issue("emotion_missing", detail="no piece carries an accent colour of the mood palette"))

    groups = vivid_groups(infos)
    res.vivid_count = len(groups)
    if len(groups) > 2:
        issues.append(Issue("too_many_vivid", tuple(g[0] for g in groups), f"{len(groups)} vivid colours"))
    for g1, g2 in combinations(groups, 2):
        a, b = infos[g1[0]], infos[g2[0]]
        if not vivid_pair_ok(a, b):
            issues.append(Issue("vivid_clash", (g1[0], g2[0]), f"{a.hex} vs {b.hex}"))

    counted = tones(items)
    if len(counted) > MAX_TONES:
        loose = tuple(n for n, i in enumerate(items) if i.type not in UNCOUNTED)
        issues.append(Issue("too_many_colours", loose, ", ".join(sorted(counted))))

    major = [n for n, i in enumerate(items) if i.slot in MAJOR]
    for x, y in combinations(major, 2):
        if dark_clash(infos[x], infos[y]):
            issues.append(Issue("dark_clash", (x, y), f"{items[x].color_hex} vs {items[y].color_hex}"))

    for n, it in enumerate(items):
        if avoid and not it.wardrobe_id and family_of(it.color_hex) in avoid:
            issues.append(Issue("avoided_color", (n,), family_of(it.color_hex)))
        if not it.wardrobe_id and not name_fits(it.color_name, it.color_hex):
            issues.append(Issue("name_mismatch", (n,), it.color_name))
    return res
