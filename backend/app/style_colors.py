"""The colour ways of each style: whole outfits whose colours go together, read off the owner's style pictures.

A style decides the quiet base of an outfit (its colour way); the feeling decides one coloured piece on top of it.
`dress` runs inside postprocess.finalize, before the colour validation. It only recolours suggested pieces, never the
user's own clothes, and never changes a garment.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace

from .catalog import family
from .color_science import avoid_safe, color_distance, family_of
from .color_validation import delta_e, info, recolor
from .color_validation.harmony import vivid_pair_ok
from .color_validation.validator import accents, carries_emotion
from .schemas import OutfitItem

BLACK, CHARCOAL = "#1C1C20", "#4A4B50"
WHITE, IVORY, CREAM, OAT, STONE = "#F6F5F1", "#F1EBDD", "#EBE1CC", "#D5C9B4", "#B9AF9F"
HEATHER, GREY, SILVER = "#C6C8CB", "#8D9095", "#B9BCC2"
NAVY, INDIGO = "#1F2A44", "#2B3954"
LIGHT_DENIM, DENIM, GREY_DENIM, DIRTY_DENIM = "#A9BFD3", "#5B7594", "#7B838C", "#8A8F82"
SKY, ICE = "#A8C0E0", "#DCE6F0"
CHOCOLATE, BROWN, TAUPE, CAMEL, COGNAC, SAND = "#5A4036", "#6F4C35", "#8C7B6B", "#BE945F", "#9A5A33", "#CDB791"
BURGUNDY, OXBLOOD = "#6E2839", "#4B2226"
OLIVE, SAGE = "#5B5A3E", "#A3AE95"
ROSE, BLUSH, MAUVE = "#D9A5A4", "#F0DAD8", "#A98088"
GOLD = "#C9A565"


@dataclass(frozen=True)
class Way:
    """One harmonious set of colours, by place. A dress takes the colour of the top."""
    top: str
    bottom: str
    outer: str
    shoes: str
    accessory: str

    def of(self, slot: str) -> str:
        return self.top if slot == "one_piece" else getattr(self, slot)

    @property
    def colours(self) -> tuple[str, ...]:
        return self.top, self.bottom, self.outer, self.shoes, self.accessory

    @property
    def light(self) -> float:
        return info(self.top).L + info(self.bottom).L


def _w(*rows: str | tuple[str, str, str, str, str]) -> list[Way]:
    return [Way(*r) for r in rows]


# top, bottom, outer, shoes, accessory
WAYS: dict[str, list[Way]] = {
    "casual": _w((WHITE, DENIM, OAT, WHITE, CAMEL), (HEATHER, INDIGO, STONE, WHITE, NAVY), (CREAM, LIGHT_DENIM, CAMEL, BROWN, BROWN),
                 (NAVY, OAT, STONE, WHITE, COGNAC)),
    "sporty": _w((CHARCOAL, HEATHER, BLACK, WHITE, WHITE), (BLACK, BLACK, HEATHER, WHITE, WHITE), (NAVY, HEATHER, NAVY, WHITE, WHITE),
                 (WHITE, NAVY, HEATHER, WHITE, NAVY)),
    "old_money": _w((WHITE, NAVY, BROWN, CHOCOLATE, COGNAC), (NAVY, CREAM, CAMEL, CHOCOLATE, COGNAC), (CHOCOLATE, CREAM, OAT, BLACK, COGNAC),
                    (IVORY, WHITE, NAVY, CAMEL, COGNAC), (ICE, CREAM, NAVY, COGNAC, COGNAC), (BLACK, IVORY, CREAM, BLACK, BLACK),
                    (NAVY, CHOCOLATE, CAMEL, BLACK, CHOCOLATE)),
    "classic": _w((WHITE, NAVY, CAMEL, CHOCOLATE, COGNAC), (ICE, CHARCOAL, NAVY, BLACK, BLACK), (CREAM, CHOCOLATE, CAMEL, CHOCOLATE, COGNAC),
                  (NAVY, STONE, SAND, COGNAC, COGNAC)),
    "minimal": _w((WHITE, BLACK, STONE, BLACK, BLACK), (BLACK, BLACK, GREY, BLACK, SILVER), (IVORY, OAT, STONE, WHITE, TAUPE),
                  (HEATHER, CHARCOAL, CHARCOAL, WHITE, SILVER)),
    "streetwear": _w((NAVY, LIGHT_DENIM, NAVY, CAMEL, NAVY), (HEATHER, LIGHT_DENIM, BLACK, WHITE, NAVY), (WHITE, DIRTY_DENIM, CHARCOAL, WHITE, BLACK),
                     (OLIVE, BLACK, BLACK, CAMEL, BROWN), (BLACK, GREY_DENIM, OLIVE, BROWN, SILVER)),
    "clean": _w((WHITE, NAVY, NAVY, WHITE, SILVER), (NAVY, WHITE, CREAM, WHITE, SILVER), (CREAM, BLACK, OAT, WHITE, BLACK),
                (HEATHER, NAVY, CREAM, WHITE, NAVY), (WHITE, HEATHER, OAT, WHITE, GOLD), (NAVY, NAVY, HEATHER, CAMEL, GOLD),
                (ICE, IVORY, NAVY, WHITE, SILVER)),
    "stockholm": _w((NAVY, LIGHT_DENIM, STONE, WHITE, MAUVE), (WHITE, LIGHT_DENIM, TAUPE, WHITE, BLACK), (WHITE, CHARCOAL, NAVY, CAMEL, GREY),
                    (BURGUNDY, OAT, CHARCOAL, BLACK, SILVER), (CHARCOAL, LIGHT_DENIM, BLACK, CAMEL, SILVER), (CREAM, DENIM, TAUPE, WHITE, MAUVE)),
    "downtown": _w((BLACK, BLACK, CHOCOLATE, BLACK, BLACK), (TAUPE, INDIGO, CHOCOLATE, CHOCOLATE, BROWN), (BURGUNDY, DENIM, BROWN, BROWN, BLACK),
                   (CREAM, INDIGO, BROWN, BROWN, OLIVE), (NAVY, DENIM, CAMEL, CAMEL, BROWN), (CHOCOLATE, GREY_DENIM, CAMEL, BROWN, SAND)),
    "vintage": _w((WHITE, GREY_DENIM, BROWN, BROWN, BROWN), (BLACK, DENIM, BURGUNDY, BLACK, BROWN), (CREAM, DIRTY_DENIM, BROWN, CHOCOLATE, COGNAC),
                  (SAGE, CREAM, BROWN, CHOCOLATE, COGNAC), (CREAM, GREY, BROWN, CHOCOLATE, NAVY)),
    "starboy": _w((WHITE, CHARCOAL, BLACK, BLACK, SILVER), (BLACK, GREY_DENIM, BLACK, BLACK, SILVER), (CREAM, CHARCOAL, BLACK, BLACK, SILVER),
                  (BLACK, BLACK, BLACK, BLACK, SILVER), (WHITE, LIGHT_DENIM, BLACK, WHITE, BLACK)),
    "techwear": _w((BLACK, BLACK, BLACK, BLACK, SILVER), (BLACK, "#5C5F62", BLACK, BLACK, BLACK), (GREY, BLACK, BLACK, BLACK, SILVER),
                   (BLACK, BLACK, GREY, BLACK, BLACK), (BLACK, "#66695C", BLACK, BLACK, BLACK)),
    "y2k": _w((NAVY, DIRTY_DENIM, HEATHER, WHITE, SILVER), (BLACK, LIGHT_DENIM, BLACK, BLACK, SILVER), (HEATHER, DENIM, OLIVE, BLACK, BLACK),
              (NAVY, CHARCOAL, WHITE, ICE, SILVER), (WHITE, LIGHT_DENIM, NAVY, WHITE, NAVY)),
    "elegant": _w((WHITE, BLACK, BLACK, BLACK, BLACK), (WHITE, NAVY, NAVY, BLACK, NAVY), (WHITE, CHARCOAL, CHARCOAL, BLACK, SILVER),
                  (IVORY, BLACK, CAMEL, BLACK, BLACK), (BLACK, BLACK, BLACK, BLACK, SILVER)),
    "coastal": _w((OAT, SKY, IVORY, SAND, SAND), (IVORY, LIGHT_DENIM, NAVY, WHITE, COGNAC), (WHITE, HEATHER, NAVY, SAND, NAVY),
                  (SKY, WHITE, IVORY, SAND, SAND), (WHITE, WHITE, SKY, COGNAC, SAND), (NAVY, WHITE, IVORY, SAND, COGNAC)),
    "tomboy_chic": _w((WHITE, LIGHT_DENIM, BLACK, BLACK, BLACK), (BROWN, DENIM, BLACK, BLACK, COGNAC), (WHITE, NAVY, CHARCOAL, BLACK, BLACK),
                      (GREY, BLACK, GREY, BLACK, BLACK), (HEATHER, SAND, BLACK, BLACK, BROWN), (BLACK, IVORY, OLIVE, CAMEL, BLACK)),
    "boho_chic": _w((IVORY, IVORY, CAMEL, TAUPE, SAND), (WHITE, WHITE, SAND, TAUPE, TAUPE), (BLUSH, IVORY, CAMEL, SAND, COGNAC),
                    (CREAM, LIGHT_DENIM, CAMEL, BROWN, BROWN), (SAND, IVORY, BROWN, TAUPE, GOLD)),
    "chic": _w((CREAM, DENIM, NAVY, BLACK, BROWN), (WHITE, DENIM, IVORY, BLACK, BURGUNDY), (BLACK, BLACK, IVORY, BLACK, BLACK),
               (BLACK, GREY_DENIM, SAND, BLACK, BLACK), (IVORY, BLACK, BLACK, BLACK, GOLD), (NAVY, IVORY, SAND, BLACK, BURGUNDY)),
    "mob_wife": _w((BLACK, BLACK, CHOCOLATE, BLACK, CHOCOLATE), (WHITE, BLACK, BROWN, BLACK, BLACK), (BLACK, BLACK, SAND, BLACK, GOLD),
                   (BLACK, BLACK, CAMEL, BURGUNDY, BLACK), (CHOCOLATE, BLACK, BROWN, CHOCOLATE, GOLD)),
    "frugal_chic": _w((BLACK, LIGHT_DENIM, STONE, BLACK, BLACK), (TAUPE, NAVY, TAUPE, BLACK, CHOCOLATE), (BLACK, DENIM, GREY, BLACK, CHOCOLATE),
                      (WHITE, IVORY, GREY, BLACK, BLACK), (IVORY, CHARCOAL, SAND, BLACK, GOLD)),
    "romantic": _w((ROSE, IVORY, IVORY, BLUSH, GOLD), (IVORY, IVORY, ROSE, BLUSH, GOLD), (BLUSH, STONE, IVORY, ROSE, GOLD),
                   (BLUSH, BLUSH, IVORY, GOLD, IVORY), (IVORY, SAGE, BLUSH, IVORY, GOLD), (IVORY, LIGHT_DENIM, ROSE, BLUSH, IVORY)),
    "dark_academia": _w((IVORY, BLACK, CHOCOLATE, CHOCOLATE, COGNAC), (BLACK, CHOCOLATE, BROWN, BLACK, BROWN), (NAVY, NAVY, TAUPE, BLACK, CAMEL),
                        (BLACK, BLACK, BROWN, OXBLOOD, CHOCOLATE), (IVORY, BROWN, BURGUNDY, CHOCOLATE, COGNAC), (CREAM, CHARCOAL, BROWN, OXBLOOD, BROWN)),
}

# Jewellery stays gold or silver whatever the feeling's colour is
METAL_TYPES = family({"necklace", "watch"}) | {"eyeglasses"}
METALS = (GOLD, SILVER)
METAL_NAMES = {"tr": ("Altın", "Gümüş"), "en": ("Gold", "Silver")}
# Where the feeling's colour looks best, first to last: near the face or as a small accent, never on denim
ACCENT_ORDER = (["top", "one_piece", "outer", "accessory", "bottom", "shoes"],
                ["outer", "one_piece", "accessory", "top", "bottom", "shoes"])  # the second outfit wears it elsewhere
DENIM_TYPES = {"jeans", "slim_jeans", "baggy_jeans", "flared_jeans", "denim_jacket", "denim_skirt", "denim_shorts", "long_denim_shorts", "denim_shirt"}
DENIMS = (LIGHT_DENIM, DENIM, GREY_DENIM, DIRTY_DENIM, INDIGO, NAVY, BLACK, CHARCOAL, WHITE, IVORY, CREAM, GREY)
SUEDES = (CAMEL, SAND, BROWN, CHOCOLATE, TAUPE)
# Materials that look wrong in a strong colour: the feeling's colour goes on another piece
NATURAL_TYPES = {"leather_jacket", "suede_fringe", "fur_coat", "belt", "wide_belt", "tights", "sunglasses"}
KEPT = 0.07  # a piece this close (OKLab) to its colour way is left as the model chose it


def _allowed(way: Way, avoid: set[str]) -> bool:
    return not any(family_of(c) in avoid for c in way.colours)


def _suits(way: Way, lead: str | None) -> bool:
    """No coloured piece of the way fights the feeling's colour."""
    if not lead:
        return True
    a = info(lead)
    return all(c.neutral or not (c.vivid and a.vivid) or vivid_pair_ok(a, c) for c in map(info, way.colours))


