"""Patterns on suggested pieces (patterns.py): what may have one, how the name and colour follow, one per outfit."""

import re
from pathlib import Path

import pytest

from app import patterns, style_colors as sc
from app.catalog import GARMENTS, STYLES
from app.fallback import recommend_fallback
from app.postprocess import finalize, validate_swap
from app.schemas import OutfitItem, RecommendRequest, SwapRequest

APP = Path(__file__).resolve().parents[2] / "mobile" / "src" / "lib" / "garmentPatterns.ts"


def req(**kw):
    return RecommendRequest(**{"text": "mutluyum", "locale": "tr", "fit": "womenswear", "style": "classic", "patterns": True, "all_types": True, "types_version": 4, **kw})


def raw(*items):
    its = [{"slot": GARMENTS[t], "type": t, "name": n, "color_hex": "#1F2A44", "color_name": "Lacivert", "pattern": p} for t, n, p in items]
    return {"emotions": {"happy": 1.0}, "intensity": 0.5, "mood_summary": "x",
            "outfits": [{"title": "A", "vibe": "v", "why_colors": "Renkler güzel duruyor burada.", "why_pieces": "Parçalar rahat duruyor burada.",
                         "tip": "Kolları kıvır biraz.", "items": its}]}


def one(r, *items):
    return finalize(raw(*items), r, source="ai", rec_id="x").outfits[0].items


SET = (("blouse", "İpek bluz", "dots"), ("trousers", "Kumaş pantolon", "pinstripe"), ("loafers", "Deri loafer", None))


def test_tables_name_real_garments_and_every_style():
    assert set(patterns.STYLES) == set(STYLES)
    assert all(t in GARMENTS for ts in patterns.TYPES.values() for t in ts)


def test_the_app_has_every_overlay_the_server_may_ask_for():
    keys = set(re.findall(r"'([a-z_]+-(?:pinstripe|tartan|dots|leopard|argyle|breton))'", APP.read_text()))
    assert keys == {f"{t}-{p}" for p, ts in patterns.TYPES.items() for t in ts}


def test_one_pattern_per_outfit_and_the_name_says_it():
    top, bottom, _ = one(req(), *SET)
    assert (top.pattern, bottom.pattern) == ("dots", None)
    assert top.name == "Puantiyeli ipek bluz" and bottom.name == "Kumaş pantolon"


def test_an_app_without_patterns_gets_none():
    items = one(req(patterns=False), *SET)
    assert [i.pattern for i in items] == [None] * 3 and items[0].name == "İpek bluz"


def test_a_named_pattern_is_drawn_or_the_word_goes():
    assert one(req(), ("shirt", "Çizgili gömlek", None), *SET[1:])[0].pattern == "pinstripe"
    knit = one(req(), ("knit", "Ekose triko", None), ("jeans", "Düz jean", None), SET[2])[0]
    assert knit.pattern is None and knit.name == "Triko"


@pytest.mark.parametrize("kw,ok", [({"style": "mob_wife"}, True), ({"style": "mob_wife", "occasion": "work"}, False), ({"style": "classic"}, False),
                                   ({"style": "stockholm", "fit": "menswear"}, False), ({"style": "stockholm"}, True),
                                   ({"style": "mob_wife", "prefs": {"avoid_colors": ["brown", "beige", "orange", "yellow"]}}, False)])
def test_leopard_only_where_it_belongs(kw, ok):
    assert patterns.allowed("leopard", "coat", req(**kw)) is ok


def test_leopard_keeps_its_own_colours():
    items = one(req(style="mob_wife"), ("blouse", "Saten bluz", "leopard"), ("trousers", "Kumaş pantolon", None), ("heels", "Topuklu", None),
                ("bag", "Deri çanta", None))
    assert items[0].color_hex == patterns.LEOPARD_HEX and items[0].color_name == "Leopar tonları"


def test_basic_types_only_get_what_the_older_picture_has():
    r = req(all_types=False)
    assert patterns.allowed("dots", "slip_dress", r) and not patterns.allowed("dots", "camisole", req(all_types=False, style="sporty"))


