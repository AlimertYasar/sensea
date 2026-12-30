"""Wardrobe photo -> shop product shot: model cascade, fidelity check, monthly limit, fallbacks, logging."""
import asyncio
import base64
import io
import logging

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.images as images
import app.main as m
from app.main import app
from app.schemas import TagResponse
from tests.test_cutout import FIRST, Fal, _data_uri, _photo_b64, _png

client = TestClient(app)
CHEAP, STRONG, THIRD = "fal-ai/flux-2/turbo/edit", "fal-ai/nano-banana/edit", "fal-ai/flux-2/edit"


def _jpeg_uri(colour=(30, 60, 160)) -> str:
    im = Image.new("RGB", (200, 200), (255, 255, 255))
    for x in range(50, 150):
        for y in range(40, 170):
            im.putpixel((x, y), colour)
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


SHOT = {"images": [{"url": _jpeg_uri()}], "has_nsfw_concepts": [False]}


PHOTO = _jpeg_uri()


class Check:
    """Fake Claude fidelity check: answers verdicts in order and records what it saw."""

    def __init__(self, *verdicts):
        self.verdicts = list(verdicts)
        self.calls = []

    async def __call__(self, original, shot, garment, colour, details):
        self.calls.append((original[:30], shot[:30], garment, colour, details))
        return self.verdicts.pop(0), "extra logo on the sleeve"


def _use(monkeypatch, fal: Fal, models=(CHEAP, STRONG, THIRD)):
    monkeypatch.setattr(images, "FAL_KEY", "test-key")
    monkeypatch.setattr(images, "FAL_PRODUCT_MODELS", list(models))
    monkeypatch.setattr(images, "FAL_BG_MODELS", [FIRST])
    mk = lambda: httpx.AsyncClient(transport=httpx.MockTransport(fal))  # noqa: E731
    monkeypatch.setattr(images, "_product_client", mk)
    monkeypatch.setattr(images, "_bg_client", mk)


def _run(check, **kw):
    return asyncio.run(images.product_photo("data:image/jpeg;base64," + _photo_b64(), "sweatshirt", "#1F2A44",
                                            "navy", kw.get("details", "white NASA logo on the chest"), "top", check))


def test_prompt_is_english_and_built_from_the_tag():
    p = images.product_prompt("sweatshirt", "#1F2A44", "Navy", "white NASA logo on the chest", "top")
    assert "exact same sweatshirt" in p and "navy (#1F2A44)" in p and "NASA logo" in p
    assert "Remove any person, face, hands, hanger" in p and "spread out to the sides" in p
    assert images.PACKSHOT_STYLE in p and images.PACKSHOT_STYLE in images.piece_prompt("tshirt", "#FFFFFF", "unisex")
    pants = images.product_prompt("trousers", "#111111", "black", None, "bottom").lower()
    assert "sleeve" not in pants.replace("do not add a top, sleeves", "") and "waistband" in pants
    assert "do not add a top, sleeves" in pants and "remove any belt" in pants
    shoe = images.product_prompt("sneakers", "#FFFFFF", "white", None, "shoes")
    assert "side profile" in shoe and "sleeves" not in shoe


def test_first_model_ok_uses_url_square_and_sync_mode(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT)})
    _use(monkeypatch, fal)
    shot, idx = _run(Check("ok"))
    assert shot.startswith("data:image/jpeg;base64,") and idx == 0
    body = next(b for _, u, b in fal.calls if u.endswith(CHEAP))
    assert body["image_urls"] == ["https://v3.fal.media/files/x/garment.jpg"]
    assert body["image_size"] == {"width": 1024, "height": 1024} and body["sync_mode"] is True
    assert fal.models() == [CHEAP]


def test_first_model_error_moves_to_second(monkeypatch, caplog):
    fal = Fal({CHEAP: (500, {"detail": "overloaded"}), STRONG: (200, SHOT)})
    _use(monkeypatch, fal)
    with caplog.at_level(logging.WARNING, logger="sensea.images"):
        shot, idx = _run(Check("minor"))
    assert shot and idx == 1 and fal.models() == [CHEAP, STRONG]
    body = next(b for _, u, b in fal.calls if u.endswith(STRONG))
    assert body["aspect_ratio"] == "1:1" and body["sync_mode"] is True
    assert "model=fal-ai/flux-2/turbo/edit" in caplog.text and "status=500" in caplog.text and "overloaded" in caplog.text


