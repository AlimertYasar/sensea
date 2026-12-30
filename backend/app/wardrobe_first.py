"""Wardrobe first: build outfits from the user's own clothes and let suggestions fill only the gaps.

Runs inside postprocess.finalize (for the LLM and the fallback engine alike) whenever a wardrobe list was sent.

An owned piece is used when
  - its type suits the weather (weather_rules) and the occasion (OCCASION_BLOCK), and its warmth the temperature,
  - its colour suits the outfit's emotion palette (neutral / muted, or near a palette swatch) and does not clash
    with the other owned pieces (the colour validator's harmony rules; suggested pieces can still be recoloured).
Otherwise its place goes to another owned piece that fits, or to a suggested piece (source "ai"). A suggested
piece is never a generic "plain white tee": it is a specific piece from the style catalogue in a palette colour,
and the colour validator tunes it afterwards. Owned pieces are never recoloured or retyped.
"""

from __future__ import annotations

import hashlib

from . import taste, weather_rules
from .catalog import GARMENTS, MENSWEAR_BLOCK, family
from .color_science import avoid_safe, color_distance, name_for
from .color_validation import MAX_TONES, info, tones, validate
from .schemas import OutfitItem, WardrobeItem

CORE = ("outer", "top", "one_piece", "bottom", "shoes")
HARMONY = {"too_many_vivid", "vivid_clash", "dark_clash"}
# A vivid owned piece must be at least this close (redmean, color_science.color_distance) to a palette swatch.
# ACCENT_CLOSE (80) means "this exact palette colour"; this is looser: "in the palette's colour family".
PALETTE_NEAR = 130
# Garment types that don't suit an occasion (owned pieces and suggestions; the model is told the same).
OCCASION_BLOCK: dict[str, set[str]] = {
    "work": (family({"hoodie", "tank", "joggers", "shorts", "cap", "beanie", "sandals"}) - {"beret", "mules"}) | {
        "crop_tee", "jersey", "camisole", "lace_cami", "off_shoulder", "track_jacket", "mini_skirt", "ruffle_mini", "denim_mini",
        "wrap_skort", "windbreaker", "zip_training_top", "clogs", "duffel", "overalls",
        "layered_tee", "rugby_shirt", "flannel_shirt", "kimono", "lined_boots", "skate_shoes",
        "shearling_boots", "platform_shearling", "shearling_slippers"},
    "sport": family({"heels", "loafers", "blazer", "coat", "dress", "skirt", "blouse", "shirt", "necklace", "trousers",
                     "jeans", "boots"})
    | {"leather_jacket", "suede_fringe", "tie", "ring", "bracelet", "tights", "wide_belt", "suede_jacket", "overshirt", "straw_bag", "kimono", "skate_shoes", "steel_watch"},
    "travel": family({"heels"}),
    "date": set(),
    "night_out": set(),
    "everyday": set(),
}
TYPE_NAMES = {  # used only when the style catalogue has nothing for a slot
    "top": ("Örme üst", "Knit top", "knit"), "bottom": ("Kumaş pantolon", "Tailored trousers", "trousers"),
    "one_piece": ("Midi elbise", "Midi dress", "dress"), "shoes": ("Deri sneaker", "Leather sneakers", "sneakers"),
    "outer": ("Astarlı ceket", "Lined jacket", "jacket"), "accessory": ("Deri çanta", "Leather bag", "bag"),
}


def recency_penalty(w: WardrobeItem) -> float:
    """Prefer pieces that haven't been worn for a while; avoid repeating yesterday's clothes."""
    d = w.days_since_worn
    if d is None:
        return -15.0  # never worn yet: nudge it in
    if d <= 2:
        return 160.0
    if d >= 21:
        return -25.0
    return 0.0


def owned_item(w: WardrobeItem) -> OutfitItem:
    return OutfitItem(slot=w.slot, type=w.type if w.type in GARMENTS else "tshirt", name=w.name,
                      color_hex=w.color_hex, color_name=w.color_name or w.name, wardrobe_id=w.id, source="wardrobe", cut=w.cut)


