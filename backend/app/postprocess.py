"""Turn raw (LLM or fallback) output into a validated Recommendation.

The model is good but not perfect: this layer normalises scores, repairs colours,
drops unknown garment types, maps wardrobe pieces back to the user's real items and
guarantees every outfit is wearable. Palettes and their research notes are computed
here deterministically (never by the LLM), so citations can't be hallucinated.
"""

from __future__ import annotations

import re

import json

import logging

from . import closet, color_validation, coverage, outfit_pairs, patterns, recents, style_colors, taste, wardrobe_first, weather_rules
from .catalog import EMOTIONS, GARMENTS, drawn
from .garment_looks import promises_kept, true_name
from .color_science import avoid_safe, color_notes, family_of, in_tune_palette, lift_palette, name_fits, name_for
from .schemas import HEX_RE, Outfit, OutfitItem, Recommendation, RecommendRequest, Swatch, WardrobeItem

log = logging.getLogger("sensea")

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
MENSWEAR_BLOCK = taste.MENSWEAR_BLOCK

def is_cold(req) -> bool:
    """Cold enough for the closed-shoe / no-shorts rules (kept for older callers)."""
    w = req.weather
    return bool(w) and (w.temp_c <= weather_rules.CLOSED_SHOES_C or w.condition == "snow")


_MARKUP = re.compile(r"</?\s*(?:parameter|antml:[a-z_]+|invoke|function_calls|why(?:_colors|_pieces)?|tip|vibe|title|name)\b[^>]*>?",
                     re.IGNORECASE)