def test_wrong_goes_to_next_model_then_one_more_try_with_the_reason(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT), THIRD: (200, SHOT)})
    _use(monkeypatch, fal)
    check = Check("wrong", "wrong", "ok")
    shot, idx = _run(check)
    assert shot and idx == 1
    assert fal.models() == [CHEAP, STRONG, STRONG]  # the third model is never tried, the cheap one never twice
    prompts = [b["prompt"] for _, u, b in fal.calls if u.endswith((CHEAP, STRONG))]
    assert "rejected" not in prompts[0] and all("extra logo on the sleeve" in p for p in prompts[1:])
    assert check.calls[0][2] == "sweatshirt" and "NASA" in check.calls[0][4]


def test_three_wrong_shots_give_up(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT)})
    _use(monkeypatch, fal)
    check = Check("wrong", "wrong", "wrong", "ok")
    assert _run(check) == (None, None) and len(check.calls) == 3


def test_check_and_retry_never_hear_about_the_belt_we_took_off(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT)})
    _use(monkeypatch, fal)
    seen = []

    async def check(original, shot, garment, colour, details):
        seen.append(details)
        return ("wrong", "Image 2 lacks the belt with buckle; legs are wider") if len(seen) == 1 else ("ok", "")

    shot, idx = asyncio.run(images.product_photo(PHOTO, "trousers", "#111111", "black",
                                                 "belt loops, fabric belt with metal buckle, brown patch at the back, slim legs",
                                                 "bottom", check))
    assert shot and idx == 1 and seen == ["belt loops, slim legs"] * 2
    retry = [b["prompt"] for _, u, b in fal.calls if u.endswith(STRONG)][0]
    assert "rejected: legs are wider" in retry and "lacks the belt" not in retry


@pytest.mark.parametrize("broken,verdict", [("belt_left_out", "minor"), ("none", "minor"), ("print_or_logo_invented", "wrong")])
def test_a_missing_belt_is_never_a_reason_to_reject(monkeypatch, broken, verdict):
    from app import llm

    async def answer(**kw):
        return {"problem": "no belt", "broken": broken, "verdict": "wrong"}, None

    monkeypatch.setattr(llm, "call_tool", answer)
    assert asyncio.run(llm.check_product(PHOTO, PHOTO, "trousers", "black"))[0] == verdict


def test_worn_belt_is_not_listed_as_a_detail_to_keep():
    d = "Plain black fabric, high waist with belt loops, a fabric belt with buckle, tapered leg."
    p = images.product_prompt("trousers", "#111111", "black", d, "bottom")
    assert "Details to keep: Plain black fabric, high waist with belt loops, tapered leg." in p
    assert images._bottom_notes("Düz kesim, kemer kayışı görünüyor") == "Düz kesim"
    assert "leather belt" in images.product_prompt("coat", "#111111", "black", "leather belt", "outer")


def test_wrong_then_ok_on_fallback(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT)})
    _use(monkeypatch, fal)
    shot, idx = _run(Check("wrong", "ok"))
    assert shot and idx == 1


def test_check_error_gives_no_photo(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT)})
    _use(monkeypatch, fal)

    async def broken(*a):
        raise RuntimeError("api down")

    assert _run(broken) == (None, None)


def test_no_image_data_in_logs(monkeypatch, caplog):
    leaked = _jpeg_uri()
    fal = Fal({CHEAP: (500, {"detail": "boom", "echo": leaked}), STRONG: (422, {"detail": "bad", "img": leaked})})
    _use(monkeypatch, fal)
    photo = _photo_b64()
    with caplog.at_level(logging.DEBUG):
        out = asyncio.run(images.product_photo(photo, "tshirt", "#C8323C", "red", None, "top", Check()))
    assert out == (None, None)
    assert "base64," not in caplog.text and photo[:40] not in caplog.text and leaked[30:70] not in caplog.text


# ---------------------------------------------------------------- endpoints
@pytest.fixture
def on(monkeypatch):
    """Product shots switched on, with a fake tagger and a fake check."""
    monkeypatch.setattr(m, "_product_on", lambda: True)
    monkeypatch.setattr(m, "llm_enabled", lambda: True)

    async def fake_tag(image_b64, locale, all_types=False):
        return TagResponse(slot="top", type="sweatshirt", name="Lacivert sweatshirt", color_hex="#1F2A44",
                           color_name="lacivert", details="white logo on the chest")

    monkeypatch.setattr(m, "tag_with_llm", fake_tag)
    state = {"check": Check(*["ok"] * 20)}
    monkeypatch.setattr(m, "check_product", lambda *a: state["check"](*a))
    return state


