"""Weather and outerwear rules (app/weather_rules.py), enforced after the model answers."""

import os

os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.setdefault("SENSEA_REQUIRE_AUTH", "0")

import pytest  # noqa: E402

from app import weather_rules  # noqa: E402
from app.fallback import recommend_fallback  # noqa: E402
from app.llm import _user_prompt  # noqa: E402
from app.postprocess import finalize, validate_swap  # noqa: E402
from app.schemas import RecommendRequest, SwapRequest  # noqa: E402


def raw(*items, color="#445566"):
    it = lambda t, s, c=color: {"slot": s, "type": t, "name": t, "color_hex": c, "color_name": "c"}  # noqa: E731
    return {"emotions": {"calm": 1}, "intensity": 0.4, "mood_summary": "ok", "outfits": [
        {"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [it(*x) for x in items]}]}


def outfit(req, *items, wardrobe=None, **kw):
    return finalize(raw(*items, **kw), req, source="ai", rec_id="x", wardrobe=wardrobe).outfits[0]


def req(temp=None, cond="clear", outerwear=None, **kw):
    w = {"weather": {"temp_c": temp, "condition": cond}} if temp is not None else {}
    prefs = kw.pop("prefs", {})
    if outerwear is not None:
        prefs["outerwear"] = outerwear
    return RecommendRequest(text="iyiyim", locale="tr", **w, **({"prefs": prefs} if prefs else {}), **kw)


def types(o):
    return [i.type for i in o.items]


def outers(o):
    return [i for i in o.items if i.slot == "outer"]


BASIC = (("tshirt", "top"), ("jeans", "bottom"), ("sneakers", "shoes"))


@pytest.mark.parametrize("pref", [None, True])
def test_cold_yes_adds_heavy_outer_at_5_or_below(pref):
    o = outfit(req(5, outerwear=pref), *BASIC)
    assert [i.type for i in outers(o)] in (["coat"], ["puffer"])


@pytest.mark.parametrize("temp", [6, 9, 12])
def test_cool_yes_adds_jacket_or_trench(temp):
    o = outfit(req(temp, outerwear=True), *BASIC)
    assert len(outers(o)) == 1 and outers(o)[0].type in {"jacket", "coat", "puffer"}


def test_cool_keeps_a_jacket_the_model_gave():
    o = outfit(req(10, outerwear=True), ("jacket", "outer"), *BASIC)
    assert types(o).count("jacket") == 1 and len(outers(o)) == 1


def test_very_cold_upgrades_light_outer():
    o = outfit(req(2, outerwear=True), ("cardigan", "outer"), *BASIC, color="#8A6F4E")
    (out,) = outers(o)
    assert out.type in {"coat", "puffer"}


def test_mild_weather_adds_nothing():
    o = outfit(req(15, outerwear=True), *BASIC)
    assert not outers(o)


def test_no_preference_never_adds_outer_but_warms_the_top():
    o = outfit(req(3, outerwear=False), *BASIC)
    assert not outers(o)
    assert "knit" in types(o) and "tshirt" not in types(o)
    o = outfit(req(10, outerwear=False), *BASIC)
    assert not outers(o) and "longsleeve" in types(o)


def test_no_preference_keeps_an_outer_the_model_chose():
    o = outfit(req(3, outerwear=False), ("coat", "outer"), *BASIC)
    assert [i.type for i in outers(o)] == ["coat"]


def test_no_preference_still_tells_the_model_to_keep_warm():
    p = _user_prompt(req(4, outerwear=False))
    assert "does NOT want a coat" in p and "knit" in p
    assert "coat or puffer" in _user_prompt(req(4, outerwear=True))


def test_hot_removes_outer_layer():
    o = outfit(req(29), ("coat", "outer"), *BASIC)
    assert not outers(o)
    assert "NO outer layer" in _user_prompt(req(29))


def test_hot_keeps_an_anchored_outer():
    wardrobe = [{"id": "j1", "slot": "outer", "type": "jacket", "name": "Ceketim", "color_hex": "#222222"}]
    r = req(30, wardrobe=wardrobe, anchor_ids=["j1"])
    o = finalize(raw(*BASIC), r, source="ai", rec_id="x", wardrobe=r.wardrobe).outfits[0]
    assert [i.wardrobe_id for i in outers(o)] == ["j1"]


def test_snow_needs_boots_even_with_sneakers():
    o = outfit(req(1, "snow"), ("coat", "outer"), ("knit", "top"), ("jeans", "bottom"), ("sneakers", "shoes"))
    assert types(o)[-1] == "boots"


def test_rain_needs_closed_shoes():
    o = outfit(req(20, "rain"), ("tshirt", "top", "#78A1BE"), ("jeans", "bottom"), ("sandals", "shoes"), color="#C8A27A")
    shoes = [i for i in o.items if i.slot == "shoes"][0]
    assert shoes.type in weather_rules.CLOSED_SHOES


def test_rain_mild_sneakers_are_fine():
    o = outfit(req(20, "rain"), *BASIC)
    assert types(o) == ["tshirt", "jeans", "sneakers"]


@pytest.mark.parametrize("temp,ok", [(18, False), (19, True), (25, True)])
def test_sandals_only_above_18(temp, ok):
    o = outfit(req(temp), ("tshirt", "top"), ("shorts", "bottom"), ("sandals", "shoes"))
    assert ("sandals" in types(o)) is ok


def test_heels_replaced_in_the_cold():
    o = outfit(req(8, outerwear=False, fit="womenswear"), ("blouse", "top"), ("skirt", "bottom"), ("heels", "shoes"))
    assert types(o)[-1] in weather_rules.CLOSED_SHOES


def test_shorts_replaced_in_the_cold():
    o = outfit(req(11), ("tshirt", "top"), ("shorts", "bottom"), ("sneakers", "shoes"))
    assert "shorts" not in types(o)


def test_missing_weather_changes_nothing():
    o = outfit(req(None), ("tank", "top"), ("shorts", "bottom"), ("sandals", "shoes"))
    assert types(o) == ["tank", "shorts", "sandals"]
    assert "Weather rules" not in _user_prompt(req(None))


def test_outer_never_duplicated():
    o = outfit(req(3, outerwear=True), ("jacket", "outer"), ("coat", "outer"), *BASIC)
    assert len(outers(o)) == 1
    assert not weather_rules.issues(o.items, req(3).weather, None)


def test_own_shoes_replaced_by_own_boots_in_snow():
    wardrobe = [{"id": "s1", "slot": "shoes", "type": "sneakers", "name": "Sneakerım", "color_hex": "#EEEEEE"},
                {"id": "b1", "slot": "shoes", "type": "boots", "name": "Botum", "color_hex": "#3A2A20"}]
    r = req(-1, "snow", wardrobe=wardrobe)
    raw_o = raw(("coat", "outer"), ("knit", "top"), ("jeans", "bottom"))
    raw_o["outfits"][0]["items"].append({"wardrobe_id": "s1"})
    o = finalize(raw_o, r, source="ai", rec_id="x", wardrobe=r.wardrobe).outfits[0]
    assert [i.wardrobe_id for i in o.items if i.slot == "shoes"] == ["b1"]


def test_avoided_types_respected_when_replacing():
    o = outfit(req(1, "snow", prefs={"avoid_types": ["puffer"]}), ("cardigan", "outer"), *BASIC)
    assert [i.type for i in outers(o)] == ["coat"]


@pytest.mark.parametrize("weather,pref", [((3, "snow"), None), ((8, "rain"), True), ((4, "clear"), False),
                                          ((30, "clear"), None), ((16, "rain"), None)])
def test_fallback_outfits_follow_the_rules(weather, pref):
    for style in ("casual", "sporty", "classic", "streetwear"):
        r = req(*weather, outerwear=pref, style=style)
        for o in recommend_fallback(r).outfits:
            assert not weather_rules.issues(o.items, r.weather, r.prefs), (style, types(o))
            if pref is False or weather[0] >= 26:
                assert not outers(o)


def test_swap_rejects_pieces_wrong_for_the_weather():
    base = {"outfit": {"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [
        {"slot": "top", "type": "knit", "name": "Triko", "color_hex": "#445566", "color_name": "c"},
        {"slot": "bottom", "type": "jeans", "name": "Jean", "color_hex": "#223344", "color_name": "c"},
        {"slot": "shoes", "type": "boots", "name": "Bot", "color_hex": "#222222", "color_name": "c"}]},
        "index": 2, "palette": [{"hex": "#445566", "name": "x"}], "locale": "tr",
        "weather": {"temp_c": 10, "condition": "rain"}}
    r = SwapRequest(**base)
    piece = lambda t: {"type": t, "name": f"Yeni {t}", "color_hex": "#333333", "color_name": "Antrasit"}  # noqa: E731
    assert validate_swap(piece("sandals"), r) is None
    assert validate_swap(piece("heels"), r) is None
    assert validate_swap(piece("loafers"), r) is not None


def test_denied_location_request_still_returns_an_outfit():
    from fastapi.testclient import TestClient

    from app.main import app
    r = TestClient(app).post("/v1/recommend", json={"text": "biraz yorgunum", "locale": "tr",
                                                    "prefs": {"outerwear": True}})
    assert r.status_code == 200 and len(r.json()["outfits"]) == 2


def test_sheepskin_shoes_have_their_season():
    """Lined shoes are for cool days; the backless slipper stays home in rain and cold."""
    from app.schemas import Weather
    from app.weather_rules import LINED_SHOES, piece_ok

    ok = lambda t, temp, cond="clear": piece_ok(t, Weather(temp_c=temp, condition=cond), None)  # noqa: E731
    for t in LINED_SHOES - {"shearling_slippers"}:
        assert ok(t, 3) and ok(t, 0, "snow") and ok(t, 15) and not ok(t, 25) and not ok(t, 23, "rain")
    assert ok("shearling_slippers", 16) and not any(ok("shearling_slippers", *w) for w in ((8,), (16, "rain"), (0, "snow"), (25,)))
    assert ok("sneakers", 25) and ok("sandals", 25)
