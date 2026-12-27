"""Example looks per style for the stylist, and the widened piece lists."""

import random

import pytest

from app import fallback, style_looks
from app.catalog import MENSWEAR_BLOCK, basic
from app.llm import _user_prompt
from app.schemas import RecommendRequest
from app.wardrobe_first import type_ok

STYLES = list(style_looks.LOOKS)


def req(style="sporty", fit="menswear", temp=18, **kw):
    weather = None if temp is None else {"temp_c": temp, "condition": kw.pop("condition", "clear")}
    return RecommendRequest(**{"text": "iyiyim", "style": style, "styles": [style], "fit": fit, "weather": weather, "all_types": True, "types_version": 2, **kw})


def shown(line: str) -> list[list[str]]:
    looks = line.split("): ", 1)[1].split(".\n")[0]
    return [x.split(": ")[1].split(" + ") for x in looks.split("; ")]


@pytest.mark.parametrize("style", STYLES)
def test_every_look_uses_the_styles_own_pieces(style):
    pools = {p[0]: p[3] for slot in fallback.WARDROBE[style].values() for p in slot}
    for fit, looks in style_looks.LOOKS[style].items():
        for season, types in looks:
            assert season in ("hot", "mild", "cold") and set(types) <= set(pools), types
            slots = [style_looks.GARMENTS[t] for t in types]
            assert "shoes" in slots and ("one_piece" in slots or {"top", "bottom"} <= set(slots)), types
            assert all(slots.count(s) == 1 for s in set(slots) - {"accessory"}), types
            if fit == "menswear":
                assert not set(types) & MENSWEAR_BLOCK and not any("f" in pools[t].split() for t in types), types


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("fit", ["menswear", "womenswear"])
@pytest.mark.parametrize("temp", [2, 10, 18, 28])
def test_looks_fit_the_day(style, fit, temp):
    r = req(style, fit, temp)
    line = style_looks.prompt_line(r, random.Random(1))
    assert line
    if line.startswith("Looks"):
        assert all(type_ok(t, r) for look in shown(line) for t in look)


def test_every_style_has_looks():
    assert set(STYLES) == set(fallback.WARDROBE)


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("temp", [2, 10, 18, 28])
def test_each_season_has_a_choice_of_looks(style, temp):
    """Below 6 degrees only the looks with a real coat stay."""
    for fit, looks in style_looks.LOOKS[style].items():
        r = req(style, fit, temp)
        ok, now = style_looks._usable(r), style_looks.season(r.weather)
        assert sum(when == now and all(map(ok, types)) for when, types in looks) >= 2, (style, fit, temp)


def test_no_style_is_thin():
    for style in STYLES:
        for fit in style_looks.LOOKS[style]:
            r = req(style, fit)
            n = {s: len({p[0] for p in pool if fallback._allowed(p, r) and type_ok(p[0], r)}) for s, pool in fallback.WARDROBE[style].items()}
            assert n["top"] * n["bottom"] * n["shoes"] >= 40, (style, fit, n)


def test_ruled_out_types_and_sections_stay_out():
    r = req("sporty", "womenswear", prefs={"avoid_types": ["leggings", "hoodie"]})
    for seed in range(30):
        assert not {"leggings", "hoodie"} & {t for look in shown(style_looks.prompt_line(r, random.Random(seed))) for t in look}
    for seed in range(30):
        line = style_looks.prompt_line(req("chic", "menswear"), random.Random(seed))
        assert not any(t in MENSWEAR_BLOCK for t in line.split("today: ")[1].split(".\n")[0].split(": ")[1].split(", "))


def test_two_requests_start_from_different_looks():
    assert len({style_looks.prompt_line(req(), random.Random(s)) for s in range(20)}) > 5


def test_a_mix_shows_both_styles():
    line = style_looks.prompt_line(req("sporty", styles=["sporty", "classic"]), random.Random(3))
    assert "sporty: " in line and "classic: " in line and len(shown(line)) == style_looks.SHOWN


def test_older_apps_only_see_basic_types():
    for seed in range(20):
        types = {t for look in shown(style_looks.prompt_line(req(all_types=False), random.Random(seed))) for t in look}
        assert types == {basic(t) for t in types}


def test_in_the_prompt_but_not_in_wardrobe_mode():
    assert "Looks people wear in this style" in _user_prompt(req())
    owned = [{"id": "a", "name": "Tişört", "type": "tshirt", "slot": "top", "color_hex": "#FFFFFF"}]
    assert "Looks people wear" not in _user_prompt(req(wardrobe=owned))