def clean_text(s: object) -> str:
    """Drop tool-call markup a model sometimes leaks into a text field (e.g. '</why> <parameter name="tip">')."""
    t = _MARKUP.sub(" ", str(s or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t.strip('"').strip()


def split_leak(why: object, tip: object) -> tuple[str, str]:
    """If the tip ended up inside 'why' (leaked markup), take it out and use it as the tip."""
    w, t = str(why or ""), str(tip or "")
    m = re.search(r"</\s*why(?:_\w+)?\s*>|<\s*parameter[^>]*name=[\"']?tip", w, re.IGNORECASE)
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


def _garment_type(it: dict) -> str:
    gtype = str(it.get("type", "")).strip().lower()
    return gtype if gtype in GARMENTS else TYPE_ALIASES.get(gtype, gtype)


def _pattern(raw: dict) -> str | None:
    p = raw.get("pattern")
    return p if p in patterns.TYPES else None


def shown(items: list[OutfitItem], req) -> list[OutfitItem]:
    """The pieces with a type the app has a photo of: an older version gets the basic type, the name stays."""
    items = [i if i.wardrobe_id or promises_kept(i.type, i.name) else i.model_copy(update={"name": true_name(i.type, i.name, req.locale)}) for i in items]
    return [i if drawn(i.type, req) == i.type else i.model_copy(update={"type": drawn(i.type, req)}) for i in items]


def _allowed_slots(raw: dict, wardrobe: dict[str, WardrobeItem], avoid_t: set[str]) -> set[str]:
    """Places the model filled with a piece the user may be shown (their own, or not of an avoided type)."""
    out = set()
    for it in raw.get("items") or []:
        if not isinstance(it, dict):
            continue
        owned = wardrobe.get(str(it.get("wardrobe_id")))
        gtype = _garment_type(it)
        if owned:
            out.add(owned.slot)
        elif gtype in GARMENTS and gtype not in avoid_t:
            out.add(GARMENTS[gtype])
    return out


def _repair_outfit(raw: dict, req: RecommendRequest, fallback_colour: Swatch,
                   wardrobe: dict[str, WardrobeItem], palette: list[Swatch] | None = None) -> Outfit | None:
    avoid_c = set(req.prefs.avoid_colors) if req.prefs else set()
    avoid_t = set(req.prefs.avoid_types) if req.prefs else set()
    options = [p.hex for p in (palette or [])]
    items: list[OutfitItem] = []
    seen_slots: dict[str, int] = {}
    used_ids: set[str] = set()
    allowed_slots = _allowed_slots(raw, wardrobe, avoid_t)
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
            gtype = _garment_type(it)
            if gtype not in GARMENTS:
                continue
            slot = GARMENTS[gtype]
            if gtype in avoid_t and slot in allowed_slots:
                continue  # another piece already fills this place; otherwise taste.replace_avoided finds a stand-in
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
                                color_hex=hx, color_name=cname, wardrobe_id=owned.id if owned else None,
                                cut=owned.cut if owned else None, pattern=None if owned else _pattern(it)))

    has = set(seen_slots)
    if "one_piece" in has and ("top" in has or "bottom" in has):
        items = [i for i in items if i.slot != "one_piece"]
        has.discard("one_piece")
    if "one_piece" not in has and ("top" in has) != ("bottom" in has) and len(items) >= 2:
        # One half is missing: complete it with a specific suggested piece instead of dropping the outfit
        # (never a generic "plain basic": a piece from the style catalogue in a palette colour).
        missing = "bottom" if "top" in has else "top"
        piece = taste.stand_in(missing, req, options, None, str(raw.get("title") or ""), avoid_t)
        if piece is None:  # every type of this place is avoided: an outfit still needs one
            piece = taste.stand_in(missing, req, options, None, str(raw.get("title") or ""), set())
        if piece is not None:
            items.append(piece)
            has.add(missing)
    if "one_piece" not in has and not ("top" in has and "bottom" in has):
        return None
    if "shoes" not in has:
        piece = taste.stand_in("shoes", req, options, None, str(raw.get("title") or ""), avoid_t)
        if piece is None:
            shoe = next((t for t in ("sneakers", "loafers", "boots") if t not in avoid_t), "sneakers")
            hx = avoid_safe(options[3] if len(options) > 3 else "#F5F5F4", avoid_c, options)
            name = {"sneakers": ("Sneaker", "Sneakers"), "loafers": ("Loafer", "Loafers"),
                    "boots": ("Bot", "Boots")}[shoe][0 if req.locale == "tr" else 1]
            piece = OutfitItem(slot="shoes", type=shoe, name=name, color_hex=hx, color_name=name_for(hx, req.locale))
        items.append(piece)
    # weather is a hard rule, not a hint (see weather_rules.py): outer layer by preference, closed shoes, no shorts
    items = weather_rules.apply(items, weather=req.weather, prefs=req.prefs, locale=req.locale, style_mix=req.style_mix,
                                occasion=req.occasion, wardrobe=wardrobe, options=options, avoid_c=avoid_c,
                                avoid_t=avoid_t, anchors=set(req.anchor_ids or []))

    items.sort(key=lambda i: SLOT_ORDER[i.slot])
    tr = req.locale == "tr"
    raw = {**raw}
    tip_raw = raw.get("tip")
    colors_raw, pieces_raw = str(raw.get("why_colors") or ""), str(raw.get("why_pieces") or "")
    # why_pieces leaked into why_colors ('</why_colors> <parameter name="why_pieces">...'): split it back out
    m = re.search(r"</\s*why_colors\s*>|<\s*parameter[^>]*name=[\"']?why_pieces", colors_raw, re.IGNORECASE)
    if m:
        rest = re.sub(r"^[^<>]{0,30}>", "", colors_raw[m.end():])
        colors_raw = colors_raw[: m.start()]
        pieces_raw = pieces_raw or rest
    colors_txt, tip_a = split_leak(colors_raw, tip_raw)
    pieces_txt, tip_b = split_leak(pieces_raw, tip_a)
    colors_txt, pieces_txt = _clip(colors_txt, 320), _clip(pieces_txt, 320)
    if colors_txt or pieces_txt:  # never show one of the two parts empty
        colors_txt = colors_txt or (None if not req.plain else closet.COLOURS[req.locale]) or (
            "Renkler bu duygunun paletinden: insanlar bu duyguyu ortalamada bu tonlarla eşleştiriyor." if tr
            else "The colours come from this feeling's palette: on average, people link this feeling with these tones.")
        pieces_txt = pieces_txt or (
            "Parçalar stiline, gününe ve havaya göre seçildi; kombin en fazla üç renkte tutuldu." if tr
            else "The pieces follow your style, your day and the weather, and the outfit stays within three colours.")
        raw["why"], raw["tip"] = " ".join(x for x in (colors_txt, pieces_txt) if x), tip_b or (closet.TIP[req.locale] if req.plain else "")
    else:  # an older answer with a single 'why'
        raw["why"], raw["tip"] = split_leak(raw.get("why"), tip_raw)
    if req.plain and not raw["why"]:
        raw["why"] = "Parçalar stiline ve gününe göre seçildi." if tr else "The pieces follow your style and your day."
    return Outfit(
        title=_clip(raw.get("title"), 40) or "Sensea",
        vibe=_clip(raw.get("vibe"), 60),
        items=items[:7],
        # The model sometimes leaves these empty (eval: ~1 in 4 outfits); never show a blank section.
        why_colors=colors_txt or None,
        why_pieces=pieces_txt or None,
        why=_clip(raw.get("why"), 640) or (
            "Renkler bugünkü ruh hâlinin paletinden; parçalar stiline ve gününe göre seçildi." if tr
            else "The colours come from today's mood palette; the pieces follow your style and your day."),
        tip=_clip(raw.get("tip"), 180) or (
            "Paletin vurgu rengini tek bir parçada kullan, gerisini sade tut." if tr
            else "Keep the palette's accent colour to one piece and let the rest stay quiet."),
    )


