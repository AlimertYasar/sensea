"""The colour ways of each style: whole outfits whose colours go together, read off the owner's style pictures (WAYS) and
off about 900 outfits people wear (seen_outfits.py, WORN). The way whose pieces are closest to the outfit's own wins.

A style decides the quiet base of an outfit (its colour way); the feeling decides one coloured piece on top of it.
`dress` runs inside postprocess.finalize, before the colour validation. It only recolours suggested pieces, never the
user's own clothes, and never changes a garment. The feeling's colour is worn in a shade cloth is really dyed in
(`wearable`), and the whole outfit stays within three colours, neutrals included, at most two of them lively (`quiet`).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace

from .catalog import GARMENTS, drawn, family
from .garment_types import basic
from .color_science import avoid_safe, color_distance, family_of
from .color_validation import MAX_TONES, UNCOUNTED, accents, delta_e, info, recolor, tones, validate
from .color_validation.harmony import NAVY_L, tone, vivid_pair_ok
from .color_validation.shades import SHADES, shade_near, shades_of
from .color_validation.validator import ACCENT_CLOSE, carries_emotion
from .schemas import OutfitItem
from .seen_outfits import SEEN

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
    types: tuple[tuple[str, str], ...] = ()  # (place, garment type) of the outfit it was seen on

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
STEEL_TYPES = {"steel_watch"}  # steel is never gold
TORTOISE_TYPES = {"tinted_glasses"}  # a tortoiseshell frame is brown
METAL_NAMES = {"tr": ("Altın", "Gümüş"), "en": ("Gold", "Silver")}
# Where the feeling's colour looks best, first to last: near the face or as a small accent, never on denim
ACCENT_ORDER = (["top", "one_piece", "outer", "accessory", "bottom", "shoes"],
                ["one_piece", "outer", "accessory", "top", "bottom", "shoes"])  # the second outfit wears it elsewhere
SOFT_OUTER = family({"cardigan"}) | {"track_jacket", "kimono", "overshirt"}
CLOTH_ACCESSORIES = family({"scarf", "beanie", "cap"}) | {"tie", "headband"}
DENIM_TYPES = {"jeans", "slim_jeans", "baggy_jeans", "flared_jeans", "denim_jacket", "denim_skirt", "denim_shorts", "long_denim_shorts", "denim_shirt"}
DENIMS = (LIGHT_DENIM, DENIM, GREY_DENIM, DIRTY_DENIM, INDIGO, NAVY, BLACK, CHARCOAL, WHITE, IVORY, CREAM, GREY)
# A way's jeans colour on tailored cloth: nobody's wool trousers are washed blue
CLOTH_OF = {LIGHT_DENIM: CREAM, DENIM: NAVY, GREY_DENIM: CHARCOAL, DIRTY_DENIM: STONE}
SUEDES = (CAMEL, SAND, BROWN, CHOCOLATE, TAUPE)
# Materials that look wrong in a strong colour: the feeling's colour goes on another piece
NATURAL_TYPES = {"leather_jacket", "suede_fringe", "fur_coat", "belt", "wide_belt", "tights", "sunglasses", "tinted_glasses", "suede_loafers", "moccasins"}
EYEWEAR = (BLACK, CHOCOLATE)
EYEWEAR_TYPES = family({"sunglasses"}) - METAL_TYPES
LEATHER_TYPES = family({"bag", "belt"})  # worn in the leather of the shoes
# How much of the outfit a piece is: the colour that covers least goes first when there are too many
WEIGHT = {"accessory": 1, "shoes": 2, "outer": 4, "bottom": 5, "top": 6, "one_piece": 8}
SAME_COLOUR = 0.08  # a second coloured piece only repeats the first
MAX_LIVELY = 2  # colour, blue denim, camel: with three of them even a three-colour outfit looks loud
WARM_C = 0.062  # camel and cognac; browns below it are dark or dull enough to be quiet
KEPT = 0.04  # a piece this close (OKLab) to its colour way is left as the model chose it


# The colour words of seen_outfits.py; blue denim has its own washes
CLOTH = {
    "white": WHITE, "cream": CREAM, "oat": OAT, "sand": SAND, "tan": "#BFA078", "camel": CAMEL, "cognac": COGNAC, "brown": CHOCOLATE,
    "taupe": TAUPE, "rust": "#8E4A2F", "butter": "#EADDB0", "blush": "#E6CBCC", "burgundy": BURGUNDY, "red": BURGUNDY, "sage": SAGE,
    "olive": OLIVE, "forest": FOREST, "navy": NAVY, "blue": "#465D82", "lblue": "#B7C9DB", "grey": GREY, "charcoal": CHARCOAL,
    "black": BLACK, "gold": GOLD, "light": LIGHT_DENIM, "mid": DENIM, "dark": INDIGO,
}
_PLAIN = (BLACK, CHOCOLATE)  # what a coat or a bag nobody noted is in: the outfit's own black or brown


def _seen_way(look: tuple[tuple[str, str], ...]) -> Way | None:
    """A worn outfit as a colour way; places it left open repeat a colour it already has."""
    at: dict[str, str] = {}
    types: dict[str, str] = {}
    for gtype, word in look:
        slot = GARMENTS[gtype]
        if slot == "accessory" and gtype in UNCOUNTED | {"tights", "gloves"}:
            continue
        slot = "top" if slot == "one_piece" else slot
        if slot not in at:  # of a shirt under a knit, the knit is what shows
            at[slot], types[slot] = CLOTH[word], gtype
        elif slot == "top" and types["top"] in ("tshirt", "shirt", "tank", "camisole", "blouse"):
            at[slot], types[slot] = CLOTH[word], gtype
    if "top" not in at or not ("bottom" in at or GARMENTS[types["top"]] == "one_piece"):
        return None
    worn = [at[s] for s in ("shoes", "accessory", "bottom", "outer", "top") if s in at]
    plain = next((c for c in worn if c in _PLAIN), None) or next((c for c in worn if not is_hue(c) and c not in DENIMS[:5]), BLACK)
    bottom = at.get("bottom", plain)
    outer = at.get("outer") or (plain if info(at["top"]).L > 0.5 else next((c for c in (bottom, plain) if c not in DENIMS[:5]), BLACK))
    return Way(at["top"], bottom, outer, at.get("shoes", plain), at.get("accessory", plain),
               tuple((GARMENTS[t], t) for t in types.values()))


def _seen_ways() -> dict[str, dict[str, list[Way]]]:
    """Only the ones that also pass the colour rules: the correction would change the others again."""
    out: dict[str, dict[str, list[Way]]] = {}
    for style, by in SEEN.items():
        for section, looks in by.items():
            kept = out.setdefault(style, {}).setdefault(section, [])
            for way in filter(None, map(_seen_way, looks)):
                shown = [OutfitItem(slot=s, type=t, name=t, color_hex=way.of(s), color_name=t) for s, t in _PLACES]
                bad = {i.code for i in validate(shown, [], check_emotion=False).issues} - {"name_mismatch"}
                if not bad and sum(1 for c in set(way.colours) if is_hue(c)) <= 1 and way not in kept:
                    kept.append(way)
    return out


_PLACES = (("top", "tshirt"), ("bottom", "trousers"), ("outer", "coat"), ("shoes", "boots"), ("accessory", "bag"))


def ways_of(style: str, fit: str) -> list[Way]:
    """Every colour way of a style, for this section."""
    return WAYS[style] + WORN.get(style, {}).get("womenswear" if fit == "womenswear" else "menswear", [])


def _allowed(way: Way, avoid: set[str]) -> bool:
    return not any(family_of(c) in avoid for c in way.colours)


def _owned_gap(way: Way, items: list[OutfitItem]) -> float:
    return sum(delta_e(way.of(i.slot), i.color_hex) for i in items if i.wardrobe_id)


def _type_gap(way: Way, items: list[OutfitItem]) -> float:
    """0 when the way was seen on these very pieces, 1 when on none of them (or it isn't known on which)."""
    seen = dict(way.types)
    big = [i for i in items if i.slot != "accessory"]
    gaps = [0.0 if seen.get(i.slot) == i.type else 0.5 if basic(seen.get(i.slot, "")) == basic(i.type) else 1.0 for i in big]
    return sum(gaps) / len(gaps) if gaps else 1.0


def _cost(way: Way, items: list[OutfitItem], palette: list[str], star: int | None, avoid: set[str], first: Way | None, salt: str) -> float:
    """How far a colour way is from the outfit: its pieces, the colours chosen for them, and room for the feeling's colour."""
    free = [i for i in items if not i.wardrobe_id and i.type not in METAL_TYPES | EYEWEAR_TYPES]
    cost = 0.35 * _type_gap(way, items) + 3 * _owned_gap(way, items)
    cost += 0.4 * sum(delta_e(way.of(i.slot), i.color_hex) for i in free) / max(1, len(free))
    place = items[star].slot if star is not None else None
    if place and (accent := _accent(items[star], way, palette, avoid)):  # a pale colour where the way is pale, a deep one where it is deep
        cost += 0.6 * abs(info(accent).L - info(way.of(place)).L)
    for slot in {i.slot for i in items}:
        if (is_hue(way.of(slot)) or slot not in ("bottom", place) and own_colour(way.of(slot))) and slot != place and (not place or delta_e(way.of(slot), way.of(place)) > SAME_COLOUR):
            cost += 0.4  # a colour of its own, not the feeling's
    if first:
        cost += 0.15 * (way.light < first.light - 0.1)
    return cost + int(hashlib.sha256(f"{salt}|{way.colours}".encode()).hexdigest()[:4], 16) / 0xFFFF * 0.08


def _worn_today(way: Way, req) -> bool:
    from .wardrobe_first import type_ok  # imported late: it imports the catalogues that import us

    return all(type_ok(t, req) for _, t in way.types) if way.types else True


def ways_for(req, palettes: list[list[str]], items: list[list[OutfitItem]] | None = None) -> list[Way]:
    """One colour way per outfit: from the lead style, then a second style of the mix or another way of the same one.

    Without the pieces (for the prompt) the request picks them, the same ones every time, among outfits that suit the day.
    With the pieces, the way seen on the most similar outfit wins; colours the model took from the prompt count too, so
    the two mostly agree. With owned pieces the way closest to them wins. The second outfit ("lift") prefers a lighter way.
    """
    avoid = set(req.prefs.avoid_colors) if req.prefs else set()
    lately = [[p.color_hex for p in o.pieces] for o in getattr(req, "recent", None) or []]  # another day, another way
    text = f"{getattr(req, 'text', '')}|{req.fit}|{'+'.join(req.style_mix)}{lately[:3] if lately else ''}"
    salt = int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)
    weights = getattr(req, "style_weights", None) or {}
    out: list[Way] = []
    for n, palette in enumerate(palettes):
        style = req.style_mix[0]
        if n and len(req.style_mix) > 1 and (not weights or weights.get(req.style_mix[1], 0) >= 0.5 * weights.get(style, 1)):
            style = req.style_mix[1]
        ways = ways_of(style, req.fit)
        pool = [w for w in ways if w not in out and _allowed(w, avoid)]
        if not pool:  # every way holds a colour the user never wears: swap just those colours
            base = WAYS[style][salt % len(WAYS[style])]
            pool = [replace(base, types=(), **{s: avoid_safe(base.of(s), avoid, [*palette, WHITE, BLACK, GREY, NAVY, SAND])
                                               for s in ("top", "bottom", "outer", "shoes", "accessory")})]
        worn = items[n] if items and n < len(items) else []
        if worn:
            star = _carrier(worn, palette, n > 0, req.fit)
            out.append(min(pool, key=lambda w: _cost(w, worn, palette, star, avoid, out[0] if out else None, text)))
            continue
        calm = [w for w in pool if not any(map(is_hue, w.colours)) and _worn_today(w, req)] or pool
        if out:
            calm = [w for w in calm if w.light >= out[0].light] or calm
        out.append(calm[(salt >> (4 * n)) % len(calm)])
    return out


