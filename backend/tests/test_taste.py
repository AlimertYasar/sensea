"""Taste preferences: style weights, cut and garment types never to suggest."""
import pytest

from app import fallback, taste
from app.catalog import GARMENTS
from app.color_science import family_of
from app.fallback import recommend_fallback
from app.llm import _user_prompt
from app.postprocess import finalize
from app.schemas import RecommendRequest, SwapRequest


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
                  prefs={"avoid_types": ["kimono", "skirt", 3, "skirt"]})
    assert req.style_weights == {"minimal": 0.6, "sporty": 1.0}
    assert req.fit_pref.top is None and req.fit_pref.bottom == "slim"
    assert req.prefs.avoid_types == ["skirt", "denim_skirt", "maxi_skirt", "mini_skirt", "pencil_skirt", "pleated_skirt", "ruffle_skirt"]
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