def _owned_gap(way: Way, items: list[OutfitItem]) -> float:
    return sum(delta_e(way.of(i.slot), i.color_hex) for i in items if i.wardrobe_id)


def ways_for(req, palettes: list[list[str]], items: list[list[OutfitItem]] | None = None) -> list[Way]:
    """One colour way per outfit: from the lead style, then a second style of the mix or another way of the same one.

    The same request gets the same ways, so the prompt (sent before the feeling is known, with empty palettes) and the
    correction agree unless a way fights the feeling's colour. With owned pieces the way closest to them wins. The second outfit ("lift") prefers a lighter way than the first.
    """
    avoid = set(req.prefs.avoid_colors) if req.prefs else set()
    salt = int(hashlib.sha256(f"{getattr(req, 'text', '')}|{req.fit}|{'+'.join(req.style_mix)}".encode()).hexdigest()[:8], 16)
    weights = getattr(req, "style_weights", None) or {}
    out: list[Way] = []
    for n, palette in enumerate(palettes):
        style = req.style_mix[0]
        if n and len(req.style_mix) > 1 and (not weights or weights.get(req.style_mix[1], 0) >= 0.5 * weights.get(style, 1)):
            style = req.style_mix[1]
        lead = (accents(palette) or [None])[0]
        ways = WAYS[style]
        turn = (salt >> (4 * n)) % len(ways)
        pool = [w for w in ways[turn:] + ways[:turn] if w not in out]
        pool = [w for w in pool if _allowed(w, avoid) and _suits(w, lead)] or [w for w in pool if _allowed(w, avoid)]
        if not pool:  # every way holds a colour the user never wears: swap just those colours
            base = WAYS[style][salt % len(WAYS[style])]
            pool = [replace(base, **{s: avoid_safe(base.of(s), avoid, [*palette, WHITE, BLACK, GREY, NAVY, SAND])
                                     for s in ("top", "bottom", "outer", "shoes", "accessory")})]
        worn = (items[n] if items and n < len(items) else [])
        if any(i.wardrobe_id for i in worn):
            pool = sorted(pool, key=lambda w: _owned_gap(w, worn))[:1]
        elif n and out:
            pool = [w for w in pool if w.light >= out[0].light] or pool
        out.append(pool[0])
    return out


