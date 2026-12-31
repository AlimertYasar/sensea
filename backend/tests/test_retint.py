"""The drawn garment takes the shade of its picture (Dec 2026: light blue jeans came out mid blue in two paid rounds)."""
import asyncio
import base64
import io

import pytest
from PIL import Image, ImageDraw

from app import tryon
from app.color_validation.harmony import delta_e
from app.fabric_photos import fabric_photo
from app.garment_color import _hex
from app.retint import retint
from app.schemas import OutfitItem

WALL, SKIN, NIGHT = (190, 178, 166), (214, 168, 140), (20, 20, 22)
JEANS, JACKET = (109, 126, 145), (106, 89, 57)
ON_JEANS = [{"x": x, "y": y} for x, y in ((430, 600), (560, 600), (430, 700), (570, 750), (420, 800))]
ON_JACKET = [{"x": x, "y": y} for x, y in ((370, 250), (630, 250), (370, 380), (630, 380), (360, 300))]


def model(jeans=JEANS, jacket=JACKET, wall=WALL) -> str:
    im = Image.new("RGB", (768, 1024), wall)
    d = ImageDraw.Draw(im)
    d.ellipse([330, 40, 440, 190], fill=SKIN)
    d.rectangle([240, 200, 528, 480], fill=jacket)
    d.rectangle([340, 200, 428, 480], fill=NIGHT)
    d.rectangle([290, 481, 478, 900], fill=jeans)
    d.rectangle([375, 600, 393, 900], fill=wall)
    d.rectangle([310, 700, 316, 706], fill=(20, 30, 60))  # a dark fold
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def at(uri: str, x: int, y: int) -> str:
    return _hex(Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))).convert("RGB").getpixel((x, y)))


def jeans(points=ON_JEANS, colour="#98A5B0", slot="bottom"):
    return slot, colour, fabric_photo("jeans", colour), points


def jacket(points=ON_JACKET, colour="#5C4628"):
    return "outer", colour, fabric_photo("jacket", colour), points


def test_each_garment_takes_its_own_shade_and_nothing_else_changes():
    before = model()
    after = retint(before, [jacket(), jeans()])
    assert delta_e(at(after, 330, 650), "#98A5B0") < 0.03 and delta_e(at(after, 280, 300), "#5C4628") < 0.03
    for spot in ((380, 100), (385, 300), (100, 500), (384, 800)):  # face, sweater, wall, between the legs
        assert delta_e(at(after, *spot), at(before, *spot)) < 0.012


@pytest.mark.parametrize("why,picture,pieces", [
    ("right already", model(jeans=(152, 165, 176)), [jeans()]),
    ("no points", model(), [jeans(None)]),
    ("points beside it", model(), [jeans([{"x": 50, "y": 50}, {"x": 60, "y": 300}, {"x": 430, "y": 600}])]),
    ("another colour altogether", model(jeans=(150, 40, 40)), [jeans()]),
    ("patterned, shoes or an accessory", model(), [jeans(slot="")]),
    ("black and white are told, not changed", model(), [jeans(colour="#1A1A1A")]),
    ("runs into the wall", model(jeans=(120, 135, 160), wall=(125, 140, 165)), [jeans()]),
    ("runs into another garment", model(jacket=JEANS), [jacket(), jeans()]),
    ("like skin", model(jeans=(196, 160, 120)), [jeans(colour="#A8835C")]),
    ("grey can't be told from the wall", model(jeans=(120, 120, 120)), [jeans(colour="#A0A0A0")]),
])
def test_left_as_drawn(why, picture, pieces):
    assert retint(picture, pieces) == picture, why


def test_the_outfit_photo_is_settled_after_the_comparison(monkeypatch):
    look = [OutfitItem(slot=s, type=t, name=t, color_hex=c, color_name="x") for s, t, c in
            (("bottom", "jeans", "#98A5B0"), ("outer", "jacket", "#5C4628"))]
    photos, drawn = [fabric_photo(i.type, i.color_hex) for i in look], model()

    async def draw(*_):
        return drawn

    async def check(_, image, pieces, locale):
        spots = {"jeans": ON_JEANS, "jacket": ON_JACKET}
        return {"pieces": [{"type": p.type, "verdict": "ok", "broken": "none", "problem": "", "note": "", "points": spots[p.type]}
                           for p in pieces], "body": "", "tuck": ""}
    monkeypatch.setattr(tryon, "_draw", draw)
    image, count = asyncio.run(tryon.outfit_photo(look, photos, "menswear", "tr", None, check))
    assert count == 1 and delta_e(at(image, 330, 650), "#98A5B0") < 0.03 and delta_e(at(image, 280, 300), "#5C4628") < 0.03
