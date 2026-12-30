"""Taste preferences: style weights, cut and garment types never to suggest."""
from typing import get_args

import pytest

from app import fallback, taste, wardrobe_first, weather_rules
from app.catalog import GARMENTS, MENSWEAR_BLOCK
from app.color_science import family_of
from app.fallback import recommend_fallback, swap_fallback
from app.llm import _user_prompt
from app.postprocess import finalize, validate_swap
from app.schemas import ColorFamily, Prefs, RecommendRequest, SwapRequest


def raw(*items, n=2):
    one = {"title": "T", "vibe": "v", "why_colors": "c" * 30, "why_pieces": "p" * 30, "tip": "t" * 20,
           "items": [{"type": t, "slot": GARMENTS[t], "name": t.title(), "color_hex": hx, "color_name": ""} for t, hx in items]}
    return {"emotions": {"happy": 1}, "intensity": 0.5, "mood_summary": "x", "outfits": [one] * n, "wellbeing_concern": False}


def build(req, *items, wardrobe=None):
    rec = finalize(raw(*items), req, source="ai", rec_id="x", wardrobe=wardrobe)
    return [[i.type for i in o.items] for o in rec.outfits], rec


def request(**kw):
    return RecommendRequest(**{"text": "mutluyum", "locale": "en", **kw})


LOOK = (("hoodie", "#FFC93C"), ("shorts", "#1C1C22"), ("sneakers", "#F4F2EE"), ("cap", "#1C1C22"))


def test_avoided_types_give_way_to_another_type_in_the_same_place():
    types, rec = build(request(prefs={"avoid_types": ["hoodie", "shorts", "cap"]}), *LOOK)
    for t, o in zip(types, rec.outfits):
        assert not {"hoodie", "shorts", "cap"} & set(t), t
        assert sorted(i.slot for i in o.items) == ["accessory", "bottom", "shoes", "top"], "every place is still filled"


def test_stand_ins_follow_weather_and_occasion():
    types, _ = build(request(occasion="work", weather={"temp_c": 3, "condition": "rain"}, prefs={"avoid_types": ["coat", "boots"]}),
                     ("shirt", "#FFC93C"), ("trousers", "#1C1C22"), ("boots", "#1C1C22"), ("coat", "#1C1C22"))
    for t in types:
        assert "puffer" in t and not {"coat", "boots", "sandals", "joggers"} & set(t), t
        assert {"sneakers", "loafers"} & set(t)


def test_avoided_boots_hold_even_in_snow():
    types, _ = build(request(weather={"temp_c": -2, "condition": "snow"}, prefs={"avoid_types": ["boots"]}),
                     ("knit", "#FFC93C"), ("jeans", "#1C1C22"), ("boots", "#1C1C22"), ("puffer", "#1C1C22"))
    assert all("boots" not in t and "sandals" not in t and "heels" not in t for t in types), types


def test_no_dresses_means_a_top_and_a_bottom():
    types, _ = build(request(fit="womenswear", prefs={"avoid_types": ["dress", "skirt"]}), ("dress", "#FFC93C"), ("heels", "#1C1C22"), ("bag", "#1C1C22"))
    for t in types:
        slots = {GARMENTS[x] for x in t}
        assert {"top", "bottom", "shoes"} <= slots and "one_piece" not in slots and "skirt" not in t


def test_menswear_stand_ins_stay_menswear():
    every = {t for t, s in GARMENTS.items() if s == "bottom"} - {"skirt", "joggers"}
    types, _ = build(request(fit="menswear", prefs={"avoid_types": sorted(every)}), *LOOK)
    assert all("joggers" in t for t in types)


def test_own_clothes_can_always_be_worn():
    own = [{"id": "h1", "slot": "top", "type": "hoodie", "name": "My hoodie", "color_hex": "#F4F2EE", "color_name": "White"}]
    req = request(wardrobe=own, anchor_ids=["h1"], prefs={"avoid_types": ["hoodie", "jeans"]})
    types, rec = build(req, ("tshirt", "#FFC93C"), ("jeans", "#1C1C22"), ("sneakers", "#F4F2EE"), wardrobe=req.wardrobe)
    for t, o in zip(types, rec.outfits):
        assert any(i.wardrobe_id == "h1" for i in o.items) and "jeans" not in t


def test_avoided_colours_reach_the_colour_validation():
    _, rec = build(request(prefs={"avoid_colors": ["yellow", "white"], "avoid_types": ["hoodie"]}), *LOOK)
    for o in rec.outfits:
        assert not {family_of(i.color_hex) for i in o.items} & {"yellow", "white"}


