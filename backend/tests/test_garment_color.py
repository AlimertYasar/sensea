"""Fabric colour: measured where Claude points, and kept in the product shot."""
import asyncio
import base64
import io

from PIL import Image, ImageDraw

from app import images, llm
from app.color_validation.harmony import delta_e
from app.garment_color import match_shot, measure, true_colour

BLUE, NAVY = "#38546A", "#1F3A52"


def _b64(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def _photo(colour=BLUE) -> Image.Image:
    im = Image.new("RGB", (400, 400), "#C9B7B0")
    ImageDraw.Draw(im).rectangle([100, 60, 300, 340], fill=colour)
    return im


def _shot(colour) -> Image.Image:
    im = Image.new("RGB", (400, 400), "#FFFFFF")
    d = ImageDraw.Draw(im)
    d.rectangle([100, 60, 300, 340], fill=colour)
    d.rectangle([220, 120, 260, 130], fill="#FFFFFF")  # white logo
    return im


ON = [{"x": x, "y": y} for x, y in ((400, 300), (600, 300), (500, 500), (400, 700), (600, 700))]


def test_measures_the_fabric_and_survives_one_stray_point():
    assert delta_e(measure(_b64(_photo()), ON), BLUE) < 0.01
    assert delta_e(measure(_b64(_photo()), [*ON[:4], {"x": 20, "y": 20}]), BLUE) < 0.01


def test_no_measurement_for_checks_or_bad_points():
    im = _photo()
    ImageDraw.Draw(im).rectangle([200, 60, 300, 340], fill="#F0F0F0")
    assert measure(_b64(im), ON) is None
    for bad in (None, "x", [], [{"x": 1}], [{"x": 5000, "y": 1}] * 5):
        assert measure(_b64(_photo()), bad) is None


def test_colour_comes_from_the_photo_but_neutrals_and_misses_stay_as_named():
    used = true_colour(NAVY, BLUE)
    assert delta_e(used, BLUE) < delta_e(NAVY, BLUE) and used != NAVY
    assert true_colour("#1C1C1E", "#373735") == "#1C1C1E"  # black under a lamp looks grey
    assert true_colour("#F5F5F3", "#897F77") == "#F5F5F3"  # white in a dim room
    assert true_colour("#C8323C", "#2E6E7E") == "#C8323C"  # the points missed the garment
    assert true_colour(NAVY, None) == NAVY


def test_real_readings_that_went_wrong():
    """Colours from the 2026-12-23 run on real photos (named, measured)."""
    assert true_colour("#2F6F7E", "#6C6D69") == "#2F6F7E"  # petrol check averaged to grey
    hoodie = [true_colour(n, m) for n, m in (("#C8B28F", "#766055"), ("#C8B49A", "#614A3B"), ("#C2AD8E", "#5B463A"))]
    assert all(delta_e(a, b) < 0.06 for a in hoodie for b in hoodie)  # one dim photo, one colour
    assert true_colour("#2E4A62", "#345066") == "#314D63"  # a well-lit photo still counts fully


def test_shot_is_pulled_to_the_colour_and_white_stays_white():
    out = match_shot(_shot("#252E40"), BLUE)
    assert delta_e("#%02X%02X%02X" % out.getpixel((150, 200)), BLUE) < 0.03
    assert out.getpixel((240, 125)) == (255, 255, 255) and out.getpixel((5, 5)) == (255, 255, 255)


def test_good_light_or_patterned_shots_are_left_alone():
    good, white = _shot(BLUE), _shot("#E8E6E0")
    assert match_shot(good, "#3A566C") is good and match_shot(white, "#F5F5F3") is white
    check = _shot("#2E6E7E")
    d = ImageDraw.Draw(check)
    for x in range(100, 300, 40):
        d.rectangle([x, 60, x + 20, 340], fill="#15202E")
    assert match_shot(check, "#8A3030") is check


def test_tag_uses_the_measured_colour(monkeypatch):
    async def answer(**kw):
        return {"is_garment": True, "type": "knit", "name": "Polar", "color_hex": NAVY, "color_name": "Petrol",
                "fabric_points": ON, "warmth": "warm"}, None

    monkeypatch.setattr(llm, "call_tool", answer)
    res = asyncio.run(llm.tag_with_llm(_b64(_photo()), "tr"))
    assert res.color_hex == true_colour(NAVY, measure(_b64(_photo()), ON)) != NAVY


def test_patterned_piece_keeps_the_named_colour(monkeypatch):
    async def answer(**kw):
        return {"is_garment": True, "type": "shirt", "name": "Ekose", "color_hex": NAVY, "color_name": "Petrol",
                "patterned": True, "fabric_points": ON, "warmth": "light"}, None

    monkeypatch.setattr(llm, "call_tool", answer)
    assert asyncio.run(llm.tag_with_llm(_b64(_photo()), "tr")).color_hex == NAVY


def test_shrink_keeps_the_wanted_colour():
    buf = io.BytesIO()
    _shot("#252E40").save(buf, "PNG")
    uri = images._shrink(buf.getvalue(), 200, BLUE)
    im = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1])))
    assert delta_e("#%02X%02X%02X" % im.getpixel((75, 100)), BLUE) < 0.04
