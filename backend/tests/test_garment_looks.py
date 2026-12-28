"""A suggested piece is the same garment in the pieces view (the app's photo of its type) and in the realistic photo."""
import asyncio
import re

import pytest

from app import images, llm
from app.catalog import GARMENTS
from app.fallback import WARDROBE
from app.garment_looks import LOOKS, look, promises_kept, sleeves, true_name
from app.garment_types import MORE
from app.postprocess import shown
from app.schemas import Outfit, OutfitItem, RecommendRequest


def piece(slot, gtype, name, **kw):
    return OutfitItem(slot=slot, type=gtype, name=name, color_hex="#46454F", color_name="Arduvaz", **kw)


def test_every_type_says_what_its_photo_shows():
    assert set(LOOKS) == set(GARMENTS)
    assert not any("green" in words for words in LOOKS.values())  # the shooting colour


def test_both_photos_draw_the_garment_of_the_pieces_view():
    polo, coat, mine = piece("top", "knit_polo", "Örme polo"), piece("outer", "coat", "Yün kaban"), piece("bottom", "trousers", "Pantolonum", wardrobe_id="w1")
    flat, worn = images.piece_words([polo, coat, mine], {2: "corduroy trousers"}), images.piece_words([polo, coat, mine], {2: "corduroy trousers"}, worn=True)
    assert "long-sleeve" in flat[0] and "cream-white knitted collar and cuffs" in flat[0] and flat[0] == worn[0]
    assert "buttoned" in flat[1] and "buttoned" not in worn[1] and worn[1].endswith("worn open")
    assert flat[2] == worn[2] == "corduroy trousers"  # their own clothes are described from their name
    model = images.build_prompt(Outfit(title="t", vibe="v", items=[polo, coat, mine], why="w", tip="t"), "menswear", "calm", False, worn)
    assert flat[0] in model
    prompts = []

    async def fake(client, prompt, seed, strong=False):
        prompts.append(prompt)
        return "data:image/jpeg;base64,x"

    async def check(uri, garment, colour):
        assert "long-sleeve" in garment
        return True

    old, key, gem = images._fal_piece, images.FAL_KEY, images.GEMINI_KEY
    images._fal_piece, images.FAL_KEY, images.GEMINI_KEY = fake, "x", ""
    try:
        asyncio.run(images.render_piece(None, polo, "menswear", check))
    finally:
        images._fal_piece, images.FAL_KEY, images.GEMINI_KEY = old, key, gem
    assert "one men's long-sleeve fine-knit polo sweater" in prompts[0]


@pytest.mark.parametrize("gtype", ["tote", "work_jacket", "wide_trousers", "belt"])
def test_flat_in_the_words_does_not_make_a_shoe(gtype):
    assert "ONE shoe" not in images.piece_prompt(gtype, "#46454F", "menswear", GARMENTS[gtype])


@pytest.mark.parametrize("gtype,name,want", [
    ("knit_polo", "Kısa kollu örme polo", "Triko polo"), ("polo", "Uzun kollu polo", None), ("knit", "İnce balıkçı yaka kazak", None),
    ("coat", "Kısa yün palto", None), ("half_zip", "Yarım fermuarlı ince örme", "Yarım fermuarlı ince örme"), ("tshirt", "Kısa kollu tişört", "Kısa kollu tişört")])
def test_a_name_never_promises_what_the_photo_does_not_show(gtype, name, want):
    got = true_name(gtype, name, "tr")
    assert promises_kept(gtype, got) and (got == want if want else got != name)
    req = RecommendRequest(text="iyiyim", all_types=True, types_version=3)
    assert shown([piece(GARMENTS[gtype], gtype, name)], req)[0].name == got
    assert shown([piece(GARMENTS[gtype], gtype, name, wardrobe_id="w1")], req)[0].name == name  # their own words stay


def test_the_catalogue_keeps_its_promises():
    names = [(p[0], n) for places in WARDROBE.values() for pieces in places.values() for p in pieces for n in p[1:3]]
    names += [(t, n) for t, spec in MORE.items() for n in spec[2:4]]
    assert not [x for x in names if not promises_kept(*x)]
    assert look("knit") and look("something_new") == "something new"


@pytest.mark.parametrize("gtype", [t for t, slot in GARMENTS.items() if slot in ("top", "outer", "one_piece")])
def test_every_piece_says_its_sleeves(gtype):
    words, arms = look(gtype), sleeves(gtype)
    said = {"long": r"long[- ]sleeve|long (\w+ )?sleeves", "short": r"short[- ]sleeve|short (\w+ )?sleeves|elbow-length", "none": r"sleeveless|thin straps"}
    assert re.search(said[arms], words), words
    if arms != "long" and gtype != "layered_tee":
        assert not re.search(said["long"], words), words


def outfit(*items):
    return Outfit(title="t", vibe="v", items=list(items), why="w", tip="t")


def test_a_cardigan_covers_the_short_sleeves_under_it():
    # Alimert, 28 Dec 2026: the cardigan was long-sleeved in the pieces and short-sleeved on the model
    cardigan, polo = piece("outer", "cardigan", "Kısa ince hırka"), piece("top", "polo", "Pike polo")
    prompt = images.build_prompt(outfit(cardigan, polo), "menswear", "calm", False)
    assert "patch pockets, long sleeves down to the wrists" in prompt and "The cardigan is the outer layer" in prompt
    assert "outer layer" not in images.build_prompt(outfit(polo, piece("bottom", "trousers", "Pantolon")), "menswear", "calm", False)
    assert images.arms_seen([polo, cardigan]) == (1, "long") and images.arms_seen([polo]) == (0, "short")
    assert images.arms_seen([piece("outer", "gilet", "Yelek"), polo]) == (1, "short")
    assert images.arms_seen([piece("outer", "cardigan", "Hırkam", wardrobe_id="w1"), polo]) is None


@pytest.mark.parametrize("drawn,photos", [("long", 1), ("short", 2), ("unclear", 1), (None, 1)])
def test_wrong_sleeves_on_the_model_are_drawn_once_more(monkeypatch, drawn, photos):
    prompts = []

    async def draw(prompt, *_):
        prompts.append(prompt)
        return f"data:image/jpeg;base64,{len(prompts)}", "fal"

    async def read(**_):
        if drawn is None:
            raise RuntimeError("busy")
        return {"sleeves": drawn}, {}

    monkeypatch.setattr(images, "_draw_model", draw)
    monkeypatch.setattr(llm, "call_tool", read)
    worn = outfit(piece("outer", "cardigan", "Hırka"), piece("top", "polo", "Polo"))
    image, _ = asyncio.run(images.render(worn, "menswear", "calm", None, None, llm.check_sleeves))
    assert len(prompts) == photos and image.endswith(str(photos))
    assert ("no bare forearms" in prompts[-1]) is (photos == 2)


def test_the_first_photo_stays_when_the_second_cannot_be_drawn(monkeypatch):
    calls = []

    async def draw(prompt, *_):
        calls.append(prompt)
        if len(calls) == 2:
            raise RuntimeError("busy")
        return "data:image/jpeg;base64,1", "fal"

    async def wrong(*_):
        return False

    monkeypatch.setattr(images, "_draw_model", draw)
    image, provider = asyncio.run(images.render(outfit(piece("top", "polo", "Polo"), piece("bottom", "trousers", "Pantolon")), "menswear", "calm", None, None, wrong))
    assert (image, provider, len(calls)) == ("data:image/jpeg;base64,1", "fal", 2)
