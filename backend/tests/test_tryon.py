"""Try wardrobe pieces on a model: prompt, check, one redraw, limits. No network: fal and Claude are faked."""
import asyncio
import json
import logging
import re

import httpx
import pytest
from fastapi.testclient import TestClient

import app.images as images
import app.llm as llm
import app.main as m
import app.tryon as tryon
from app.schemas import TryOnPiece, TryOnRequest, TryOnWorn, tryon_layer
from tests.test_cutout import _photo_b64

client = TestClient(m.app)
PHOTO = _photo_b64()
SHOTS = ["data:image/jpeg;base64,Zmlyc3Q=", "data:image/jpeg;base64,c2Vjb25k"]
TOP = {"id": "w1", "slot": "top", "type": "longsleeve", "color_hex": "#1F2A44", "image_b64": PHOTO}
JEANS = {"id": "w2", "slot": "bottom", "type": "jeans", "color_hex": "#111111", "image_b64": PHOTO}
SHOES = {"id": "w3", "slot": "shoes", "type": "sneakers", "color_hex": "#FFFFFF", "image_b64": PHOTO}
TEE = {"id": "w4", "slot": "top", "type": "tshirt", "color_hex": "#FFFFFF", "image_b64": PHOTO}
HOODIE = {"id": "w5", "slot": "top", "type": "hoodie", "color_hex": "#808080", "image_b64": PHOTO}
COAT = {"id": "w6", "slot": "outer", "type": "coat", "color_hex": "#C8A070", "image_b64": PHOTO}
PIECES = [TryOnPiece(**p) for p in (TOP, JEANS, SHOES)]


def _report(*broken, body=""):
    """One entry per piece: '' = ok, otherwise what is broken."""
    return {"body": body, "lost": "", "pieces": [
        {"type": "x", "verdict": "wrong" if b else "ok", "broken": b or "none", "problem": b and f"{b} problem",
         "note": b and f"{b} notu"} for b in broken]}


class Fal:
    def __init__(self, *answers):
        self.answers, self.bodies = list(answers), []

    def __call__(self, request):
        self.bodies.append((str(request.url), json.loads(request.content)))
        a = self.answers.pop(0)
        return httpx.Response(200, json={"images": [{"url": a}]}) if isinstance(a, str) else httpx.Response(a, json={"detail": "x"})


asked: list[str] = []  # what the check was told the model still wears


@pytest.fixture
def use(monkeypatch, tmp_path):
    """Fakes fal and Claude; returns a function that dresses the stock model in `pieces`."""
    (tmp_path / "menswear.jpg").write_bytes(b"stock")
    monkeypatch.setattr(tryon, "ASSETS", tmp_path)
    tryon.stock_photo.cache_clear()

    def go(fal, *reports):
        left = list(reports)
        asked.clear()

        async def check(photos, image, pieces, locale, worn=""):
            asked.append(worn)
            r = left.pop(0)
            if isinstance(r, Exception):
                raise r
            return {**r, "pieces": r["pieces"][:len(pieces)]}

        async def describe(photos, pieces):
            return ["detail"] * len(pieces)

        monkeypatch.setattr(images, "FAL_KEY", "test-key")
        monkeypatch.setattr(tryon, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(fal)))
        monkeypatch.setattr(m, "llm_enabled", lambda: True)
        monkeypatch.setattr(m, "check_tryon", check)
        monkeypatch.setattr(m, "describe_tryon", describe)
        return lambda pieces=(TOP, JEANS, SHOES), **kw: asyncio.run(tryon.try_on(
            TryOnRequest(pieces=list(pieces), fit="menswear", **kw), describe, check))
    yield go
    tryon.stock_photo.cache_clear()


