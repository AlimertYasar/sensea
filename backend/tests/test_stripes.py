"""Straight stripes measured on the drawn shot, old striped pieces, and the count of "try again"."""
import asyncio
import base64
import io
import math

import pytest
from PIL import Image, ImageDraw

from app import images, llm, stripes


def _uri(im):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _sweater(wave=0.0, only=None, slope=0.0, size=768, upright=False, stripe=(245, 245, 240)):
    """A navy body with white stripes; `wave` is the height of the wave as a part of the picture's width."""
    im = Image.new("RGB", (size, size), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([size * .2, size * .1, size * .8, size * .9], fill=(22, 26, 48))
    for n in range(6):
        for x in range(int(size * .2), int(size * .8)):
            bend = wave if only is None or n == only else 0
            y = size * (.35 + n * .08) + bend * size * math.sin(x / size * 20) + slope * (x - size / 2)
            d.line([x, y, x, y + size * .03], fill=stripe)
    return _uri(im.rotate(90) if upright else im)


@pytest.mark.parametrize("kw,wavy", [({}, False), ({"slope": .05}, False), ({"upright": True}, False), ({"size": 1024}, False),
                                     ({"wave": .008}, True), ({"wave": .012, "only": 3}, True), ({"wave": .012, "upright": True}, True)])
def test_a_wave_is_measured_even_when_only_one_stripe_has_it(kw, wavy):
    assert (stripes.worst_bend(_sweater(**kw)) > stripes.WAVY) is wavy


def test_what_cannot_be_measured_is_left_to_the_reading():
    assert stripes.worst_bend(_sweater(stripe=(22, 26, 48))) is None  # plain
    assert stripes.worst_bend(_uri(Image.new("RGB", (300, 300), "white"))) is None


@pytest.mark.parametrize("details,wave,verdict", [("stripes; lines straight", .012, "lines"), ("stripes; lines straight", 0, "ok"),
                                                  ("waves; lines curved by design", .012, "ok"), ("stripes", .012, "ok")])
def test_a_measured_wave_counts_when_every_reading_missed_it(monkeypatch, details, wave, verdict):
    async def fake(**kw):
        if kw["tool"]["name"] == "read_stripes":
            return {"seen": "", "course": "straight", "ends": "whole"}, None
        return {"problem": "none", "lines": "kept", "broken": "none", "verdict": "ok"}, None

    monkeypatch.setattr(llm, "call_tool", fake)
    shot = _sweater(wave, only=3)
    assert asyncio.run(llm.check_product(shot, shot, "half zip", "navy", details))[0] == verdict


@pytest.mark.parametrize("details,answer,want", [
    ("white stripes", None, "white stripes; lines straight"), ("red plaid", None, "red plaid; lines straight"),
    ("wavy white stripes", ("few", "with_fabric"), "white stripes; lines straight"),
    ("wavy stripes", ("many", "own_shape"), "wavy stripes; lines curved by design"),
    ("stripes; lines straight", None, "stripes; lines straight"), ("small logo", None, "small logo"), (None, None, None)])
def test_an_old_striped_piece_gets_its_line_note(monkeypatch, details, answer, want):
    async def fake(**kw):
        assert answer, "no question needed"
        return {"seen": "", "waves": answer[0], "bends": answer[1]}, None

    monkeypatch.setattr(llm, "call_tool", fake)
    assert asyncio.run(llm.read_old_lines(_sweater(), details)) == want


def test_the_straightest_shot_is_given_when_none_is_right(monkeypatch):
    drawn = iter([_sweater(.012), _sweater(.006), _sweater(.02)])
    kept = []

    async def upload(*a):
        return "https://x/y"

    async def one(*a):
        return next(drawn)

    async def check(*a):
        return "lines", "wavy"

    monkeypatch.setattr(images, "FAL_KEY", "k")
    monkeypatch.setattr(images, "FAL_PRODUCT_MODELS", ["a", "b"])
    monkeypatch.setattr(images, "_fal_upload", upload)
    monkeypatch.setattr(images, "_one_product", one)
    monkeypatch.setattr(images, "_shrink", lambda shot, *a: kept.append(shot) or shot)
    assert asyncio.run(images.product_photo(_sweater(), "knit", "#111827", "navy", "stripes; lines straight", "top", check))[0] == kept[1]


@pytest.mark.parametrize("again", [True, False])
def test_try_again_is_counted(monkeypatch, again):
    from fastapi.testclient import TestClient
    from app import main as m
    counted = []

    async def count(name, tier, n=1):
        counted.append(name)

    async def shot(*a):
        return "data:image/png;base64,AA"

    monkeypatch.setenv("SENSEA_DEV_TIERS", "1")
    monkeypatch.setattr(m, "_count", count)
    monkeypatch.setattr(m, "_make_product", shot)
    monkeypatch.setattr(m, "_product_on", lambda: True)
    body = {"image_b64": _sweater(size=300), "type": "knit", "color_hex": "#1F2A44", "color_name": "Lacivert", "details": "logo", "again": again}
    r = TestClient(m.app).post("/v1/wardrobe/product", json=body, headers={"X-Dev-Tier": "plus", "X-Install-Id": f"again-{again}"})
    assert r.status_code == 200 and ("product_again" in counted) is again