def style_palettes(req) -> tuple[list[Swatch], list[Swatch]]:
    """Without a feeling: the colours of two of the style's own ways, where the feeling's palettes would be."""
    out = []
    for w in style_colors.ways_for(req, [[], []]):
        hexes = list(dict.fromkeys(h.upper() for h in (w.top, w.outer, w.accessory, w.bottom, w.shoes)))
        hexes += [h for h in SPARE_TONES if h not in hexes][: max(0, 3 - len(hexes))]
        out.append([Swatch(hex=h, name=name_for(h, req.locale)) for h in hexes[:5]])
    return out[0], out[1]


# one tone of every colour family, the easiest to wear first
SPARE_TONES = ["#1C1C22", "#F4F2EE", "#9A9AA0", "#D8C7A8", "#1F2A44", "#6B4A34", "#6FA2C8", "#7A9A78", "#D9A5A4", "#8E6FA8", "#8E2F3A",
               "#D07A3E", "#D9B44A"]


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
    # someone who avoids many colours still gets three (the answer needs them): tones they do wear first
    spare = sorted(SPARE_TONES, key=lambda h: family_of(h) in avoid)
    out += [Swatch(hex=h, name=name_for(h, req.locale)) for h in spare if all(o.hex != h for o in out)][: max(0, 3 - len(out))]
    return out


def _as_list(v: object) -> list:
    """Models occasionally return a nested array as a JSON string ("[{...}]"); accept both."""
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return []
    return v if isinstance(v, list) else []