def prompt_lines(ways: list[Way]) -> list[str]:
    rows = [f"- Outfit {n + 1}: top or dress {w.top}, bottom {w.bottom}, outer layer {w.outer}, shoes {w.shoes}, accessories {w.accessory}"
            for n, w in enumerate(ways)]
    return ["Style colours (use these for every suggested piece except the ONE that carries the feeling's accent colour):", *rows]


def nearest_way(styles: list[str], items: list[OutfitItem]) -> Way:
    """The colour way an existing outfit is closest to (for replacing one of its pieces)."""
    return min((w for s in styles for w in WAYS[s]), key=lambda w: sum(delta_e(w.of(i.slot), i.color_hex) for i in items))


def base_colour(way: Way, slot: str, gtype: str) -> str:
    """The way's colour for this piece; denim and suede only come in colours that material has."""
    want = way.of(slot)
    if gtype in METAL_TYPES:
        return min(METALS, key=lambda m: min(color_distance(m, c) for c in way.colours))
    for types, real in ((DENIM_TYPES, DENIMS), ({"suede_fringe"}, SUEDES)):
        if gtype in types and want not in real:
            return DENIM if types is DENIM_TYPES else min(real, key=lambda c: delta_e(c, want))
    return want


def _carrier(items: list[OutfitItem], way: Way, palette: list[str], second: bool) -> int | None:
    """The suggested piece that wears the feeling's colour: the model's own choice first, else the best place for it."""
    order = {s: n for n, s in enumerate(ACCENT_ORDER[second])}
    free = [n for n, i in enumerate(items) if not i.wardrobe_id and i.type not in METAL_TYPES | DENIM_TYPES | NATURAL_TYPES and i.pattern != "leopard"]
    free.sort(key=lambda n: order.get(items[n].slot, 9))
    chosen = [n for n in free if carries_emotion(items[n].color_hex, palette)
              and delta_e(items[n].color_hex, way.of(items[n].slot)) > KEPT]
    return (chosen or free or [None])[0]