def test_a_covered_shirt_is_not_asked_about_and_a_lost_piece_is_redrawn_not_fatal(use):
    use(Fal(SHOTS[0]), OK)([HOODIE], base_b64=PHOTO, worn=[_worn(TEE), _worn(JEANS)])
    assert "jeans" in asked[0] and "tshirt" not in asked[0]
    use(Fal(SHOTS[0]), OK)([TEE], base_b64=PHOTO, worn=[_worn(HOODIE)])
    assert "hoodie" in asked[0]  # what goes on underneath must not take the hoodie off
    gone = {**OK, "lost": "the jeans are gone"}
    fal = Fal(*SHOTS)
    shot, _, drawn = use(fal, gone, gone)([HOODIE], base_b64=PHOTO, worn=[_worn(JEANS)])
    assert shot == SHOTS[0] and drawn == 2 and "jeans are gone" in fal.bodies[1][1]["prompt"]


OK = _report("", "", "")


def _post(install, pieces=(TOP, JEANS, SHOES), tier="plus", **kw):
    return client.post("/v1/wardrobe/tryon", json={"pieces": list(pieces), "fit": "menswear", "locale": "tr", **kw},
                       headers={"X-Dev-Tier": tier, "X-Install-Id": install})


def _worn(p):
    return {k: p[k] for k in ("slot", "type", "color_hex")}


def test_layers():
    assert [tryon_layer(p["slot"], p["type"]) for p in (TEE, HOODIE, COAT, JEANS)] == ["base", "mid", "outer", "bottom"]
    assert tryon_layer("outer", "cardigan") == "mid"


def test_prompt_keeps_the_person_and_maps_each_photo():
    p = tryon.build_prompt(PIECES, [], [], ["white logo", "loose cut.", ""])
    assert "Image 2: the navy longsleeve (white logo)." in p and "jeans (loose cut)." in p and "Image 4:" in p
    assert "Keep the same person" in p and "same logos and lettering" in p
    assert "Take off" not in p and "Keep on" not in p


def test_prompt_layers_a_hoodie_over_a_tshirt_and_a_coat_over_both():
    worn = [TryOnWorn(**_worn(TEE)), TryOnWorn(**_worn(JEANS))]
    p = tryon.build_prompt([TryOnPiece(**COAT), TryOnPiece(**HOODIE)], worn, [])
    assert re.search(r"hoodie is worn over the [\w -]*white tshirt", p) and "coat is worn over the" in p and re.search(r"Keep on, unchanged: the [\w -]*white tshirt", p)
    p = tryon.build_prompt([TryOnPiece(**HOODIE)], [], [TryOnWorn(**{**_worn(HOODIE), "color_hex": "#111111"})])
    assert re.search(r"Take off the [\w -]*black hoodie", p)


def test_first_step_starts_from_our_model_with_the_cheap_model(use):
    fal = Fal(SHOTS[0])
    shot, verdicts, drawn = use(fal, OK)()
    assert shot == SHOTS[0] and drawn == 1 and [v.verdict for v in verdicts] == ["ok"] * 3
    url, body = fal.bodies[0]
    assert url.endswith("flux-2/flash/edit") and len(body["image_urls"]) == 4 and body["sync_mode"] is True
    assert body["image_urls"][0] == "data:image/jpeg;base64,c3RvY2s="  # "stock"


def test_next_step_continues_from_the_look_so_far(use):
    fal = Fal(SHOTS[1])
    use(fal, OK)([HOODIE], base_b64=PHOTO, worn=[_worn(TEE)])
    body = fal.bodies[0][1]
    assert len(body["image_urls"]) == 2 and body["image_urls"][0].endswith(PHOTO) and "Keep on" in body["prompt"]


def test_more_than_three_pieces_are_two_drawings_inner_layers_first(use):
    fal = Fal(*SHOTS)
    shot, verdicts, drawn = use(fal, OK, OK)([COAT, SHOES, HOODIE, JEANS, TEE])
    assert drawn == 2 and shot == SHOTS[1] and [v.id for v in verdicts] == ["w4", "w2", "w5", "w6", "w3"]
    assert fal.bodies[1][1]["image_urls"][0] == SHOTS[0]


def test_small_faults_are_told_not_redrawn(use):
    _, verdicts, drawn = use(Fal(SHOTS[0]), _report("", "", "detail"))()
    assert drawn == 1 and verdicts[2].verdict == "wrong" and verdicts[2].note == "detail notu"


