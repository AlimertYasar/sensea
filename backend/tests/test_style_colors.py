"""Style colour ways: the base of an outfit follows its style, one piece carries the feeling's colour."""

import pytest

from app import style_colors as sc
from app.catalog import STYLES
from app.color_science import family_of, in_tune_palette, name_for
from app.color_validation import accents, delta_e, validate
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
    loud = [i for i in out if i.color_hex != way.of(i.slot).upper()]
    assert len(loud) == 1 and loud[0].color_hex == accents(pal)[0].upper() and loud[0].slot == "top"


def test_the_models_own_choice_of_coloured_piece_stays():
    pal, way = palette("happy"), sc.WAYS["old_money"][0]
    items = [piece(s, t, pal[0] if s == "accessory" else way.of(s)) for s, t in SLOTS]
    assert [i.color_hex for i in sc.dress(items, way, pal, set(), "tr")] == [i.color_hex for i in items]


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
        way = sc.nearest_way(["mob_wife"], [i for i in o.items if i is not it])
        hx = swap_fallback(s)["color_hex"]
        assert hx == it.color_hex or carries_emotion(hx, pal) or min(delta_e(hx, c) for c in way.colours) < 0.01
