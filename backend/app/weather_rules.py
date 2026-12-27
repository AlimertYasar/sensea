"""Weather rules for outfits, enforced in code (the prompt asks for the same, but the model can miss it).

Thresholds (°C, the app sends whole degrees):
  <= 5 or snow   heavy outer layer (coat / puffer)         - only if the user wants outerwear added
  6 .. 12        jacket or trench coat                     - only if the user wants outerwear added
  >= 26          no outer layer
  snow           boots
  rain or <= 12  closed shoes (sneakers, boots, loafers)
  rain or <= 18  never sandals / open-toe shoes

The outerwear preference (Prefs.outerwear) is asked once in the app: True = add a coat/jacket when it is
cold, False = never add one (warmer tops instead), None = not answered yet, treated like True so nobody
gets sent out in a T-shirt at 2°C before they have answered.

Replacements keep the replaced piece's colour, so the outfit's colour harmony is not disturbed; pieces that
are added (an outer layer) take a dark neutral from the outfit's own palette.
"""

from __future__ import annotations

from typing import Callable

from .catalog import GARMENTS, MORE, family
from .color_science import avoid_safe, name_for
from .schemas import OutfitItem, WardrobeItem

HEAVY_C = 5
JACKET_C = 12
HOT_C = 26
CLOSED_SHOES_C = 12
OPEN_TOE_C = 18

HEAVY_OUTER = family({"coat", "puffer"}) - {"trench"}  # a trench is too thin for frost
JACKET_OUTER = family({"jacket", "coat", "puffer"})
LINED_C = 22
CLOSED_SHOES = family({"sneakers", "boots", "loafers"}) - {"shearling_slippers"}  # a backless slipper is not for rain or cold
LINED_SHOES = {"lined_boots", "shearling_boots", "platform_shearling", "shearling_slippers"}  # too warm from LINED_C on
BOOTS = family({"boots"})
OPEN_SHOES = family({"sandals"})
SHORTS = family({"shorts"})
LIGHT_TOPS = family({"tank", "tshirt", "polo"}) | {"camp_shirt", "camisole", "lace_cami"}
TAILORED_STYLES = {"classic", "old_money", "minimal", "elegant", "chic", "tomboy_chic", "dark_academia", "frugal_chic"}
WARMTH_RANK = {"warm": 2, "medium": 1, "light": 0}

NAMES = {
    "coat": ("Yün kaban", "Wool coat"), "puffer": ("Şişme mont", "Puffer jacket"),
    "jacket": ("Astarlı ceket", "Lined jacket"), "boots": ("Bot", "Boots"), "sneakers": ("Sneaker", "Sneakers"),
    "loafers": ("Loafer", "Loafers"), "trousers": ("Düz pantolon", "Straight trousers"), "jeans": ("Jean", "Jeans"),
    "joggers": ("Jogger", "Joggers"), "knit": ("Kalın triko", "Chunky knit"),
    "longsleeve": ("Uzun kollu tişört", "Long-sleeve tee"),
    "tshirt": ("Tişört", "T-shirt"), "shirt": ("Gömlek", "Shirt"), "polo": ("Polo", "Polo"), "blouse": ("Bluz", "Blouse"),
    "tank": ("Atlet", "Tank top"), "hoodie": ("Kapüşonlu", "Hoodie"), "cardigan": ("Hırka", "Cardigan"), "blazer": ("Blazer", "Blazer"),
    "shorts": ("Şort", "Shorts"), "skirt": ("Etek", "Skirt"), "dress": ("Elbise", "Dress"), "heels": ("Topuklu", "Heels"),
    "sandals": ("Sandalet", "Sandals"), "bag": ("Çanta", "Bag"), "cap": ("Şapka", "Cap"), "beanie": ("Bere", "Beanie"),
    "scarf": ("Atkı", "Scarf"), "watch": ("Saat", "Watch"), "sunglasses": ("Güneş gözlüğü", "Sunglasses"), "belt": ("Kemer", "Belt"),
    "necklace": ("Kolye", "Necklace"),
    **{t: (tr, en) for t, (_, _, tr, en) in MORE.items()},
}


def wants_outerwear(prefs) -> bool:
    return getattr(prefs, "outerwear", None) is not False


