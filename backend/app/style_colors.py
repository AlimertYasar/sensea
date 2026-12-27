"""The colour ways of each style: whole outfits whose colours go together, read off the owner's style pictures.

A style decides the quiet base of an outfit (its colour way); the feeling decides one coloured piece on top of it.
`dress` runs inside postprocess.finalize, before the colour validation. It only recolours suggested pieces, never the
user's own clothes, and never changes a garment. The feeling's colour is worn in a shade cloth is really dyed in
(`wearable`), and the whole outfit stays within three colours, neutrals included (`quiet`).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace

from .catalog import family
from .color_science import avoid_safe, color_distance, family_of
from .color_validation import MAX_TONES, UNCOUNTED, accents, delta_e, hue_distance, info, recolor, tones, validate
from .color_validation.harmony import NAVY_L, tone, vivid_pair_ok
from .color_validation.validator import ACCENT_CLOSE, carries_emotion
from .schemas import OutfitItem

BLACK, CHARCOAL = "#1C1C20", "#4A4B50"
WHITE, IVORY, CREAM, OAT, STONE = "#F6F5F1", "#F1EBDD", "#EBE1CC", "#D5C9B4", "#B9AF9F"
HEATHER, GREY, SILVER = "#C6C8CB", "#8D9095", "#B9BCC2"
NAVY, INDIGO = "#1F2A44", "#2B3954"
LIGHT_DENIM, DENIM, GREY_DENIM, DIRTY_DENIM = "#A9BFD3", "#5B7594", "#7B838C", "#8A8F82"
SKY, ICE = "#A8C0E0", "#DCE6F0"
CHOCOLATE, BROWN, TAUPE, CAMEL, COGNAC, SAND = "#5A4036", "#6F4C35", "#8C7B6B", "#BE945F", "#9A5A33", "#CDB791"
BURGUNDY, OXBLOOD = "#6E2839", "#4B2226"
OLIVE, SAGE, FOREST = "#5B5A3E", "#A3AE95", "#2F4034"
RUST = "#9C4F2E"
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
                     (OLIVE, BLACK, BLACK, CAMEL, BROWN), (BLACK, GREY_DENIM, OLIVE, BLACK, BLACK)),
    "clean": _w((WHITE, NAVY, NAVY, WHITE, SILVER), (NAVY, WHITE, CREAM, WHITE, SILVER), (CREAM, BLACK, OAT, WHITE, BLACK),
                (HEATHER, NAVY, CREAM, WHITE, NAVY), (WHITE, HEATHER, OAT, WHITE, GOLD), (NAVY, NAVY, HEATHER, CAMEL, GOLD),
                (ICE, IVORY, NAVY, WHITE, SILVER),
                (WHITE, LIGHT_DENIM, BROWN, WHITE, BROWN), (CREAM, DENIM, OAT, COGNAC, COGNAC), (BLACK, HEATHER, BLACK, BLACK, BLACK)),
    "stockholm": _w((NAVY, LIGHT_DENIM, STONE, WHITE, NAVY), (WHITE, LIGHT_DENIM, TAUPE, WHITE, TAUPE), (WHITE, CHARCOAL, NAVY, WHITE, CHARCOAL),
                    (BURGUNDY, OAT, CHARCOAL, BLACK, BLACK), (CHARCOAL, LIGHT_DENIM, CHARCOAL, CAMEL, CAMEL), (CREAM, DENIM, TAUPE, WHITE, TAUPE),
                    (HEATHER, CREAM, NAVY, WHITE, NAVY), (NAVY, WHITE, NAVY, WHITE, NAVY), (CHOCOLATE, DENIM, CHOCOLATE, COGNAC, COGNAC)),
    "downtown": _w((BLACK, BLACK, CHOCOLATE, BLACK, BLACK), (TAUPE, INDIGO, CHOCOLATE, CHOCOLATE, BROWN), (BURGUNDY, DENIM, BROWN, BROWN, BROWN),
                   (CREAM, INDIGO, BROWN, BROWN, BROWN), (NAVY, DENIM, CAMEL, CAMEL, BROWN), (CHOCOLATE, GREY_DENIM, CAMEL, BROWN, SAND),
                   (BLACK, LIGHT_DENIM, BLACK, BLACK, BLACK), (CREAM, CHOCOLATE, BROWN, BROWN, BROWN), (BURGUNDY, INDIGO, CHOCOLATE, CHOCOLATE, CHOCOLATE)),
    "vintage": _w((WHITE, GREY_DENIM, BROWN, BROWN, BROWN), (BLACK, DENIM, BURGUNDY, BLACK, BLACK), (CREAM, DIRTY_DENIM, BROWN, CHOCOLATE, COGNAC),
                  (SAGE, CREAM, BROWN, CHOCOLATE, COGNAC), (CREAM, GREY, BROWN, CHOCOLATE, BROWN),
                  (OLIVE, CHOCOLATE, BROWN, BLACK, BLACK), (OAT, BROWN, CHOCOLATE, BROWN, BROWN), (CREAM, BROWN, BROWN, CHOCOLATE, CHOCOLATE)),
    "starboy": _w((WHITE, CHARCOAL, BLACK, BLACK, SILVER), (BLACK, GREY_DENIM, BLACK, BLACK, SILVER), (CREAM, CHARCOAL, BLACK, BLACK, SILVER),
                  (BLACK, BLACK, BLACK, BLACK, SILVER), (WHITE, LIGHT_DENIM, BLACK, WHITE, BLACK),
                  (WHITE, CHARCOAL, BLACK, WHITE, BLACK), (NAVY, WHITE, NAVY, WHITE, NAVY)),
    "techwear": _w((BLACK, BLACK, BLACK, BLACK, SILVER), (BLACK, "#5C5F62", BLACK, BLACK, BLACK), (GREY, BLACK, BLACK, BLACK, SILVER),
                   (BLACK, BLACK, GREY, BLACK, BLACK), (BLACK, "#66695C", BLACK, BLACK, BLACK),
                   (WHITE, BLACK, BLACK, BLACK, BLACK)),
    "y2k": _w((NAVY, DIRTY_DENIM, HEATHER, WHITE, SILVER), (BLACK, LIGHT_DENIM, BLACK, BLACK, SILVER), (HEATHER, DENIM, BLACK, BLACK, BLACK),
              (NAVY, CHARCOAL, WHITE, WHITE, NAVY), (WHITE, LIGHT_DENIM, NAVY, WHITE, NAVY),
              (BURGUNDY, DENIM, BURGUNDY, BURGUNDY, BURGUNDY), (BLACK, BLACK, BLACK, WHITE, SILVER)),
    "elegant": _w((WHITE, BLACK, BLACK, BLACK, BLACK), (WHITE, NAVY, NAVY, BLACK, NAVY), (WHITE, CHARCOAL, CHARCOAL, BLACK, SILVER),
                  (IVORY, BLACK, CAMEL, BLACK, BLACK), (BLACK, BLACK, BLACK, BLACK, SILVER),
                  (BURGUNDY, CREAM, CREAM, BROWN, BROWN), (WHITE, CHOCOLATE, CREAM, CHOCOLATE, CHOCOLATE)),
    "coastal": _w((OAT, SKY, IVORY, SAND, SAND), (IVORY, LIGHT_DENIM, NAVY, WHITE, COGNAC), (WHITE, HEATHER, NAVY, SAND, NAVY),
                  (SKY, WHITE, IVORY, SAND, SAND), (WHITE, WHITE, SKY, COGNAC, SAND), (NAVY, WHITE, IVORY, SAND, COGNAC),
                  (SKY, CREAM, CREAM, COGNAC, COGNAC), (WHITE, NAVY, CREAM, COGNAC, COGNAC)),
    "tomboy_chic": _w((WHITE, LIGHT_DENIM, BLACK, BLACK, BLACK), (BROWN, DENIM, BLACK, BLACK, COGNAC), (WHITE, NAVY, CHARCOAL, BLACK, BLACK),
                      (GREY, BLACK, GREY, BLACK, BLACK), (HEATHER, SAND, BLACK, BLACK, BROWN), (BLACK, IVORY, OLIVE, BLACK, BLACK),
                      (BURGUNDY, BLACK, BLACK, BLACK, BLACK), (WHITE, CHARCOAL, BLACK, WHITE, BLACK)),
    "boho_chic": _w((IVORY, IVORY, CAMEL, TAUPE, SAND), (WHITE, WHITE, SAND, TAUPE, TAUPE), (BLUSH, IVORY, CAMEL, SAND, COGNAC),
                    (CREAM, LIGHT_DENIM, CAMEL, BROWN, BROWN), (SAND, IVORY, BROWN, TAUPE, GOLD),
                    (CREAM, RUST, CREAM, COGNAC, COGNAC), (CREAM, BROWN, BROWN, BROWN, BROWN)),
    "chic": _w((CREAM, DENIM, NAVY, BROWN, BROWN), (WHITE, DENIM, IVORY, BLACK, BLACK), (BLACK, BLACK, IVORY, BLACK, BLACK),
               (BLACK, GREY_DENIM, SAND, BLACK, BLACK), (IVORY, BLACK, BLACK, BLACK, GOLD), (NAVY, IVORY, SAND, BROWN, BROWN),
               (BLACK, CREAM, SAND, COGNAC, COGNAC), (CREAM, BLACK, SAND, BLACK, BLACK)),
    "mob_wife": _w((BLACK, BLACK, CHOCOLATE, BLACK, CHOCOLATE), (WHITE, BLACK, BROWN, BLACK, BLACK), (BLACK, BLACK, SAND, BLACK, GOLD),
                   (BLACK, BLACK, CAMEL, BURGUNDY, BLACK), (CHOCOLATE, BLACK, BROWN, CHOCOLATE, GOLD),
                   (BLACK, BLACK, BLACK, BURGUNDY, BURGUNDY)),
    "frugal_chic": _w((BLACK, LIGHT_DENIM, STONE, BLACK, BLACK), (TAUPE, NAVY, TAUPE, BLACK, CHOCOLATE), (BLACK, DENIM, GREY, BLACK, BLACK),
                      (WHITE, IVORY, GREY, BLACK, BLACK), (IVORY, CHARCOAL, SAND, BLACK, GOLD),
                      (WHITE, OAT, OAT, WHITE, OAT), (CHOCOLATE, OAT, CHOCOLATE, CHOCOLATE, CHOCOLATE), (BLACK, GREY, BLACK, BLACK, BLACK), (OLIVE, CHOCOLATE, BROWN, BROWN, BROWN)),
    "romantic": _w((ROSE, IVORY, IVORY, BLUSH, GOLD), (IVORY, IVORY, ROSE, BLUSH, GOLD), (BLUSH, STONE, IVORY, ROSE, GOLD),
                   (BLUSH, BLUSH, IVORY, GOLD, IVORY), (IVORY, SAGE, IVORY, IVORY, GOLD), (IVORY, LIGHT_DENIM, BLUSH, BLUSH, IVORY),
                   (CREAM, BLUSH, CREAM, CREAM, GOLD), (BURGUNDY, CREAM, CREAM, COGNAC, COGNAC)),
    "dark_academia": _w((IVORY, BLACK, CHOCOLATE, CHOCOLATE, COGNAC), (BLACK, CHOCOLATE, BROWN, BLACK, BROWN), (NAVY, NAVY, TAUPE, BLACK, CAMEL),
                        (BLACK, BLACK, BROWN, OXBLOOD, CHOCOLATE), (IVORY, BROWN, BURGUNDY, CHOCOLATE, COGNAC), (CREAM, CHARCOAL, BROWN, CHOCOLATE, BROWN),
                        (FOREST, TAUPE, CHOCOLATE, BROWN, BROWN), (CREAM, CHOCOLATE, BROWN, CHOCOLATE, CHOCOLATE), (BURGUNDY, BROWN, CHOCOLATE, BROWN, BROWN)),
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
# A way's jeans colour on tailored cloth: nobody's wool trousers are washed blue
CLOTH_OF = {LIGHT_DENIM: CREAM, DENIM: NAVY, GREY_DENIM: CHARCOAL, DIRTY_DENIM: STONE}
SUEDES = (CAMEL, SAND, BROWN, CHOCOLATE, TAUPE)
# Materials that look wrong in a strong colour: the feeling's colour goes on another piece
NATURAL_TYPES = {"leather_jacket", "suede_fringe", "fur_coat", "belt", "wide_belt", "tights", "sunglasses"}
EYEWEAR = (BLACK, CHOCOLATE)
EYEWEAR_TYPES = family({"sunglasses"}) - METAL_TYPES
# Shades clothes are really dyed in: the feeling's colour takes the nearest one, so it looks worn-in, not neon
SHADES: dict[str, tuple[str, str]] = {
    "#E8D596": ("Tereyağı", "Butter"), "#C9A24B": ("Hardal", "Mustard"), "#CDB290": ("Açık deve tüyü", "Tan"), "#A48A66": ("Koyu bej", "Dark beige"),
    "#C8774F": ("Kiremit", "Terracotta"), "#D98A78": ("Yumuşak mercan", "Soft coral"), "#8F1F26": ("Vişne", "Cherry"),
    "#B5606E": ("Gül kurusu", "Dusty rose"), "#D3A3A8": ("Eski gül", "Old rose"), "#E3BFC6": ("Pudra pembesi", "Powder pink"),
    "#A9C1D9": ("Pudra mavisi", "Powder blue"), "#7E9DBB": ("Dumanlı mavi", "Smoky blue"), "#4C6A98": ("Denim mavisi", "Denim blue"),
    "#3F5FA8": ("Kobalt mavisi", "Cobalt blue"), "#A3B59A": ("Adaçayı", "Sage"), "#A9CDBC": ("Yumuşak nane", "Soft mint"),
    "#86B39F": ("Okaliptüs yeşili", "Eucalyptus green"), "#B3A8CE": ("Lila", "Lilac"), "#8E86B5": ("Lavanta", "Lavender"),
    "#6A4C86": ("Mürdüm moru", "Plum purple"),
}
SHADE_HUE = 32.0  # a shade of another hue is another colour, not a calmer one
CALM_CHROMA = 0.055  # a colour the model chose at or below this is already calm enough
LEATHER_TYPES = family({"bag", "belt"})  # worn in the leather of the shoes
# How much of the outfit a piece is: the colour that covers least goes first when there are too many
WEIGHT = {"accessory": 1, "shoes": 2, "outer": 4, "bottom": 5, "top": 6, "one_piece": 8}
SAME_COLOUR = 0.08  # a second coloured piece only repeats the first
KEPT = 0.04  # a piece this close (OKLab) to its colour way is left as the model chose it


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
    if gtype in EYEWEAR_TYPES:
        return min(EYEWEAR, key=lambda m: min(color_distance(m, c) for c in way.colours))
    for types, real in ((DENIM_TYPES, DENIMS), ({"suede_fringe"}, SUEDES)):
        if gtype in types and want not in real:
            return DENIM if types is DENIM_TYPES else min(real, key=lambda c: delta_e(c, want))
    return want if gtype in DENIM_TYPES else CLOTH_OF.get(want, want)


def wearable(hx: str, palette: list[str]) -> str:
    """The feeling's colour as cloth is dyed: the nearest calm shade that still reads as this palette's colour.

    A neon tone too far from every shade moves toward one only as far as it stays that colour.
    """
    c = info(hx)
    if c.C <= CALM_CHROMA:
        return hx.upper()
    near = [s for s in SHADES if hue_distance(info(s).h, c.h) <= SHADE_HUE]
    if not near:
        return hx.upper()

    def cost(s: str) -> float:  # same hue first; neither washed out nor louder than the colour it stands for
        i = info(s)
        return hue_distance(i.h, c.h) / 100 + delta_e(s, hx) + 6 * max(0.0, 0.7 * c.C - i.C, i.C - c.C)

    shade = min(near, key=cost)
    a, b = (tuple(int(x[i:i + 2], 16) for i in (1, 3, 5)) for x in (hx, shade))
    for step in range(20, 0, -1):
        mix = "#" + "".join(f"{round(p + (q - p) * step / 20):02X}" for p, q in zip(a, b))
        if any(color_distance(mix, x) < ACCENT_CLOSE - 2 for x in accents(palette)):
            return mix
    return hx.upper()


def is_hue(hx: str) -> bool:
    """A colour of its own, however pale (blush, sage), not a neutral, a brown or a denim blue."""
    return tone(info(hx)).startswith("hue")


def _dyed(item: OutfitItem, hx: str, locale: str) -> OutfitItem:
    """Recoloured, with the shade's own name when it has one."""
    if hx.upper() == item.color_hex.upper():
        return item
    new = recolor(item, hx.upper(), locale)
    names = SHADES.get(hx.upper())
    return new.model_copy(update={"color_name": names[locale != "tr"]}) if names else new