def finalize(raw: dict, req: RecommendRequest, *, source: str, rec_id: str, tier: str = "free",
             wardrobe: list[WardrobeItem] | None = None, diagnostics: dict | None = None) -> Recommendation:
    plain = req.plain  # no feeling: nothing is read into it, and no colour stands for one
    emotions = [] if plain else normalise_emotions(raw.get("emotions") or {})
    dominant = "calm" if plain else emotions[0][0]
    if plain:
        tune, lift = (filter_palette(p, req) for p in style_palettes(req))
    else:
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

    if req.own_only:
        outfits = _own_outfits(outfits, req, [p.hex for p in tune], [p.hex for p in lift], dominant)
        return _recommendation(raw, req, source, rec_id, tier, dominant, emotions, tune, lift, outfits)

    # "Build an outfit with this piece": make sure anchored wardrobe pieces are really in every outfit
    anchors = [by_id[a] for a in (req.anchor_ids or []) if a in by_id]
    for o in outfits:
        for a in anchors:
            if any(i.wardrobe_id == a.id for i in o.items):
                continue
            if a.slot in ("top", "bottom"):  # the chosen top or bottom replaces a suggested dress; wardrobe_first adds the other half
                if any(i.slot == "one_piece" and i.wardrobe_id in {x.id for x in anchors} for i in o.items):
                    continue
                o.items = [i for i in o.items if i.slot != "one_piece"]
            piece = OutfitItem(slot=a.slot, type=a.type if a.type in GARMENTS else "tshirt", name=a.name,
                               color_hex=a.color_hex, color_name=a.color_name or a.name, wardrobe_id=a.id, cut=a.cut)
            o.items = [i for i in o.items if i.slot != a.slot] + [piece]
            if a.slot == "one_piece":
                o.items = [i for i in o.items if i.slot not in ("top", "bottom")]
            o.items.sort(key=lambda i: SLOT_ORDER[i.slot])

    # Wardrobe first (only when a wardrobe was sent): owned pieces that fit the weather, occasion and palette are
    # used; the rest is filled with suggestions. The second outfit avoids the first one's pieces when it can.
    wardrobe_mode = bool(by_id)
    if wardrobe_mode:
        taken: set[str] = set()
        anchor_ids = set(req.anchor_ids or [])
        for n, o in enumerate(outfits):
            pal = [p.hex for p in (tune if n == 0 else lift)]
            items = wardrobe_first.arrange(o.items, req, by_id, pal, taken, anchor_ids)
            items.sort(key=lambda i: SLOT_ORDER[i.slot])
            outfits[n] = o.model_copy(update={"items": items[:7]})
            taken |= {i.wardrobe_id for i in items if i.wardrobe_id and i.wardrobe_id not in anchor_ids}

    # Garment types the user never wants give way to another type in the same place (their own clothes stay).
    for n, o in enumerate(outfits):
        pal = [p.hex for p in (tune if n == 0 else lift)]
        items = taste.replace_avoided(o.items, req, pal, salt=o.title, extra=coverage.excess(o.items, req, dominant))
        if items is not o.items:
            outfits[n] = o.model_copy(update={"items": sorted(items, key=lambda i: SLOT_ORDER[i.slot])[:7]})

    # A suggested piece nobody wears with the others gives way to one people do wear with them.
    for n, o in enumerate(outfits):
        used = {i.type for k, x in enumerate(outfits) if k != n for i in x.items}
        o.items = outfit_pairs.settle(o.items, req, used, dominant)
        o.items = outfit_pairs.renew(outfit_pairs.open_up(o.items, req, dominant, used), req, dominant, used)

    # Colour validation runs last, after the weather rules and the anchored pieces are in place. It only changes
    # colours (never garment types), so it cannot undo a weather fix; the final check below covers both.
    avoid_c = set(req.prefs.avoid_colors) if req.prefs else set()
    # Before it, every suggested piece takes its style's colours and one of them wears the feeling's colour.
    feeling = [[] if plain else [p.hex for p in s] for s in (tune, lift)]
    ways = style_colors.ways_for(req, feeling[: len(outfits)], [o.items for o in outfits])
    for n, o in enumerate(outfits):
        pal = feeling[n]
        o = o.model_copy(update={"items": patterns.settle(o.items, req)})
        o = color_validation.with_items(o, style_colors.dress(o.items, ways[n], pal, avoid_c, req.locale, second=n > 0, fit=req.fit,
                                                                      lately=recents.colours(req)))
        fixed, result = color_validation.correct(o, pal, avoid_c, req.locale, base=ways[n].colours)
        if wardrobe_mode and not plain and not result.after.emotion_ok and all(i.wardrobe_id for i in fixed.items if i.slot != "accessory"):
            # all their own clothes and none carries the feeling's colour: an accessory in the lead accent does
            acc = [a for a in color_validation.accents(pal)]
            items = wardrobe_first.add_accent([i for i in fixed.items], req, pal, acc[0] if acc else None)
            items.sort(key=lambda i: SLOT_ORDER[i.slot])
            fixed = fixed.model_copy(update={"items": items})
            result = color_validation.CorrectionResult(before=result.before, after=color_validation.validate(items, pal, avoid_c))
        fixed = fixed.model_copy(update={"items": [i.model_copy(update={"source": "wardrobe" if i.wardrobe_id else "ai"})
                                                    for i in shown(fixed.items, req)]})
        outfits[n] = fixed
        w_issues = weather_rules.issues(fixed.items, req.weather, req.prefs, set(req.anchor_ids or []))
        if not result.ok or w_issues:
            log.info("outfit %d still has issues: colour %s, weather %s", n, result.after.codes(), w_issues)
        if diagnostics is not None:
            diagnostics.setdefault("color", []).append(result)
            diagnostics.setdefault("weather", []).append(w_issues)

    return _recommendation(raw, req, source, rec_id, tier, dominant, emotions, tune, lift, outfits)


def _own_outfits(outfits: list[Outfit], req, tune: list[str], lift: list[str], dominant: str) -> list[Outfit]:
    """A feeling, but only their own clothes: the stylist's words, on the good combinations nearest to what it chose."""
    out: list[Outfit] = []
    worn: list[tuple] = []
    for o, pal in zip(outfits, (tune, lift)):
        like = [i.wardrobe_id for i in o.items if i.wardrobe_id]
        look = next((x for x in closet.looks(req, pal, dominant, like) if x.main not in worn and (x.good or not worn)), None)
        if look:
            worn.append(look.main)
            out.append(o.model_copy(update={"items": shown(look.items, req)}))
    if not out:
        raise ValueError("no outfit from the wardrobe alone")
    return out