def needed_outer(weather, prefs) -> set[str] | None:
    """The outer types that satisfy the rule, or None when no outer layer is required."""
    if not weather or not wants_outerwear(prefs):
        return None
    if weather.temp_c <= HEAVY_C or weather.condition == "snow":
        return HEAVY_OUTER
    if weather.temp_c <= JACKET_C:
        return JACKET_OUTER
    return None


def shoe_rule(weather) -> set[str] | None:
    """Allowed shoe types, or None when any shoe is fine."""
    if not weather:
        return None
    if weather.condition == "snow":
        return BOOTS
    if weather.condition in ("rain", "storm") or weather.temp_c <= CLOSED_SHOES_C:
        return CLOSED_SHOES - LINED_SHOES if weather.temp_c >= LINED_C else CLOSED_SHOES
    if weather.temp_c >= LINED_C:
        return {t for t, slot in GARMENTS.items() if slot == "shoes"} - LINED_SHOES
    return None


def open_toe_banned(weather) -> bool:
    return bool(weather) and (weather.condition in ("rain", "storm", "snow") or weather.temp_c <= OPEN_TOE_C)


def piece_ok(gtype: str, weather, prefs) -> bool:
    """Can this garment type be worn in this weather? (used for swaps)"""
    if not weather:
        return True
    slot = GARMENTS.get(gtype)
    if slot == "shoes":
        allowed = shoe_rule(weather)
        if allowed is not None and gtype not in allowed:
            return False
        return not (gtype in OPEN_SHOES and open_toe_banned(weather))
    if gtype in SHORTS:
        return weather.temp_c > JACKET_C and weather.condition != "snow"
    if slot == "outer":
        need = needed_outer(weather, prefs)
        if weather.temp_c >= HOT_C:
            return False
        return need is None or gtype in need
    return True


def issues(items: list[OutfitItem], weather, prefs, anchors: set[str] = frozenset()) -> list[str]:
    """What is still wrong for the weather (empty = fine). Anchored wardrobe pieces are the user's choice."""
    if not weather:
        return []
    out = []
    free = [i for i in items if not (i.wardrobe_id and i.wardrobe_id in anchors)]
    outer = [i for i in items if i.slot == "outer"]
    need = needed_outer(weather, prefs)
    if need and not any(o.type in need or o.wardrobe_id for o in outer):
        out.append("outer layer missing")
    if len(outer) > 1:
        out.append("outer layer duplicated")
    if weather.temp_c >= HOT_C and any(o in free for o in outer):
        out.append("outer layer in the heat")
    allowed = shoe_rule(weather)
    for i in free:
        if i.slot == "shoes" and ((allowed is not None and i.type not in allowed)
                                  or (i.type in OPEN_SHOES and open_toe_banned(weather))):
            out.append(f"{i.type} in this weather")
        if i.type in SHORTS and not piece_ok(i.type, weather, prefs):
            out.append("shorts in the cold")
    return sorted(set(out))


