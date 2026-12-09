"""Turn raw (LLM or fallback) output into a validated Recommendation.

The model is good but not perfect: this layer normalises scores, repairs colours,
drops unknown garment types, maps wardrobe pieces back to the user's real items and
guarantees every outfit is wearable. Palettes and their research notes are computed
here deterministically (never by the LLM), so citations can't be hallucinated.
"""

from __future__ import annotations

import re

import json

from .catalog import EMOTIONS, GARMENTS
from .color_science import avoid_safe, color_notes, family_of, in_tune_palette, lift_palette, name_fits, name_for
from .schemas import HEX_RE, Outfit, OutfitItem, Recommendation, RecommendRequest, Swatch, WardrobeItem

SLOT_ORDER = {"outer": 0, "top": 1, "one_piece": 1, "bottom": 2, "shoes": 3, "accessory": 4}
# Names models use for garments we draw under another type (seen in the eval: overshirt, trench).
TYPE_ALIASES = {
    "overshirt": "jacket", "shacket": "jacket", "bomber": "jacket", "denim jacket": "jacket", "vest": "jacket",
    "trench": "coat", "trenchcoat": "coat", "trench coat": "coat", "parka": "puffer", "overcoat": "coat",
    "sweater": "knit", "jumper": "knit", "pullover": "knit", "turtleneck": "knit", "sweatshirt": "hoodie",
    "tee": "tshirt", "t-shirt": "tshirt", "top": "tank", "camisole": "tank",
    "pants": "trousers", "chinos": "trousers", "slacks": "trousers", "culottes": "trousers", "leggings": "joggers",
    "sweatpants": "joggers", "denim": "jeans", "sneaker": "sneakers", "trainers": "sneakers", "boot": "boots",
    "ankle boots": "boots", "loafer": "loafers", "flats": "loafers", "mules": "loafers", "heel": "heels",
    "tote": "bag", "backpack": "bag", "handbag": "bag", "glasses": "sunglasses", "hat": "cap", "bracelet": "watch",
}
MENSWEAR_BLOCK = {"dress", "skirt", "heels", "blouse", "necklace"}

# Below this temperature (or in snow) every outfit must have a real outer layer and closed shoes.
COLD_C = 10
FREEZING_C = 3  # a cardigan or blazer alone is not enough here
LIGHT_OUTER = {"cardigan", "blazer"}
TAILORED_STYLES = {"classic", "old_money", "minimal"}
COLD_NAMES = {
    "coat": ("Yün kaban", "Wool coat"), "puffer": ("Şişme mont", "Puffer jacket"),
    "jacket": ("Astarlı ceket", "Lined jacket"), "boots": ("Bot", "Boots"), "sneakers": ("Sneaker", "Sneakers"),
    "loafers": ("Loafer", "Loafers"), "trousers": ("Düz pantolon", "Straight trousers"), "jeans": ("Jean", "Jeans"),
    "joggers": ("Jogger", "Joggers"),
}
WARMTH_RANK = {"warm": 2, "medium": 1, "light": 0}


def is_cold(req) -> bool:
    w = req.weather
    return bool(w) and (w.temp_c < COLD_C or w.condition == "snow")


def _first_allowed(types: tuple[str, ...], avoid_t: set[str]) -> str | None:
    return next((t for t in types if t not in avoid_t), None)