def type_ok(gtype: str, req) -> bool:
    """Weather and occasion rules for a garment type (not warmth, not colour)."""
    slot = GARMENTS.get(gtype)
    if slot is None:
        return False
    if gtype in OCCASION_BLOCK.get(getattr(req, "occasion", "everyday"), set()):
        return False
    w = req.weather
    if slot == "outer" and w:
        if w.temp_c >= weather_rules.HOT_C:
            return False
        need = weather_rules.needed_outer(w, req.prefs)
        return need is None or gtype in need
    return weather_rules.piece_ok(gtype, w, req.prefs)


def piece_fits(w: WardrobeItem, req) -> bool:
    """Can this owned piece be worn today (weather, warmth, occasion)?"""
    weather = req.weather
    if w.slot == "outer" and weather:
        if weather.temp_c >= weather_rules.HOT_C:
            return False
        need = weather_rules.needed_outer(weather, req.prefs)
        if need and not (w.type in need or w.warmth == "warm"):
            return False
        if w.type in OCCASION_BLOCK.get(req.occasion, set()):
            return False
        return True
    if not type_ok(w.type, req):
        return False
    if weather:
        if weather.temp_c >= weather_rules.HOT_C and w.warmth == "warm" and w.slot in ("top", "bottom", "one_piece"):
            return False
        if weather.temp_c <= weather_rules.HEAVY_C and w.warmth == "light" and w.slot in ("bottom", "one_piece"):
            return False
    return True


def colour_fits(items: list[OutfitItem], n: int, palette: list[str]) -> bool:
    """Does the owned piece at items[n] suit the palette and the other owned pieces?

    Clashes with suggested pieces don't count: the colour validator can recolour those, never owned clothes.
    """
    it = items[n]
    c = info(it.color_hex)
    if c.vivid and palette and min(color_distance(it.color_hex, p) for p in palette) >= PALETTE_NEAR:
        return False
    owned = [k for k, x in enumerate(items) if x.wardrobe_id]
    if n not in owned:
        owned.append(n)
        owned.sort()
    sub = [items[k] for k in owned]
    m = owned.index(n)
    res = validate(sub, palette, check_emotion=False)
    for issue in res.issues:
        if issue.code not in HARMONY:
            continue
        if m in issue.items or (issue.code == "too_many_vivid" and c.vivid):
            return False
    return True


def _mood(req, palette: list[str]) -> list[str]:
    """The colours owned pieces are measured against: the feeling's, so none when no feeling was written."""
    return [] if getattr(req, "plain", False) else palette


def _cut_cost(w: WardrobeItem, items: list[OutfitItem], req) -> float:
    """A soft nudge by cut: the user's preferred one first, and not loose on loose outside sporty and streetwear."""
    if not w.cut:
        return 0.0
    want = getattr(getattr(req, "fit_pref", None), w.slot, None) if w.slot in ("top", "bottom") else None
    cost = 0.0 if not want else -20.0 if w.cut == want else 40.0
    other = {"top": "bottom", "bottom": "top"}.get(w.slot)
    loose = any(i.slot == other and i.cut == "relaxed" for i in items)
    if w.cut == "relaxed" and loose and not {"streetwear", "sporty"} & set(req.style_mix):
        cost += 30.0
    return cost


def _crowd_cost(w: WardrobeItem, items: list[OutfitItem], n: int | None) -> float:
    """An owned piece that would bring a fourth colour among the user's own clothes comes after one that doesn't."""
    own = [i for k, i in enumerate(items) if i.wardrobe_id and k != n]
    return 150.0 * max(0, len(tones([*own, owned_item(w)])) - MAX_TONES)


def _rank(w: WardrobeItem, palette: list[str], target: str | None) -> float:
    pal = min((color_distance(w.color_hex, p) for p in palette), default=0.0)
    near = color_distance(w.color_hex, target) * 0.5 if target else 0.0
    return pal + near + recency_penalty(w)


