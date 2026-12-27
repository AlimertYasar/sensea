"""Which pieces are worn together: learned from the noted outfits."""

import pytest

from app import outfit_pairs as op
from app.catalog import GARMENTS, STYLES
from app.fallback import recommend_fallback, swap_fallback
from app.postprocess import finalize
from app.schemas import OutfitItem, RecommendRequest, SwapRequest
from app.seen_outfits import SEEN
from app.style_colors import CLOTH, is_hue, lively, MAX_LIVELY


def req(**kw):
    kw = {"text": "mutluyum", "locale": "en", "fit": "womenswear", "style": "old_money", "all_types": True, **kw}
    return RecommendRequest(**{"styles": [kw["style"]], **kw})


def items(*types, own=()):
    return [OutfitItem(slot=GARMENTS[t], type=t, name=t, color_hex="#F6F5F1", color_name="white", wardrobe_id="w1" if t in own else None) for t in types]


def test_every_noted_piece_and_colour_is_known():
    for style, by in SEEN.items():
        assert style in STYLES
        for section, looks in by.items():
            assert section in ("womenswear", "menswear") and looks
            for look in looks:
                assert all(t in GARMENTS and c in CLOTH for t, c in look), (style, look)


def test_usual_pairs_score_above_odd_ones():
    m = lambda a, b, s="old_money", f="menswear": op.match(a, b, [s], f)
    assert m("loafers", "trousers") > m("runners", "trousers")
    assert m("ring", "cargo") == 1.0  # jewellery goes with anything
    assert m("sandals", "tshirt", "casual") >= op.USUAL  # hardly noted for men: no evidence against it


def test_a_piece_nobody_wears_with_the_rest_gives_way():
    r = req(fit="menswear")
    out = op.settle(items("shirt", "trousers", "blazer", "runners"), r)
    assert [i.type for i in out[:3]] == ["shirt", "trousers", "blazer"]
    assert out[3].type != "runners" and not op._clashes(out, r.style_mix, "menswear")


def test_own_clothes_are_never_replaced():
    out = op.settle(items("shirt", "trousers", "blazer", "runners", own=("runners",)), req(fit="menswear"))
    assert out[3].type == "runners"


def test_the_replacement_respects_weather_and_avoided_types():
    r = req(fit="menswear", weather={"temp_c": 2, "condition": "snow"}, prefs={"avoid_types": ["loafers"]})
    out = finalize({"emotions": [], "outfits": [{"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [
        {"slot": i.slot, "type": i.type, "name": i.name, "color_hex": i.color_hex, "color_name": "white"}
        for i in items("shirt", "trousers", "coat", "sandals")]}]}, r, source="ai", rec_id="x")
    from app.garment_types import basic
    assert [basic(i.type) for i in out.outfits[0].items if i.slot == "shoes"] == ["boots"]


@pytest.mark.parametrize("style", ["old_money", "casual", "minimal", "streetwear", "chic", "clean"])
@pytest.mark.parametrize("text", ["mutluyum", "sinirliyim", "heyecanlıyım"])
def test_suggested_outfits_are_calm_and_go_together(style, text):
    r = req(style=style, text=text, weather={"temp_c": 18, "condition": "clear"})
    for o in recommend_fallback(r).outfits:
        assert not op._clashes(o.items, r.style_mix, "womenswear"), [i.type for i in o.items]
        assert len(lively(o.items)) <= MAX_LIVELY
        assert sum(is_hue(i.color_hex) for i in o.items) <= 2  # the accent and at most an accessory repeating it


def test_a_swapped_piece_goes_with_the_rest():
    r = req(fit="menswear")
    rec = recommend_fallback(r)
    o = rec.outfits[0]
    n = next(k for k, i in enumerate(o.items) if i.slot == "shoes")
    s = SwapRequest(outfit=o, index=n, palette=rec.palette, dominant="happy", locale="en", fit="menswear", style="old_money", styles=["old_money"], all_types=True)
    assert op.swap_line(s, ["loafers", "runners"])
    assert op.together(swap_fallback(s)["type"], [i.type for k, i in enumerate(o.items) if k != n], ["old_money"], "menswear") >= op.USUAL