def _tag(install: str, **extra):
    return client.post("/v1/wardrobe/tag", json={"image_b64": _photo_b64(), "locale": "tr", **extra},
                       headers={"X-Dev-Tier": "plus", "X-Install-Id": install})


def test_tag_returns_product_image_and_cutout_equals_it(monkeypatch, on):
    fal = Fal({CHEAP: (200, SHOT), FIRST: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    r = _tag("prod-1")
    assert r.status_code == 200, r.text
    js = r.json()
    assert js["product_image"] and js["cutout"] == js["product_image"] and js["product_failed"] is False
    assert js["product_remaining"] == 59 and js["details"] == "white logo on the chest"
    # tagged first, then the product shot (its prompt carries the tag), then the white backdrop made transparent
    body = next(b for _, u, b in fal.calls if u.endswith(CHEAP))
    assert "white logo on the chest" in body["prompt"] and "lacivert" in body["prompt"]
    assert fal.models() == [CHEAP, FIRST]


def test_white_piece_gets_a_transparent_backdrop_too(monkeypatch, on):
    async def white(image_b64, locale, all_types=False):
        return TagResponse(slot="bottom", type="jeans", name="Beyaz pantolon", color_hex="#F4F1EA", color_name="beyaz")

    monkeypatch.setattr(m, "tag_with_llm", white)
    fal = Fal({CHEAP: (200, SHOT), FIRST: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    assert _tag("prod-white").json()["product_image"].startswith("data:image/png")
    fal.answers[FIRST] = (500, {})  # no clean cut: the shot on white stays
    assert _tag("prod-white").json()["product_image"].startswith("data:image/jpeg")


def test_failed_product_falls_back_to_background_removal_and_is_given_back(monkeypatch, on, caplog):
    on["check"] = Check("wrong", "wrong", "wrong")
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT), FIRST: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    with caplog.at_level(logging.WARNING):
        r = _tag("prod-2")
    js = r.json()
    assert js["product_image"] is None and js["product_failed"] is True
    assert js["cutout"].startswith("data:image/png") and fal.models() == [CHEAP, STRONG, STRONG, FIRST]
    assert js["product_remaining"] == 60  # a failed shot does not count
    assert asyncio.run(m.usage().used("prod-2", "product_month")) == 0
    assert "falling back to background removal" in caplog.text


def test_limit_reached_tagging_still_works_without_product(monkeypatch, on):
    fal = Fal({CHEAP: (200, SHOT), FIRST: (200, {"image": {"url": _data_uri(_png())}})})
    _use(monkeypatch, fal)
    monkeypatch.setitem(m.LIMITS["plus"], "product_month", 1)
    assert _tag("prod-3").json()["product_image"]
    r = _tag("prod-3")
    assert r.status_code == 200
    js = r.json()
    assert js["type"] == "sweatshirt" and js["product_image"] is None and js["product_limit"] is True
    assert js["product_failed"] is False and js["product_remaining"] == 0
    assert js["cutout"].startswith("data:image/png")  # background removal as before
    assert asyncio.run(m.usage().used("prod-3", "tag_month")) == 2


def test_product_counts_are_kept_for_admin(monkeypatch, on):
    on["check"] = Check("wrong", "ok")
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT), FIRST: (500, {})})
    _use(monkeypatch, fal)
    before = {r["name"]: r["count"] for r in asyncio.run(m.usage().event_stats(1)) if r["name"].startswith("product_")}
    r = _tag("prod-4")
    assert r.json()["product_image"].startswith("data:image/jpeg")  # backdrop removal failed: the white shot stays
    after = {r["name"]: r["count"] for r in asyncio.run(m.usage().event_stats(1)) if r["name"].startswith("product_")}
    assert after.get("product_fallback", 0) == before.get("product_fallback", 0) + 1


