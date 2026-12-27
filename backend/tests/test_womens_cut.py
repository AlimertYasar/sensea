"""The women's section gives women's outfits, not only pieces everybody wears."""
import asyncio

import pytest

from app import llm
from app.catalog import MENSWEAR_STYLES, STYLES, WOMENS_CUT
from app.fallback import recommend_fallback
from app.postprocess import finalize
from app.schemas import RecommendRequest, WardrobeItem


def item(slot, gtype, wid=None):
    return {"slot": slot, "type": gtype, "name": gtype, "color_hex": "#46454F", "color_name": "Arduvaz", "wardrobe_id": wid}


def plain(**ids):
    pieces = {"outer": "coat", "top": "tshirt", "bottom": "jeans", "shoes": "boots", "accessory": "scarf"}
    one = {"title": "T", "vibe": "v", "items": [item(s, t, ids.get(s)) for s, t in pieces.items()], "why_colors": "Sakin renkler yan yana.",
           "why_pieces": "Rahat bir kesim var.", "tip": "Sade tut."}
    return {"emotions": {"calm": 1.0}, "outfits": [one, {**one, "items": [dict(i) for i in one["items"]]}]}


def request(**kw):
    return RecommendRequest(**{"text": "iyiyim", "fit": "womenswear", "style": "clean", "occasion": "work", "all_types": True, "types_version": 3,
                               "weather": {"temp_c": 6, "condition": "clear"}, **kw})


def has_cut(o):
    return any(i.type in WOMENS_CUT for i in o.items)


def test_an_outfit_anyone_wears_gets_a_womens_piece():
    assert all(has_cut(o) for o in finalize(plain(), request(), source="ai", rec_id="x").outfits)
    man = finalize(plain(), request(fit="menswear"), source="ai", rec_id="x")
    assert not any(has_cut(o) for o in man.outfits if not {i.type for i in o.items} & {"trench"})
    for kw in ({"style": "tomboy_chic", "styles": ["tomboy_chic"]}, {"occasion": "sport"}):  # asked for as they are
        assert not all(has_cut(o) for o in finalize(plain(), request(**kw), source="ai", rec_id="x").outfits)


@pytest.mark.parametrize("style", [s for s in STYLES if s not in MENSWEAR_STYLES | {"tomboy_chic"}])
def test_every_style_does_in_every_weather(style):
    for temp in (-2, 8, 18, 30):
        rec = recommend_fallback(request(style=style, weather={"temp_c": temp, "condition": "clear"}))
        assert all(has_cut(o) for o in rec.outfits), temp


def test_their_own_clothes_and_wishes_hold():
    own = [WardrobeItem(id=f"w{s}", slot=s, type=t, name=t, color_hex="#46454F") for s, t in (("top", "tshirt"), ("bottom", "jeans"), ("shoes", "boots"), ("outer", "coat"))]
    rec = finalize(plain(top="wtop", bottom="wbottom", shoes="wshoes", outer="wouter"), request(occasion="everyday"), source="ai", rec_id="x", wardrobe=own)
    assert sum(bool(i.wardrobe_id) for i in rec.outfits[0].items) >= 3
    never = {"heels", "boots", "skirt", "dress"}
    rec = finalize(plain(), request(prefs={"avoid_types": sorted(never)}), source="ai", rec_id="x")
    assert not {i.type for o in rec.outfits for i in o.items} & (never | {"heeled_boots", "knee_boots", "pencil_skirt", "kitten_heels"})


def test_an_unusable_answer_is_asked_for_once_more(monkeypatch):
    answers = [{"outfits": []}, plain()]

    async def raw(req, **_):
        return answers.pop(0), {}
    monkeypatch.setattr(llm, "recommend_raw", raw)
    assert asyncio.run(llm.recommend_with_llm(request())).source == "ai" and not answers
