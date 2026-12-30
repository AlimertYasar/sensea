"""Style colour ways: the base of an outfit follows its style, one piece carries the feeling's colour."""

import pytest

from app import style_colors as sc
from app.catalog import EMOTIONS, STYLES
from app.color_science import family_of, in_tune_palette, name_for
from app.color_science import color_distance, lift_palette
from app.color_validation import MAX_TONES, accents, delta_e, info, tones, validate
from app.color_validation.shades import is_shade_of
from app.color_validation.validator import carries_emotion
from app.fallback import recommend_fallback, swap_fallback
from app.schemas import OutfitItem, RecommendRequest, SwapRequest

SLOTS = (("top", "tshirt"), ("bottom", "trousers"), ("outer", "coat"), ("shoes", "boots"), ("accessory", "bag"))


def piece(slot, gtype, hx, **kw):
    return OutfitItem(slot=slot, type=gtype, name=gtype, color_hex=hx, color_name=name_for(hx, "tr"), **kw)


def palette(emotion):
    return [s.hex for s in in_tune_palette([(emotion, 1.0)], "tr")]


def req(**kw):
    return RecommendRequest(**{"text": "mutluyum", "locale": "tr", "fit": "womenswear", **kw})


def test_every_style_has_several_ways():
    assert set(sc.WAYS) == set(STYLES)
    assert all(len(w) >= 4 and len(set(w)) == len(w) for w in sc.WAYS.values())


@pytest.mark.parametrize("style", sorted(sc.WAYS))
def test_ways_are_harmonious_on_their_own(style):
    for way in sc.WAYS[style]:
        res = validate([piece(s, t, way.of(s)) for s, t in SLOTS], [], check_emotion=False)
        assert res.ok, (way, res.codes())


def test_one_piece_carries_the_feeling_and_the_rest_the_style():
    pal, way = palette("happy"), sc.WAYS["old_money"][0]
    items = [piece(s, t, "#C04040") for s, t in SLOTS]
    out = sc.dress(items, way, pal, set(), "tr")
    assert [i.type for i in out] == [t for _, t in SLOTS]
    loud = [i for i in out if i.color_hex not in {c.upper() for c in way.colours}]
    assert len(loud) == 1 and loud[0].color_hex == sc.wearable(accents(pal)[0], pal) and loud[0].slot == "top"


def test_the_models_own_choice_of_coloured_piece_stays():
    pal, way = palette("happy"), sc.WAYS["old_money"][0]
    items = [piece(s, t, pal[0] if s == "accessory" else way.of(s)) for s, t in SLOTS]
    out = sc.dress(items, way, pal, set(), "tr")
    assert out[0] == items[0] and len(tones(out)) <= MAX_TONES  # the rest makes room, the coloured bag does not
    assert is_shade_of(out[4].color_hex, pal[0])  # in a depth that suits the outfit


def test_own_clothes_and_materials_are_respected():
    pal, way = palette("happy"), sc.WAYS["romantic"][0]
    items = [piece("top", "shirt", "#335577", wardrobe_id="w1"), piece("bottom", "jeans", "#C04040"),
             piece("shoes", "ballet_flats", "#C04040"), piece("accessory", "earrings", "#C04040")]
    top, jeans, shoes, earrings = sc.dress(items, way, pal, set(), "tr")
    assert top == items[0]
    assert jeans.color_hex in {c.upper() for c in sc.DENIMS}
    assert carries_emotion(shoes.color_hex, pal)
    assert earrings.color_hex in {m.upper() for m in sc.METALS} and earrings.color_name in ("Altın", "Gümüş")


def test_same_request_same_ways_and_the_second_is_not_darker():
    for style in sc.WAYS:
        r = req(style=style, styles=[style], all_types=True)
        a, b = sc.ways_for(r, [[], []])
        assert [a, b] == sc.ways_for(r, [[], []]) and a != b
        if any(w.light >= a.light for w in sc.WAYS[style] if w != a):
            assert b.light >= a.light


def test_avoided_colours_never_come_back():
    for style in sc.WAYS:
        r = req(style=style, styles=[style], all_types=True, prefs={"avoid_colors": ["black", "brown"]})
        for o in recommend_fallback(r).outfits:
            assert not {family_of(i.color_hex) for i in o.items} & {"black", "brown"}


def test_ways_follow_owned_pieces():
    r = req(style="chic", styles=["chic"], all_types=True)
    worn = [piece("top", "shirt", sc.NAVY, wardrobe_id="a"), piece("bottom", "trousers", sc.IVORY, wardrobe_id="b")]
    assert sc.ways_for(r, [palette("calm")], [worn])[0].top == sc.NAVY


def test_prompt_names_the_colours():
    from app.llm import _user_prompt
    r = req(style="old_money")
    text = _user_prompt(r)
    assert "Style colours" in text and all(w.top in text and w.shoes in text for w in sc.ways_for(r, [[], []]))


def test_swapped_piece_stays_in_the_outfits_colours():
    r = req(style="mob_wife", styles=["mob_wife"], all_types=True)
    rec = recommend_fallback(r)
    o = rec.outfits[0]
    pal = [p.hex for p in rec.palette]
    for n, it in enumerate(o.items):
        s = SwapRequest(outfit=o, index=n, palette=rec.palette, dominant="happy", locale="tr", fit="womenswear", style="mob_wife",
                        styles=["mob_wife"], all_types=True)
        way = sc.nearest_way(["mob_wife"], [i for i in o.items if i is not it], "womenswear")
        hx = swap_fallback(s)["color_hex"]
        assert hx == it.color_hex or carries_emotion(hx, pal) or min(delta_e(hx, c) for c in way.colours) < 0.01