def test_product_endpoint_plus_only_limit_and_no_charge_on_failure(monkeypatch, on):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (500, {}), FIRST: (500, {})})
    _use(monkeypatch, fal)
    body = {"image_b64": _photo_b64(), "type": "sweatshirt", "color_hex": "#1F2A44", "color_name": "lacivert"}
    assert client.post("/v1/wardrobe/product", json=body, headers={"X-Dev-Tier": "premium"}).status_code == 402
    monkeypatch.setitem(m.LIMITS["plus"], "product_month", 2)
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "prod-5"}
    r = client.post("/v1/wardrobe/product", json=body, headers=h)
    assert r.status_code == 200 and r.json()["product_image"] and r.json()["remaining"] == 1
    on["check"] = Check("wrong")
    r = client.post("/v1/wardrobe/product", json=body, headers=h)
    assert r.json()["product_failed"] is True and r.json()["remaining"] == 1  # given back
    on["check"] = Check("ok")
    assert client.post("/v1/wardrobe/product", json=body, headers=h).json()["remaining"] == 0
    r = client.post("/v1/wardrobe/product", json=body, headers=h)
    assert r.status_code == 429 and r.json()["detail"] == "PRODUCT_LIMIT"
    assert asyncio.run(m.usage().used("prod-5", "tag_month")) == 0  # tagging quota untouched


def test_me_reports_products_left():
    r = client.get("/v1/me", headers={"X-Dev-Tier": "plus", "X-Install-Id": "prod-me"})
    assert r.json()["products_left"] == 60


def test_without_keys_tag_behaves_as_before():
    r = _tag("prod-6")
    js = r.json()
    assert r.status_code == 200 and js["product_image"] is None and js["product_failed"] is False
    assert js["product_limit"] is False and js["cutout_failed"] is False


# ---------------------------------------------------------------- fallback model, daily cap, bought packs
BODY = {"image_b64": _photo_b64(), "type": "sweatshirt", "color_hex": "#1F2A44", "color_name": "lacivert"}


def test_default_models_are_flash_then_flux2_edit():
    assert images.FAL_PRODUCT_MODELS[:2] == ["fal-ai/flux-2/flash/edit", "fal-ai/flux-2/edit"]


def test_daily_attempt_cap_counts_failed_shots_too(monkeypatch, on):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (500, {}), FIRST: (500, {})})
    _use(monkeypatch, fal)
    monkeypatch.setitem(m.LIMITS["plus"], "product_day", 2)
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "prod-day"}
    on["check"] = Check("wrong")
    assert client.post("/v1/wardrobe/product", json=BODY, headers=h).json()["product_failed"] is True
    on["check"] = Check("ok")
    assert client.post("/v1/wardrobe/product", json=BODY, headers=h).json()["product_image"]
    r = client.post("/v1/wardrobe/product", json=BODY, headers=h)
    assert r.status_code == 429 and r.json()["detail"] == "PRODUCT_DAILY_LIMIT"
    assert asyncio.run(m.usage().used("prod-day", "product_month")) == 1  # the failed one was given back
    # tagging keeps working and says why there is no product shot
    js = _tag("prod-day").json()
    assert js["product_daily_limit"] is True and js["product_limit"] is False and js["product_image"] is None


def test_credits_are_used_after_the_month_and_refunded_on_failure(monkeypatch, on):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (500, {}), FIRST: (500, {})})
    _use(monkeypatch, fal)
    monkeypatch.setitem(m.LIMITS["plus"], "product_month", 1)
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "prod-cr"}
    assert asyncio.run(m.usage().add_credits("prod-cr", "tx-cr-1", "sensea_products_30", 2))
    r = client.post("/v1/wardrobe/product", json=BODY, headers=h).json()
    assert r["remaining"] == 0 and r["credits"] == 2  # monthly shot first
    on["check"] = Check("wrong")
    r = client.post("/v1/wardrobe/product", json=BODY, headers=h).json()
    assert r["product_failed"] is True and r["credits"] == 2  # a failed shot gives the credit back
    on["check"] = Check("ok", "ok")
    assert client.post("/v1/wardrobe/product", json=BODY, headers=h).json()["credits"] == 1
    assert client.post("/v1/wardrobe/product", json=BODY, headers=h).json()["credits"] == 0
    r = client.post("/v1/wardrobe/product", json=BODY, headers=h)
    assert r.status_code == 429 and r.json()["detail"] == "PRODUCT_LIMIT"
    assert asyncio.run(m.usage().used("prod-cr", "product_day")) == 4  # the refused try is not an attempt


