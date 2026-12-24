"""Wardrobe background removal: fal upload, model fallback chain, cutout checks, logging."""
import asyncio
import base64
import io
import json
import logging

import httpx
from fastapi.testclient import TestClient
from PIL import Image

import app.images as images
from app.main import app

client = TestClient(app)


def _photo_b64() -> str:
    im = Image.new("RGB", (120, 150), (180, 170, 160))
    for x in range(40, 80):
        for y in range(40, 110):
            im.putpixel((x, y), (200, 30, 40))
    buf = io.BytesIO()
    im.save(buf, format="JPEG")
    return base64.b64encode(buf.getvalue()).decode()


def _png(mode: str = "cut", size=(100, 100)) -> bytes:
    if mode == "opaque":  # the photo back, no alpha
        im = Image.new("RGB", size, (200, 30, 40))
    elif mode == "solid_alpha":  # alpha channel present but nothing removed
        im = Image.new("RGBA", size, (200, 30, 40, 255))
    elif mode == "empty":
        im = Image.new("RGBA", size, (0, 0, 0, 0))
    elif mode == "black":
        im = Image.new("RGBA", size, (0, 0, 0, 0))
        for x in range(20, 80):
            for y in range(20, 80):
                im.putpixel((x, y), (0, 0, 0, 255))
    else:  # a red garment in the middle, transparent around it
        im = Image.new("RGBA", size, (0, 0, 0, 0))
        for x in range(30, 70):
            for y in range(20, 90):
                im.putpixel((x, y), (200, 30, 40, 255))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _data_uri(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()


class Fal:
    """Fake fal.ai: storage upload + per-model answers. Records every call."""

    def __init__(self, answers: dict):
        self.answers = answers
        self.calls: list[tuple[str, str, dict | None]] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        body = None
        if req.headers.get("content-type", "").startswith("application/json"):
            body = json.loads(req.content or b"{}")
        self.calls.append((req.method, url, body))
        if "storage/auth/token" in url:
            return httpx.Response(200, json={"token": "t", "token_type": "Bearer", "base_url": images.FAL_CDN,
                                             "expires_at": "2099-01-01T00:00:00+00:00"})
        if url.endswith("/files/upload"):
            return httpx.Response(200, json={"access_url": "https://v3.fal.media/files/x/garment.jpg"})
        model = url.split("https://fal.run/", 1)[-1]
        status, payload = self.answers.get(model, (500, {"detail": "unknown model"}))
        return httpx.Response(status, json=payload)

    def models(self) -> list[str]:
        return [u.split("https://fal.run/", 1)[1] for m, u, _ in self.calls if u.startswith("https://fal.run/")]


def _use(monkeypatch, fal: Fal):
    monkeypatch.setattr(images, "FAL_KEY", "test-key")
    monkeypatch.setattr(images, "FAL_BG_MODELS", [FIRST, BIREF, BRIA])
    monkeypatch.setattr(images, "_bg_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(fal)))


FIRST, BIREF, BRIA = "fal-ai/first-model", "fal-ai/birefnet", "fal-ai/bria/background/remove"


def test_default_chain_order():
    assert images.FAL_BG_MODELS == [BIREF, BRIA]


def test_upload_url_is_sent_not_data_uri(monkeypatch):
    fal = Fal({FIRST: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    out = asyncio.run(images.remove_background(_photo_b64()))
    assert out and out.startswith("data:image/png;base64,")
    body = next(b for m, u, b in fal.calls if u.endswith(FIRST))
    assert body["image_url"] == "https://v3.fal.media/files/x/garment.jpg"
    assert body["sync_mode"] is True


def test_422_moves_to_next_model_with_birefnet_options(monkeypatch, caplog):
    fal = Fal({FIRST: (422, {"detail": [{"msg": "image_url must be a URL"}]}),
               BIREF: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    with caplog.at_level(logging.WARNING, logger="sensea.images"):
        out = asyncio.run(images.remove_background(_photo_b64()))
    assert out is not None
    assert fal.models() == [FIRST, BIREF]
    body = next(b for m, u, b in fal.calls if u.endswith(BIREF))
    assert body["model"] == "General Use (Light)" and body["output_format"] == "png" and body["refine_foreground"] is True
    assert "model=fal-ai/first-model" in caplog.text and "status=422" in caplog.text and "must be a URL" in caplog.text


def test_non_transparent_result_is_rejected(monkeypatch):
    fal = Fal({FIRST: (200, {"image": {"url": _data_uri(_png("opaque"))}}),
               BIREF: (200, {"image": {"url": _data_uri(_png("solid_alpha"))}}),
               BRIA: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    out = asyncio.run(images.remove_background(_photo_b64()))
    assert out is not None and fal.models() == [FIRST, BIREF, BRIA]


def test_clean_cutout_rules():
    assert images.clean_cutout(_png("opaque")) is None
    assert images.clean_cutout(_png("solid_alpha")) is None
    assert images.clean_cutout(_png("empty")) is None
    assert images.clean_cutout(_png("black")) is None
    trimmed = Image.open(io.BytesIO(images.clean_cutout(_png())))
    # garment is 40x70 inside 100x100: trimmed to it plus a small margin
    assert 40 < trimmed.width < 52 and 70 < trimmed.height < 82
    assert trimmed.mode == "RGBA"


def test_all_failing_gives_none_and_no_image_data_in_logs(monkeypatch, caplog):
    leaked = _data_uri(_png("opaque"))
    fal = Fal({FIRST: (500, {"detail": "boom", "echo": leaked}),
               BIREF: (200, {"image": {"url": leaked}}),
               BRIA: (422, {"detail": "bad"})})
    _use(monkeypatch, fal)
    photo = _photo_b64()
    with caplog.at_level(logging.WARNING, logger="sensea.images"):
        out = asyncio.run(images.remove_background(photo))
    assert out is None
    assert fal.models() == [FIRST, BIREF, BRIA]
    assert "base64," not in caplog.text
    assert photo[:40] not in caplog.text and leaked[30:70] not in caplog.text
    for m in (FIRST, BIREF, BRIA):
        assert f"model={m}" in caplog.text


def test_tag_reports_cutout_failed(monkeypatch):
    fal = Fal({FIRST: (500, {}), BIREF: (500, {}), BRIA: (500, {})})
    _use(monkeypatch, fal)
    r = client.post("/v1/wardrobe/tag", json={"image_b64": _photo_b64(), "locale": "tr"},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": "cf1"})
    assert r.status_code == 200, r.text
    assert r.json()["cutout"] is None and r.json()["cutout_failed"] is True


def test_tag_without_fal_key_is_not_a_failure():
    r = client.post("/v1/wardrobe/tag", json={"image_b64": _photo_b64(), "locale": "tr"},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": "cf2"})
    assert r.status_code == 200 and r.json()["cutout_failed"] is False


def test_cutout_endpoint_plus_only_and_own_limit(monkeypatch):
    import app.main as m
    fal = Fal({FIRST: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    body = {"image_b64": _photo_b64()}
    assert client.post("/v1/wardrobe/cutout", json=body, headers={"X-Dev-Tier": "premium"}).status_code == 402
    monkeypatch.setitem(m.LIMITS["plus"], "cutout_month", 2)
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "cut-limit"}
    r = client.post("/v1/wardrobe/cutout", json=body, headers=h)
    assert r.status_code == 200 and r.json()["cutout"].startswith("data:image/png") and r.json()["remaining"] == 1
    assert client.post("/v1/wardrobe/cutout", json=body, headers=h).status_code == 200
    r = client.post("/v1/wardrobe/cutout", json=body, headers=h)
    assert r.status_code == 429 and r.json()["detail"] == "CUTOUT_LIMIT"
    # the tagging quota is untouched
    assert asyncio.run(m.usage().left("cut-limit", "cutout_month", 2)) == 0
    assert asyncio.run(m.usage().left("cut-limit", "tag_month", 400)) == 400


def test_cutout_endpoint_reports_failure(monkeypatch):
    fal = Fal({FIRST: (500, {}), BIREF: (500, {}), BRIA: (500, {})})
    _use(monkeypatch, fal)
    r = client.post("/v1/wardrobe/cutout", json={"image_b64": _photo_b64()},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": "cut-fail"})
    assert r.status_code == 200 and r.json() == {"cutout": None, "cutout_failed": True, "already_clear": False, "remaining": 199}


# ---------------------------------------------------------------- white garments on a white backdrop
def _eaten_png() -> bytes:
    """What a failed cut of a white T-shirt looks like: a solid rim, the fabric inside half gone."""
    im = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    im.paste((240, 240, 240, 255), (20, 15, 80, 90))
    im.paste((240, 240, 240, 90), (30, 25, 70, 70))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_a_cut_that_ate_the_fabric_is_refused_only_for_light_pieces():
    assert images.clean_cutout(_eaten_png(), light=True) is None
    assert images.clean_cutout(_eaten_png()) is not None
    assert images.clean_cutout(_png(), light=True) is not None


def test_light_colours():
    assert images.is_light("#FFFFFF") and images.is_light("#EAE4D8")
    assert not images.is_light("#1F2A44") and not images.is_light("#B99B6B")


def test_saved_white_shot_is_cleared_and_a_transparent_one_costs_nothing(monkeypatch):
    fal = Fal({FIRST: (200, {"image": {"url": _data_uri(_eaten_png())}}), BIREF: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "saved-shot"}
    body = {"shot": True, "color_hex": "#F4F1EA", "slot": "bottom"}
    r = client.post("/v1/wardrobe/cutout", json={"image_b64": _data_uri(_png()), **body}, headers=h).json()
    assert r["already_clear"] is True and r["cutout"] is None and r["remaining"] == 200 and fal.calls == []
    r = client.post("/v1/wardrobe/cutout", json={"image_b64": _photo_b64(), **body}, headers=h).json()
    assert r["cutout"].startswith("data:image/png") and r["already_clear"] is False and r["remaining"] == 199
    assert fal.models() == [FIRST, BIREF]  # the eaten cut went on to the next model
    r = client.post("/v1/wardrobe/cutout", json={"image_b64": "x" * 200, **body}, headers=h)
    assert r.status_code == 422