def _dress_for_cold(items: list[OutfitItem], req: RecommendRequest, wardrobe: dict[str, WardrobeItem],
                    options: list[str], avoid_c: set[str], avoid_t: set[str]) -> list[OutfitItem]:
    """Cold weather is a hard rule, not a hint: add a warm outer layer and swap open shoes and shorts."""
    w = req.weather
    assert w is not None
    freezing = w.temp_c < FREEZING_C or w.condition == "snow"
    tr = req.locale == "tr"
    neutrals = [h for h in options[3:] or options] or ["#1C1C22"]
    dark = avoid_safe(neutrals[-1], avoid_c, options)

    def suggested(slot: str, gtype: str, hx: str) -> OutfitItem:
        nm = COLD_NAMES.get(gtype, (gtype, gtype))[0 if tr else 1]
        return OutfitItem(slot=slot, type=gtype, name=nm, color_hex=hx, color_name=name_for(hx, req.locale))

    def from_wardrobe(slot: str, ok) -> OutfitItem | None:
        used = {i.wardrobe_id for i in items if i.wardrobe_id}
        cands = [x for x in wardrobe.values() if x.slot == slot and x.id not in used and ok(x)]
        best = max(cands, key=lambda x: (WARMTH_RANK.get(x.warmth, 1), x.days_since_worn or 0), default=None)
        if not best:
            return None
        return OutfitItem(slot=slot, type=best.type if best.type in GARMENTS else "jacket", name=best.name,
                          color_hex=best.color_hex, color_name=best.color_name or best.name, wardrobe_id=best.id)

    outer = next((i for i in items if i.slot == "outer"), None)
    too_light = None
    if outer and freezing and outer.type in LIGHT_OUTER:
        too_light = outer
        items = [i for i in items if i is not outer]
        outer = None
    if not outer:
        piece = from_wardrobe("outer", lambda x: x.warmth != "light" and not (freezing and x.type in LIGHT_OUTER))
        if not piece and too_light and too_light.wardrobe_id:
            piece = too_light  # their own blazer beats a coat they don't have
        if not piece:
            lead = req.style_mix[0] if req.style_mix else "casual"
            prefs = ("coat", "puffer", "jacket") if lead in TAILORED_STYLES or req.occasion == "work" else (
                ("puffer", "coat", "jacket") if freezing else ("jacket", "coat", "puffer"))
            gtype = _first_allowed(prefs, avoid_t)
            piece = suggested("outer", gtype, dark) if gtype else None
        if piece:
            items.append(piece)

    for i, it in enumerate(items):
        if it.wardrobe_id:
            continue  # their own piece: leave it, the outer layer is what matters most
        if it.type == "sandals":
            gtype = _first_allowed(("boots", "sneakers", "loafers"), avoid_t)
            if gtype:
                items[i] = suggested("shoes", gtype, it.color_hex)
        elif it.type == "shorts":
            gtype = _first_allowed(("trousers", "jeans", "joggers"), avoid_t)
            if gtype:
                items[i] = suggested("bottom", gtype, it.color_hex)
    return items


_MARKUP = re.compile(r"</?\s*(?:parameter|antml:[a-z_]+|invoke|function_calls|why|tip|vibe|title|name)\b[^>]*>?",
                     re.IGNORECASE)


