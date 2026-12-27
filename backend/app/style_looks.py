"""Whole outfits people wear in a style, as garment types: what the stylist is shown before it builds its own.

Collected in December 2026 from about 540 outfits seen while researching the six oldest styles; no picture, person or
brand is kept, only which pieces go together. A few are drawn at random for every request, so the same words on another
day start from other outfits. A style without looks here offers a random handful of its own pieces (fallback.WARDROBE).
"""

from __future__ import annotations

import random

from . import taste
from .catalog import GARMENTS, MENSWEAR_BLOCK, drawn

SHOWN = 4  # looks in one request

# style: {section: "season: types; season: types"}   season: hot / mild / cold
_LOOKS: dict[str, dict[str, str]] = {
    "sporty": {
        "menswear": """
            hot: tshirt shorts runners; hot: tank shorts sneakers sunglasses; hot: oversize_tee shorts runners cap
            mild: tshirt wide_joggers track_jacket runners; mild: sweatshirt shorts sneakers cap; mild: half_zip joggers runners watch
            mild: hoodie wide_joggers runners cap; mild: zip_hoodie joggers chunky_sneakers backpack
            cold: sweatshirt joggers gilet chunky_sneakers; cold: half_zip wide_joggers puffer runners beanie; cold: hoodie joggers parka high_tops
            hot: tshirt athletic_shorts runners cap; hot: tank athletic_shorts runners duffel
            mild: sweatshirt jersey_shorts court_sneakers cap; mild: tshirt joggers windbreaker runners duffel""",
        "womenswear": """
            hot: oversize_tee leggings runners cap; hot: crop_tee shorts sneakers sunglasses; hot: tank leggings runners backpack
            mild: hoodie leggings runners cap crossbody; mild: sweatshirt leggings runners cap; mild: zip_hoodie wide_joggers runners shoulder_bag
            mild: half_zip wide_joggers sneakers; mild: crop_tee wide_joggers track_jacket runners; mild: longsleeve leggings gilet runners
            cold: longsleeve leggings puffer runners; cold: hoodie wide_joggers long_puffer chunky_sneakers beanie; cold: half_zip leggings gilet runners headband
            mild: zip_training_top leggings runners cap
            mild: zip_training_top wide_joggers court_sneakers duffel; mild: crop_tee wide_joggers windbreaker court_sneakers""",
    },
    "old_money": {
        "menswear": """
            hot: polo linen_pants loafers; hot: linen_shirt linen_pants loafers belt; hot: polo tailored_shorts loafers sunglasses; hot: shirt tailored_shorts loafers watch
            mild: knit pleated_trousers loafers belt; mild: vneck_knit pleated_trousers loafers tie watch; mild: cable_knit trousers loafers
            mild: sweater_vest pleated_trousers oxfords tie; mild: half_zip trousers loafers sunglasses; mild: shirt chinos db_blazer loafers belt
            cold: turtleneck pleated_trousers coat loafers watch; cold: half_zip trousers peacoat chelsea; cold: cable_knit pleated_trousers trench boots scarf
            mild: knit_polo pleated_trousers loafers belt
            mild: shirt chinos suede_jacket loafers""",
        "womenswear": """
            hot: waistcoat pleated_skirt kitten_heels bag; hot: linen_shirt maxi_skirt sandals belt; hot: off_shoulder skirt sandals tote; hot: polo linen_pants loafers sunglasses
            mild: knit wide_trousers ballet_flats belt; mild: shirt wide_trousers cardigan kitten_heels bag; mild: sweater_vest pleated_trousers loafers belt
            mild: shirt wide_trousers kitten_heels sunglasses; mild: polo wide_trousers ballet_flats bag; mild: knit_dress trench loafers belt
            cold: turtleneck mini_skirt coat knee_boots tights; cold: turtleneck flared_jeans coat boots scarf; cold: cable_knit pleated_skirt coat knee_boots bag
            hot: linen_shirt skirt sandals belt straw_bag; hot: high_neck_tank linen_pants sandals straw_bag
            mild: knit_polo wide_trousers ballet_flats bag
            cold: turtleneck flared_jeans coat heeled_boots scarf""",
    },
    "classic": {
        "menswear": """
            hot: linen_shirt pleated_trousers loafers belt; hot: polo trousers loafers watch
            mild: shirt trousers blazer oxfords tie bag; mild: shirt trousers db_blazer loafers tie; mild: knit pleated_trousers db_blazer loafers eyeglasses
            mild: turtleneck trousers blazer chelsea watch; mild: vneck_knit pleated_trousers loafers tie; mild: waistcoat pleated_trousers oxfords watch
            cold: turtleneck trousers coat oxfords bag; cold: shirt pleated_trousers trench chelsea scarf; cold: knit trousers peacoat boots gloves
            mild: knit_polo pleated_trousers loafers watch
            mild: shirt trousers overshirt chelsea""",
        "womenswear": """
            hot: waistcoat wide_trousers kitten_heels bag; hot: blouse linen_pants loafers belt; hot: camisole wide_trousers sandals clutch
            mild: turtleneck wide_trousers blazer heels bag; mild: shirt trousers blazer loafers clutch; mild: turtleneck trousers blazer boots
            mild: blouse wide_trousers tweed_jacket kitten_heels bag; mild: waistcoat wide_trousers loafers belt; mild: blouse pencil_skirt blazer heels
            cold: turtleneck wide_trousers coat boots earrings; cold: turtleneck pencil_skirt coat knee_boots bag; cold: knit trousers trench chelsea scarf
            hot: high_neck_tank wide_trousers kitten_heels bag
            mild: turtleneck trousers blazer heeled_boots bag
            cold: turtleneck wide_trousers coat heeled_boots earrings""",
    },
    "minimal": {
        "menswear": """
            hot: tshirt trousers sneakers; hot: tshirt pleated_trousers sneakers belt; hot: linen_shirt linen_pants loafers
            mild: tshirt jeans jacket sneakers watch; mild: half_zip wide_trousers sneakers; mild: shirt wide_trousers sneakers; mild: henley wide_trousers sneakers tote
            mild: polo jeans oxfords sunglasses; mild: knit trousers loafers; mild: sweatshirt pleated_trousers sneakers eyeglasses
            cold: knit jeans leather_jacket sneakers; cold: turtleneck wide_trousers coat chelsea; cold: half_zip trousers long_puffer boots
            mild: tshirt jeans overshirt court_sneakers
            mild: knit_polo wide_trousers loafers; mild: tshirt pleated_trousers suede_jacket court_sneakers""",
        "womenswear": """
            hot: tshirt pleated_trousers loafers; hot: tank jeans sandals belt; hot: linen_shirt linen_pants sandals belt; hot: tank wide_trousers sandals bag
            mild: half_zip trousers sneakers shoulder_bag; mild: tshirt jeans cardigan sneakers tote; mild: tshirt jeans blazer loafers tote
            mild: henley wide_trousers sneakers bag; mild: bodysuit trousers ballet_flats belt; mild: slip_dress blazer mules
            cold: turtleneck wide_trousers coat boots; cold: knit maxi_skirt coat chelsea bag; cold: sweater_vest trousers trench loafers scarf
            hot: high_neck_tank wide_trousers sandals belt
            mild: shirt jeans court_sneakers tote
            cold: turtleneck jeans coat heeled_boots""",
    },
    "streetwear": {
        "menswear": """
            hot: oversize_tee baggy_jeans sneakers cap; hot: jersey long_denim_shorts high_tops cap; hot: tank cargo chunky_sneakers sunglasses
            mild: hoodie baggy_jeans high_tops cap; mild: oversize_tee cargo sneakers beanie; mild: hoodie baggy_jeans denim_jacket work_boots cap
            mild: tshirt baggy_jeans work_jacket runners cap; mild: half_zip baggy_jeans sneakers cap; mild: zip_hoodie baggy_jeans work_boots belt
            mild: camp_shirt baggy_jeans work_boots cap; mild: tshirt baggy_jeans track_jacket sneakers tote
            cold: hoodie cargo puffer work_boots beanie; cold: sweatshirt baggy_jeans parka chunky_sneakers beanie; cold: hoodie baggy_jeans varsity high_tops backpack
            hot: oversize_tee jersey_shorts court_sneakers cap
            mild: hoodie jersey_shorts clogs cap; mild: tshirt cargo windbreaker sneakers cap""",
        "womenswear": """
            hot: crop_tee baggy_jeans sneakers cap; hot: jersey baggy_jeans sneakers shoulder_bag; hot: lace_cami cargo mules shoulder_bag; hot: tank long_denim_shorts high_tops cap
            mild: tank baggy_jeans leather_jacket sneakers; mild: crop_tee cargo leather_jacket chunky_sneakers sunglasses; mild: shirt baggy_jeans sneakers tie tote
            mild: hoodie baggy_jeans boots beanie; mild: tshirt baggy_jeans varsity sneakers shoulder_bag; mild: tshirt denim_skirt track_jacket sneakers
            mild: tank cargo bomber sneakers cap
            cold: hoodie baggy_jeans puffer work_boots beanie; cold: turtleneck cargo leather_jacket boots shoulder_bag; cold: sweatshirt wide_joggers parka chunky_sneakers beanie
            hot: crop_tee denim_mini sneakers shoulder_bag
            mild: tshirt denim_mini track_jacket court_sneakers; mild: tank baggy_jeans windbreaker court_sneakers cap""",
    },
    "casual": {
        "menswear": """
            hot: oversize_tee long_denim_shorts sneakers cap; hot: camp_shirt shorts runners cap; hot: tshirt shorts sneakers cap; hot: linen_shirt linen_pants espadrilles
            mild: polo cargo sneakers watch; mild: linen_shirt baggy_jeans sneakers; mild: half_zip trousers sneakers cap; mild: half_zip jeans sneakers
            mild: denim_shirt chinos boots belt; mild: tshirt slim_jeans leather_jacket sneakers; mild: shirt jeans work_jacket boots
            cold: hoodie trousers gilet runners; cold: knit jeans parka boots beanie; cold: sweatshirt jeans peacoat chelsea scarf
            hot: tshirt jersey_shorts court_sneakers cap
            mild: tshirt jeans suede_jacket court_sneakers; mild: tshirt chinos overshirt boots; mild: knit_polo jeans clogs""",
        "womenswear": """
            hot: camisole tailored_shorts sneakers belt; hot: tshirt denim_skirt sneakers bag; hot: camisole ruffle_skirt sneakers; hot: tank denim_shorts sandals tote
            hot: maxi_dress sandals tote
            mild: half_zip baggy_jeans sneakers belt; mild: tshirt jeans leather_jacket ballet_flats shoulder_bag; mild: tank jeans cardigan sneakers
            mild: knit jeans loafers belt; mild: sweatshirt leggings sneakers tote; mild: polo wide_trousers sneakers cap; mild: shirt_dress denim_jacket sneakers
            cold: cable_knit jeans coat boots scarf; cold: turtleneck baggy_jeans parka boots beanie; cold: sweatshirt jeans long_puffer sneakers beanie
            hot: camisole ruffle_mini court_sneakers; hot: tshirt wrap_skort sneakers bag; hot: tank denim_mini sandals straw_bag
            mild: half_zip baggy_jeans court_sneakers belt; mild: tshirt jeans suede_jacket ballet_flats shoulder_bag; mild: polo denim_mini court_sneakers""",
    },
}