def apply(items: list[OutfitItem], *, weather, prefs, locale: str, style_mix: list[str], occasion: str,
          wardrobe: dict[str, WardrobeItem], options: list[str], avoid_c: set[str], avoid_t: set[str],
          anchors: set[str] = frozenset()) -> list[OutfitItem]:
    """Make the outfit fit the weather. Changes as little as possible; never adds a second outer layer."""
    if not weather:
        return items
    items = list(items)
    temp, cond = weather.temp_c, weather.condition
    tr = locale == "tr"
    neutrals = [h for h in options[3:] or options] or ["#1C1C22"]
    dark = avoid_safe(neutrals[-1], avoid_c, options)
    lead = style_mix[0] if style_mix else "casual"
    tailored = lead in TAILORED_STYLES or occasion == "work"

    def suggested(slot: str, gtype: str, hx: str) -> OutfitItem:
        nm = NAMES.get(gtype, (gtype, gtype))[0 if tr else 1]
        hx = avoid_safe(hx, avoid_c, options)
        return OutfitItem(slot=slot, type=gtype, name=nm, color_hex=hx, color_name=name_for(hx, locale))

    def from_wardrobe(slot: str, ok: Callable[[WardrobeItem], bool]) -> OutfitItem | None:
        used = {i.wardrobe_id for i in items if i.wardrobe_id}
        cands = [x for x in wardrobe.values() if x.slot == slot and x.id not in used and ok(x)]
        best = max(cands, key=lambda x: (WARMTH_RANK.get(x.warmth, 1), x.days_since_worn or 0), default=None)
        if not best:
            return None
        return OutfitItem(slot=slot, type=best.type if best.type in GARMENTS else "jacket", name=best.name,
                          color_hex=best.color_hex, color_name=best.color_name or best.name, wardrobe_id=best.id,
                          cut=best.cut)

    def first_allowed(types: tuple[str, ...]) -> str | None:
        return next((t for t in types if t not in avoid_t), None)

    def anchored(i: OutfitItem) -> bool:
        return bool(i.wardrobe_id and i.wardrobe_id in anchors)

    # ---- outer layer
    outers = [i for i in items if i.slot == "outer"]
    for extra in outers[1:]:  # never two outer layers
        items.remove(extra)
    outer = outers[0] if outers else None
    if temp >= HOT_C:
        if outer and not anchored(outer):
            items.remove(outer)
    else:
        need = needed_outer(weather, prefs)
        if need:
            heavy = need is HEAVY_OUTER
            owned_ok = bool(outer and outer.wardrobe_id and (
                not heavy or wardrobe.get(outer.wardrobe_id) is None or wardrobe[outer.wardrobe_id].warmth != "light"))
            if not (outer and (outer.type in need or owned_ok or anchored(outer))):
                piece = from_wardrobe("outer", lambda x: x.type in need or x.warmth == "warm")
                if not piece and outer and outer.wardrobe_id:
                    piece = outer  # their own blazer beats a coat they don't have
                if not piece:
                    prefs_order = ("coat", "puffer", "jacket") if tailored else (
                        ("puffer", "coat", "jacket") if heavy else ("jacket", "coat", "puffer"))
                    gtype = first_allowed(tuple(t for t in prefs_order if t in need))
                    piece = suggested("outer", gtype, outer.color_hex if outer else dark) if gtype else None
                if piece is not outer:
                    if outer:
                        items.remove(outer)
                    if piece:
                        items.append(piece)
        elif not wants_outerwear(prefs) and temp <= JACKET_C:
            # no coat wanted: keep them warm with the top instead
            warm = "knit" if temp <= HEAVY_C or cond == "snow" else "longsleeve"
            for n, it in enumerate(items):
                if it.slot == "top" and it.type in LIGHT_TOPS and not it.wardrobe_id and warm not in avoid_t:
                    items[n] = suggested("top", warm, it.color_hex)

    # ---- bottoms and shoes
    allowed = shoe_rule(weather)
    for n, it in enumerate(items):
        if anchored(it):
            continue
        if it.type in SHORTS and not piece_ok(it.type, weather, prefs):
            own = from_wardrobe("bottom", lambda x: x.type not in SHORTS)
            gtype = first_allowed(("trousers", "jeans", "joggers"))
            items[n] = own or (suggested("bottom", gtype, it.color_hex) if gtype else it)
        elif it.slot == "shoes":
            bad = (allowed is not None and it.type not in allowed) or (it.type in OPEN_SHOES and open_toe_banned(weather))
            if not bad:
                continue
            ok_types = allowed or CLOSED_SHOES
            own = from_wardrobe("shoes", lambda x: x.type in ok_types)
            if own:
                items[n] = own
                continue
            if cond == "snow" and "boots" in avoid_t:  # no boots at all: at least closed shoes
                if it.type in CLOSED_SHOES:
                    continue
                ok_types = CLOSED_SHOES
            order = ("boots", "sneakers", "loafers") if cond == "snow" else (
                ("boots", "loafers", "sneakers") if temp <= HEAVY_C else
                ("loafers", "boots", "sneakers") if tailored else ("sneakers", "boots", "loafers"))
            gtype = first_allowed(tuple(t for t in order if t in ok_types))
            if gtype:
                items[n] = suggested("shoes", gtype, it.color_hex)  # same colour: harmony stays as it was
    return items
