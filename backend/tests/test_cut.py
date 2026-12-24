"""The cut of a wardrobe piece (slim / regular / relaxed): read from the photo, kept, and used in outfits and drawings."""
import asyncio

import pytest

import app.images as images
import app.llm as llm
import app.tryon as tryon
from app.postprocess import swap_candidates, validate_swap
from app.schemas import OutfitItem, RecommendRequest, SwapRequest, TryOnPiece, WardrobeItem
from tests.test_cutout import _photo_b64
from tests.test_wardrobe_first import BLUE_TEE, JEANS, SNEAKERS, item, req, run, slots

BAGGY = {**JEANS, "id": "baggy", "cut": "relaxed"}
SLIM = {**JEANS, "id": "slim", "cut": "slim"}


@pytest.mark.parametrize("gtype,cut,kept", [
    ("jeans", "relaxed", "relaxed"), ("tshirt", "slim", "slim"), ("shirt", "regular", "regular"), ("hoodie", "relaxed", "relaxed"),
    ("jeans", "unclear", None), ("jeans", None, None), ("sneakers", "slim", None), ("coat", "relaxed", None)])
def test_tag_keeps_a_cut_only_when_seen_and_only_for_these_types(monkeypatch, gtype, cut, kept):
    async def answer(**kw):
        return {"is_garment": True, "type": gtype, "name": "X", "color_hex": "#1F2A44", "color_name": "Lacivert",
                "warmth": "medium", "cut": cut}, None

    monkeypatch.setattr(llm, "call_tool", answer)
    assert asyncio.run(llm.tag_with_llm(_photo_b64(), "tr")).cut == kept


def test_unknown_cut_never_blocks_a_request():
    assert WardrobeItem(**{**JEANS, "cut": "skinny"}).cut is None
    assert OutfitItem(slot="bottom", type="jeans", name="x", color_hex="#111111", color_name="x", cut="?").cut is None


def _bottom(wardrobe, **kw):
    rec = run(req(wardrobe, **kw), [item("tshirt", "top", wid="t1"), item("jeans", "bottom"), item("sneakers", "shoes", wid="s1")])
    return slots(rec.outfits[0])["bottom"]


@pytest.mark.parametrize("want,got", [("relaxed", "baggy"), ("slim", "slim")])
def test_preferred_cut_decides_between_equal_trousers(want, got):
    b = _bottom([BLUE_TEE, SLIM, BAGGY, SNEAKERS], fit_pref={"bottom": want})
    assert b.wardrobe_id == got and b.cut == want


def test_oversized_top_goes_with_narrower_trousers_except_in_streetwear():
    wide = {**BLUE_TEE, "cut": "relaxed"}
    assert _bottom([wide, BAGGY, SLIM, SNEAKERS], style="classic").wardrobe_id == "slim"
    assert _bottom([wide, BAGGY, SLIM, SNEAKERS], style="streetwear").wardrobe_id == "baggy"
    # the only trousers they own are still worn
    assert _bottom([wide, BAGGY, SNEAKERS], style="classic").wardrobe_id == "baggy"


def test_swap_keeps_the_cut():
    r = req([BLUE_TEE, SLIM, BAGGY, SNEAKERS])
    rec = run(r, [item("tshirt", "top", wid="t1"), item("jeans", "bottom", wid="slim"), item("sneakers", "shoes", wid="s1")])
    o = rec.outfits[0]
    n = next(k for k, i in enumerate(o.items) if i.slot == "bottom")
    s = SwapRequest(outfit=o, index=n, palette=rec.palette, wardrobe=r.wardrobe, dominant="calm")
    other = swap_candidates(s)[0]
    assert other.cut and validate_swap({"wardrobe_id": other.id}, s).cut == other.cut


def test_the_model_is_told_the_cut_only_when_there_is_one():
    def prompt(*w):
        return llm._user_prompt(RecommendRequest(text="sakinim", wardrobe=list(w)))
    assert '"cut": "relaxed"' in prompt(BAGGY) and llm.CUT_RULE in prompt(BAGGY)
    assert '"cut"' not in prompt(JEANS)


def test_model_photo_and_try_on_are_drawn_in_that_cut():
    items = [OutfitItem(slot="bottom", type="jeans", name="Kot", color_hex="#35507A", color_name="Mavi", cut="relaxed"),
             OutfitItem(slot="shoes", type="sneakers", name="Ayakkabı", color_hex="#FFFFFF", color_name="Beyaz")]
    assert images.with_cuts(items, ["denim jeans", "sneakers"]) == ["baggy, wide loose-leg denim jeans", "sneakers"]
    assert images.with_cuts(items, None) == ["baggy, wide loose-leg jeans", "sneakers"]
    assert images.with_cuts(items[1:], None) is None
    p = [TryOnPiece(id="a", slot="top", type="tshirt", color_hex="#FFFFFF", image_b64=_photo_b64(), cut="relaxed"),
         TryOnPiece(id="b", slot="bottom", type="jeans", color_hex="#35507A", image_b64=_photo_b64())]
    text = tryon.build_prompt(p, [[0], [1]], ["", ""])
    assert text.count("Its owner says how it fits") == 1 and "oversized" in text
