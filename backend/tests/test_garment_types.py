"""The detailed garment types and the styles of December 2026: rules follow the basic type, older apps get only that one."""

import json
import re
from pathlib import Path
from typing import get_args

import pytest

from app import llm, schemas, taste, weather_rules, wardrobe_first
from app.catalog import BASIC, GARMENTS, MENSWEAR_BLOCK, MORE, STYLE_BRIEFS, STYLES, WOMENSWEAR_EXTRA, basic, garments_for
from app.fallback import STYLE_WORDS, WARDROBE, recommend_fallback
from app.schemas import OutfitItem, Prefs, RecommendRequest, SwapRequest, Weather

NEW_STYLES = STYLES[6:]


def _req(**kw):
    return RecommendRequest(**{"text": "bugün çok mutluyum", "locale": "tr", **kw})


def test_every_detailed_type_has_a_basic_type_in_the_same_place():
    for t, (base, slot, tr, en) in MORE.items():
        assert t not in BASIC and BASIC[base] == slot and tr and en, t
    assert WOMENSWEAR_EXTRA <= set(MORE)
    assert len(GARMENTS) == len(BASIC) + len(MORE)


def test_every_style_is_complete():
    assert list(get_args(schemas.Style)) == STYLES
    assert set(STYLE_BRIEFS) == set(WARDROBE) == set(STYLE_WORDS["tr"]) == set(STYLE_WORDS["en"]) == set(STYLES)
    for style, places in WARDROBE.items():
        for slot, pieces in places.items():
            assert all(GARMENTS[p[0]] == slot for p in pieces), style
            assert all("f" in p[3] for p in pieces if p[0] in MENSWEAR_BLOCK), f"{style}/{slot}: women's piece without the f tag"
        for slot in ("top", "bottom", "outer", "shoes", "accessory"):
            assert [p for p in places[slot] if "f" not in p[3] and "hot" not in p[3]], f"{style}/{slot}"


@pytest.mark.parametrize("style", NEW_STYLES)
@pytest.mark.parametrize("fit", ["womenswear", "menswear"])
@pytest.mark.parametrize("temp,cond", [(2, "snow"), (10, "rain"), (17, "clear"), (30, "clear"), (None, None)])
def test_new_styles_make_whole_outfits_that_follow_the_rules(style, fit, temp, cond):
    weather = Weather(temp_c=temp, condition=cond) if cond else None
    for occasion in ("everyday", "work"):
        req = _req(styles=[style], style=style, fit=fit, weather=weather, occasion=occasion, all_types=True)
        for o in recommend_fallback(req).outfits:
            slots = {i.slot for i in o.items}
            assert "shoes" in slots and ("one_piece" in slots or {"top", "bottom"} <= slots)
            assert not weather_rules.issues(o.items, weather, None)
            if fit == "menswear":
                assert not {i.type for i in o.items} & MENSWEAR_BLOCK


def test_older_apps_only_get_types_they_have_a_photo_of():
    for style in NEW_STYLES:
        old = recommend_fallback(_req(style=style, fit="womenswear"))
        new = recommend_fallback(_req(style=style, fit="womenswear", all_types=True))
        assert all(i.type in BASIC for o in old.outfits for i in o.items)
        assert [[basic(i.type) for i in o.items] for o in new.outfits] == [[i.type for i in o.items] for o in old.outfits]
        assert [[i.name for i in o.items] for o in new.outfits] == [[i.name for i in o.items] for o in old.outfits]


def test_the_model_is_only_offered_types_the_app_knows():
    for level in (0, 1, 2):
        types = list(garments_for(level))
        for tool in (llm.TOOL, llm.TAG_TOOL, llm.SWAP_TOOL):
            assert json.dumps(types) in json.dumps(llm.with_types(tool, garments_for(level))), tool["name"]
        for version in ("v1", "v2"):
            assert ("knee_boots" in llm.system_prompt(version, level)) is (level > 0)


def test_weather_rules_cover_the_family():
    ok = lambda t, temp, cond="clear": weather_rules.piece_ok(t, Weather(temp_c=temp, condition=cond), None)  # noqa: E731
    assert ok("knee_boots", 0, "snow") and not ok("high_tops", 0, "snow")
    assert not ok("denim_shorts", 8) and ok("denim_shorts", 25)
    assert not ok("espadrilles", 15) and not ok("mules", 25, "rain") and ok("ballet_flats", 10)
    assert ok("trench", 10) and not ok("trench", 2) and ok("fur_coat", 2) and not ok("db_blazer", 8)