def prompt_lines(ways: list[Way], req=None) -> list[str]:
    def seen(w: Way) -> str:
        if not w.types or req is None or req.wardrobe:
            return ""
        return f" (worn like this: {' + '.join(dict.fromkeys(drawn(t, req) for _, t in w.types))})"

    rows = [f"- Outfit {n + 1}: top or dress {w.top}, bottom {w.bottom}, outer layer {w.outer}, shoes {w.shoes}, accessories {w.accessory}{seen(w)}"
            for n, w in enumerate(ways)]
    return ["Style colours (use these for every suggested piece except the ONE that carries the feeling's accent colour):", *rows]


def nearest_way(styles: list[str], items: list[OutfitItem], fit: str = "") -> Way:
    """The colour way an existing outfit is closest to (for replacing one of its pieces)."""
    return min((w for s in styles for w in ways_of(s, fit)), key=lambda w: sum(delta_e(w.of(i.slot), i.color_hex) for i in items))


def base_colour(way: Way, slot: str, gtype: str) -> str:
    """The way's colour for this piece; denim and suede only come in colours that material has."""
    want = way.of(slot)
    if gtype in STEEL_TYPES:
        return SILVER
    if gtype in TORTOISE_TYPES:
        return CHOCOLATE
    if gtype in METAL_TYPES:
        return min(METALS, key=lambda m: min(color_distance(m, c) for c in way.colours))
    if gtype in EYEWEAR_TYPES:
        return min(EYEWEAR, key=lambda m: min(color_distance(m, c) for c in way.colours))
    for types, real in ((DENIM_TYPES, DENIMS), ({"suede_fringe"}, SUEDES)):
        if gtype in types and want not in real:
            return DENIM if types is DENIM_TYPES else min(real, key=lambda c: delta_e(c, want))
    return want if gtype in DENIM_TYPES else CLOTH_OF.get(want, want)