def test_credits_endpoint_credits_each_store_purchase_once(monkeypatch):
    bought = [("tx-a", "sensea_products_30")]

    async def fake_rc(rc_id):
        assert rc_id == "prod-buy"
        return list(bought)

    monkeypatch.setattr(m, "rc_pack_purchases", fake_rc)
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "prod-buy"}
    r = client.post("/v1/wardrobe/credits", headers=h).json()
    assert r["added"] == 30 and r["credits"] == 30
    assert client.post("/v1/wardrobe/credits", headers=h).json() == {"added": 0, "credits": 30, "remaining": 60}
    bought.append(("tx-b", "sensea_products_100"))
    assert client.post("/v1/wardrobe/credits", headers=h).json()["credits"] == 130
    assert client.get("/v1/me", headers=h).json()["product_credits"] == 130


def test_rc_pack_purchases_reads_consumables_only(monkeypatch):
    import app.entitlements as ent

    payload = {"subscriber": {"non_subscriptions": {
        "sensea_products_30": [{"id": "r1", "store_transaction_id": "GPA.1"}],
        "some_other_item": [{"id": "r2"}]}}}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, headers):
            assert url.endswith("/subscribers/u1") and headers["Authorization"].startswith("Bearer ")
            return httpx.Response(200, json=payload)

    monkeypatch.setattr(ent, "RC_SECRET", "test-secret")
    monkeypatch.setattr(ent.httpx, "AsyncClient", FakeClient)
    assert asyncio.run(ent.rc_pack_purchases("u1")) == [("r1", "sensea_products_30")]
    monkeypatch.setattr(ent, "RC_SECRET", "")
    assert asyncio.run(ent.rc_pack_purchases("u1")) == []


# ---------------------------------------------------------------- many photos in one sitting (Dec 2026)
def test_a_day_is_enough_for_a_whole_wardrobe_and_the_month_caps_the_attempts(monkeypatch, on):
    assert m.LIMITS["plus"]["product_day"] == 60 and m.LIMITS["plus"]["product_try_month"] == 2 * m.LIMITS["plus"]["product_month"]
    fal = Fal({CHEAP: (200, SHOT), STRONG: (500, {}), FIRST: (500, {})})
    _use(monkeypatch, fal)
    monkeypatch.setitem(m.LIMITS["plus"], "product_try_month", 2)
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "prod-tries"}
    on["check"] = Check("wrong", "ok", "ok")
    assert client.post("/v1/wardrobe/product", json=BODY, headers=h).json()["product_failed"] is True
    r = client.post("/v1/wardrobe/product", json=BODY, headers=h).json()
    assert r["product_image"] and r["remaining"] == 0 and r["today"] == 58
    assert client.post("/v1/wardrobe/product", json=BODY, headers=h).json()["detail"] == "PRODUCT_LIMIT"
    assert client.get("/v1/me", headers=h).json()["products_left"] == 0
    assert asyncio.run(m.usage().add_credits("prod-tries", "tx-tries", "sensea_products_30", 1))  # a bought pack still works
    assert client.post("/v1/wardrobe/product", json=BODY, headers=h).json()["product_image"]


class Busy(Fal):
    """fal at its concurrency limit: refuses the first `n` model calls with a 429."""

    def __init__(self, answers, n):
        super().__init__(answers)
        self.n = n

    def __call__(self, req):
        if str(req.url).startswith("https://fal.run/") and self.n:
            self.n -= 1
            self.calls.append((req.method, str(req.url), None))
            return httpx.Response(429, json={"detail": "concurrent_requests_limit"}, headers={"X-Fal-needs-retry": "1"})
        return super().__call__(req)


def test_a_busy_fal_is_waited_for_instead_of_giving_up(monkeypatch):
    waits = []

    async def no_sleep(s):
        waits.append(s)

    monkeypatch.setattr(images.asyncio, "sleep", no_sleep)
    fal = Busy({CHEAP: (200, SHOT)}, 3)
    _use(monkeypatch, fal)
    shot, idx = _run(Check("ok"))
    assert shot and idx == 0 and fal.models() == [CHEAP] * 4 and len(waits) == 3 and waits[2] > waits[0]


def test_a_fal_that_stays_busy_ends_after_the_wait(monkeypatch):
    monkeypatch.setattr(images, "FAL_BUSY_WAIT_S", 0)
    fal = Busy({CHEAP: (200, SHOT), STRONG: (200, SHOT)}, 99)
    _use(monkeypatch, fal)
    assert _run(Check()) == (None, None) and fal.models() == [CHEAP, STRONG]


