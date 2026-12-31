"""The realistic photo shows the very pieces of the pieces view (Alimert, 31 Dec 2026: light blue jeans came out grey, a black
sweater charcoal, white-and-olive shoes all olive, and "Çelik kol saati" had a leather strap)."""
import asyncio
import base64
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import images, llm, main, tryon
from app.catalog import GARMENTS
from app.fabric_photos import LAYERS, fabric_photo
from app.schemas import OutfitItem
from tests.test_api import _outfit

PLUS = {"X-Dev-Tier": "plus", "X-Install-Id": "outfit-photo"}

client = TestClient(main.app)
APP_LAYERS = Path(__file__).resolve().parents[2] / "mobile/assets/garments"


def item(slot, gtype, hx, own=None):
    return OutfitItem(slot=slot, type=gtype, name=gtype, color_hex=hx, color_name="x", wardrobe_id=own)


def opened(uri):
    return Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))).convert("RGB")


LOOK = [item("outer", "jacket", "#5C4A28", "w1"), item("top", "cable_knit", "#1E1E22", "w2"), item("bottom", "jeans", "#98A5B0", "w3"),
        item("shoes", "sneakers", "#5D6146", "w4"), item("accessory", "steel_watch", "#B8BCC6")]
PHOTOS = [fabric_photo(i.type, i.color_hex) for i in LOOK]


@pytest.fixture
def fal(monkeypatch):
    """Every drawing asked: (model, prompt, reference pictures)."""
    asked = []

    async def draw(_client, model, prompt, uris):
        asked.append((model, prompt, uris))
        return f"data:image/jpeg;base64,{len(asked)}"
    monkeypatch.setattr(tryon, "_draw", draw)
    return asked


def report(pieces, **faults):
    return {"pieces": [{"type": p.type, "verdict": "wrong" if p.type in faults else "ok", "broken": faults.get(p.type, "none"),
                        "problem": f"wrong {p.type}" if p.type in faults else "", "note": ""} for p in pieces], "body": "", "tuck": ""}


# ---------------------------------------------------------------- the app's fabric photo, made on the server
def test_the_server_has_the_same_garment_photos_as_the_app():
    names = {f.name for f in APP_LAYERS.glob("*.webp")}
    assert names == {f.name for f in LAYERS.glob("*.webp")}, "run evals.build_garments' to_server()"
    assert not [n for n in names if (APP_LAYERS / n).read_bytes() != (LAYERS / n).read_bytes()]
    assert not [t for t in GARMENTS if f"{t}-cloth.webp" not in names]


def test_the_fabric_photo_has_the_colour_and_the_pattern():
    red, blue = opened(fabric_photo("tshirt", "#B02020")), opened(fabric_photo("tshirt", "#2040B0"))
    assert red.getpixel((2, 2)) == (255, 255, 255)
    r, b = red.getpixel((320, 330)), blue.getpixel((320, 330))
    assert r[0] > 2 * r[2] and b[2] > 2 * b[0]
    assert fabric_photo("shirt", "#FFFFFF", "pinstripe") != fabric_photo("shirt", "#FFFFFF")
    assert fabric_photo("../../x", "#FFFFFF") == fabric_photo("tshirt", "#FFFFFF")


# ---------------------------------------------------------------- drawing
def test_every_piece_is_drawn_from_its_picture(fal):
    _, drawn = asyncio.run(tryon.outfit_photo(LOOK, PHOTOS, "menswear", "tr"))
    (model, prompt, uris), = fal
    assert drawn == 1 and model == tryon.LOOK_MODELS[0] and len(uris) == 4  # five pieces, two of them side by side
    assert "a young adult man" in prompt and "image 1 in the garments" not in prompt and "tank top" not in prompt
    assert "black cable knit" in prompt and "not charcoal" in prompt and "#98A5B0" in prompt and "steel watch" in prompt
    assert "same logos and lettering" in prompt and "No text, no logos" not in prompt
    assert "jacket is worn open over the black cable knit" in prompt


def test_their_own_pieces_are_described_from_the_picture_and_suggested_ones_are_known(fal):
    async def describe(photos, pieces):
        assert [p.type for p in pieces] == ["jacket", "cable_knit", "jeans", "sneakers"] and photos == PHOTOS[:4]
        return ["wool", "cables", "faded thighs", "white swoosh and toe"], ["full_opening", "closed", "", ""]
    asyncio.run(tryon.outfit_photo(LOOK, PHOTOS, "menswear", "tr", describe))
    prompt = fal[0][1]
    assert "khaki sneakers, main colour #5D6146 (white swoosh and toe)" in prompt and "(faded thighs)" in prompt
    assert "stainless-steel link bracelet" in prompt


