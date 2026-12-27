"""Automatic, minimal colour correction. Never drops an outfit and never changes a garment's type.

Order of preference for a replacement colour: a colour from the outfit's own emotion palette, then a classic
neutral; never a colour family the user avoids. Only suggested pieces are recoloured (the user's own wardrobe
pieces are real clothes). After every change the whole outfit is validated again.
"""

from __future__ import annotations

import re

from ..color_science import _NAME_WORDS, avoid_safe, family_of, name_fits, name_for
from ..schemas import Outfit, OutfitItem
from .harmony import delta_e, info
from .models import CorrectionResult, ValidationResult
from .shades import shade_near
from .validator import accents, carries_emotion, validate

# Classic wardrobe neutrals (black, white, cream, grey, navy, beige, camel, brown, denim blue)
NEUTRALS = ["#1C1C22", "#F4F2EE", "#EFE6D2", "#9A9AA0", "#1F2A44", "#D8C7A8", "#B8875A", "#6B4A34", "#4A6A8F"]
MAX_STEPS = 4
# rough order in which pieces are recoloured first when several would fix an issue: small pieces first,
# so the big blocks that carry the mood keep their colour
SLOT_COST = {"accessory": 0, "shoes": 1, "outer": 2, "bottom": 2, "top": 3, "one_piece": 3}


def _candidates(palette: list[str], avoid: set[str], base: tuple[str, ...] = ()) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    if base:  # an outfit with a colour way: its own colours, then neutrals; the feeling's colour in the shades it is worn in
        worn = [shade_near(h) for h in accents(palette)]
        tiers = ((0, base), (0, [h for h in palette if info(h).neutral]), (1, NEUTRALS), (2, worn), (3, palette))
    else:
        tiers = ((0, palette), (1, NEUTRALS))
    for tier, colours in tiers:
        for h in colours:
            h = h.upper()
            if family_of(h) in avoid or any(h == c for c, _ in out):
                continue
            out.append((h, tier))
    return out


def _score(res: ValidationResult) -> int:
    # an emotion colour lost or an avoided colour weighs more than a style clash
    weight = {"emotion_missing": 3, "avoided_color": 3}
    return sum(weight.get(i.code, 1) for i in res.issues)


_COLOUR_WORD = re.compile(r"\b(" + "|".join(sorted({w for ws in _NAME_WORDS.values() for w in ws}, key=len, reverse=True))
                          + r")\b", re.IGNORECASE)


def recolor(item: OutfitItem, hx: str, locale: str) -> OutfitItem:
    """Same garment, new colour: hex, colour name and any colour word in its name are kept truthful."""
    name = item.name
    if not name_fits(name, hx):
        stripped = re.sub(r"\s+", " ", _COLOUR_WORD.sub("", name)).strip(" -,")
        name = stripped[:1].upper() + stripped[1:] if stripped else item.type
    return item.model_copy(update={"color_hex": hx, "color_name": name_for(hx, locale), "name": name})


def _fix_text(text: str, old: OutfitItem, new: OutfitItem) -> str:
    if old.color_name and old.color_name != new.color_name:
        text = re.sub(re.escape(old.color_name), new.color_name, text, flags=re.IGNORECASE)
    return text


def with_items(outfit: Outfit, items: list[OutfitItem]) -> Outfit:
    """The outfit with recoloured pieces (same pieces, same order); its texts name the new colours."""
    texts = {k: getattr(outfit, k) for k in ("why", "why_colors", "why_pieces", "tip")}
    for old, new in zip(outfit.items, items):
        texts = {k: (_fix_text(v, old, new) if v else v) for k, v in texts.items()}
    return outfit.model_copy(update={"items": items, **texts})


def correct(outfit: Outfit, palette: list[str], avoid: set[str] = frozenset(), locale: str = "tr",
            base: tuple[str, ...] = ()) -> tuple[Outfit, CorrectionResult]:
    """`base`: the colours of the outfit's style (style_colors), as good a replacement as the palette."""
    items = list(outfit.items)
    before = validate(items, palette, avoid)
    if before.ok:
        return outfit, CorrectionResult(before=before, after=before)

    # a colour name that doesn't describe its hex: rename first (cheap, changes no colour)
    for n, it in enumerate(items):
        if not it.wardrobe_id and not name_fits(it.color_name, it.color_hex):
            items[n] = it.model_copy(update={"color_name": name_for(it.color_hex, locale)})

    cands = _candidates(palette, avoid, base)
    changed: set[int] = set()
    current = validate(items, palette, avoid)
    for _ in range(MAX_STEPS):
        if current.ok:
            break
        involved = {n for i in current.issues for n in i.items}
        if any(i.code == "emotion_missing" for i in current.issues):
            involved |= set(range(len(items)))
        best = None
        for n in sorted(involved):
            it = items[n]
            if it.wardrobe_id:
                continue
            for hx, tier in cands:
                if hx == it.color_hex.upper():
                    continue
                trial = items[:n] + [recolor(it, hx, locale)] + items[n + 1:]
                res = validate(trial, palette, avoid)
                key = (_score(res), 0 if n in changed else 1, tier, SLOT_COST.get(it.slot, 2),
                       delta_e(hx, it.color_hex))
                if best is None or key < best[0]:
                    best = (key, n, trial, res)
        if best is None or _score(best[3]) >= _score(current):
            break
        _, n, items, current = best
        changed.add(n)

    used_fallback = False
    if any(i.code != "too_many_colours" for i in current.issues):  # own clothes may bring a fourth colour: no reason to start over
        items, extra = _safe_fallback(items, palette, avoid, locale)
        changed |= extra
        current = validate(items, palette, avoid)
        used_fallback = True

    fixed = with_items(outfit, items)
    return fixed, CorrectionResult(before=before, after=current, changed=sorted(changed), used_fallback=used_fallback)


def _safe_fallback(items: list[OutfitItem], palette: list[str], avoid: set[str], locale: str) -> tuple[list[OutfitItem], set[int]]:
    """Last resort: one accent piece in the lead mood colour, everything else suggested in the palette's neutrals."""
    items = list(items)
    changed: set[int] = set()
    free = [n for n, it in enumerate(items) if not it.wardrobe_id]
    if not free:
        return items, changed
    acc = [a for a in accents(palette) if family_of(a) not in avoid] or accents(palette)
    lead = avoid_safe(acc[0], avoid, palette) if acc else None
    light, dark = (palette[3], palette[4]) if len(palette) >= 5 else (NEUTRALS[1], NEUTRALS[0])
    light, dark = avoid_safe(light, avoid, NEUTRALS), avoid_safe(dark, avoid, NEUTRALS)
    has_accent = any(carries_emotion(it.color_hex, palette) for it in items)
    order = sorted(free, key=lambda n: ({"top": 0, "one_piece": 0, "outer": 1, "accessory": 2}.get(items[n].slot, 3)))
    accent_n = None if has_accent or not lead else order[0]
    for n in free:
        it = items[n]
        if n == accent_n:
            target = lead
        elif carries_emotion(it.color_hex, palette) and accent_n is None:
            accent_n = n  # keep the first piece that already carries the mood
            continue
        else:
            target = dark if it.slot in ("bottom", "shoes", "outer") else light
        if target and target.upper() != it.color_hex.upper():
            items[n] = recolor(it, target.upper(), locale)
            changed.add(n)
    return items, changed