@pytest.mark.parametrize("style", sorted(sc.WAYS))
def test_an_outfit_never_has_more_than_three_colours(style):
    for text in ("mutluyum", "heyecanlıyım", "sakinim", "sinirliyim", "kendime güveniyorum", "yorgunum"):
        for fit in ("womenswear", "menswear"):
            for temp in (6, 18, 28):
                r = req(text=text, fit=fit, style=style, styles=[style], all_types=True, weather={"temp_c": temp, "condition": "clear"})
                rec = recommend_fallback(r)
                for o, pal in zip(rec.outfits, (rec.palette, rec.lift_palette)):
                    assert len(tones(o.items)) <= MAX_TONES, [(i.type, i.color_hex) for i in o.items]
                    assert validate(o.items, [p.hex for p in pal]).ok


def test_a_real_colourful_outfit_becomes_calm():
    """Seen in the app in December 2026: orange jacket, blue tee, white jeans, navy sneakers, pink cap."""
    pal = [s.hex for s in lift_palette([("confident", 1.0)], "tr")]
    items = [piece("outer", "jacket", "#D2A475"), piece("top", "tshirt", "#5969D5"), piece("bottom", "jeans", "#E8E9ED"),
             piece("shoes", "sneakers", "#242B42"), piece("accessory", "cap", "#D5A6B5")]
    for way in sc.WAYS["casual"]:
        out = sc.dress(items, way, pal, set(), "tr")
        assert len(tones(out)) <= MAX_TONES and sum(sc.is_hue(i.color_hex) for i in out) <= 1
        assert any(carries_emotion(i.color_hex, pal) for i in out)


def test_the_feelings_colour_is_worn_calm_but_stays_its_colour():
    for a in EMOTIONS:
        for b in EMOTIONS:
            mix = [(a, 1.0)] if a == b else [(a, 0.6), (b, 0.4)]
            for swatches in (in_tune_palette(mix, "tr"), lift_palette(mix, "tr")):
                pal = [s.hex for s in swatches]
                for hx in accents(pal):
                    worn = sc.wearable(hx, pal)
                    assert carries_emotion(worn, pal) and info(worn).C <= info(hx).C + 0.03, (hx, worn)


def test_shades_have_honest_names():
    from app.color_science import name_fits
    assert all(name_fits(n, hx) for hx, names in sc.SHADES.items() for n in names)


def test_own_clothes_keep_their_colours_when_they_are_many():
    own = [piece("outer", "coat", "#2E6B4F", wardrobe_id="a"), piece("top", "shirt", "#F6F5F1", wardrobe_id="b"),
           piece("bottom", "jeans", "#1C1C20", wardrobe_id="c"), piece("shoes", "boots", "#9A5A33", wardrobe_id="d")]
    bag = piece("accessory", "bag", "#C04040")
    out = sc.quiet([*own, bag], "tr")
    assert out[:4] == own and len(tones(out)) == len(tones(own))


def test_men_wear_the_colour_above_the_trousers():
    pal, way = palette("happy"), sc.WAYS["casual"][0]
    items = [piece("top", "tshirt", sc.WHITE), piece("bottom", "trousers", pal[0]), piece("shoes", "sneakers", sc.WHITE)]
    out = sc.dress(items, way, pal, set(), "tr", fit="menswear")
    assert carries_emotion(out[0].color_hex, pal) and not carries_emotion(out[1].color_hex, pal)


def test_black_shoes_take_a_black_bag():
    out = sc.quiet([piece("top", "shirt", sc.WHITE), piece("shoes", "loafers", sc.BLACK), piece("accessory", "bag", sc.COGNAC)], "tr")
    assert out[2].color_hex == sc.BLACK


def test_brown_bag_matches_brown_shoes():
    out = sc.quiet([piece("top", "shirt", sc.WHITE), piece("shoes", "loafers", sc.CHOCOLATE), piece("accessory", "bag", sc.COGNAC)], "tr")
    assert out[2].color_hex == sc.CHOCOLATE


def test_a_swapped_piece_brings_no_fourth_colour():
    from app.postprocess import validate_swap
    rec = recommend_fallback(req(style="chic", styles=["chic"], all_types=True))
    o = rec.outfits[0]
    for n, it in enumerate(o.items):
        s = SwapRequest(outfit=o, index=n, palette=rec.palette, dominant="happy", locale="tr", fit="womenswear", style="chic",
                        styles=["chic"], all_types=True)
        new = validate_swap({"type": it.type, "name": "Başka parça", "color_hex": "#2FA84F", "color_name": "Yeşil"}, s)
        assert new and len(tones([new if k == n else i for k, i in enumerate(o.items)])) <= MAX_TONES


def test_pale_pink_is_a_colour_beside_another_one():
    pal = [s.hex for s in lift_palette([("angry", 1.0)], "tr")]
    items = [piece("outer", "cardigan", "#82CAB2"), piece("top", "tshirt", sc.CREAM), piece("bottom", "skirt", sc.WHITE), piece("shoes", "boots", sc.BLUSH)]
    for way in sc.WAYS["romantic"]:
        coloured = [i.color_hex for i in sc.dress(items, way, pal, set(), "tr") if sc.is_hue(i.color_hex)]
        assert all(sc.delta_e(c, coloured[0]) <= sc.SAME_COLOUR for c in coloured)  # a second one only repeats the first


def test_steel_is_silver_and_tortoiseshell_is_brown():
    """The photo keeps its own steel and its own mottled frame, so the colour that is named has to be that one."""
    for style in STYLES:
        for way in sc.ways_of(style, "menswear"):
            assert sc.base_colour(way, "accessory", "steel_watch") == sc.SILVER and sc.base_colour(way, "accessory", "tinted_glasses") == sc.CHOCOLATE