def _comes_in(slot: str, gtype: str, hx: str) -> bool:
    """Whether this piece is made in this colour (shoes, bags and leather are never denim blue)."""
    c = info(hx)
    if gtype not in DENIM_TYPES and c.neutral and tone(c) == "blue" and c.L >= NAVY_L and (slot in ("shoes", "accessory") or gtype in NATURAL_TYPES):
        return False
    if gtype in DENIM_TYPES:
        return hx in DENIMS
    if gtype == "suede_fringe":
        return hx in SUEDES
    return gtype not in NATURAL_TYPES or c.neutral


def _repeat(items: list[OutfitItem], n: int, among: list[int], star: int | None, avoid: set[str]) -> str | None:
    """The colour of another piece that suits items[n] best."""
    it, best = items[n], None
    for m in among:
        hx = items[m].color_hex.upper()
        if items[m].pattern == "leopard" or not _comes_in(it.slot, it.type, hx) or family_of(hx) in avoid:
            continue
        if m == star and it.slot != "accessory" and not info(hx).neutral:
            continue  # only something small echoes the feeling's colour
        trial = items[:n] + [it.model_copy(update={"color_hex": hx})] + items[n + 1:]
        clash = any(i.code in ("dark_clash", "vivid_clash") and n in i.items for i in validate(trial, [], check_emotion=False).issues)
        key = (clash, m == star, delta_e(hx, it.color_hex))
        if best is None or key < best[0]:
            best = (key, hx)
    return best and best[1]