def best_owned(slot: str, items: list[OutfitItem], n: int | None, req, wardrobe: dict[str, WardrobeItem],
               palette: list[str], taken: set[str], allow_taken: bool = True,
               target: str | None = None) -> WardrobeItem | None:
    """The best owned piece for `slot` (placed at items[n], or added when n is None) that fits, or None."""
    in_use = {x.wardrobe_id for k, x in enumerate(items) if x.wardrobe_id and k != n}
    palette = _mood(req, palette)
    cands = []
    for w in wardrobe.values():
        if w.slot != slot or w.id in in_use or (n is not None and items[n].wardrobe_id == w.id):
            continue
        if not piece_fits(w, req):
            continue
        trial = list(items)
        if n is None:
            trial.append(owned_item(w))
            k = len(trial) - 1
        else:
            trial[n] = owned_item(w)
            k = n
        if not colour_fits(trial, k, palette):
            continue
        cands.append(w)
    fresh = [w for w in cands if w.id not in taken]
    pool = fresh or (cands if allow_taken else [])
    return min(pool, key=lambda w: _rank(w, palette, target) + _cut_cost(w, items, req) + _crowd_cost(w, items, n),
               default=None)


def named_piece(slot: str, gtype: str, req, hx: str, avoid_c: set[str], palette: list[str]) -> OutfitItem:
    """A suggested piece of exactly this type, with the catalogue's name for it."""
    from .fallback import WARDROBE

    name_i = 2 if req.locale == "tr" else 1
    styles = [*req.style_mix, *WARDROBE]
    known = next((p for st in styles for p in WARDROBE[st].get(slot, []) if p[0] == gtype), None)
    name = known[name_i] if known else weather_rules.NAMES.get(gtype, (gtype, gtype))[name_i % 2]
    hx = avoid_safe(hx.upper(), avoid_c, palette)
    return OutfitItem(slot=slot, type=gtype, name=name, color_hex=hx, color_name=name_for(hx, req.locale), source="ai")


def suggest(slot: str, req, palette: list[str], *, avoid_c: set[str], avoid_t: set[str],
            prefer_type: str | None = None, hex_hint: str | None = None, salt: str = "") -> OutfitItem | None:
    """A specific suggested piece for a slot, from the style catalogue, in a palette colour."""
    from .fallback import WARDROBE, _allowed  # the fallback's style catalogue (imported late: it imports us)

    name_i = 2 if req.locale == "tr" else 1
    menswear = req.fit == "menswear"

    def ok(p) -> bool:
        t = p[0]
        if t in avoid_t or not type_ok(t, req):
            return False
        if menswear and t in MENSWEAR_BLOCK:
            return False
        return _allowed(p, req)

    styles = list(req.style_mix) + [s for s in WARDROBE if s not in req.style_mix]
    pool = []
    for st in styles:
        pool = taste.prefer_cut([p for p in WARDROBE[st].get(slot, []) if ok(p)], slot, req)
        if pool:
            break
    if prefer_type:
        pool = [p for p in pool if p[0] == prefer_type] or pool
    if pool:
        h = int(hashlib.sha256(f"{req.text}|{slot}|{salt}".encode()).hexdigest()[:6], 16)
        gtype, name = pool[h % len(pool)][0], pool[h % len(pool)][name_i]
    else:
        tr_name, en_name, gtype = TYPE_NAMES[slot]
        if gtype in avoid_t or not type_ok(gtype, req) or (menswear and gtype in MENSWEAR_BLOCK):
            gtype = next((t for t, s in GARMENTS.items() if s == slot and t not in avoid_t and type_ok(t, req)
                          and not (menswear and t in MENSWEAR_BLOCK)), None)
            if gtype is None:
                return None
            tr_name = en_name = weather_rules.NAMES.get(gtype, (gtype, gtype))[0 if req.locale == "tr" else 1]
        name = tr_name if req.locale == "tr" else en_name
    pal = palette or ["#1C1C22", "#F4F2EE"]
    # accent on the top / one piece, the second accent on an accessory, neutrals on the rest
    pick = {"top": 0, "one_piece": 0, "accessory": 2, "outer": 4, "bottom": 4, "shoes": 3}.get(slot, 0)
    hx = hex_hint or pal[min(pick, len(pal) - 1)]
    hx = avoid_safe(hx.upper(), avoid_c, palette)
    return OutfitItem(slot=slot, type=gtype, name=name, color_hex=hx, color_name=name_for(hx, req.locale), source="ai")


