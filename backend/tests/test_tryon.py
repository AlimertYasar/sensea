"""Try wardrobe pieces on a model: prompt, check, one redraw, limits. No network: fal and Claude are faked."""
import asyncio
import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

import app.images as images
import app.llm as llm
import app.main as m
import app.tryon as tryon
from app.schemas import TryOnPiece
from tests.test_cutout import _photo_b64

client = TestClient(m.app)
PHOTO = _photo_b64()
SHOTS = ["data:image/jpeg;base64,Zmlyc3Q=", "data:image/jpeg;base64,c2Vjb25k"]
TOP = {"id": "w1", "slot": "top", "type": "sweatshirt", "color_hex": "#1F2A44", "image_b64": PHOTO}
JEANS = {"id": "w2", "slot": "bottom", "type": "jeans", "color_hex": "#111111", "image_b64": PHOTO}
SHOES = {"id": "w3", "slot": "shoes", "type": "sneakers", "color_hex": "#FFFFFF", "image_b64": PHOTO}
PIECES = [TryOnPiece(**p) for p in (TOP, JEANS, SHOES)]


def _report(*broken, body=""):
    """One entry per piece: '' = ok, otherwise what is broken."""
    return {"body": body, "pieces": [
        {"type": "x", "verdict": "wrong" if b else "ok", "broken": b or "none", "problem": b and f"{b} problem",
         "note": b and f"{b} notu"} for b in broken]}


class Fal:
    def __init__(self, *answers):
        self.answers, self.bodies = list(answers), []

    def __call__(self, request):
        self.bodies.append((str(request.url), json.loads(request.content)))
        a = self.answers.pop(0)
        return httpx.Response(200, json={"images": [{"url": a}]}) if isinstance(a, str) else httpx.Response(a, json={"detail": "x"})


@pytest.fixture
def use(monkeypatch):
    def go(fal, *reports):
        left = list(reports)

        async def check(photos, image, pieces, locale):
            r = left.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

        async def describe(photos, pieces):
            return ["white logo on the chest", "loose straight cut", "red heel tab"][:len(pieces)]

        monkeypatch.setattr(images, "FAL_KEY", "test-key")
        monkeypatch.setattr(tryon, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(fal)))
        monkeypatch.setattr(m, "llm_enabled", lambda: True)
        monkeypatch.setattr(m, "check_tryon", check)
        monkeypatch.setattr(m, "describe_tryon", describe)
        return lambda: asyncio.run(tryon.try_on(PIECES, "menswear", "tr", describe, check))
    return go


def _post(install, pieces=(TOP, JEANS, SHOES), tier="plus"):
    return client.post("/v1/wardrobe/tryon", json={"pieces": list(pieces), "fit": "menswear", "locale": "tr"},
                       headers={"X-Dev-Tier": tier, "X-Install-Id": install})


def test_prompt_maps_each_photo_to_its_garment_and_keeps_logos():
    p = tryon.build_prompt(PIECES, "menswear", ["white logo", "loose cut.", ""])
    assert "Image 1: the navy sweatshirt (white logo)." in p and "jeans (loose cut)." in p and "Image 3:" in p
    assert "same logos and lettering" in p and "young adult man" in p and "both shoes" in p
    assert "Complete the outfit" not in p


def test_prompt_fills_in_what_was_not_chosen():
    p = tryon.build_prompt(PIECES[:1] + [TryOnPiece(**{**TOP, "slot": "outer", "type": "coat"})], "unisex")
    assert "plain dark straight trousers and" not in p and "plain dark straight trousers, plain white sneakers" in p
    assert "t-shirt" not in p


def test_good_drawing_is_made_once(use):
    fal = Fal(SHOTS[0])
    shot, verdicts, drawn = use(fal, _report("", "", ""))()
    assert shot == SHOTS[0] and drawn == 1 and [v.verdict for v in verdicts] == ["ok"] * 3
    url, body = fal.bodies[0]
    assert url.endswith("fal-ai/flux-2/edit") and len(body["image_urls"]) == 3 and body["sync_mode"] is True


def test_small_faults_are_told_not_redrawn(use):
    fal = Fal(SHOTS[0])
    shot, verdicts, drawn = use(fal, _report("", "", "detail"))()
    assert drawn == 1 and verdicts[2].verdict == "wrong" and verdicts[2].note == "detail notu"


def test_serious_fault_is_redrawn_once_and_the_better_one_kept(use):
    fal = Fal(*SHOTS)
    shot, _, drawn = use(fal, _report("missing", "", ""), _report("", "", ""))()
    assert shot == SHOTS[1] and drawn == 2 and "missing problem" in fal.bodies[1][1]["prompt"]
    shot, _, drawn = use(Fal(*SHOTS), _report("colour", "", ""), _report("colour", "missing", ""))()
    assert shot == SHOTS[0] and drawn == 2