def dress(items: list[OutfitItem], way: Way, palette: list[str], avoid: set[str], locale: str, second: bool = False) -> list[OutfitItem]:
    """The outfit in its style's colour way, with exactly one suggested piece in the feeling's colour."""
    lead = next((a for a in accents(palette) if family_of(a) not in avoid), None)
    owned_carries = any(i.wardrobe_id and carries_emotion(i.color_hex, palette) for i in items)
    star = None if owned_carries or not lead else _carrier(items, way, palette, second)
    out = []
    for n, it in enumerate(items):
        if it.wardrobe_id or it.pattern == "leopard":  # leopard keeps its own colours
            out.append(it)
            continue
        if n == star:
            keep = carries_emotion(it.color_hex, palette) and family_of(it.color_hex) not in avoid
            want = it.color_hex if keep else lead
        else:
            want = base_colour(way, it.slot, it.type)
            if delta_e(want, it.color_hex) <= KEPT and family_of(it.color_hex) not in avoid:
                want = it.color_hex  # close enough: the model's own shade and colour name stay
        if family_of(want) in avoid:
            want = avoid_safe(want, avoid, list(way.colours))
        new = it if want.upper() == it.color_hex.upper() else recolor(it, want.upper(), locale)
        if it.type in METAL_TYPES and want in METALS:
            new = new.model_copy(update={"color_name": METAL_NAMES[locale][METALS.index(want)]})
        out.append(new)
    return out


def swap_colours(req) -> list[str]:
    """Colours a replaced piece may take: the feeling's accents if the old piece was the one wearing them, else the style's."""
    target = req.outfit.items[req.index]
    palette = [p.hex for p in req.palette]
    avoid = set(req.prefs.avoid_colors) if req.prefs else set()
    others = [i for n, i in enumerate(req.outfit.items) if n != req.index]
    way = nearest_way(req.style_mix, others)
    if carries_emotion(target.color_hex, palette) and not any(carries_emotion(i.color_hex, palette) for i in others):
        options = accents(palette)
    else:
        options = [way.of(target.slot), way.accessory, way.outer] if target.slot in ("accessory", "outer") else [way.of(target.slot), way.top]
    options = list(dict.fromkeys(c.upper() for c in options if family_of(c) not in avoid))
    return options or [avoid_safe(way.of(target.slot), avoid, [*palette, WHITE, BLACK, GREY, NAVY, SAND])]
