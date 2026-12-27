"""A season instead of today's weather: the user may want a spring outfit on a winter day."""
import random

import pytest

from app import style_looks
from app.catalog import GARMENTS
from app.fallback import recommend_fallback
from app.llm import _user_prompt, day_prompt
from app.schemas import RecommendRequest, SwapRequest
from app.weather_rules import HEAVY_OUTER, JACKET_OUTER, OPEN_SHOES, SHORTS


def req(**kw):
    return RecommendRequest(**{"text": "iyiyim", "style": "casual", "fit": "womenswear", "all_types": True, "types_version": 3, **kw})


def outfits(**kw):
    for n in range(12):
        yield from recommend_fallback(req(text=f"iyiyim {n}", **kw)).outfits


def types(o):
    return {i.type for i in o.items}


def test_the_season_replaces_the_weather():
    r = req(season="spring", weather={"temp_c": -3, "condition": "snow"})
    assert r.weather.temp_c > 12 and r.weather.condition == "clear"
    assert req(weather={"temp_c": -3}).weather.temp_c == -3, "no season: the real weather counts"
    assert req(season="monsoon", weather={"temp_c": 5}).weather.temp_c == 5, "an unknown season is ignored"


@pytest.mark.parametrize("style", ["casual", "sporty", "old_money", "streetwear", "chic"])
def test_each_season_dresses_for_itself(style):
    for o in outfits(season="winter", style=style):
        assert types(o) & HEAVY_OUTER and not types(o) & (OPEN_SHOES | SHORTS), types(o)
    for o in outfits(season="autumn", style=style):
        assert types(o) & JACKET_OUTER and not types(o) & (OPEN_SHOES | SHORTS), types(o)
    for o in outfits(season="spring", style=style, weather={"temp_c": -3, "condition": "snow"}):
        assert not types(o) & {"puffer"}, types(o)
    for o in outfits(season="summer", style=style):
        assert not any(GARMENTS[t] == "outer" for t in types(o)), types(o)


def test_the_stylist_is_told_the_season_and_no_temperature():
    r = req(season="spring", weather={"temp_c": 2, "condition": "rain"})
    text = _user_prompt(r)
    assert "Season: spring" in text and "Weather:" not in text and "17C" not in text
    assert "Weather: 2C, rain" in _user_prompt(req(weather={"temp_c": 2, "condition": "rain"}))
    assert "Weather: unknown" in day_prompt(req())


def test_the_reason_names_the_season_not_a_temperature():
    for locale, word in (("tr", "ilkbahara"), ("en", "spring")):
        o = recommend_fallback(req(season="spring", locale=locale)).outfits[0]
        assert word in o.why_pieces and "°" not in o.why_pieces


def test_a_swap_keeps_the_season():
    o = recommend_fallback(req(season="summer")).outfits[0]
    s = SwapRequest(outfit=o, index=0, palette=[{"hex": "#112233", "name": "x"}], season="summer", weather={"temp_c": 1})
    assert s.weather.temp_c >= 26


def test_looks_for_the_season():
    assert [style_looks.season(req(season=s).weather, s) for s in ("winter", "spring", "summer", "autumn")] == ["cold", "mild", "hot", "mild"]
    assert "Looks people wear" in style_looks.prompt_line(req(season="autumn"), random.Random(1))