def test_a_piece_that_came_out_different_is_drawn_once_more(fal):
    async def check(photos, image, pieces, locale):
        return report(pieces, jeans="colour") if image.endswith("1") else report(pieces)
    image, drawn = asyncio.run(tryon.outfit_photo(LOOK, PHOTOS, "menswear", "tr", None, check))
    assert drawn == 2 and image.endswith("2") and fal[1][0] == tryon.LOOK_MODELS[1] and "wrong jeans" in fal[1][1]


@pytest.mark.parametrize("right,drawings", [(True, 1), (False, 2), (None, 1)])
def test_a_cardigan_with_short_sleeves_is_drawn_once_more(fal, right, drawings):
    look = [item("outer", "cardigan", "#46454F"), item("top", "polo", "#FFFFFF"), item("bottom", "trousers", "#222222")]

    async def check(photos, image, pieces, locale):
        return report(pieces)

    async def sleeves(image, garment, want):
        assert (garment, want) == ("cardigan", "long")
        if right is None:
            raise RuntimeError("busy")
        return right
    asyncio.run(tryon.outfit_photo(look, [fabric_photo(i.type, i.color_hex) for i in look], "menswear", "tr", None, check, sleeves))
    assert len(fal) == drawings and ("no bare forearms" in fal[-1][1]) is (drawings == 2)


def test_whose_sleeves_are_seen():
    cardigan, polo = item("outer", "cardigan", "#46454F"), item("top", "polo", "#FFFFFF")
    assert tryon.arms_seen([polo, cardigan]) == (1, "long") and tryon.arms_seen([polo]) == (0, "short")
    assert tryon.arms_seen([item("outer", "gilet", "#46454F"), polo]) == (1, "short")
    assert tryon.arms_seen([item("outer", "cardigan", "#46454F", "w1"), polo]) is None


def test_a_broken_body_is_never_sent(fal):
    async def check(photos, image, pieces, locale):
        return {**report(pieces), "body": "three arms"}
    with pytest.raises(RuntimeError):
        asyncio.run(tryon.outfit_photo(LOOK, PHOTOS, "menswear", "tr", None, check))


@pytest.mark.parametrize("slots", [["top", "bottom"], ["top", "outer", "bottom", "shoes", "accessory", "accessory", "accessory"],
                                   ["one_piece", "outer", "shoes", "accessory", "accessory", "accessory", "accessory"], ["one_piece"]])
def test_no_piece_is_lost_and_four_pictures_are_the_most(slots):
    kinds = {"top": "tshirt", "bottom": "jeans", "outer": "coat", "shoes": "boots", "accessory": "cap", "one_piece": "dress"}
    ps = [tryon.TryOnPiece(id=str(n), slot=s, type=kinds[s], color_hex="#222222", image_b64="x" * 100) for n, s in enumerate(slots)]
    groups = tryon._groups(ps, photos=4)
    assert sorted(n for g in groups for n in g) == list(range(len(ps))) and len(groups) <= 4


# ---------------------------------------------------------------- the request
def test_the_model_is_drawn_from_what_the_app_shows(monkeypatch):
    o, got = _outfit(), {}
    o["items"][0]["wardrobe_id"] = "w1"
    png = io.BytesIO()
    Image.new("RGBA", (300, 400), (0, 0, 0, 0)).save(png, "PNG")

    async def render(outfit, fit, dominant, locale, shots, *_):
        got["shots"] = shots
        return "data:image/jpeg;base64,x", "fal", 2
    monkeypatch.setattr(main.images, "render", render)
    r = client.post("/v1/render", headers=PLUS, json={"outfit": o, "fit": "menswear", "pieces": True, "piece_indexes": [1],
                    "refs": [{"wardrobe_id": "w1", "image_b64": base64.b64encode(png.getvalue()).decode()}]}).json()
    assert r["pieces"][0] is None and all(r["pieces"][1:]) and got["shots"][1:] == r["pieces"][1:]
    assert opened(got["shots"][0]).getpixel((9, 9)) == (255, 255, 255)  # the see-through part is white, not black


# ---------------------------------------------------------------- Alimert's trial, 31 Dec 2026: a giant watch on the floor, a reddish jacket
def test_the_watch_goes_on_the_wrist_and_never_shares_with_the_shoes(fal):
    asyncio.run(tryon.outfit_photo(LOOK, PHOTOS, "menswear", "tr"))
    prompt = fal[0][1]
    assert "strapped around one wrist at its real, natural size" in prompt
    assert "Image 4: the khaki sneakers" in prompt and "Right half of image 3: the stone grey steel watch" in prompt
    assert "the olive brown jacket, main colour #5C4A28, a yellowish olive-toned brown, not reddish and not chocolate" in prompt
    assert "dark brown" not in prompt and "#98A5B0, a pale light wash" in prompt