@pytest.mark.parametrize("fit", ["womenswear", "menswear", "unisex"])
def test_the_fallback_engine_keeps_to_the_same_preferences(fit):
    avoid = {"skirt", "shorts", "heels", "cap", "jeans", "tshirt"}
    for text in ("mutluyum", "yorgunum", "stresliyim", "heyecanlıyım", "sakinim"):
        rec = recommend_fallback(request(text=text, fit=fit, prefs={"avoid_types": sorted(avoid)},
                                         style_weights={"streetwear": 1, "casual": 0.5}))
        for o in rec.outfits:
            assert not avoid & {i.type for i in o.items}


# ---------------------------------------------------------------- style mix and cut
def test_style_weights_and_cut_reach_the_prompt():
    p = _user_prompt(request(styles=["minimal", "old_money", "casual"], fit_pref={"top": "relaxed", "bottom": "slim"},
                             style_weights={"minimal": 0.9, "old_money": 0.7, "casual": 0.4, "sporty": 0.1}))
    assert "Style mix: 45% minimal, 35% old_money, 20% casual; lean on the first, borrow from the others" in p
    assert "relaxed top, slim bottom" in p
    assert "sporty" not in p


def test_shares_add_up_to_100():
    for w in ({"minimal": 1, "casual": 1, "sporty": 1}, {"minimal": 0.31, "casual": 0.17, "sporty": 0.05}):
        assert sum(n for _, n in taste.style_shares(request(styles=list(w), style_weights=w))) == 100


def test_an_older_request_is_unchanged():
    req = request(styles=["minimal", "casual"])
    p = _user_prompt(req)
    assert "Style: minimal + casual (blend these styles naturally; the first one leads)" in p
    assert "Style mix" not in p and "Fit preference" not in p
    assert req.style_mix == ["minimal", "casual"] and req.style_weights is None and req.fit_pref is None


def test_unknown_values_are_dropped_silently():
    req = request(style_weights={"cyberpunk": 1, "minimal": 0.6, "casual": "a lot", "sporty": 7},
                  fit_pref={"top": "enormous", "bottom": "slim", "sleeve": "long"},
                  prefs={"avoid_types": ["spacesuit", "skirt", 3, "skirt"]})
    assert req.style_weights == {"minimal": 0.6, "sporty": 1.0}
    assert req.fit_pref.top is None and req.fit_pref.bottom == "slim"
    assert req.prefs.avoid_types == ["skirt", "denim_mini", "denim_skirt", "maxi_skirt", "mini_skirt", "pencil_skirt", "pleated_skirt",
                                      "ruffle_mini", "ruffle_skirt", "wrap_skort"]
    assert request(style_weights=["minimal"]).style_weights is None


def test_the_chosen_styles_win_over_the_other_weights():
    req = request(styles=["casual"], style_weights={"minimal": 1, "casual": 0.2})
    assert req.style_mix == ["casual"] and taste.style_shares(req) == [("casual", 100)]


def test_the_preferred_cut_picks_from_the_catalogue():
    req = request(style="minimal", styles=["minimal"], fit_pref={"bottom": "relaxed"})
    names = {p[1] for p in taste.prefer_cut(fallback.WARDROBE["minimal"]["bottom"], "bottom", req)}
    assert names == {"Wide-leg trousers"}
    req = request(style="minimal", styles=["minimal"], fit_pref={"bottom": "regular"})
    names = {p[1] for p in taste.prefer_cut(fallback.WARDROBE["minimal"]["bottom"], "bottom", req)}
    assert "Wide-leg trousers" not in names and "Raw denim" in names


def test_swaps_know_the_same_preferences():
    rec = recommend_fallback(request())
    o = rec.outfits[0]
    k = next(n for n, i in enumerate(o.items) if i.slot == "shoes")
    shoes = [t for t, s in GARMENTS.items() if s == "shoes"]
    base = dict(outfit=o.model_dump(), index=k, palette=[p.model_dump() for p in rec.palette], locale="en",
                style_weights={"minimal": 1}, fit_pref={"top": "slim"})
    req = SwapRequest(**base, prefs={"avoid_types": [t for t in shoes if t != "loafers"]})
    assert req.style_mix == ["minimal"]
    assert fallback.swap_fallback(req)["type"] == "loafers"
    # everything avoided: no crash, the caller answers "no alternative"
    fallback.swap_fallback(SwapRequest(**base, prefs={"avoid_types": shoes}))