def test_occasions_cover_the_family():
    assert wardrobe_first.type_ok("pencil_skirt", _req(occasion="work")) and not wardrobe_first.type_ok("mini_skirt", _req(occasion="work"))
    assert not wardrobe_first.type_ok("denim_shorts", _req(occasion="work")) and wardrobe_first.type_ok("beret", _req(occasion="work"))
    assert wardrobe_first.type_ok("leggings", _req(occasion="sport")) and not wardrobe_first.type_ok("oxfords", _req(occasion="sport"))


def test_no_skirts_means_no_kind_of_skirt():
    avoid = Prefs(avoid_types=["skirt", "nonsense"]).avoid_types
    assert {"skirt", "mini_skirt", "pleated_skirt"} <= set(avoid) and "nonsense" not in avoid
    assert Prefs(avoid_types=["mini_skirt"]).avoid_types == ["mini_skirt"]  # one kind only: the others stay
    items = [OutfitItem(slot="bottom", type="pleated_skirt", name="Pileli etek", color_hex="#223344", color_name="Lacivert")]
    out = taste.replace_avoided(items, _req(fit="womenswear", prefs=Prefs(avoid_types=["skirt"])), ["#223344"])
    assert basic(out[0].type) != "skirt"


def test_the_app_has_the_same_lists():
    lib = Path(__file__).resolve().parents[2] / "mobile/src/lib"
    twin = dict(re.findall(r"^  (\w+): \['(\w+)', '\w+'\]", (lib / "garmentTypes.ts").read_text(), re.M))
    assert twin == {t: spec[0] for t, spec in MORE.items()}
    text = (lib / "garmentTypes.ts").read_text()
    women = re.search(r"WOMENSWEAR_EXTRA = \[(.*?)\]", text, re.S).group(1)
    assert set(re.findall(r"'(\w+)'", women)) == WOMENSWEAR_EXTRA


def test_every_type_and_quiz_card_has_its_photo_described():
    from evals.garment_photos import SHOTS
    from evals.look_photos import LOOKS

    assert set(SHOTS) == set(GARMENTS)
    quiz = (Path(__file__).resolve().parents[2] / "mobile/src/lib/styleQuiz.ts").read_text()
    keys = set()
    for card, fits in re.findall(r"\{ id: '([\w-]+)', fits: (WM|W|M),", quiz):
        keys |= {f"{f.lower()}-{card}" for f in fits}
    assert keys == set(LOOKS)


def test_an_app_never_gets_a_type_it_has_no_photo_of():
    """The app on phones when the later pieces came knows the detailed types, but not those: it would draw a T-shirt."""
    from app.garment_types import BATCHES, SINCE

    assert set(SINCE) <= set(MORE) and sum(map(len, BATCHES.values())) == len(SINCE) and garments_for(max(BATCHES)) == GARMENTS
    for level in range(1, max(BATCHES) + 1):
        assert {t for t in SINCE if t in garments_for(level)} == {t for t, since in SINCE.items() if since <= level}
    seen = set()
    for style in ("sporty", "casual", "streetwear", "minimal"):
        for n in range(25):
            kw = dict(text=f"mutluyum {n}", style=style, styles=[style], fit="womenswear", all_types=True)
            for version in (1, 2):
                types = {i.type for o in recommend_fallback(_req(types_version=version, **kw)).outfits for i in o.items}
                assert types <= set(garments_for(version))
                seen |= types if version == 2 else set()
    assert len(seen & set(SINCE)) >= 6
    assert "court_sneakers" not in llm.system_prompt("v1", 1) and "court_sneakers" in llm.system_prompt("v1", 2)


def test_the_app_says_which_types_it_has():
    lib = Path(__file__).resolve().parents[2] / "mobile/src/lib"
    assert "TYPES_VERSION = 3" in (lib / "garmentTypes.ts").read_text()
    assert "types_version: TYPES_VERSION" in (lib / "prefs.ts").read_text() and "types_version: TYPES_VERSION" in (lib / "api.ts").read_text()