def _read(text: str) -> list[tuple[str, tuple[str, ...]]]:
    looks = (part.split(":") for line in text.splitlines() for part in line.split(";") if ":" in part)
    return [(season.strip(), tuple(types.split())) for season, types in looks]


LOOKS = {style: {fit: _read(text) for fit, text in by_fit.items()} for style, by_fit in _LOOKS.items()}


def season(weather, picked: str | None = None) -> str:
    """Without a forecast nothing is known: the in-between looks suit most days. So do they in a picked autumn: the
    weather rules add the jacket."""
    if picked == "autumn":
        return "mild"
    if weather is None:
        return "mild"
    return "hot" if weather.temp_c >= 24 else "cold" if weather.temp_c <= 12 else "mild"


def _usable(req):
    """Whether a type may be shown for this request: weather, occasion, section and what the person rules out."""
    from .wardrobe_first import type_ok  # it imports the catalogues that import us

    banned = taste.avoided(req) | (MENSWEAR_BLOCK if req.fit != "womenswear" else set())
    return lambda t: t not in banned and type_ok(t, req)


def _pieces(style: str, req, ok, rng: random.Random) -> str:
    from .fallback import WARDROBE, _allowed

    out = []
    for slot, pool in WARDROBE[style].items():
        types = list(dict.fromkeys(p[0] for p in pool if _allowed(p, req) and ok(p[0])))
        out += rng.sample(types, min(2, len(types)))
    return ", ".join(out)


