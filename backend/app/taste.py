"""What the user told us about their taste: style mix, preferred cut and garment types never to suggest.

Colour comes from the style's colour ways and the feeling's palette (style_colors.py); taste only decides which pieces, cuts and fabrics are suggested.
`replace_avoided` runs inside postprocess.finalize, after the weather rules and before the colour validation.
The user's own wardrobe pieces are never touched: what they own can always be worn.
"""

from __future__ import annotations

import re

from . import weather_rules
from .catalog import GARMENTS, MENSWEAR_BLOCK, basic
from .schemas import OutfitItem

# Cut words in the (English) names of the style catalogue. A piece without one suits every preference.
_CUTS = {
    "slim": re.compile(r"\b(slim|tapered|fitted|skinny|fine-gauge|column)\b", re.IGNORECASE),
    "relaxed": re.compile(r"\b(relaxed|oversized|boxy|wide-leg|baggy|flowy|cargo|chunky|heavyweight)\b", re.IGNORECASE),
}


AGE_NOTE = {
    "13-17": "A teenager: comfortable, age-appropriate pieces, nothing revealing or overly formal.",
    "45+": "Well-cut, current pieces that sit well; never dated or old-fashioned.",
    None: "Let the cuts and proportions feel natural and current for that age.",
}


# --------------------------------------------------------------------------- style mix
def style_shares(req) -> list[tuple[str, int]]:
    """The styles to blend with their shares in percent (sum 100), biggest first; empty without weights."""
    weights = getattr(req, "style_weights", None) or {}
    picked = [(s, weights.get(s, 0.0)) for s in req.style_mix]
    picked = [(s, w) for s, w in picked if w > 0]
    total = sum(w for _, w in picked)
    if not total:
        return []
    exact = sorted(((s, 100 * w / total) for s, w in picked), key=lambda x: -x[1])
    shares = {s: int(v) for s, v in exact}
    for s, _ in sorted(exact, key=lambda x: int(x[1]) - x[1])[: 100 - sum(shares.values())]:
        shares[s] += 1  # largest remainders get the missing points
    return [(s, shares[s]) for s, _ in exact]


def prompt_lines(req) -> list[str]:
    """Per-request prompt lines for the style mix and the cut (the avoided types and colours are in the preferences)."""
    lines = []
    shares = style_shares(req)
    if len(shares) > 1:
        mix = ", ".join(f"{n}% {s}" for s, n in shares)
        lines.append(f"Style mix: {mix}; lean on the first, borrow from the others.")
    elif shares:
        lines.append(f"Style mix: 100% {shares[0][0]}.")
    fit = getattr(req, "fit_pref", None)
    cuts = [f"{cut} {slot}" for slot, cut in (("top", fit.top), ("bottom", fit.bottom)) if cut] if fit else []
    if cuts:
        lines.append(f"Fit preference (cut of the pieces you suggest): {', '.join(cuts)}. Say the cut in the name when it helps.")
    if lines:
        lines.append("Style and fit only decide garment types, cuts and fabrics: the colours come from the style colours and the feeling's palette.")
    if age := getattr(req, "age_range", None):
        lines.append(f"Age range: {age}. {AGE_NOTE.get(age, AGE_NOTE[None])} Style, feeling and occasion still lead. Never mention age in any text.")
    return lines


# --------------------------------------------------------------------------- cut
def cut_of(name: str) -> str | None:
    """slim / relaxed when the catalogue name says so, else None."""
    return next((cut for cut, words in _CUTS.items() if words.search(name)), None)


def prefer_cut(pieces: list, slot: str, req) -> list:
    """Catalogue pieces (type, english name, ...) without those cut against the preference, if any are left."""
    fit = getattr(req, "fit_pref", None)
    want = getattr(fit, slot, None) if fit and slot in ("top", "bottom") else None
    if not want:
        return pieces
    exact = [p for p in pieces if cut_of(p[1]) == want]
    return exact or [p for p in pieces if cut_of(p[1]) is None] or pieces


# --------------------------------------------------------------------------- types never to suggest
def avoided(req) -> set[str]:
    return set(req.prefs.avoid_types) if req.prefs else set()


def stand_in(slot: str, req, palette: list[str], colour: str | None, salt: str, avoid: set[str]) -> OutfitItem | None:
    """Another piece for the same place in the same colour (None: a palette colour). The avoided types always
    hold; when nothing suits both the weather and the occasion, the occasion gives way first, then the weather (closed
    shoes before open ones)."""
    from . import wardrobe_first

    avoid_c = set(req.prefs.avoid_colors) if req.prefs else set()
    piece = wardrobe_first.suggest(slot, req, palette, avoid_c=avoid_c, avoid_t=avoid, hex_hint=colour, salt=salt)
    if piece is not None or slot in ("accessory", "outer", "one_piece"):
        return piece  # an extra layer or accessory can simply be left out
    left = [t for t, s in GARMENTS.items() if s == slot and t not in avoid and not (req.fit == "menswear" and t in MENSWEAR_BLOCK)]
    left.sort(key=lambda t: (not weather_rules.piece_ok(t, req.weather, req.prefs), t in weather_rules.OPEN_SHOES))
    return wardrobe_first.named_piece(slot, left[0], req, colour or (palette or ["#1C1C22"])[-1], avoid_c, palette) if left else None


def replace_avoided(items: list[OutfitItem], req, palette: list[str], salt: str = "",
                    extra: set[str] = frozenset()) -> list[OutfitItem]:
    """No suggested piece is of an avoided type (or an `extra` one): each one gives way to a different type in its place."""
    avoid = avoided(req) | extra
    if not avoid:
        return items
    out: list[OutfitItem] = []
    for it in items:
        if it.wardrobe_id or it.type not in avoid:
            out.append(it)
            continue
        taken = {x.type for x in [*items, *out] if x.slot == it.slot}
        # a second accessory should not repeat the first one
        piece = stand_in(it.slot, req, palette, it.color_hex, salt + it.type, avoid | (taken if it.slot == "accessory" else set()))
        if piece is not None:
            out.append(piece)
        elif it.slot == "one_piece":  # no dresses at all: a top and a bottom instead
            halves = [stand_in("top", req, palette, it.color_hex, salt, avoid),
                      stand_in("bottom", req, palette, (palette or [it.color_hex])[-1], salt, avoid)]
            out += [h for h in halves if h] if all(halves) else [it]
        elif it.slot not in ("accessory", "outer"):
            out.append(it)  # every type of this place is avoided: an outfit still needs it
    return out