def test_failed_redraw_keeps_the_first(use):
    shot, _, drawn = use(Fal(SHOTS[0], 500), _report("colour", "", ""))()
    assert shot == SHOTS[0] and drawn == 1


def test_broken_body_twice_gives_nothing(use):
    shot, _, _ = use(Fal(*SHOTS), _report("", "", "", body="three arms"), _report("", "", "", body="no head"))()
    assert shot is None


def test_failed_check_shows_the_image_without_verdicts(use):
    shot, verdicts, _ = use(Fal(SHOTS[0]), RuntimeError("down"))()
    assert shot == SHOTS[0] and [v.verdict for v in verdicts] == [None] * 3


def test_endpoint_counts_tryon_and_image(use):
    use(Fal(SHOTS[0]), _report("", "", ""))
    r = _post("try-1")
    assert r.status_code == 200, r.text
    js = r.json()
    assert js["remaining"] == 19 and [p["id"] for p in js["pieces"]] == ["w1", "w2", "w3"]
    me = client.get("/v1/me", headers={"X-Dev-Tier": "plus", "X-Install-Id": "try-1"}).json()
    assert me["tryons_left"] == 19 and me["renders_left"] == 59


def test_endpoint_gives_both_back_on_failure_but_counts_the_attempt(use, monkeypatch):
    monkeypatch.setitem(m.LIMITS["plus"], "tryon_day", 1)
    use(Fal(500))
    r = _post("try-2")
    assert r.status_code == 502 and r.json()["detail"] == "TRYON_FAILED"
    used = lambda k: asyncio.run(m.usage().used("try-2", k))  # noqa: E731
    assert used("tryon_month") == 0 and used("render_month") == 0 and used("tryon_day") == 1
    assert _post("try-2").json()["detail"] == "TRYON_DAILY_LIMIT"


def test_endpoint_limits(use, monkeypatch):
    use(Fal(*SHOTS), _report("", "", ""), _report("", "", ""))
    assert _post("try-3", tier="premium").status_code == 402
    monkeypatch.setitem(m.LIMITS["plus"], "tryon_month", 1)
    assert _post("try-3").json()["remaining"] == 0
    assert _post("try-3").json()["detail"] == "TRYON_LIMIT"
    monkeypatch.setitem(m.LIMITS["plus"], "tryon_month", 5)
    monkeypatch.setitem(m.LIMITS["plus"], "render_month", 1)
    r = _post("try-3")
    assert r.status_code == 429 and r.json()["detail"] == "RENDER_LIMIT"
    assert asyncio.run(m.usage().used("try-3", "tryon_month")) == 1


@pytest.mark.parametrize("pieces", [
    (TOP,), (TOP, {**TOP, "id": "w9"}), (TOP, {**TOP, "id": "w9", "slot": "one_piece", "type": "dress"}),
])
def test_endpoint_wants_two_to_four_pieces_one_per_slot(pieces):
    assert _post("try-4", pieces).status_code == 422


def test_demo_without_keys():
    r = _post("try-5")
    assert r.status_code == 200 and r.json()["provider"] == "demo" and r.json()["pieces"][0]["verdict"] is None


def test_claude_check_is_read_in_the_order_asked(monkeypatch):
    async def fake(**kw):
        assert len([c for c in kw["content"] if c["type"] == "image"]) == 4 and "Turkish" in kw["content"][-1]["text"]
        return {"body": "None.", "pieces": [
            {"n": 3, "problem": "heel tab differs", "broken": "detail", "verdict": "wrong", "note": "Topuk farklı"},
            {"n": 1, "problem": "none", "broken": "none", "verdict": "ok", "note": "Aynı"},
            {"n": 2, "problem": "slightly darker", "broken": "colour", "verdict": "minor", "note": "Biraz koyu"}]}, {}
    monkeypatch.setattr(llm, "call_tool", fake)
    uri = "data:image/jpeg;base64," + PHOTO
    r = asyncio.run(llm.check_tryon([uri] * 3, uri, PIECES, "tr"))
    assert r["body"] == "" and [p["note"] for p in r["pieces"]] == ["", "Biraz koyu", "Topuk farklı"]
    assert [p["broken"] for p in r["pieces"]] == ["none", "none", "detail"]  # a small colour shift is not a fault


def test_no_image_data_in_logs(use, caplog):
    with caplog.at_level(logging.DEBUG, logger="sensea.tryon"):
        use(Fal(SHOTS[0], 500), _report("colour", "", ""))()
    assert PHOTO[:40] not in caplog.text and "base64" not in caplog.text