def wearable(hx: str, palette: list[str], like: str | None = None, avoid: set[str] = frozenset()) -> str:
    """The feeling's colour the way people wear it: deep or pale, never neon. `like` is the colour it takes the place of."""
    return shade_near(hx, like, avoid)


def _accent(item: OutfitItem, way: Way, palette: list[str], avoid: set[str], lately: list[str] = ()) -> str | None:
    """What the coloured piece takes: the palette colour the model gave it, else the one that suits its place in the way best."""
    options = [a for a in accents(palette) if family_of(a) not in avoid]
    if not options:
        return None
    was = way.of(item.slot)
    if lately and shades_of(options[0]):  # the shade changes from one outfit to the next, inside the feeling's palette
        used = [c.upper() for c in lately]
        close = [color_distance(a, item.color_hex) < ACCENT_CLOSE for a in options]
        worn = [(k, s) for k, a in enumerate(options) if shades_of(a) for s in ([x for x in shades_of(a) if family_of(x) not in avoid] or [a.upper()])]
        return min(worn, key=lambda x: abs(info(x[1]).L - info(was).L) + 0.08 * x[0] - 0.2 * close[x[0]] + 0.25 * min(3, used.count(x[1])))[1]
    if is_hue(item.color_hex) and (own := [a for a in options if color_distance(a, item.color_hex) < ACCENT_CLOSE]):
        return wearable(own[0], palette, was, avoid)
    if not is_hue(options[0]):  # a feeling in greys (tired, sad): no colour is forced on it
        return wearable(options[0], palette, was, avoid)
    worn = [(k, wearable(a, palette, was, avoid)) for k, a in enumerate(options) if is_hue(a)]
    return min(worn, key=lambda x: abs(info(x[1]).L - info(was).L) + 0.08 * x[0])[1]