def test_untidy_shot_gets_one_try_with_the_stronger_model(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT)})
    _use(monkeypatch, fal)
    assert _run(Check("untidy", "ok"))[1] == 1 and fal.models() == [CHEAP, STRONG]
    assert _run(Check("untidy", "untidy"))[1] == 1  # still creased: the stronger model's shot is used, not a third try
    fal.calls.clear()
    assert _run(Check("untidy", "wrong"))[1] == 0 and fal.models() == [CHEAP, STRONG]  # worse: the first one is kept
    fal.answers[STRONG] = (500, {})
    assert _run(Check("untidy"))[1] == 0


def test_try_again_starts_with_the_stronger_model(monkeypatch, on):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT), FIRST: (500, {})})
    _use(monkeypatch, fal)
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "prod-again"}
    assert client.post("/v1/wardrobe/product", json={**BODY, "details": "", "again": True}, headers=h).json()["product_image"]
    assert fal.models()[0] == STRONG and CHEAP not in fal.models()


@pytest.mark.parametrize("answer,verdict", [
    ({"problem": "deep creases", "broken": "untidy", "verdict": "minor"}, "untidy"),
    ({"problem": "hanger left", "broken": "person", "verdict": "wrong"}, "wrong"),
    ({"problem": "none", "broken": "none", "verdict": "ok"}, "ok")])
def test_check_tells_untidy_from_wrong(monkeypatch, answer, verdict):
    from app import llm
    seen = {}

    async def fake(**kw):
        seen.update(kw)
        return answer, None

    monkeypatch.setattr(llm, "call_tool", fake)
    assert asyncio.run(llm.check_product(PHOTO, PHOTO, "shirt", "white"))[0] == verdict
    assert seen["retries"] == llm.PHOTO_RETRIES


def test_try_again_draws_twice_at_most(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT)})
    _use(monkeypatch, fal)
    out = asyncio.run(images.product_photo(PHOTO, "tshirt", "#1F2A44", "navy", None, "top", Check("wrong", "wrong", "ok"), again=True))
    assert out == (None, None) and fal.models() == [STRONG, STRONG]


@pytest.mark.parametrize("chosen,used", [(True, "#1F2A44"), (False, "#1C1C1E")])
def test_a_colour_picked_by_hand_is_not_read_from_the_photo_again(monkeypatch, on, chosen, used):
    async def black(image_b64, locale, level=0):  # the same poor light as the first time
        return TagResponse(slot="top", type="knit", name="Kazak", color_hex="#1C1C1E", color_name="siyah")

    drawn = []

    async def shot(user, tier, source, image_b64, gtype, colour, *a):
        drawn.append(colour)

    monkeypatch.setattr(m, "tag_with_llm", black)
    monkeypatch.setattr(m, "llm_enabled", lambda: True)
    monkeypatch.setattr(m, "_make_product", shot)
    body = {**BODY, "type": "knit", "color_hex": "#1F2A44", "color_name": "Lacivert", "details": None, "colour_chosen": chosen}
    r = client.post("/v1/wardrobe/product", json=body, headers={"X-Dev-Tier": "plus", "X-Install-Id": f"chosen-{chosen}"})
    assert r.status_code == 200 and drawn == [used]


STRIPES = "white stripes on chest and sleeves, half zip; lines straight"


def test_stripes_bent_by_folds_are_asked_for_straight_and_a_designed_wave_is_kept():
    assert images.with_lines("wavy white stripes, curved hem.", "straight") == "white stripes, curved hem; lines straight"
    assert images.with_lines("wavy stripes", "curved") == "wavy stripes; lines curved by design"
    assert images.with_lines("logo", "unclear") == "logo" and images.with_lines("", None) is None
    assert images.split_lines(STRIPES) == ("white stripes on chest and sleeves, half zip", "straight")
    straight = images.product_prompt("half_zip", "#111827", "navy", STRIPES, "top")
    assert images.LINE_PROMPT["straight"] in straight and "lines straight" not in straight
    curved = images.product_prompt("knit", "#111827", "navy", "wavy stripes; lines curved by design", "top")
    assert images.LINE_PROMPT["curved"] in curved
    plain = images.product_prompt("knit", "#111827", "navy", "half zip", "top")
    assert not any(p in plain for p in images.LINE_PROMPT.values())
    # trousers lose the belt from their notes, not the line note
    assert images.LINE_PROMPT["straight"] in images.product_prompt("trousers", "#111827", "navy", "leather belt, pinstripes; lines straight", "bottom")