def prompt_line(req, rng: random.Random | None = None) -> str:
    """The looks of this request's styles, for the stylist. Not in wardrobe mode: there the person's clothes lead."""
    if req.wardrobe:
        return ""
    rng = rng or random.Random()
    ok, now = _usable(req), season(req.weather, req.season)
    section = "womenswear" if req.fit == "womenswear" else "menswear"  # without a section: what everyone wears
    show = lambda t: drawn(t, req)  # noqa: E731
    looks, loose = [], []
    for style in req.style_mix:
        fits = [types for when, types in LOOKS.get(style, {}).get(section, []) if when == now and all(map(ok, types))]
        if fits:
            looks += [(style, types) for types in rng.sample(fits, min(SHOWN, len(fits)))]
        elif pieces := _pieces(style, req, ok, rng):
            loose.append((style, ", ".join(dict.fromkeys(show(t) for t in pieces.split(", ")))))
    lines = []
    if looks:
        lead = [x for x in looks if x[0] == req.style_mix[0]]
        rest = [x for x in looks if x[0] != req.style_mix[0]]
        picked = (lead + rest)[:SHOWN] if not rest or not lead else lead[: SHOWN - 1] + rng.sample(rest, 1)
        lines.append("Looks people wear in this style (garment types only): "
                     + "; ".join(f"{s}: {' + '.join(dict.fromkeys(show(t) for t in types))}" for s, types in picked) + ".")
    if loose:
        lines.append("Pieces of this style to consider today: " + "; ".join(f"{s}: {p}" for s, p in loose) + ".")
    if lines:
        lines.append("Start each outfit from a DIFFERENT idea above and make it your own; the feeling, colours, weather and "
                     "preferences come first. Don't fall back on the style's most obvious outfit.")
    return "\n".join(lines)


assert all(t in GARMENTS for by in LOOKS.values() for looks in by.values() for _, types in looks for t in types)