def is_hue(hx: str) -> bool:
    """A colour of its own, however pale (blush, sage), not a neutral, a brown or a denim blue."""
    return tone(info(hx)).startswith("hue")


def own_colour(hx: str, gtype: str = "") -> bool:
    """A colour beside which another one is too much: a hue, or a pale or mid blue that isn't denim."""
    c = info(hx)
    return is_hue(hx) or gtype not in DENIM_TYPES and tone(c) == "blue" and c.L >= NAVY_L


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
        if own_colour(hx, it.type) and (it.slot != "accessory" or it.type in NATURAL_TYPES):
            continue  # only something small echoes a colour; shoes and coats stay neutral
        trial = items[:n] + [it.model_copy(update={"color_hex": hx})] + items[n + 1:]
        clash = any(i.code in ("dark_clash", "vivid_clash") and n in i.items for i in validate(trial, [], check_emotion=False).issues)
        key = (clash, m == star, delta_e(hx, it.color_hex))
        if best is None or key < best[0]:
            best = (key, hx)
    return best and best[1]


def _calmer(name: str, avoid: set[str]) -> str | None:
    return CHOCOLATE if name == "brown" and family_of(CHOCOLATE) not in avoid else None


def lively(items: list[OutfitItem]) -> set[str]:
    """The colours of the outfit that catch the eye: a colour of its own, blue denim, camel or cognac."""
    out = set()
    for i in items:
        c = info(i.color_hex)
        t = tone(c)
        if i.type not in UNCOUNTED and (t.startswith("hue") or t == "blue" and c.L >= NAVY_L or t == "brown" and c.C >= WARM_C):
            out.add(t)
    return out