def quiet(items: list[OutfitItem], locale: str, star: int | None = None, avoid: set[str] = frozenset()) -> list[OutfitItem]:
    """At most three colours, the way people really dress: a bag, shoes or a coat repeats a colour already worn.

    Own clothes and the piece that wears the feeling's colour (`star`) stay as they are.
    """
    items = list(items)
    fixed = {n for n, i in enumerate(items) if n == star or i.wardrobe_id or i.pattern == "leopard" or i.type in UNCOUNTED}
    while len(tones(items)) > MAX_TONES:
        groups: dict[str, list[int]] = {}
        for n, it in enumerate(items):
            if it.type not in UNCOUNTED:
                groups.setdefault("brown" if it.pattern == "leopard" else tone(info(it.color_hex)), []).append(n)
        # the smallest colour whose pieces may all change takes the colours that stay
        for name in sorted((g for g in groups if not fixed & set(groups[g])), key=lambda g: sum(WEIGHT.get(items[n].slot, 3) for n in groups[g])):
            trial = list(items)
            for n in groups[name]:
                hx = _repeat(trial, n, [m for g, ns in groups.items() if g != name for m in ns], star, avoid)
                if hx is None:
                    break
                trial[n] = _dyed(trial[n], hx, locale)
            else:
                items = trial
                break
        else:
            break  # the user's own clothes bring the colours
    # bag, belt and shoes share one leather; white shoes and sneakers in a cloth colour go with any
    shoes = next((i.color_hex for i in items if i.slot == "shoes" and tone(info(i.color_hex)) in ("brown", "black")), None)
    if shoes and family_of(shoes) not in avoid:
        items = [_dyed(i, shoes, locale) if i.type in LEATHER_TYPES and n not in fixed and tone(info(i.color_hex)) in ("brown", "black") else i
                 for n, i in enumerate(items)]
    return items


