"""Shared vocabulary between the backend and the mobile app.

Every key here has a twin in the app (src/lib/catalog.ts). If you add a garment
type, also add its drawing in the app (src/components/garments.tsx).
"""

from .garment_types import MORE, SINCE, WOMENSWEAR_EXTRA, basic, family

EMOTIONS = ["happy", "excited", "calm", "confident", "tired", "sad", "anxious", "angry"]

STYLES = [
    "casual", "sporty", "old_money", "classic", "minimal", "streetwear",
    "clean", "stockholm", "downtown",
    "vintage", "starboy", "techwear", "y2k", "elegant",
    "coastal", "tomboy_chic", "boho_chic", "chic", "mob_wife", "frugal_chic", "romantic", "dark_academia",
]
# Styles that only one section offers; every other style is in both.
MENSWEAR_STYLES = {"vintage", "starboy", "techwear", "y2k", "elegant"}
WOMENSWEAR_STYLES = {"coastal", "tomboy_chic", "boho_chic", "chic", "mob_wife", "frugal_chic", "romantic", "dark_academia"}

FITS = ["menswear", "womenswear", "unisex"]

OCCASIONS = ["everyday", "work", "date", "sport", "night_out", "travel"]

WEATHER_CONDITIONS = ["clear", "cloudy", "rain", "snow", "fog", "storm", "wind"]

SLOTS = ["top", "outer", "bottom", "one_piece", "shoes", "accessory"]

# garment type -> slot it belongs to
# Garment types whose cut (slim / regular / relaxed) is kept with a wardrobe piece. Twin of CUT_TYPES in the app
# (src/lib/catalog.ts). Sweatshirts without a hood are often tagged as knit or longsleeve, so those have one too.
# Detailed types that already say their cut (slim jeans, oversized tee) or have none (sweater vest) are left out.
CUT_TYPES = {
    "jeans", "trousers", "joggers", "tshirt", "longsleeve", "shirt", "hoodie", "knit",
    "pleated_trousers", "chinos", "linen_pants", "cargo", "turtleneck", "vneck_knit", "cable_knit", "sweatshirt",
    "half_zip", "zip_hoodie", "denim_shirt", "linen_shirt", "henley", "knit_polo", "rugby_shirt", "flannel_shirt",
}

BASIC: dict[str, str] = {
    "tshirt": "top",
    "longsleeve": "top",
    "shirt": "top",
    "polo": "top",
    "blouse": "top",
    "tank": "top",
    "knit": "top",
    "hoodie": "top",
    "cardigan": "outer",
    "jacket": "outer",
    "blazer": "outer",
    "coat": "outer",
    "puffer": "outer",
    "jeans": "bottom",
    "trousers": "bottom",
    "shorts": "bottom",
    "skirt": "bottom",
    "joggers": "bottom",
    "dress": "one_piece",
    "sneakers": "shoes",
    "boots": "shoes",
    "loafers": "shoes",
    "heels": "shoes",
    "sandals": "shoes",
    "bag": "accessory",
    "cap": "accessory",
    "beanie": "accessory",
    "scarf": "accessory",
    "watch": "accessory",
    "sunglasses": "accessory",
    "belt": "accessory",
    "necklace": "accessory",
}
GARMENTS: dict[str, str] = {**BASIC, **{t: spec[1] for t, spec in MORE.items()}}

# Never suggested in the men's section.
# Photographed as women's bags (a top-handle bag, a small chain bag, a half-moon bag): men get one of the others instead.
WOMENS_BAGS = {"bag", "crossbody", "shoulder_bag"}
MENSWEAR_BLOCK = family({"dress", "skirt", "heels", "blouse", "necklace"}) | WOMENSWEAR_EXTRA | WOMENS_BAGS
# What makes an outfit read as women's: a knit, straight trousers and lace-up boots look like a man's outfit without one of these.
WOMENS_CUT = {t for t in MENSWEAR_BLOCK if GARMENTS[t] != "accessory"} | {"flared_jeans", "trench"}
MENS_BAG = {"sport": "duffel", "travel": "backpack"}  # by occasion; otherwise a messenger bag