def crowded(items: list[OutfitItem]) -> bool:
    return len(tones(items)) > MAX_TONES or len(lively(items)) > MAX_LIVELY


def quiet(items: list[OutfitItem], locale: str, star: int | None = None, avoid: set[str] = frozenset()) -> list[OutfitItem]:
    """At most three colours, the way people really dress: a bag, shoes or a coat repeats a colour already worn.

    Own clothes and the piece that wears the feeling's colour (`star`) stay as they are.
    """
    items = list(items)
    fixed = {n for n, i in enumerate(items) if n == star or i.wardrobe_id or i.pattern == "leopard" or i.type in UNCOUNTED}
    while crowded(items):
        only = None if len(tones(items)) > MAX_TONES else lively(items)  # three colours, but all of them loud: one gives way
        groups: dict[str, list[int]] = {}
        for n, it in enumerate(items):
            if it.type not in UNCOUNTED:
                groups.setdefault("brown" if it.pattern == "leopard" else tone(info(it.color_hex)), []).append(n)
        # the smallest colour whose pieces may all change takes the colours that stay
        for name in sorted((g for g in groups if not fixed & set(groups[g]) and (only is None or g in only)), key=lambda g: sum(WEIGHT.get(items[n].slot, 3) for n in groups[g])):
            trial = list(items)
            for n in groups[name]:
                hx = _calmer(name, avoid) if only else None  # camel beside a colour and denim: a dark brown does it quietly
                hx = hx or _repeat(trial, n, [m for g, ns in groups.items() if g != name for m in ns], star, avoid)
                if hx is None:
                    break
                trial[n] = _dyed(trial[n], hx, locale)
            else:
                if not (only and len(lively(trial)) >= len(only)):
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