def _carrier(items: list[OutfitItem], way: Way, palette: list[str], second: bool, fit: str = "") -> int | None:
    """The suggested piece that wears the feeling's colour: the model's own choice first, else the best place for it."""
    order = {s: n for n, s in enumerate(ACCENT_ORDER[second])}
    free = [n for n, i in enumerate(items) if not i.wardrobe_id and i.type not in METAL_TYPES | DENIM_TYPES | NATURAL_TYPES and i.pattern != "leopard"]
    if fit == "menswear":  # men wear the colour on top, never as trousers, unless nothing else is left
        free = [n for n in free if items[n].slot != "bottom"] or free
    free.sort(key=lambda n: order.get(items[n].slot, 9))
    chosen = [n for n in free if carries_emotion(items[n].color_hex, palette)
              and delta_e(items[n].color_hex, way.of(items[n].slot)) > KEPT]
    return (chosen or free or [None])[0]


def dress(items: list[OutfitItem], way: Way, palette: list[str], avoid: set[str], locale: str, second: bool = False,
          fit: str = "") -> list[OutfitItem]:
    """The outfit in its style's colour way, with exactly one suggested piece in the feeling's colour."""
    lead = next((a for a in accents(palette) if family_of(a) not in avoid), None)
    owned_carries = any(i.wardrobe_id and carries_emotion(i.color_hex, palette) for i in items)
    star = None if owned_carries or not lead else _carrier(items, way, palette, second, fit)
    accent = None
    if star is not None:
        it = items[star]
        own = it.color_hex if carries_emotion(it.color_hex, palette) and family_of(it.color_hex) not in avoid else lead
        accent = wearable(own, palette)
        if family_of(accent) in avoid:
            accent = own.upper()
    coloured = [c for c in [accent, *(i.color_hex for i in items if i.wardrobe_id)] if c and (is_hue(c) or tone(info(c)) == "blue" and info(c).L >= NAVY_L)]
    out = []
    for n, it in enumerate(items):
        if it.wardrobe_id or it.pattern == "leopard":  # leopard keeps its own colours
            out.append(it)
            continue
        if n == star:
            want = accent
        else:
            want = base_colour(way, it.slot, it.type)
            if is_hue(want) and any(delta_e(c, want) > SAME_COLOUR for c in coloured):
                # beside the feeling's colour (or the user's own coloured piece) the rest of the outfit stays neutral
                want = min([c for c in way.colours if not is_hue(c)] or [CREAM], key=lambda c: delta_e(c, want))
            near = delta_e(want, it.color_hex) <= KEPT and info(it.color_hex).C <= info(want).C + 0.01  # a stronger tone would be a second accent
            if near and is_hue(it.color_hex) <= is_hue(want) and family_of(it.color_hex) not in avoid:
                want = it.color_hex  # close enough: the model's own shade and colour name stay
        if family_of(want) in avoid:
            want = avoid_safe(want, avoid, list(way.colours))
        new = _dyed(it, want, locale)
        if it.type in METAL_TYPES and want in METALS:
            new = new.model_copy(update={"color_name": METAL_NAMES[locale][METALS.index(want)]})
        out.append(new)
    return quiet(out, locale, star, avoid)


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
        options = [base_colour(way, target.slot, target.type), way.accessory, way.outer] if target.slot in ("accessory", "outer") else [base_colour(way, target.slot, target.type), way.top]
    options = list(dict.fromkeys(wearable(c, palette) if c in accents(palette) else c.upper() for c in options if family_of(c) not in avoid))
    # a new piece does not bring a fourth colour, nor a second hue beside one already worn
    calm = [c for c in options if len(tones([*others, target.model_copy(update={"color_hex": c})])) <= MAX_TONES] if target.type not in UNCOUNTED else options
    if not calm:
        worn = [i.color_hex.upper() for i in others if i.type not in UNCOUNTED and not is_hue(i.color_hex) and family_of(i.color_hex) not in avoid]
        calm = [c for c in dict.fromkeys(worn) if _comes_in(target.slot, target.type, c)]
    options = calm or options
    return options or [avoid_safe(way.of(target.slot), avoid, [*palette, WHITE, BLACK, GREY, NAVY, SAND])]


def settle_swap(item: OutfitItem, req) -> OutfitItem:
    """The new piece in one of the colours the outfit has room for, when the model chose another."""
    if item.wardrobe_id or item.pattern == "leopard" or item.type in METAL_TYPES | EYEWEAR_TYPES:
        return item
    worn = [*(i for n, i in enumerate(req.outfit.items) if n != req.index), item]
    if not is_hue(item.color_hex) and len(tones(worn)) <= MAX_TONES and not validate(worn, [], check_emotion=False).issues:
        return item  # a neutral that fits what is worn, even if the style would have chosen another
    options = [c for c in swap_colours(req) if _comes_in(item.slot, item.type, c)]
    if not options or min(delta_e(c, item.color_hex) for c in options) <= KEPT:
        return item
    return _dyed(item, min(options, key=lambda c: delta_e(c, item.color_hex)), req.locale)