def clean_text(s: object) -> str:
    """Drop tool-call markup a model sometimes leaks into a text field (e.g. '</why> <parameter name="tip">')."""
    t = _MARKUP.sub(" ", str(s or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t.strip('"').strip()


def split_leak(why: object, tip: object) -> tuple[str, str]:
    """If the tip ended up inside 'why' (leaked markup), take it out and use it as the tip."""
    w, t = str(why or ""), str(tip or "")
    m = re.search(r"</\s*why\s*>|<\s*parameter[^>]*name=[\"']?tip", w, re.IGNORECASE)
    if m:
        rest = re.sub(r"^[^<>]{0,30}>", "", w[m.end():])  # the rest of a '<parameter name="tip">' tag
        w = w[: m.start()]
        if not clean_text(t):
            t = rest
    return clean_text(w), clean_text(t)


def _clip(s: object, n: int) -> str:
    s = clean_text(s)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _hex(v: object) -> str | None:
    s = str(v or "").strip()
    if s and not s.startswith("#"):
        s = "#" + s
    if len(s) == 4:  # #abc -> #aabbcc
        s = "#" + "".join(c * 2 for c in s[1:])
    return s.upper() if HEX_RE.match(s) else None


# A feeling has to carry at least this share to be shown; smaller scores are the model hedging
# ("mutluyum" -> happy 0.8 + excited 0.1 + calm 0.1) and are folded back into the real feelings.
MIN_SHARE = 0.12


def normalise_emotions(raw: dict) -> list[tuple[str, float]]:
    scores = {}
    for k in EMOTIONS:
        try:
            scores[k] = max(0.0, float(raw.get(k, 0) or 0))
        except (TypeError, ValueError):
            scores[k] = 0.0
    total = sum(scores.values())
    if total <= 0:
        scores = {k: 0.0 for k in EMOTIONS}
        scores["calm"] = 1.0
        total = 1.0
    ranked = sorted(((k, v / total) for k, v in scores.items()), key=lambda kv: kv[1], reverse=True)
    kept = [(k, v) for k, v in ranked if v >= MIN_SHARE] or ranked[:1]
    kept_total = sum(v for _, v in kept)
    ranked = [(k, v / kept_total) for k, v in kept] + [(k, 0.0) for k, _ in ranked[len(kept):]]
    rounded = [(k, round(v, 3)) for k, v in ranked]
    drift = round(1 - sum(v for _, v in rounded), 3)
    rounded[0] = (rounded[0][0], round(rounded[0][1] + drift, 3))
    return rounded


def _repair_outfit(raw: dict, req: RecommendRequest, fallback_colour: Swatch,
                   wardrobe: dict[str, WardrobeItem], palette: list[Swatch] | None = None) -> Outfit | None:
    avoid_c = set(req.prefs.avoid_colors) if req.prefs else set()
    avoid_t = set(req.prefs.avoid_types) if req.prefs else set()
    options = [p.hex for p in (palette or [])]
    items: list[OutfitItem] = []
    seen_slots: dict[str, int] = {}
    used_ids: set[str] = set()
    for it in raw.get("items") or []:
        if not isinstance(it, dict):
            continue
        wid = it.get("wardrobe_id")
        owned = wardrobe.get(str(wid)) if wid else None
        if owned and owned.id in used_ids:
            continue
        if owned:  # trust the user's own data over the model's description
            gtype, slot = owned.type, owned.slot
            name, hx, cname = owned.name, owned.color_hex, owned.color_name or owned.name
        else:
            gtype = str(it.get("type", "")).strip().lower()
            gtype = TYPE_ALIASES.get(gtype, gtype)
            if gtype not in GARMENTS:
                continue
            if gtype in avoid_t:
                continue
            slot = GARMENTS[gtype]
            name = _clip(it.get("name") or gtype, 48)
            hx = _hex(it.get("color_hex")) or fallback_colour.hex
            cname = _clip(it.get("color_name") or "", 24) or fallback_colour.name
            if not name_fits(cname, hx):  # the name says one colour, the swatch shows another
                cname = name_for(hx, req.locale)
            safe = avoid_safe(hx, avoid_c, options)
            if safe != hx:  # user never wears this colour family: swap to the closest allowed tone
                hx, cname = safe, name_for(safe, req.locale)
        if req.fit == "menswear" and gtype in MENSWEAR_BLOCK and not owned:
            continue
        limit = 2 if slot == "accessory" else 1
        if seen_slots.get(slot, 0) >= limit:
            continue
        seen_slots[slot] = seen_slots.get(slot, 0) + 1
        if owned:
            used_ids.add(owned.id)
        items.append(OutfitItem(slot=slot, type=gtype if gtype in GARMENTS else "tshirt", name=name,
                                color_hex=hx, color_name=cname, wardrobe_id=owned.id if owned else None))

    has = set(seen_slots)
    if "one_piece" in has and ("top" in has or "bottom" in has):
        items = [i for i in items if i.slot != "one_piece"]
        has.discard("one_piece")
    if "one_piece" not in has and ("top" in has) != ("bottom" in has) and len(items) >= 2:
        # One half is missing: complete it with a quiet basic in a palette neutral instead of dropping the outfit.
        missing = "bottom" if "top" in has else "top"
        gtype = "trousers" if missing == "bottom" else "tshirt"
        if gtype in avoid_t:
            gtype = next((t for t, s in GARMENTS.items() if s == missing and t not in avoid_t), gtype)
        neutrals = [h for h in options[3:] or options] or ["#1C1C22"]
        hx = avoid_safe(neutrals[-1] if missing == "bottom" else neutrals[0], avoid_c, options)
        label = {"trousers": ("Düz pantolon", "Straight trousers"), "tshirt": ("Basic tişört", "Basic T-shirt")}
        nm = label.get(gtype, (gtype, gtype))[0 if req.locale == "tr" else 1]
        items.append(OutfitItem(slot=missing, type=gtype, name=nm, color_hex=hx, color_name=name_for(hx, req.locale)))
        has.add(missing)
    if "one_piece" not in has and not ("top" in has and "bottom" in has):
        return None
    if "shoes" not in has:
        shoe = next((t for t in ("sneakers", "loafers", "boots", "sandals") if t not in avoid_t), "sneakers")
        hx = avoid_safe("#F5F5F4", avoid_c, options)
        name = {"sneakers": ("Sneaker", "Sneakers"), "loafers": ("Loafer", "Loafers"), "boots": ("Bot", "Boots"),
                "sandals": ("Sandalet", "Sandals")}[shoe][0 if req.locale == "tr" else 1]
        items.append(OutfitItem(slot="shoes", type=shoe, name=name, color_hex=hx, color_name=name_for(hx, req.locale)))
    if is_cold(req):
        items = _dress_for_cold(items, req, wardrobe, options, avoid_c, avoid_t)

    items.sort(key=lambda i: SLOT_ORDER[i.slot])
    tr = req.locale == "tr"
    raw = {**raw}
    raw["why"], raw["tip"] = split_leak(raw.get("why"), raw.get("tip"))
    return Outfit(
        title=_clip(raw.get("title"), 40) or "Sensea",
        vibe=_clip(raw.get("vibe"), 60),
        items=items[:7],
        # The model sometimes leaves these empty (eval: ~1 in 4 outfits); never show a blank section.
        why=_clip(raw.get("why"), 280) or (
            "Renkler bugünkü ruh hâlinin paletinden; parçalar stiline ve gününe göre seçildi." if tr
            else "The colours come from today's mood palette; the pieces follow your style and your day."),
        tip=_clip(raw.get("tip"), 180) or (
            "Paletin vurgu rengini tek bir parçada kullan, gerisini sade tut." if tr
            else "Keep the palette's accent colour to one piece and let the rest stay quiet."),
    )


def filter_palette(palette: list[Swatch], req: RecommendRequest) -> list[Swatch]:
    """Swap swatches in colour families the user avoids for the closest allowed tone."""
    avoid = set(req.prefs.avoid_colors) if req.prefs else set()
    if not avoid:
        return palette
    out: list[Swatch] = []
    others = [p.hex for p in palette if family_of(p.hex) not in avoid]
    for p in palette:
        hx = avoid_safe(p.hex, avoid, others)
        if any(o.hex == hx for o in out):
            continue
        out.append(p if hx == p.hex else Swatch(hex=hx, name=name_for(hx, req.locale)))
    return out if len(out) >= 3 else out + [Swatch(hex=h, name=name_for(h, req.locale)) for h in ("#1C1C22", "#F4F2EE", "#9A9AA0") if all(o.hex != h for o in out) and family_of(h) not in avoid][: 3 - len(out)]


def _as_list(v: object) -> list:
    """Models occasionally return a nested array as a JSON string ("[{...}]"); accept both."""
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return []
    return v if isinstance(v, list) else []


def finalize(raw: dict, req: RecommendRequest, *, source: str, rec_id: str, tier: str = "free",
             wardrobe: list[WardrobeItem] | None = None) -> Recommendation:
    emotions = normalise_emotions(raw.get("emotions") or {})
    dominant = emotions[0][0]
    tune = filter_palette([Swatch(hex=s.hex, name=s.name) for s in in_tune_palette(emotions, req.locale)], req)
    lift = filter_palette([Swatch(hex=s.hex, name=s.name) for s in lift_palette(emotions, req.locale)], req)

    by_id = {w.id: w for w in (wardrobe or [])}
    raws = [r for r in _as_list(raw.get("outfits")) if isinstance(r, dict)]
    for r in raws:
        r["items"] = _as_list(r.get("items"))
    outfits = []
    for i, r in enumerate(raws[:2]):
        pal = tune if i == 0 else lift
        o = _repair_outfit(r, req, pal[0], by_id, pal)
        if o:
            outfits.append(o)
    if not outfits:
        raise ValueError("no usable outfit in model output")

    # "Build an outfit with this piece": make sure anchored wardrobe pieces are really in every outfit
    anchors = [by_id[a] for a in (req.anchor_ids or []) if a in by_id]
    for o in outfits:
        for a in anchors:
            if any(i.wardrobe_id == a.id for i in o.items):
                continue
            slots = {i.slot for i in o.items}
            if a.slot in ("top", "bottom") and "one_piece" in slots:
                continue
            piece = OutfitItem(slot=a.slot, type=a.type if a.type in GARMENTS else "tshirt", name=a.name,
                               color_hex=a.color_hex, color_name=a.color_name or a.name, wardrobe_id=a.id)
            o.items = [i for i in o.items if i.slot != a.slot] + [piece]
            if a.slot == "one_piece":
                o.items = [i for i in o.items if i.slot not in ("top", "bottom")]
            o.items.sort(key=lambda i: SLOT_ORDER[i.slot])

    try:
        intensity = min(1.0, max(0.0, float(raw.get("intensity", 0.5))))
    except (TypeError, ValueError):
        intensity = 0.5

    return Recommendation(
        id=rec_id,
        source=source,  # type: ignore[arg-type]
        tier=tier,  # type: ignore[arg-type]
        dominant=dominant,  # type: ignore[arg-type]
        intensity=round(intensity, 2),
        emotions=[{"key": k, "score": v} for k, v in emotions],
        mood_summary=_clip(raw.get("mood_summary"), 200),
        palette=tune,
        lift_palette=lift,
        color_notes=color_notes(emotions, req.locale),
        outfits=outfits,
        uses_wardrobe=any(i.wardrobe_id for o in outfits for i in o.items),
        wellbeing_concern=bool(raw.get("wellbeing_concern", False)),
    )


def validate_swap(raw: dict, req) -> OutfitItem | None:
    """Check a replacement piece (from Claude or the fallback) before it reaches the app."""
    target = req.outfit.items[req.index]
    avoid_c = set(req.prefs.avoid_colors) if req.prefs else set()
    avoid_t = set(req.prefs.avoid_types) if req.prefs else set()
    in_use = {i.wardrobe_id for j, i in enumerate(req.outfit.items) if i.wardrobe_id and j != req.index}
    owned = {w.id: w for w in (req.wardrobe or [])}
    wid = raw.get("wardrobe_id")
    if wid and wid in owned and owned[wid].slot == target.slot and wid not in in_use and wid != target.wardrobe_id:
        w = owned[wid]
        return OutfitItem(slot=w.slot, type=w.type if w.type in GARMENTS else "tshirt", name=w.name,
                          color_hex=w.color_hex, color_name=w.color_name or w.name, wardrobe_id=w.id)
    gtype = str(raw.get("type", "")).lower()
    if gtype not in GARMENTS or GARMENTS[gtype] != target.slot or gtype in avoid_t:
        return None
    if req.fit == "menswear" and gtype in MENSWEAR_BLOCK:
        return None
    if is_cold(req) and (gtype in ("sandals", "shorts") or (
            gtype in LIGHT_OUTER and (req.weather.temp_c < FREEZING_C or req.weather.condition == "snow"))):
        return None
    hx = _hex(raw.get("color_hex"))
    if not hx:
        return None
    name = _clip(raw.get("name"), 48)
    safe = avoid_safe(hx, avoid_c, [p.hex for p in req.palette])
    cname = _clip(raw.get("color_name"), 24) if safe == hx else name_for(safe, req.locale)
    if cname and not name_fits(cname, safe):
        cname = name_for(safe, req.locale)
    same = name.lower() == target.name.lower() and safe == target.color_hex.upper()
    if not name or same:
        return None
    return OutfitItem(slot=target.slot, type=gtype, name=name, color_hex=safe, color_name=cname or name_for(safe, req.locale))