@pytest.mark.parametrize("patterned,lines,look,note", [
    (True, "stripes", None, "; lines straight"), (True, "checks", None, "; lines straight"), (False, "stripes", None, ""), (True, "none", None, ""),
    (True, "waves", ("few", "with_fabric"), "; lines straight"),  # his creased sweater
    (True, "waves", ("many", "own_shape"), "; lines curved by design"), (True, "zigzag", ("many", "own_shape"), "; lines curved by design"),
    (True, "waves", ("few", "own_shape"), ""), (True, "waves", ("unclear", "unclear"), ""), (True, "waves", RuntimeError(), "")])
def test_the_line_note_travels_in_the_details(monkeypatch, patterned, lines, look, note):
    from app import llm
    asked = []

    async def fake(**kw):
        asked.append(kw["tool"]["name"])
        if kw["tool"]["name"] == "read_line_bends":
            if isinstance(look, Exception):
                raise look
            return {"seen": "", "waves": look[0], "bends": look[1]}, None
        return {"is_garment": True, "name": "Kazak", "sleeves": "long", "type": "knit", "color_hex": "#111827", "color_name": "Lacivert",
                "patterned": patterned, "lines": lines, "details": "white stripes", "warmth": "warm", "cut": "regular"}, None

    monkeypatch.setattr(llm, "call_tool", fake)
    assert asyncio.run(llm.tag_with_llm(_photo_b64(), "tr")).details == "white stripes" + note
    assert len(asked) == (2 if look else 1)  # ordinary stripes cost no second look


WAVY = "wavy; lines curved by design"


@pytest.mark.parametrize("details,compared,shot,broken,verdict", [
    (STRIPES, "kept", ("wavy", "whole"), "none", "lines"), (STRIPES, "kept", ("straight", "broken"), "small_difference", "lines"),
    (STRIPES, "kept", ("straight", "whole"), "none", "ok"), (STRIPES, "bent", ("straight", "whole"), "none", "ok"),
    (STRIPES, "bent", None, "none", "lines"), (STRIPES, "broken", ("unclear", "unclear"), "untidy", "lines"),
    (STRIPES, "bent", ("wavy", "whole"), "person", "wrong"),
    (WAVY, "kept", ("wavy", "whole"), "none", "ok"), (WAVY, "kept", ("wavy", "broken"), "none", "lines"),
    (WAVY, "straightened", ("straight", "whole"), "none", "lines"),
    ("stripes", "bent", None, "none", "ok"), ("stripes", "broken", None, "none", "lines")])
def test_check_finds_bent_and_broken_stripes(monkeypatch, details, compared, shot, broken, verdict):
    from app import llm
    seen, reads = {}, []

    async def fake(**kw):
        if kw["tool"]["name"] == "read_stripes":
            reads.append([c["type"] for c in kw["content"]])
            if shot is None:
                raise RuntimeError
            return {"seen": "", "course": shot[0], "ends": shot[1]}, None
        seen.update(kw)
        return {"problem": "none", "lines": compared, "broken": broken, "verdict": "wrong" if broken == "person" else "ok"}, None

    monkeypatch.setattr(llm, "call_tool", fake)
    got, why = asyncio.run(llm.check_product(PHOTO, PHOTO, "half zip", "navy", details))
    assert got == verdict and (why or verdict == "ok")  # the next drawing is told what was wrong
    assert "lines straight" not in seen["content"][-1]["text"]
    assert reads == ([["image", "text"]] if ";" in details else [])  # the shot alone, only for pieces with lines


def test_bent_stripes_are_redrawn_and_never_cost_the_user_the_photo(monkeypatch):
    fal = Fal({CHEAP: (200, SHOT), STRONG: (200, SHOT)})
    _use(monkeypatch, fal)
    assert _run(Check("lines", "ok"))[1] == 1 and fal.models() == [CHEAP, STRONG]
    fal.calls.clear()
    assert _run(Check("lines", "lines", "lines"))[1] == 1 and fal.models() == [CHEAP, STRONG, STRONG]  # the last one is used
    fal.calls.clear()
    assert _run(Check("lines", "wrong", "wrong"))[1] == 0
    fal.calls.clear()
    assert _run(Check("untidy", "lines"))[1] == 0 and fal.models() == [CHEAP, STRONG]  # creases are better than bent stripes