def test_swap_adds_no_second_pattern():
    items = [OutfitItem(slot="top", type="blouse", name="Puantiyeli bluz", color_hex="#F6F5F1", color_name="Beyaz", pattern="dots"),
             OutfitItem(slot="bottom", type="skirt", name="Etek", color_hex="#1F2A44", color_name="Lacivert")]
    outfit = {"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [i.model_dump() for i in items]}
    s = SwapRequest(outfit=outfit, index=1, palette=[{"hex": "#DDC772", "name": "Kehribar"}], dominant="happy", locale="tr", fit="womenswear", style="classic", patterns=True)
    new = {"type": "trousers", "slot": "bottom", "name": "Çizgili pantolon", "color_hex": "#1F2A44", "color_name": "Lacivert", "pattern": "pinstripe"}
    assert (got := validate_swap(new, s)).pattern is None and got.name == "Pantolon"
    items[0].pattern, outfit["items"] = None, [items[0].model_copy(update={"pattern": None}).model_dump(), items[1].model_dump()]
    assert validate_swap(new, SwapRequest(**{**s.model_dump(), "outfit": outfit})).pattern == "pinstripe"


def test_fallback_uses_patterns_sometimes_and_only_when_asked():
    texts = [f"mutluyum {n}" for n in range(30)]
    some = [i for t in texts for o in recommend_fallback(req(text=t)).outfits for i in o.items if i.pattern]
    assert some and all(patterns.said(i.name) == i.pattern for i in some)
    assert not any(i.pattern for t in texts for o in recommend_fallback(req(text=t, patterns=False)).outfits for i in o.items)


def test_image_prompt_names_the_pattern():
    it = OutfitItem(slot="top", type="shirt", name="x", color_hex="#FFFFFF", color_name="Beyaz", pattern="pinstripe")
    assert patterns.described([it], ["cotton shirt"]) == ["cotton shirt with fine vertical pinstripes"]
    assert patterns.described([it], ["striped cotton shirt"]) == ["striped cotton shirt"]
    assert sc.base_colour(sc.WAYS["classic"][0], "top", "shirt")


def test_a_piece_striped_in_its_own_photo_is_the_patterned_one():
    items = (("striped_polo", "Çizgili örgü polo", None), ("trousers", "Kumaş pantolon", "pinstripe"), ("loafers", "Deri loafer", None))
    polo, trousers, _ = one(req(fit="menswear", types_version=2), *items)
    assert (polo.name, polo.pattern, trousers.pattern) == ("Çizgili örgü polo", None, None)
    # an app without its photo shows a plain polo, so the trousers may keep theirs
    polo, trousers, _ = one(req(fit="menswear", types_version=1), *items)
    assert polo.type == "polo" and trousers.pattern == "pinstripe"


def test_argyle_and_sailor_stripes_wait_for_an_app_that_draws_them():
    vest = (("sweater_vest", "Baklava desenli süveter", None), ("trousers", "Kumaş pantolon", "pinstripe"), ("loafers", "Deri loafer", None))
    top, bottom, _ = one(req(fit="menswear", style="old_money"), *vest)
    assert (top.pattern, top.name, bottom.pattern) == ("argyle", "Baklava desenli süveter", None)
    top, bottom, _ = one(req(fit="menswear", style="old_money", types_version=3), *vest)
    assert top.pattern is None and "aklava" not in top.name and bottom.pattern == "pinstripe"


def test_a_striped_tee_has_sailor_stripes():
    items = (("tshirt", "Çizgili tişört", None), ("jeans", "Düz jean", None), ("sneakers", "Sneaker", None))
    tee = one(req(style="casual"), *items)[0]
    assert (tee.pattern, tee.name) == ("breton", "Denizci çizgili tişört")
    assert one(req(style="casual", types_version=3), *items)[0].name == "Tişört"
    assert one(req(style="casual"), ("shirt", "Çizgili gömlek", None), *items[1:])[0].pattern == "pinstripe"