def _recommendation(raw: dict, req, source: str, rec_id: str, tier: str, dominant: str, emotions: list, tune: list[Swatch],
                    lift: list[Swatch], outfits: list[Outfit]) -> Recommendation:
    try:
        intensity = min(1.0, max(0.0, float(raw.get("intensity", 0.5))))
    except (TypeError, ValueError):
        intensity = 0.5

    return Recommendation(
        id=rec_id,
        source=source,  # type: ignore[arg-type]
        tier=tier,  # type: ignore[arg-type]
        dominant=dominant,  # type: ignore[arg-type]
        intensity=0 if req.plain else round(intensity, 2),
        emotions=[{"key": k, "score": v} for k, v in emotions],
        mood_summary="" if req.plain else _clip(raw.get("mood_summary"), 200),
        palette=tune,
        lift_palette=lift,
        color_notes=[] if req.plain else color_notes(emotions, req.locale),
        outfits=outfits,
        uses_wardrobe=any(i.wardrobe_id for o in outfits for i in o.items),
        wellbeing_concern=bool(raw.get("wellbeing_concern", False)),
        plain=req.plain,
        own_only=req.own_only,
        gaps=closet.gaps(req) if req.own_only else [],
    )


def own_recommendation(req, picks: list[tuple], *, source: str, rec_id: str, tier: str) -> Recommendation:
    """Without a feeling, from their own clothes alone: the chosen combinations (closet.Look) with their texts."""
    outfits = [Outfit(title=_clip(t.get("title"), 40), vibe=_clip(t.get("vibe"), 60), items=shown(look.items, req), why_colors=_clip(t["why_colors"], 320),
                      why_pieces=_clip(t["why_pieces"], 320), why=_clip(f"{t['why_colors']} {t['why_pieces']}", 640), tip=_clip(t["tip"], 180))
               for look, t in picks]
    tune, lift = (filter_palette(p, req) for p in style_palettes(req))
    return _recommendation({}, req, source, rec_id, tier, "calm", [], tune, lift, outfits)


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
        return shown([OutfitItem(slot=w.slot, type=w.type if w.type in GARMENTS else "tshirt", name=w.name,
                          color_hex=w.color_hex, color_name=w.color_name or w.name, wardrobe_id=w.id, source="wardrobe", cut=w.cut)], req)[0]
    if req.own_only:
        return None
    gtype = _garment_type(raw)
    if gtype not in GARMENTS or GARMENTS[gtype] != target.slot or gtype in avoid_t:
        return None
    if gtype in coverage.barred([i.type for j, i in enumerate(req.outfit.items) if j != req.index], req, req.dominant):
        return None
    if req.fit == "menswear" and gtype in MENSWEAR_BLOCK:
        return None
    if not weather_rules.piece_ok(gtype, req.weather, req.prefs):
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
    new = OutfitItem(slot=target.slot, type=gtype, name=name, color_hex=safe, color_name=cname or name_for(safe, req.locale), source="ai",
                     pattern=_pattern(raw))
    new = style_colors.settle_swap(new, req)
    if new.name.lower() == target.name.lower() and new.color_hex.upper() == target.color_hex.upper():
        return None
    others = [i for j, i in enumerate(req.outfit.items) if j != req.index]
    if any(i.pattern or i.type in patterns.BUILT_IN for i in others):  # one patterned piece is enough
        new = new.model_copy(update={"pattern": None})
        new = patterns.plain(new, req)
    return shown(patterns.settle([new], req), req)[0]


def swap_candidates(req) -> list[WardrobeItem]:
    """Owned pieces that could take the swapped piece's place today (best first); empty without a wardrobe."""
    if not req.wardrobe:
        return []
    target = req.outfit.items[req.index]
    items = list(req.outfit.items)
    in_use = {i.wardrobe_id for j, i in enumerate(items) if i.wardrobe_id and j != req.index}
    palette = [p.hex for p in req.palette]
    out = []
    for w in req.wardrobe:
        if w.slot != target.slot or w.id in in_use or w.id == target.wardrobe_id:
            continue
        if not wardrobe_first.piece_fits(w, req):
            continue
        trial = items[: req.index] + [wardrobe_first.owned_item(w)] + items[req.index + 1:]
        if wardrobe_first.colour_fits(trial, req.index, [] if req.own_only else palette):  # (its colour then only sorts it)
            out.append(w)
    return sorted(out, key=lambda w: wardrobe_first._rank(w, palette, None) + wardrobe_first._cut_cost(w, items, req)
                  + wardrobe_first._crowd_cost(w, items, req.index) + 700 * (w.type in taste.avoided(req) and req.own_only))