def for_men(gtype: str, occasion: str | None = None) -> str:
    """The same piece as men wear it: only bags have another shape."""
    return MENS_BAG.get(occasion or "", "messenger_bag") if gtype in WOMENS_BAGS else gtype


def garments_for(level: int) -> dict[str, str]:
    """The types an app has photos of: 0 the basic ones, 1 the detailed ones of its time, 2 and up the later batches too (`photo_level`)."""
    if not level:
        return BASIC
    return {t: slot for t, slot in GARMENTS.items() if SINCE.get(t, 1) <= level}


def photo_level(req) -> int:
    return max(1, getattr(req, "types_version", 1)) if getattr(req, "all_types", False) else 0


def drawn(gtype: str, req) -> str:
    """The type the app shows for this one: itself, or its basic type when the app has no photo of it."""
    return gtype if gtype in garments_for(photo_level(req)) else basic(gtype)


STYLE_BRIEFS = {
    "casual": "relaxed everyday pieces: tees, knits, straight jeans, clean sneakers",
    "sporty": "athleisure: performance fabrics, joggers or leggings, track jackets, zip hoodies, runners, caps",
    "old_money": "quiet luxury: fine and cable knits, a sweater over the shoulders, linen, pleated trousers, loafers, muted heritage colors",
    "classic": "timeless tailoring: crisp shirts, blazers, trench coats, leather shoes",
    "minimal": "few pieces, clean lines, monochrome or tonal palettes, no logos",
    "streetwear": "oversized silhouettes, hoodies, cargos, baggy denim, chunky sneakers, graphic or bold accents",
    "clean": "fresh and groomed: fitted basics in white, cream and grey, neat trousers or leggings, spotless sneakers, small jewellery",
    "stockholm": "Scandinavian: straight denim or wide trousers, a good coat, fine knits, a scarf, slim sneakers, calm tones with one accent",
    "downtown": "city off-duty: leather jacket, tee, straight or baggy denim, boots or slim sneakers, dark sunglasses, mostly black",
    "vintage": "second-hand 70s-90s: washed denim, camp-collar shirts, knit polos, work or suede jackets, loafers or worn boots",
    "starboy": "night-out star: leather or varsity jacket, fitted tee or tank, baggy jeans, chunky sneakers, sunglasses, a ring or bracelet",
    "techwear": "technical and dark: water-resistant shells, cargo trousers, layered black, messenger bag, trail shoes or boots",
    "y2k": "early 2000s: jerseys, zip hoodies, baggy or long denim shorts, track jackets, chunky sneakers, caps",
    "elegant": "dressed up: double-breasted blazers, waistcoats, turtlenecks, pleated trousers, oxfords, long coats, ties",
    "coastal": "seaside ease: linen shirts and trousers, cable knits, airy dresses, espadrilles, straw-toned totes, white and sand",
    "tomboy_chic": "menswear on women: oversized blazers and shirts, waistcoats, wide trousers, loafers or oxfords, ties",
    "boho_chic": "free and textured: ruffled or maxi dresses and skirts, suede and fringe, wide belts, slouchy boots, layered jewellery",
    "chic": "polished Parisian: tweed or tailored jackets, fine knits, straight jeans or pencil skirts, ballet flats or kitten heels, a silk scarf",
    "mob_wife": "glamorous and bold: faux fur, black fitted dresses, leather, knee boots or heels, big sunglasses, gold jewellery",
    "frugal_chic": "elegant for less: few well-chosen basics worn often, white shirt, good jeans, trench, flats, one simple bag",
    "romantic": "soft and feminine: lace, ruffles, slip dresses, pleated or flowing skirts, ballet flats, delicate jewellery",
    "dark_academia": "old library: tweed, turtlenecks, sweater vests, pleated skirts or trousers, oxfords, berets, brown and deep green",
}

# Colour palettes are computed in color_science.py from published colour–emotion research.