@pytest.mark.parametrize("answer,drawings", [(False, 2), (True, 1)])
def test_a_watch_lying_on_the_floor_is_drawn_once_more(fal, answer, drawings):
    async def check(photos, image, pieces, locale):
        return report(pieces)

    async def worn(image, accessory, where):
        assert (accessory, where) == ("steel watch", "strapped around one wrist")
        return answer or image.endswith(",2")
    image, drawn = asyncio.run(tryon.outfit_photo(LOOK, PHOTOS, "menswear", "tr", None, check, None, worn))
    assert drawn == drawings and image.endswith(f",{drawings}")
    if drawn == 2:
        assert "not placed on the floor" in fal[1][1]


@pytest.mark.parametrize("said,fine", [({"loose_object": True, "place": "on_person"}, False), ({"loose_object": False, "place": "apart"}, False),
                                       ({"loose_object": False, "place": "not_visible"}, True), ({"loose_object": False, "place": "on_person"}, True)])
def test_where_the_accessory_is(monkeypatch, said, fine):
    async def call(**_):
        return said, {}
    monkeypatch.setattr(llm, "call_tool", call)
    assert asyncio.run(llm.check_worn("data:image/jpeg;base64,AA", "steel watch", "strapped around one wrist")) is fine


def test_every_accessory_has_its_place():
    assert not [t for t, slot in GARMENTS.items() if slot == "accessory" and tryon.worn_at(t) == "on the body"]


def test_a_jacket_may_hang_open_though_its_photo_is_zipped():
    zipped = {"front_photo": "closed", "front_drawn": "full_opening"}
    assert not llm._opened(zipped, "outer") and llm._opened(zipped, "mid")
    assert llm._opened({**zipped, "front_photo": "half_zip"}, "outer")


# ---------------------------------------------------------------- "sadece renk benzemiş, model aynı değil" (Alimert, 31 Dec 2026)
SAME = {"collar": "shirt", "hem": "band", "fastening": "zip", "length": "hip"}


@pytest.mark.parametrize("drawn,must_have", [
    ({}, ""),
    ({"collar": "unclear", "hem": "unclear"}, ""),
    ({"collar": "stand"}, ""),  # a folded collar is easily read as a standing one
    ({"length": "waist"}, ""),
    ({"hem": "straight"}, ""),  # one small doubt doesn't pay for a second drawing
    ({"collar": "hood"}, "a turned-down shirt collar"),
    ({"length": "knee"}, "a hem at the hips"),
    ({"hem": "straight", "fastening": "buttons"}, "a gathered or ribbed band at the hem, a zip"),
])
def test_what_makes_it_another_model(monkeypatch, drawn, must_have):
    async def call(**_):
        return {f"{k}_photo": v for k, v in SAME.items()} | {f"{k}_drawn": v for k, v in {**SAME, **drawn}.items()}, {}
    monkeypatch.setattr(llm, "call_tool", call)
    assert asyncio.run(llm.check_build(PHOTOS[0], PHOTOS[0], "jacket")) == must_have


@pytest.mark.parametrize("answer,drawings", [("a turned-down shirt collar", 2), ("", 1), (None, 1)])
def test_a_jacket_of_another_make_is_drawn_once_more(fal, answer, drawings):
    async def check(photos, image, pieces, locale):
        return report(pieces)

    async def build(photo, image, garment):
        assert (photo, garment) == (PHOTOS[0], "jacket")  # its own picture, and only what is worn on top
        if answer is None:
            raise RuntimeError("busy")
        return "" if image.endswith(",2") else answer
    image, drawn = asyncio.run(tryon.outfit_photo(LOOK, PHOTOS, "menswear", "tr", None, check, None, None, build))
    assert drawn == drawings and image.endswith(f",{drawings}")
    if drawn == 2:
        assert "as in its photo it must have a turned-down shirt collar" in fal[1][1]


@pytest.mark.parametrize("broken,verdict,drawings", [("cut", "wrong", 2), ("detail", "wrong", 2), ("cut", "minor", 1)])
def test_a_cut_that_makes_it_another_garment_counts(fal, broken, verdict, drawings):
    async def check(photos, image, pieces, locale):
        r = report(pieces)
        if image.endswith(",1"):
            r["pieces"][0].update(verdict=verdict, broken=broken, problem="much shorter")
        return r
    assert asyncio.run(tryon.outfit_photo(LOOK, PHOTOS, "menswear", "tr", None, check))[1] == drawings