def test_serious_fault_is_redrawn_by_the_stronger_model_and_the_better_one_kept(use):
    fal = Fal(*SHOTS)
    shot, _, drawn = use(fal, _report("missing", "", ""), OK)()
    assert shot == SHOTS[1] and drawn == 2 and "missing problem" in fal.bodies[1][1]["prompt"]
    assert fal.bodies[1][0].endswith("fal-ai/flux-2/edit")
    shot, _, _ = use(Fal(*SHOTS), _report("colour", "", ""), _report("colour", "missing", ""))()
    assert shot == SHOTS[0]


def test_request_error_moves_to_the_stronger_model(use):
    assert use(Fal(500, SHOTS[1]), OK)()[0] == SHOTS[1]
    assert use(Fal(SHOTS[0], 500), _report("colour", "", ""))()[0] == SHOTS[0]  # the first drawing is still there


def test_broken_body_twice_gives_nothing(use):
    shot, _, _ = use(Fal(*SHOTS), _report("", "", "", body="three arms"), _report("", "", "", body="no head"))()
    assert shot is None


def test_failed_check_shows_the_image_without_verdicts(use):
    shot, verdicts, _ = use(Fal(SHOTS[0]), RuntimeError("down"))()
    assert shot == SHOTS[0] and [v.verdict for v in verdicts] == [None] * 3


def test_endpoint_counts_one_per_drawing(use):
    use(Fal(SHOTS[0], *SHOTS), OK, OK, OK)
    assert _post("try-1", [TEE]).json()["remaining"] == 59
    assert _post("try-1", [TEE, HOODIE, COAT, JEANS]).json()["remaining"] == 57
    me = client.get("/v1/me", headers={"X-Dev-Tier": "plus", "X-Install-Id": "try-1"}).json()
    assert me["tryons_left"] == 57 and me["renders_left"] == 57


def test_endpoint_gives_both_back_on_failure_but_counts_the_attempt(use, monkeypatch):
    monkeypatch.setitem(m.LIMITS["plus"], "tryon_day", 1)
    use(Fal(500, 500))
    r = _post("try-2")
    assert r.status_code == 502 and r.json()["detail"] == "TRYON_FAILED"
    used = lambda k: asyncio.run(m.usage().used("try-2", k))  # noqa: E731
    assert used("tryon_month") == 0 and used("render_month") == 0 and used("tryon_day") == 1
    assert _post("try-2").json()["detail"] == "TRYON_DAILY_LIMIT"


def test_endpoint_limits_leave_nothing_half_taken(use, monkeypatch):
    use(Fal(*SHOTS), OK, OK)
    assert _post("try-3", tier="premium").status_code == 402
    monkeypatch.setitem(m.LIMITS["plus"], "render_month", 1)
    r = _post("try-3", [TEE, HOODIE, COAT, JEANS])  # needs two drawings
    assert r.status_code == 429 and r.json()["detail"] == "RENDER_LIMIT"
    assert [asyncio.run(m.usage().used("try-3", k)) for k in ("tryon_day", "tryon_month", "render_month")] == [0, 0, 0]
    assert _post("try-3").json()["remaining"] == 0


@pytest.mark.parametrize("pieces,worn", [
    ([], []), ([TOP, TEE], []), ([TEE], [_worn(TOP)]), ([TOP, {**TOP, "slot": "one_piece", "type": "dress"}], []),
])
def test_endpoint_wants_one_piece_per_layer(pieces, worn):
    assert _post("try-4", pieces, worn=worn).status_code == 422


def test_model_photo_is_public_and_404_when_missing(use):
    r = client.get("/v1/tryon/model/menswear")
    assert r.status_code == 200 and r.content == b"stock" and r.headers["content-type"] == "image/jpeg"
    assert client.get("/v1/tryon/model/womenswear").status_code == 404
    assert client.get("/v1/tryon/model/..").status_code in (404, 422)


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