# ---- people who rule out a lot still get whole outfits
def everyday(**kw):
    rec = recommend_fallback(request(all_types=True, patterns=True, **kw))
    assert len(rec.outfits) == 2
    for o in rec.outfits:
        slots = {i.slot for i in o.items}
        assert "shoes" in slots and ("one_piece" in slots or {"top", "bottom"} <= slots)
    return rec


def test_many_avoided_colours_still_give_a_palette():
    families = list(get_args(ColorFamily))
    for avoid in (["black", "white", "grey", "beige", "orange", "blue", "pink"], ["black", "grey", "beige", "brown", "navy", "orange", "yellow"], families):
        rec = everyday(prefs={"avoid_colors": avoid})
        assert len(rec.palette) >= 3 and len({p.hex for p in rec.palette}) == len(rec.palette)
        if len(avoid) < len(families):
            assert not {family_of(p.hex) for p in rec.palette} & set(avoid)


def test_a_style_whose_pieces_are_all_avoided_borrows_from_the_others():
    for text in "abcdefgh":
        everyday(text=text, fit="womenswear", styles=["romantic"], prefs={"avoid_types": ["blouse", "skirt", "dress"]})
        everyday(text=text, fit="menswear", styles=["clean"], prefs={"avoid_types": ["jeans", "trousers", "joggers", "shorts"]})


def test_a_man_never_gets_a_skirt_or_a_dress():
    prefs = {"avoid_types": ["jeans", "trousers"]}
    piece = wardrobe_first.suggest("bottom", request(fit="menswear", occasion="work", prefs=prefs), [], avoid_c=set(),
                                   avoid_t=set(Prefs(**prefs).avoid_types))
    assert piece is None or piece.type not in MENSWEAR_BLOCK
    assert wardrobe_first.suggest("one_piece", request(fit="menswear"), [], avoid_c=set(), avoid_t=set()) is None


def test_the_local_engine_dresses_for_the_occasion():
    for style in ("starboy", "elegant", "classic"):
        for text in "abcdef":
            for o in everyday(text=text, fit="menswear", styles=[style], occasion="sport").outfits:
                assert not {i.type for i in o.items} & wardrobe_first.OCCASION_BLOCK["sport"], style


def test_no_sandals_in_snow_when_boots_are_avoided():
    req = request(weather={"temp_c": -2, "condition": "snow"}, prefs={"avoid_types": ["boots"]})
    looks, _ = build(req, ("knit", "#F4F2EE"), ("jeans", "#1C1C22"), ("sandals", "#F4F2EE"))
    for types in looks:
        assert set(types) & weather_rules.CLOSED_SHOES and "sandals" not in types


def test_the_local_swap_only_offers_what_can_be_worn():
    outfit = {"title": "T", "vibe": "v", "why": "w", "tip": "t", "items": [
        {"slot": s, "type": t, "name": t, "color_hex": "#1C1C22", "color_name": "Black"}
        for s, t in (("outer", "puffer"), ("top", "shirt"), ("bottom", "trousers"), ("shoes", "boots"))]}
    for seed in range(40):
        for index in range(4):
            req = SwapRequest(outfit=outfit, index=index, palette=[{"hex": "#FFC93C", "name": "Yellow"}], fit="menswear", styles=["classic"],
                              weather={"temp_c": 3, "condition": "rain"}, all_types=True, seed=seed)
            assert validate_swap(swap_fallback(req), req), (index, seed)


def test_every_type_has_a_readable_name():
    assert set(GARMENTS) <= set(weather_rules.NAMES)


# --------------------------------------------------------------------------- age range
def test_age_range_is_optional_and_reaches_the_prompt():
    from app.llm import _user_prompt
    from app.schemas import RecommendRequest

    def req(**kw):
        return RecommendRequest(text="iyiyim", fit="womenswear", **kw)

    assert "Age range" not in _user_prompt(req())
    assert req(age_range="7").age_range is None, "an unknown range never blocks a request"
    assert "Age range: 45+." in _user_prompt(req(age_range="45+"))
    assert "Age range: 25-34." in _user_prompt(req(age_range="25-34"))


def test_a_teenager_never_gets_the_open_looks():
    from app import coverage
    from app.schemas import RecommendRequest

    def req(**kw):
        return RecommendRequest(text="iyiyim", fit="womenswear", age_range="13-17", occasion="night_out", **kw)

    assert coverage.limit(req(coverage="bold"), "confident") == 1
    assert coverage.limit(req(), "confident") == 1
    assert req(coverage="covered").coverage == "covered"