def _carrier(items: list[OutfitItem], palette: list[str], second: bool, fit: str = "") -> int | None:
    """The suggested piece that wears the feeling's colour: the model's own choice first, else the best place for it."""
    order = {s: n for n, s in enumerate(ACCENT_ORDER[second])}
    free = [n for n, i in enumerate(items) if not i.wardrobe_id and i.type not in METAL_TYPES | DENIM_TYPES | NATURAL_TYPES and i.pattern != "leopard"]
    if fit == "menswear":  # men wear the colour on top, never as trousers, unless nothing else is left
        free = [n for n in free if items[n].slot != "bottom"] or free
    free = [n for n in free if items[n].slot != "shoes"] or free  # nobody starts from the shoes
    soft = [n for n in free if items[n].slot != "outer" or items[n].type in SOFT_OUTER]  # a coat is a big block of colour
    free = soft or free
    free.sort(key=lambda n: (order.get(items[n].slot, 9), items[n].type not in CLOTH_ACCESSORIES))
    chosen = [n for n in free if carries_emotion(items[n].color_hex, palette) and is_hue(items[n].color_hex)]
    return (chosen or free or [None])[0]


def dress(items: list[OutfitItem], way: Way, palette: list[str], avoid: set[str], locale: str, second: bool = False,
          fit: str = "", lately: list[str] = ()) -> list[OutfitItem]:
    """The outfit in its style's colour way, with exactly one suggested piece in the feeling's colour."""
    lead = next((a for a in accents(palette) if family_of(a) not in avoid), None)
    owned_carries = any(i.wardrobe_id and carries_emotion(i.color_hex, palette) for i in items)
    star = None if owned_carries or not lead else _carrier(items, palette, second, fit)
    accent, echo = None, None
    if star is not None:
        it = items[star]
        echo = way.of(it.slot) if is_hue(way.of(it.slot)) else None
        accent = _accent(it, way, palette, avoid, lately)
    coloured = [c for c in [accent, *(i.color_hex for i in items if i.wardrobe_id)] if c and own_colour(c)]
    out = []
    for n, it in enumerate(items):
        if it.wardrobe_id or it.pattern == "leopard":  # leopard keeps its own colours
            out.append(it)
            continue
        if n == star:
            want = accent
        else:
            want = base_colour(way, it.slot, it.type)
            if is_hue(want) and accent and echo and it.slot == "accessory" and it.type not in NATURAL_TYPES and delta_e(want, echo) < 0.01 and is_hue(accent):
                want = accent  # a burgundy bag with the burgundy knit: seen like this
            elif own_colour(want, it.type) and (star is not None and (is_hue(want) or own_colour(accent)) or any(delta_e(c, want) > SAME_COLOUR for c in coloured)):
                # beside the feeling's colour (or the user's own coloured piece) the rest of the outfit stays neutral
                want = min([base_colour(way, s, it.type) for s in ("top", "bottom", "outer", "shoes", "accessory") if not own_colour(base_colour(way, s, it.type), it.type)]
                           or [CREAM], key=lambda c: delta_e(c, want))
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
    way = nearest_way(req.style_mix, others, req.fit)
    if carries_emotion(target.color_hex, palette) and not any(carries_emotion(i.color_hex, palette) for i in others):
        options = accents(palette)
    else:
        options = [base_colour(way, target.slot, target.type), way.accessory, way.outer] if target.slot in ("accessory", "outer") else [base_colour(way, target.slot, target.type), way.top]
    options = list(dict.fromkeys(wearable(c, palette) if c in accents(palette) else c.upper() for c in options if family_of(c) not in avoid))
    # a new piece does not bring a fourth colour, nor a second hue beside one already worn
    calm = [c for c in options if not crowded([*others, target.model_copy(update={"color_hex": c})])] if target.type not in UNCOUNTED else options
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
    if not is_hue(item.color_hex) and not crowded(worn) and not validate(worn, [], check_emotion=False).issues:
        return item  # a neutral that fits what is worn, even if the style would have chosen another
    options = [c for c in swap_colours(req) if _comes_in(item.slot, item.type, c)]
    if not options or min(delta_e(c, item.color_hex) for c in options) <= KEPT:
        return item
    return _dyed(item, min(options, key=lambda c: delta_e(c, item.color_hex)), req.locale)


WORN = _seen_ways()