def arrange(items: list[OutfitItem], req, wardrobe: dict[str, WardrobeItem], palette: list[str],
            taken: set[str], anchors: set[str]) -> list[OutfitItem]:
    """One outfit, wardrobe first. `taken` = owned pieces already used by the other outfit (avoided if possible)."""
    avoid_c = set(req.prefs.avoid_colors) if req.prefs else set()
    avoid_t = set(req.prefs.avoid_types) if req.prefs else set()
    items = list(items)
    gone: OutfitItem | None = None

    # 1. owned pieces that don't fit today (or repeat the other outfit while there is another choice) are replaced
    for k in range(len(items)):
        it = items[k]
        if not it.wardrobe_id or it.wardrobe_id in anchors:
            continue
        w = wardrobe.get(it.wardrobe_id)
        fits = w is not None and piece_fits(w, req) and colour_fits(items, k, _mood(req, palette))
        repeat = it.wardrobe_id in taken
        if fits and not repeat:
            continue
        alt = best_owned(it.slot, items, k, req, wardrobe, palette, taken, allow_taken=False)
        if alt is not None:
            items[k] = owned_item(alt)
        elif not fits:
            sub = suggest(it.slot, req, palette, avoid_c=avoid_c, avoid_t=avoid_t,
                          prefer_type=it.type if type_ok(it.type, req) else None, salt=f"{k}{it.wardrobe_id}")
            if sub is not None:
                items[k] = sub
            elif it.slot == "one_piece":  # nothing to put in a dress's place: a top and a bottom (step 3) instead
                gone = it
    items = [i for i in items if i is not gone]

    # 2. a suggested piece gives way to an owned piece that fits the same place
    for k in range(len(items)):
        it = items[k]
        if it.wardrobe_id:
            continue
        if it.slot == "one_piece":
            top = best_owned("top", items, None, req, wardrobe, palette, taken)
            if top is None:
                continue
            with_top = items[:k] + [owned_item(top)] + items[k + 1:]
            bottom = best_owned("bottom", with_top, None, req, wardrobe, palette, taken)
            if bottom is not None:
                items = with_top + [owned_item(bottom)]
            continue
        w = best_owned(it.slot, items, k, req, wardrobe, palette, taken, target=it.color_hex)
        if w is not None:
            items[k] = owned_item(w)

    # 3. never incomplete: top + bottom (or one piece) and shoes
    slots = {i.slot for i in items}
    needs = ["shoes"] if "shoes" not in slots else []
    if "one_piece" not in slots:
        needs += [s for s in ("top", "bottom") if s not in slots]
    for slot in needs:
        w = best_owned(slot, items, None, req, wardrobe, palette, taken)
        piece = owned_item(w) if w else taste.stand_in(slot, req, palette, None, slot, avoid_t)
        if piece is not None:
            items.append(piece)
    return items


def add_accent(items: list[OutfitItem], req, palette: list[str], accent: str | None) -> list[OutfitItem]:
    """All owned and none carries the feeling's colour: a suggested accessory in the lead accent brings it in."""
    if not accent:
        return items
    avoid_c = set(req.prefs.avoid_colors) if req.prefs else set()
    avoid_t = set(req.prefs.avoid_types) if req.prefs else set()
    piece = suggest("accessory", req, palette, avoid_c=avoid_c, avoid_t=avoid_t, hex_hint=accent, salt="accent")
    if piece is None:
        return items
    acc = [k for k, i in enumerate(items) if i.slot == "accessory"]
    if len(acc) >= 2 or len(items) >= 7:
        k = acc[-1] if acc else None
        if k is None:
            return items
        return items[:k] + [piece] + items[k + 1:]
    return items + [piece]
