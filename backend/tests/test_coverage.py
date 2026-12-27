"""How much an outfit shows: the user's choice, else the feeling and the occasion."""

import pytest

from app import coverage as cv
from app.catalog import GARMENTS, STYLES, WOMENSWEAR_STYLES, MENSWEAR_STYLES
from app.fallback import recommend_fallback, swap_fallback
from app.postprocess import finalize, validate_swap
from app.schemas import NOT_COVERED, OutfitItem, RecommendRequest, SwapRequest

WOMEN = [s for s in STYLES if s not in MENSWEAR_STYLES]


def req(**kw):
    kw = {"text": "mutluyum", "locale": "en", "fit": "womenswear", "style": "romantic", "all_types": True, "types_version": 2,
          "weather": {"temp_c": 24, "condition": "clear"}, **kw}
    return RecommendRequest(**{"styles": [kw["style"]], **kw})


def ai(r, *types, own=(), emotion="happy"):
    raw = {"emotions": {emotion: 1.0}, "outfits": [{"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [
        {"slot": GARMENTS[t], "type": t, "name": t, "color_hex": "#F6F5F1", "color_name": "white"} for t in types]}]}
    return [i.type for i in finalize(raw, r, source="ai", rec_id="x").outfits[0].items]


def bare(types):
    return [t for t in types if t in cv.BARE]


@pytest.mark.parametrize("style", WOMEN)
@pytest.mark.parametrize("temp", [2, 17, 30])
def test_covered_never_shows(style, temp):
    r = req(style=style, coverage="covered", weather={"temp_c": temp, "condition": "clear"})
    for o in recommend_fallback(r).outfits:
        types = {i.type for i in o.items}
        assert not types & set(NOT_COVERED) and not any("shorts" in t for t in types), types
        assert "one_piece" in {i.slot for i in o.items} or {"top", "bottom"} <= {i.slot for i in o.items}


def test_covered_replaces_the_models_open_pieces():
    out = ai(req(coverage="covered"), "camisole", "mini_skirt", "ballet_flats")
    assert len(out) == 3 and not set(out) & set(NOT_COVERED)


@pytest.mark.parametrize("emotion,occasion,level,most", [
    ("happy", "everyday", None, 1), ("tired", "everyday", None, 0), ("confident", "night_out", None, 2), ("sad", "date", None, 1),
    ("confident", "work", None, 0), ("confident", "night_out", "balanced", 1), ("tired", "everyday", "bold", 2)])
def test_the_feeling_and_the_occasion_decide_without_a_choice(emotion, occasion, level, most):
    r = req(coverage=level, occasion=occasion)
    assert cv.limit(r.model_copy(update={"weather": None}), emotion) == most
    out = ai(r.model_copy(update={"weather": None}), "camisole", "mini_skirt", "ballet_flats", emotion=emotion)
    assert len(bare(out)) <= most and (most < 2 or len(bare(out)) == 2)


def test_bold_opens_one_piece_when_the_day_allows_it():
    assert bare(ai(req(coverage="bold"), "knit", "skirt", "ballet_flats"))
    assert not bare(ai(req(coverage="bold", weather={"temp_c": 5, "condition": "clear"}), "knit", "skirt", "boots"))
    assert not bare(ai(req(coverage="bold", occasion="work"), "shirt", "trousers", "loafers"))


def test_men_and_unknown_values_are_left_alone():
    r = req(fit="menswear", style="casual", coverage="covered")
    assert r.prefs is None and cv.prompt_line(r) == "" and not cv.barred(["shorts"], r, "happy")
    assert req(coverage="whatever").coverage is None


def test_own_clothes_stay_and_count():
    own = OutfitItem(slot="top", type="camisole", name="c", color_hex="#F6F5F1", color_name="w", wardrobe_id="w1")
    mini = OutfitItem(slot="bottom", type="mini_skirt", name="m", color_hex="#F6F5F1", color_name="w")
    assert cv.excess([own, mini], req(coverage="balanced"), "happy") == {"mini_skirt"}
    assert cv.excess([own], req(coverage="covered"), "happy") == set()


def test_a_swapped_piece_keeps_the_limit():
    r = req(coverage="balanced")
    rec = recommend_fallback(r)
    items = [OutfitItem(slot=GARMENTS[t], type=t, name=t, color_hex="#F6F5F1", color_name="w") for t in ("camisole", "trousers", "heels")]
    s = lambda seed: SwapRequest(outfit=rec.outfits[0].model_copy(update={"items": items}), index=1, palette=rec.palette, dominant="happy",  # noqa: E731
                                 locale="en", fit="womenswear", style="romantic", all_types=True, types_version=2, coverage="balanced", seed=seed)
    assert all(swap_fallback(s(n))["type"] not in cv.BARE for n in range(12))
    assert validate_swap({"type": "mini_skirt", "slot": "bottom", "name": "Mini", "color_hex": "#1C1C22"}, s(1)) is None


def test_the_prompt_says_it():
    from app.llm import _user_prompt

    assert "Coverage: covered" in _user_prompt(req(coverage="covered")) and "let the feeling decide" in _user_prompt(req())
