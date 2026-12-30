"""Try wardrobe pieces on a model: prompt, check, one redraw, limits. No network: fal and Claude are faked."""
import asyncio
import base64
import io
import itertools
import json
import logging
import uuid
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.images as images
import app.llm as llm
import app.main as m
import app.tryon as tryon
from tests.agreed import AGREED
from app.catalog import GARMENTS
from app.schemas import (NO_TUCK, SHIRTS, UNDER_SHIRT, TryOnPiece, TryOnRequest, tryon_layer, tuck_default)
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
def use(monkeypatch, tmp_path):
    """Fakes fal and Claude; returns a function that dresses the stock model in `pieces`."""
    (tmp_path / "menswear.jpg").write_bytes(b"stock")
    monkeypatch.setattr(tryon, "ASSETS", tmp_path)
    tryon.stock_photo.cache_clear()

    def go(fal, *reports):
        left = list(reports)

        async def check(photos, image, pieces, locale):
            r = left.pop(0)
            if isinstance(r, Exception):
                raise r
            return {**r, "pieces": r["pieces"][:len(pieces)]}

        async def describe(photos, pieces):
            return ["detail"] * len(pieces), [""] * len(pieces)

        monkeypatch.setattr(images, "FAL_KEY", "test-key")
        monkeypatch.setattr(tryon, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(fal)))
        monkeypatch.setattr(m, "llm_enabled", lambda: True)
        monkeypatch.setattr(m, "check_tryon", check)
        monkeypatch.setattr(m, "describe_tryon", describe)
        return lambda pieces=(TOP, JEANS, SHOES): asyncio.run(tryon.try_on(
            [TryOnPiece(**p) for p in pieces], "menswear", "tr", describe, check))
    yield go
    tryon.stock_photo.cache_clear()


OK = _report("", "", "")


def _post(install, pieces=(TOP, JEANS, SHOES), tier="plus"):
    return client.post("/v1/wardrobe/tryon", json={"pieces": list(pieces), "fit": "menswear", "locale": "tr"},
                       headers={"X-Dev-Tier": tier, "X-Install-Id": install})


def test_layers():
    assert [tryon_layer(p["slot"], p["type"]) for p in (TEE, HOODIE, COAT, JEANS)] == ["base", "mid", "outer", "bottom"]
    assert tryon_layer("outer", "cardigan") == "mid"


def test_prompt_keeps_the_person_and_maps_each_photo():
    p = tryon.build_prompt(PIECES, [[0], [1], [2]], ["white logo", "loose cut.", ""])
    assert "Image 2: the navy longsleeve, main colour #1F2A44 (white logo)." in p and "#111111, deep black, not charcoal or grey (loose cut)." in p and "Image 4:" in p
    assert "Keep the same person" in p and "same logos and lettering" in p


def test_prompt_layers_a_hoodie_over_a_tshirt_and_a_coat_over_both():
    white, grey, camel = (tryon._name(TryOnPiece(**p)) for p in (TEE, HOODIE, COAT))
    pieces = [TryOnPiece(**x) for x in (TEE, HOODIE, COAT)]
    p = tryon.build_prompt(pieces, [[0], [1], [2]], fronts=["closed", "full_opening", "full_opening"])  # a zip-up hoodie
    assert f"The {grey} is worn over the {white}" in p and "pullover" not in p and f"The {camel} is worn over the {grey}" in p


def test_more_than_three_pieces_share_photos_the_least_visible_first():
    def groups(*pieces):
        ps = sorted((TryOnPiece(**p) for p in pieces), key=tryon._order)
        return [[ps[n].type for n in g] for g in tryon._groups(ps)]

    assert groups(TEE, HOODIE, JEANS) == [["tshirt"], ["hoodie"], ["jeans"]]
    assert groups(TEE, HOODIE, JEANS, SHOES) == [["tshirt", "sneakers"], ["hoodie"], ["jeans"]]
    assert groups(COAT, SHOES, HOODIE, JEANS, TEE) == [["tshirt", "sneakers"], ["hoodie"], ["coat", "jeans"]]
    hat = {**SHOES, "id": "w7", "slot": "accessory", "type": "cap"}
    assert groups(COAT, SHOES, HOODIE, JEANS, TEE, hat) == [["tshirt", "sneakers"], ["hoodie", "jeans"], ["coat", "cap"]]
    assert groups(TEE, JEANS, SHOES, hat) == [["tshirt"], ["jeans"], ["sneakers", "cap"]]


def test_a_pullover_stays_closed_and_the_tshirt_under_it_is_not_shown_to_the_model(use):
    white, grey = (tryon._name(TryOnPiece(**p)) for p in (TEE, HOODIE))
    fal = Fal(SHOTS[0])
    shot, verdicts, drawn = use(fal, _report("missing", "", ""))([TEE, HOODIE, JEANS])
    body = fal.bodies[0][1]
    assert len(body["image_urls"]) == 3 and f"Image 2: the {grey}" in body["prompt"]  # model, hoodie, jeans
    assert f"The {grey} is a pullover" in body["prompt"] and f"The {white} is under the {grey}: at most a thin edge" in body["prompt"]
    assert drawn == 1 and [v.verdict for v in verdicts] == [None, "ok", "ok"]  # a covered T-shirt is never "missing"


def test_a_collared_shirt_keeps_its_photo_under_a_half_zip():
    ps = [TryOnPiece(**x) for x in ({**TEE, "type": "shirt"}, {**HOODIE, "type": "knit"})]
    fronts = ["full_opening", "half_zip"]
    assert tryon._hidden(ps, fronts) == set()
    p = tryon.build_prompt(ps, [[0], [1]], fronts=fronts)
    assert "only a short zip at the neck" in p and "only the collar comes out at the neckline" in p


LAYERS = [TEE, {**TEE, "id": "w20", "type": "shirt", "color_hex": "#C5D6EA"}, {**HOODIE, "id": "w21", "type": "knit", "color_hex": "#1A1A1A"},
          {**COAT, "id": "w22", "type": "jacket", "color_hex": "#5A3E28"}, JEANS, SHOES]


def test_a_sweater_between_a_shirt_and_an_open_jacket_is_what_the_chest_shows(use):
    """Dec 30 2026, the owner's phone: the sweater shared a photo with the trousers, the prompt told at length how the shirt under
    it was buttoned, and two drawings in a row came without the sweater."""
    fal = Fal(SHOTS[0])
    use(fal, _report(*[""] * 6))(LAYERS)
    said = fal.bodies[0][1]["prompt"]
    assert "Image 3: the black knit" in said and "Right half of image 4: the" in said  # its own photo; the jacket shares
    assert "3 layers, from the inside out: ice blue shirt, then black knit, then dark brown jacket. None is left out." in said
    assert "covers its whole front: only the collar comes out" in said and "done up" not in said
    assert "between its front edges the black knit covers the chest and belly" in said
    # a jacket that is itself a pullover, or two layers only, say nothing of the kind
    assert "layers, from the inside out" not in _said([TEE, HOODIE, JEANS])


def test_a_piece_left_out_is_asked_for_first_with_a_photo_of_its_own(use):
    fal = Fal(*SHOTS)
    shot, _, drawn = use(fal, _report("", "missing", "", "", "", ""), _report("", "colour", "", "", "colour", "colour"))(LAYERS)
    first, second = (b[1]["prompt"] for b in fal.bodies)
    assert "Left half of image 2: the ice blue shirt" in first and "Image 2: the ice blue shirt" in second
    assert "Left half of image 2: the ice blue shirt" not in second and "Right half" in second
    assert "left out of an earlier attempt" not in first
    assert second.index("The ice blue shirt was left out of an earlier attempt") < second.index("Image 2:")
    assert drawn == 2 and shot == SHOTS[1]  # some wrong shades beat a missing garment


@pytest.mark.parametrize("lost", range(6))
def test_whatever_was_left_out_the_photos_still_fit(lost):
    for cut in range(1, 7):
        for some in itertools.combinations([*LAYERS[1:], HAT], cut):
            ps = sorted((TryOnPiece(**p) for p in some), key=tryon._order)
            groups = tryon._groups(ps, set(), {lost} & set(range(len(ps))))
            assert len(groups) <= 3 and sorted(n for g in groups for n in g) == list(range(len(ps)))
            assert all(sum(tryon_layer(ps[n].slot, ps[n].type) in tryon.UPPER for n in g) < 2 for g in groups)


def test_a_missing_piece_is_told_plainly(monkeypatch):
    p = _check(monkeypatch, SHOTS[0], HOODIE, verdict="wrong", broken="missing", note="Kazak bulunamadı, yerine gömlek var")
    assert (p["broken"], p["note"]) == ("missing", "Görselde çıkmadı")


def test_a_pullover_drawn_open_is_redrawn(use, monkeypatch):
    assert use(Fal(*SHOTS), _report("", "closure", ""), OK)([TEE, HOODIE, JEANS])[0] == SHOTS[1]

    async def fake(**kw):  # Claude sees the difference but shrugs it off
        return {"body": "none", "pieces": [{"n": 1, "front_photo": "half_zip", "front_drawn": "full_opening",
                                            "problem": "none", "broken": "none", "verdict": "ok", "note": ""}]}, {}
    monkeypatch.setattr(llm, "call_tool", fake)
    uri = "data:image/jpeg;base64," + PHOTO
    p = asyncio.run(llm.check_tryon([uri], uri, [TryOnPiece(**HOODIE)], "tr"))["pieces"][0]
    assert (p["verdict"], p["broken"]) == ("wrong", "closure") and p["note"] and "closed" in p["problem"]


def _check(monkeypatch, image, piece, sleeves="normal", **answer):
    async def fake(**kw):
        return {"sleeves": sleeves, "body": "none", "pieces": [{"n": 1, "front_photo": "full_opening", "front_drawn": "full_opening",
                "drawn_points": [], "problem": "none", "broken": "none", "verdict": "ok", "note": "", **answer}]}, {}
    monkeypatch.setattr(llm, "call_tool", fake)
    return asyncio.run(llm.check_tryon([image], image, [TryOnPiece(**piece)], "tr"))["pieces"][0]


def _plain(colour):
    buf = io.BytesIO()
    Image.new("RGB", (300, 400), colour).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def test_doubled_sleeves_are_redrawn_and_told(use, monkeypatch):
    assert "Exactly two sleeves of the outermost garment" in tryon.build_prompt(PIECES, [[0], [1], [2]])
    shot, _, drawn = use(Fal(*SHOTS), _report("", "", "sleeves"), _report("colour", "logo_or_print", ""))([TOP, JEANS, COAT])
    assert shot == SHOTS[1] and drawn == 2  # a wrong shade beats four sleeves
    p = _check(monkeypatch, SHOTS[0], COAT, sleeves="doubled")
    assert (p["verdict"], p["broken"], p["note"]) == ("wrong", "sleeves", "Kolları çift çizildi")
    assert _check(monkeypatch, SHOTS[0], JEANS, sleeves="doubled")["broken"] == "none"  # trousers have no sleeves


@pytest.mark.parametrize("wanted, drawn, broken", [  # measured on the owner's own try-ons
    ("#533C2C", "#655135", "colour"), ("#533C2C", "#342815", "colour"),  # a brown jacket drawn olive
    ("#242D3E", "#242A40", "none"), ("#A37B5E", "#CD9B6C", "none"), ("#363636", "#282627", "none")])
def test_another_hue_is_a_fault_even_when_claude_lets_it_through(monkeypatch, wanted, drawn, broken):
    points = [{"x": 200 + 100 * i, "y": 500} for i in range(5)]
    p = _check(monkeypatch, _plain(drawn), {**COAT, "color_hex": wanted}, drawn_points=points)
    assert p["broken"] == broken and (broken == "none" or wanted in p["problem"])
    assert _check(monkeypatch, _plain(drawn), {**COAT, "color_hex": wanted})["broken"] == "none"  # patterned: no points


SHIRT = {**TEE, "type": "shirt", "color_hex": "#1F2A44"}


def test_a_shirt_with_nothing_under_it_is_buttoned_up():
    def prompt(*pieces, fronts):
        return tryon.build_prompt([TryOnPiece(**p) for p in pieces], [[n] for n in range(len(pieces))], fronts=fronts)

    shirt = tryon._name(TryOnPiece(**SHIRT))
    for fronts in (["full_opening", ""], None):  # also when the photo couldn't be described
        assert f"The {shirt} is worn done up" in prompt(SHIRT, JEANS, fronts=fronts)
    assert f"The {shirt} is worn done up" in prompt(SHIRT, COAT, fronts=["full_opening", "full_opening"])
    assert "worn done up" not in prompt(TEE, COAT, fronts=["closed", "full_opening"])  # the coat may stay open
    assert "worn done up" not in prompt(TEE, JEANS, fronts=None) and "worn done up" not in prompt(JEANS, fronts=None)


def test_a_shirt_drawn_open_is_redrawn(monkeypatch):
    p = _check(monkeypatch, SHOTS[0], SHIRT, worn_open=True)
    assert (p["verdict"], p["broken"], p["note"]) == ("wrong", "closure", "Önü açık bırakıldı") and "button it up" in p["problem"]
    assert _check(monkeypatch, SHOTS[0], SHIRT, worn_open=False)["broken"] == "none"
    assert _check(monkeypatch, SHOTS[0], COAT, worn_open=True)["broken"] == "none"  # a coat may hang open


# (piece, front Claude reads): a wrap dress and a V-neck blouse have no type of their own
OPEN_BY_DESIGN = [("one_piece", "dress", "full_opening"), ("one_piece", "shirt_dress", "full_opening"), ("one_piece", "slip_dress", "none"),
                  ("top", "blouse", "full_opening"), ("top", "blouse", "closed"), ("top", "off_shoulder", "closed"),
                  ("top", "camisole", "closed"), ("outer", "cardigan", "full_opening")]


@pytest.mark.parametrize("slot, gtype, front", OPEN_BY_DESIGN)
def test_a_piece_that_is_open_by_design_is_not_closed_up_or_redrawn(monkeypatch, slot, gtype, front):
    piece = {**TEE, "slot": slot, "type": gtype}
    for fronts in ([front], None):
        assert "done up" not in tryon.build_prompt([TryOnPiece(**piece)], [[0]], fronts=fronts)
    # even when Claude calls the neckline or the wrap "worn open"
    p = _check(monkeypatch, SHOTS[0], piece, front_photo=front, front_drawn=front, worn_open=True)
    assert (p["verdict"], p["broken"]) == ("ok", "none")


@pytest.mark.parametrize("gtype", ["shirt", "camp_shirt", "denim_shirt", "linen_shirt", "flannel_shirt"])
def test_every_kind_of_shirt_follows_the_button_rule(monkeypatch, gtype):
    piece = {**SHIRT, "type": gtype}
    assert "is worn done up" in tryon.build_prompt([TryOnPiece(**piece)], [[0]])
    assert _check(monkeypatch, SHOTS[0], piece, worn_open=True)["broken"] == "closure"


OVER = {**SHIRT, "id": "w8"}  # a shirt over TEE
OPEN = {**OVER, "worn_open": True}
CARDIGAN = {**HOODIE, "id": "w9", "slot": "outer", "type": "cardigan"}
HAT = {**SHOES, "id": "w7", "slot": "accessory", "type": "cap"}


def test_layers_are_the_same_as_in_the_app():
    """mobile/tests/tryon.test.mjs holds the app to the same file."""
    twin = json.loads((Path(__file__).parents[2] / "mobile" / "tests" / "tryonLayers.json").read_text(encoding="utf-8"))
    assert twin["layers"] == {t: tryon_layer(slot, t) for t, slot in GARMENTS.items()}
    assert set(twin["underShirt"]) == UNDER_SHIRT
    assert {t for t, layer in twin["layers"].items() if layer == "shirt"} == SHIRTS


def test_a_shirt_goes_between_the_tshirt_and_the_sweater():
    ps = sorted((TryOnPiece(**p) for p in (COAT, HOODIE, OVER, TEE)), key=tryon._order)
    assert [p.type for p in ps] == ["tshirt", "shirt", "hoodie", "coat"]


def test_an_open_shirt_shows_the_tshirt_and_a_buttoned_one_hides_it(use):
    white, navy = (tryon._name(TryOnPiece(**p)) for p in (TEE, OVER))
    fal = Fal(SHOTS[0])
    _, verdicts, _ = use(fal, _report("", "", ""))([TEE, OPEN, JEANS])
    body = fal.bodies[0][1]
    assert len(body["image_urls"]) == 4 and [v.verdict for v in verdicts] == ["ok"] * 3  # the T-shirt is compared too
    assert f"The {navy} is worn open over the {white}" in body["prompt"] and "done up" not in body["prompt"]
    fal = Fal(SHOTS[0])
    _, verdicts, _ = use(fal, _report("missing", "", ""))([TEE, OVER, JEANS])  # no `worn_open`: buttoned
    body = fal.bodies[0][1]
    assert len(body["image_urls"]) == 3 and [v.verdict for v in verdicts] == [None, "ok", "ok"]
    assert f"The {navy} is worn done up" in body["prompt"] and white not in body["prompt"]  # not a word about the hidden T-shirt
    assert "worn open" not in body["prompt"]


@pytest.mark.parametrize("mid", [HOODIE, CARDIGAN, {**HOODIE, "type": "zip_hoodie"}, {**HOODIE, "type": "waistcoat"}, {**CARDIGAN, "type": "kimono"}])
def test_under_a_sweater_or_cardigan_the_shirt_is_buttoned(mid):
    ps = [TryOnPiece(**p) for p in (TEE, OVER, mid)]
    fronts = ["closed", "full_opening", "full_opening"]
    assert "is worn done up" in tryon._layering(ps, fronts) and tryon._hidden(ps, fronts) == {0}
    assert _post("try-6", [TEE, OPEN, mid]).status_code == 422


@pytest.mark.parametrize("is_open", [True, False])
def test_every_allowed_choice_fits_in_three_photos_with_no_two_tops_together(is_open):
    tried = 0
    for size in range(1, 7):
        for choice in itertools.combinations((TEE, OPEN if is_open else OVER, HOODIE, COAT, JEANS, SHOES, HAT), size):
            try:
                req = TryOnRequest(pieces=choice)
            except ValueError:
                continue
            ps = sorted(req.pieces, key=tryon._order)
            groups = tryon._groups(ps, tryon._hidden(ps, None))
            assert len(groups) <= 3
            assert all(sum(tryon_layer(ps[n].slot, ps[n].type) in tryon.UPPER for n in g) < 2 for g in groups)
            tried += 1
    assert tried == (79 if is_open else 126)


@pytest.mark.parametrize("pieces", [
    [OVER, {**TEE, "type": "polo"}], [OVER, {**TEE, "type": "rugby_shirt"}], [OVER, {**TEE, "type": "blouse"}],  # these replace the shirt
    [OVER, {**TOP, "slot": "one_piece", "type": "dress"}], [OVER, {**SHIRT, "id": "w10"}],
    [OPEN], [{**TEE, "worn_open": True}, OVER], [TEE, {**COAT, "worn_open": True}],
    [TEE, OVER, HOODIE, COAT, JEANS, SHOES, HAT]])  # seven
def test_a_choice_against_the_rules_is_refused_before_anything_is_counted(pieces):
    assert _post("try-7", pieces).status_code == 422
    assert [asyncio.run(m.usage().used("try-7", k)) for k in ("tryon_day", "tryon_month", "render_month")] == [0, 0, 0]


def test_a_shirt_redrawn_after_a_fault_uses_one_right(use):
    use(Fal(*SHOTS), _report("", "closure"), _report("", ""))
    assert _post("try-8", [TEE, OPEN]).json()["remaining"] == 59


def _pair(monkeypatch, shirt, inner_sleeve="inside", tee=None, front=None, **drawn):
    """How the check settles a T-shirt (first) under a shirt (second); also returns what Claude was told."""
    told = []
    row = {"front_photo": "full_opening", "front_drawn": "full_opening", "worn_open": True, "drawn_points": [], "problem": "none",
           "broken": "none", "verdict": "ok", "note": ""}

    async def fake(**kw):
        if kw["tool"]["name"] == "read_shirt_front":
            if front is None:
                raise RuntimeError("no answer")
            return {"between": "", "front": front}, {}
        told.append(kw["content"][-1]["text"])
        return {"sleeves": "normal", "inner_sleeve": inner_sleeve, "body": "none", "pieces": [
            {**row, "n": 1, "front_photo": "closed", "front_drawn": "closed", "worn_open": False, **(tee or {})}, {**row, "n": 2, **drawn}]}, {}
    monkeypatch.setattr(llm, "call_tool", fake)
    image = _plain("#FFFFFF")
    pieces = asyncio.run(llm.check_tryon([image] * 2, image, [TryOnPiece(**TEE), TryOnPiece(**shirt)], "tr"))["pieces"]
    return *pieces, told[0]


def test_the_check_follows_the_open_or_buttoned_choice(monkeypatch):
    tee, shirt, told = _pair(monkeypatch, OPEN)
    assert tee["broken"] == shirt["broken"] == "none" and "Garment 2 is meant to be worn open over garment 1" in told
    _, shirt, _ = _pair(monkeypatch, OPEN, worn_open=False)
    assert shirt["broken"] == "closure" and "hang open" in shirt["problem"] and shirt["note"] == "Önü açık olmalıydı, ilikli çizildi"
    assert _pair(monkeypatch, OPEN, worn_open=False, front_drawn="hidden")[1]["broken"] == "none"  # a closed coat over it
    _, shirt, told = _pair(monkeypatch, OVER)
    assert shirt["broken"] == "closure" and shirt["note"] == "Önü açık bırakıldı" and "meant to be worn open" not in told
    assert _pair(monkeypatch, OVER, worn_open=False)[1]["broken"] == "none"


def test_the_shirt_front_is_asked_on_its_own_and_that_answer_counts(monkeypatch):
    """The first real trial: asked for buttoned, drawn open, and the long comparison said worn_open=false, "ok"."""
    assert _pair(monkeypatch, OVER, front="open", worn_open=False)[1]["broken"] == "closure"
    assert _pair(monkeypatch, OVER, front="buttoned", worn_open=True)[1]["broken"] == "none"
    assert _pair(monkeypatch, OPEN, front="buttoned", worn_open=True)[1]["broken"] == "closure"
    assert _pair(monkeypatch, OPEN, front="hidden", worn_open=False)[1]["broken"] == "none"
    # no clear answer: the comparison decides, as before
    assert _pair(monkeypatch, OVER, front="unclear", worn_open=True)[1]["broken"] == "closure"


def test_a_redraw_that_opens_the_shirt_does_not_replace_a_buttoned_one(monkeypatch):
    fine = {"type": "x", "verdict": "ok", "broken": "none", "problem": "", "note": ""}
    faults, shots = ["colour", "closure"], ["first", "second"]

    async def draw(*a):
        return shots.pop(0)

    async def check(*a):
        return {"pieces": [fine, {**fine, "verdict": "wrong", "broken": faults.pop(0), "problem": "p"}], "body": ""}
    monkeypatch.setattr(tryon, "_draw", draw)
    shot, _, drawn = asyncio.run(tryon.try_on([TryOnPiece(**TEE), TryOnPiece(**OVER)], "menswear", "tr", None, check))
    assert (shot, drawn) == ("first", 2)


def test_the_tshirt_under_an_open_shirt_is_checked_for_colour_and_logo(monkeypatch):
    logo = {"broken": "wrong_logo", "verdict": "wrong", "problem": "another logo", "note": "Logo farklı"}
    assert _pair(monkeypatch, OPEN, tee=logo)[0]["broken"] == "wrong_logo"
    shade = {"broken": "colour", "verdict": "wrong", "problem": "blue", "note": "Mavi"}
    assert _pair(monkeypatch, OPEN, tee=shade)[0]["broken"] == "colour"
    assert {"wrong_logo", "colour"} <= tryon.SERIOUS


def test_a_tshirt_sleeve_outside_the_shirt_is_a_serious_fault(monkeypatch):
    for shirt, is_open in ((OPEN, True), (OVER, False)):
        p = _pair(monkeypatch, shirt, inner_sleeve="outside", worn_open=is_open)[1]
        assert (p["verdict"], p["broken"], p["note"]) == ("wrong", "sleeves", "İçteki parçanın kolu dışarıda çizildi")
    assert "sleeves" in tryon.SERIOUS and "inner_sleeve" in llm.TRYON_CHECK_TOOL["input_schema"]["required"]
    assert "are inside the sleeves of" in tryon._layering([TryOnPiece(**TEE), TryOnPiece(**OPEN)])
    # no shirt over a T-shirt: the answer means nothing
    assert _check(monkeypatch, SHOTS[0], COAT)["broken"] == "none"


@pytest.mark.parametrize("gtype, slot, said", [
    ("tshirt", "top", "short"), ("polo", "top", "short"), ("camp_shirt", "top", "short"), ("tank", "top", "none"),
    ("waistcoat", "top", "none"), ("gilet", "outer", "none"), ("dress", "one_piece", "none"),
    ("shirt", "top", "long"), ("knit", "top", "long"), ("coat", "outer", "long"), ("shirt_dress", "one_piece", "long")])
def test_sleeves_are_as_long_as_the_garments_own(gtype, slot, said):
    p = tryon.build_prompt([TryOnPiece(**{**TEE, "slot": slot, "type": gtype})], [[0]])
    assert ("ending at the wrist" in p, "short sleeve ends above the elbow" in p, "gets no sleeves" in p) == (
        said == "long", said == "short", said == "none")


def test_the_outermost_garment_sets_the_sleeves():
    def said(*pieces):
        return tryon._layering([TryOnPiece(**p) for p in pieces])

    assert "ending at the wrist" in said(TEE, COAT) and "above the elbow" not in said(TEE, COAT)
    short_over_long = said({**TEE, "type": "longsleeve"}, {**OPEN, "type": "camp_shirt"})
    assert "or the longer sleeve of the garment underneath" in short_over_long and "ending at the wrist" not in short_over_long


def test_the_paid_trial_asks_only_for_looks_the_server_takes():
    from evals.tryon_models import layer_looks, shirt_looks

    read = {"photo": "x.jpg", "color_hex": "#FFFFFF"}
    for tee, shirt, sweater in ((("top", "tshirt"), ("top", "linen_shirt"), ("outer", "cardigan")),
                                (("top", "polo"), ("top", "blouse"), ("outer", "jacket"))):  # read wrong from the photo
        looks = shirt_looks(*({**read, "slot": s, "type": t} for s, t in (tee, shirt, sweater)))
        reqs = [TryOnRequest(pieces=[{**p, "id": str(n), "image_b64": PHOTO} for n, p in enumerate(look)]) for look in looks]
        assert [[tryon_layer(p.slot, p.type) for p in r.pieces] for r in reqs] == [["base", "shirt"], ["base", "shirt"], ["base", "shirt", "mid"]]
        assert [any(p.worn_open for p in r.pieces) for r in reqs] == [True, False, False]
    layers = layer_looks(*({**read, "slot": s, "type": t} for s, t in (
        ("top", "polo"), ("outer", "jacket"), ("top", "knit"), ("bottom", "trousers"), ("shoes", "sneakers"), ("top", "tshirt"))))
    reqs = [TryOnRequest(pieces=[{**p, "id": str(n), "image_b64": PHOTO} for n, p in enumerate(look)]) for look in layers]
    assert [len(r.pieces) for r in reqs] == [6] and [tryon_layer(p.slot, p.type) for p in reqs[0].pieces][:4] == ["base", "shirt", "mid", "outer"]


def test_a_long_note_is_cut_between_words():
    assert llm._short("bordo manşet eklenmiş", 15) == "bordo manşet…" and llm._short("kısa", 15) == "kısa"


def test_another_brands_logo_is_redrawn(use):
    assert use(Fal(*SHOTS), _report("wrong_logo", "", ""), OK)()[0] == SHOTS[1]


def test_draws_on_our_model_with_the_cheap_model(use):
    fal = Fal(SHOTS[0])
    shot, verdicts, drawn = use(fal, OK)()
    assert shot == SHOTS[0] and drawn == 1 and [v.verdict for v in verdicts] == ["ok"] * 3
    url, body = fal.bodies[0]
    assert url.endswith("flux-2/flash/edit") and len(body["image_urls"]) == 4 and body["sync_mode"] is True
    assert body["image_urls"][0] == "data:image/jpeg;base64,c3RvY2s="  # "stock"


def test_five_pieces_are_one_drawing_with_four_photos_and_verdicts_in_the_order_asked(use):
    fal = Fal(SHOTS[0])
    _, verdicts, drawn = use(fal, _report("", "", "", "", "detail"))([COAT, SHOES, HOODIE, JEANS, TEE])
    body = fal.bodies[0][1]
    assert drawn == 1 and len(body["image_urls"]) == 4 and "Left half of image 4: the" in body["prompt"]
    assert [v.id for v in verdicts] == ["w6", "w3", "w5", "w2", "w4"] and verdicts[1].verdict == "wrong"
    sheet = Image.open(io.BytesIO(base64.b64decode(body["image_urls"][3].split(",", 1)[1])))
    assert sheet.size == (1536, 1024)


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


def test_endpoint_counts_one_per_look(use):
    use(Fal(SHOTS[0], *SHOTS), OK, _report("", "", "", ""))
    assert _post("try-1", [TEE]).json()["remaining"] == 59
    assert _post("try-1", [TEE, HOODIE, COAT, JEANS]).json()["remaining"] == 58
    me = client.get("/v1/me", headers={"X-Dev-Tier": "plus", "X-Install-Id": "try-1"}).json()
    assert me["tryons_left"] == 58 and me["renders_left"] == 58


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
    monkeypatch.setitem(m.LIMITS["plus"], "render_month", 0)
    r = _post("try-3")
    assert r.status_code == 429 and r.json()["detail"] == "RENDER_LIMIT"
    assert [asyncio.run(m.usage().used("try-3", k)) for k in ("tryon_day", "tryon_month", "render_month")] == [0, 0, 0]


@pytest.mark.parametrize("pieces", [[], [TOP, TEE], [TOP, {**TOP, "slot": "one_piece", "type": "dress"}]])
def test_endpoint_wants_one_piece_per_layer(pieces):
    assert _post("try-4", pieces).status_code == 422


def test_there_are_two_models_and_no_section_gets_the_man():
    assert sorted(p.stem for p in tryon.ASSETS.glob("*.jpg")) == ["menswear", "womenswear"]
    tryon.stock_photo.cache_clear()
    photos = {fit: client.get(f"/v1/tryon/model/{fit}").content for fit in ("menswear", "womenswear", "unisex")}
    assert photos["unisex"] == photos["menswear"] != photos["womenswear"]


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


def test_an_incomplete_comparison_is_asked_once_more(monkeypatch):
    row = {"front_photo": "none", "front_drawn": "none", "drawn_points": [], "problem": "none", "broken": "none", "verdict": "ok", "note": ""}
    full = [{"n": n, **row} for n in (1, 2, 3)]
    uri = "data:image/jpeg;base64," + PHOTO

    def check(*answers):
        left = list(answers)

        async def fake(**kw):
            return {"sleeves": "normal", "body": "none", "pieces": left.pop(0)}, {}
        monkeypatch.setattr(llm, "call_tool", fake)
        return len(asyncio.run(llm.check_tryon([uri] * 3, uri, PIECES, "tr"))["pieces"]), len(left)

    assert check(full[:2], full) == (3, 0)
    assert check(json.dumps(full), full) == (3, 1)  # a list sent as text is still a list
    assert check([{**p, "n": p["n"] - 1} for p in full], full) == (3, 1)  # counted from 0
    with pytest.raises(RuntimeError):
        check(full[:2], full[1:], full)


def test_no_image_data_in_logs(use, caplog):
    with caplog.at_level(logging.DEBUG, logger="sensea.tryon"):
        use(Fal(SHOTS[0], 500), _report("colour", "", ""))()
    assert PHOTO[:40] not in caplog.text and "base64" not in caplog.text


# ---- the first drawing is shown at once, its correction follows ----------------------
def _early(use, reports, second=SHOTS[1], ask=True, other=False):
    """Asks for a try-on as a signed-in Plus user while the second drawing is held back; returns (first answer, was the
    correction still being drawn then, the corrected answer, try-ons left, drawings made)."""
    async def go():
        gate = asyncio.Event()
        fal = Fal(SHOTS[0], second)

        async def slow(request):
            if fal.bodies:
                await gate.wait()
            return fal(request)
        use(fal, *reports)
        tryon._client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(slow))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=m.app), base_url="http://test") as c:
            async def signed():
                r = await c.post("/v1/auth/register", json={**AGREED, "email": f"{uuid.uuid4().hex}@sensea.app", "password": "correct horse"})
                return {"Authorization": f"Bearer {r.json()['token']}", "X-Dev-Tier": "plus"}
            me = await signed()
            asked = asyncio.create_task(c.post("/v1/wardrobe/tryon", headers=me, json={
                "pieces": [TOP, JEANS, SHOES], "fit": "menswear", **({"early": True} if ask else {})}))
            await asyncio.wait({asked}, timeout=0.5)
            waiting = not asked.done()
            if waiting:
                gate.set()
            first = await asked
            drawings = len(fal.bodies)
            gate.set()
            key = first.json().get("fixing") if first.status_code == 200 else None
            fixed = key and await c.post("/v1/wardrobe/tryon/fixed", headers=await signed() if other else me, json={"fixing": key})
            left = (await c.get("/v1/me", headers=me)).json()["tryons_left"]
            return first, waiting, fixed, left, drawings
    return asyncio.run(go())


@pytest.fixture(autouse=True)
def _real_client(monkeypatch):
    monkeypatch.setattr(tryon, "_client", tryon._client)  # put back after a test that swaps it by hand


def test_a_faulty_first_drawing_is_shown_at_once_and_its_correction_follows_for_one_right(use):
    first, waited, fixed, left, _ = _early(use, [_report("colour", "", ""), OK])
    assert not waited and first.json()["image"] == SHOTS[0] and first.json()["pieces"][0]["verdict"] == "wrong"
    assert fixed.json()["image"] == SHOTS[1] and fixed.json()["pieces"][0]["verdict"] == "ok" and not fixed.json()["fixing"]
    assert left == first.json()["remaining"] == fixed.json()["remaining"] == 59


def test_the_first_drawing_stays_when_its_correction_fails(use):
    _, _, fixed, left, _ = _early(use, [_report("colour", "", "")], second=500)
    assert fixed.json()["image"] == SHOTS[0] and left == 59


def test_a_good_drawing_and_an_older_app_get_one_answer(use):
    first, _, fixed, _, drawings = _early(use, [OK])
    assert first.json()["fixing"] is None and fixed is None and drawings == 1
    first, waited, _, _, _ = _early(use, [_report("colour", "", ""), OK], ask=False)
    assert waited and first.json()["image"] == SHOTS[1] and first.json()["fixing"] is None


def test_a_broken_body_is_never_shown_first(use):
    first, waited, _, _, _ = _early(use, [_report("", "", "", body="three arms"), OK])
    assert waited and first.json()["image"] == SHOTS[1]
    first, _, _, left, _ = _early(use, [_report("", "", "", body="three arms")] * 2)
    assert first.status_code == 502 and left == 60


def test_a_correction_is_only_for_the_account_that_asked(use):
    assert _early(use, [_report("colour", "", ""), OK], other=True)[2].status_code == 404


# ---- the top inside or outside the trousers (the numbers are the owner's scenarios) ----------------------
BLOUSE = {**TEE, "type": "blouse"}
TROUSERS = {**JEANS, "type": "trousers"}
BELT = {**SHOES, "id": "w10", "slot": "accessory", "type": "belt", "color_hex": "#3B2A20"}
DRESS = {**TOP, "slot": "one_piece", "type": "dress"}


def _asked(pieces, tuck=None):
    """The pieces as the endpoint hands them on, inner to outer."""
    req = TryOnRequest(pieces=pieces, **({"tuck": tuck} if tuck is not None else {}))
    return sorted(req.pieces, key=tryon._order)


def _said(pieces, tuck=None):
    ps = _asked(pieces, tuck)
    return tryon.build_prompt(ps, tryon._groups(ps, tryon._hidden(ps, None)), ["plain"] * len(ps))


SNAPSHOT = json.loads((Path(__file__).parent / "tryon_prompts.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("look", SNAPSHOT)
def test_tuck_12_without_a_choice_the_prompt_is_the_one_from_before(look):
    pieces = [{**p, "image_b64": PHOTO} for p in SNAPSHOT[look]["pieces"]]
    assert _said(pieces) == SNAPSHOT[look]["prompt"]


def test_tuck_13_the_prompt_says_inside_or_outside():
    white = tryon._name(TryOnPiece(**TEE))
    inside, outside = _said([TEE, JEANS], "in"), _said([TEE, JEANS], "out")
    assert f"The {white} is tucked in: its hem is inside the waistband" in inside and "untucked" not in inside
    assert f"The {white} is worn untucked: its whole hem hangs loose" in outside and "is tucked in:" not in outside
    p = _said([TEE, OPEN, JEANS], "in")  # the T-shirt inside, the open shirt always outside
    assert f"The {white} is tucked in" in p and "always hangs loose outside, never tucked in" in p and "from neckline to waistband" in p
    navy = tryon._name(TryOnPiece(**OVER))
    p = _said([TEE, OVER, JEANS], "in")  # buttoned: the shirt, and still not a word about the T-shirt
    assert f"The {navy} is tucked in" in p and "down to the waistband" in p and white not in p


def test_tuck_a_belt_shows_when_the_top_is_inside_and_is_left_out_when_it_hangs_over(use):
    assert "The belt is worn at that waistband" in _said([TEE, JEANS, BELT], "in")
    fal = Fal(SHOTS[0])
    use(fal, OK)
    r = client.post("/v1/wardrobe/tryon", json={"pieces": [TEE, JEANS, BELT], "fit": "menswear", "tuck": "out"},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": "tuck-belt"}).json()
    assert len(fal.bodies[0][1]["image_urls"]) == 3 and "belt (" not in fal.bodies[0][1]["prompt"]
    assert [p["verdict"] for p in r["pieces"]] == ["ok", "ok", None]


@pytest.mark.parametrize("pieces", [[DRESS, SHOES], [TEE, HOODIE, JEANS], [TEE, OVER, CARDIGAN, JEANS], [TEE, SHOES],
                                    [{**TEE, "type": "crop_tee"}, JEANS], [{**TEE, "type": "bodysuit"}, OPEN, JEANS]])
def test_tuck_14_a_choice_that_does_not_apply_is_dropped(use, pieces):
    assert _said(pieces, "in") == _said(pieces) and not any(p.tuck for p in _asked(pieces, "in"))
    use(Fal(SHOTS[0]), _report(*[""] * 4))
    assert client.post("/v1/wardrobe/tryon", json={"pieces": pieces, "fit": "menswear", "tuck": "in"},
                       headers={"X-Dev-Tier": "plus", "X-Install-Id": f"tuck-14-{uuid.uuid4().hex}"}).status_code == 200


@pytest.mark.parametrize("value", ["half", "", 5, None, ["in"], {"a": 1}])
def test_tuck_15_an_unknown_choice_is_dropped(value):
    r = client.post("/v1/wardrobe/tryon", json={"pieces": [TEE, JEANS], "tuck": value},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": f"tuck-15-{uuid.uuid4().hex}"})
    assert r.status_code == 200 and _said([TEE, JEANS], value) == _said([TEE, JEANS])
    # nor can it be slipped in on a piece
    assert not any(p.tuck for p in TryOnRequest(pieces=[{**TEE, "tuck": "in"}, JEANS]).pieces)


def _tucked(report, wrong=True):
    return {**report, "tuck": "the top was left hanging out" if wrong else ""}


def test_tuck_16_a_wrong_waist_is_redrawn_once_for_one_right(use):
    ask = {"json": {"pieces": [TEE, JEANS], "fit": "menswear", "tuck": "in"}, "headers": {"X-Dev-Tier": "plus", "X-Install-Id": "tuck-16"}}
    fal = Fal(*SHOTS)
    use(fal, _tucked(_report("", "")), _tucked(_report("", ""), False))
    r = client.post("/v1/wardrobe/tryon", **ask).json()
    assert r["image"] == SHOTS[1] and r["remaining"] == 59 and "left hanging out" in fal.bodies[1][1]["prompt"]
    assert fal.bodies[1][0].endswith("fal-ai/flux-2/edit")
    use(Fal(*SHOTS), _tucked(_report("", "")), _tucked(_report("", "")))  # wrong again: the first one stays
    r = client.post("/v1/wardrobe/tryon", **ask).json()
    assert r["image"] == SHOTS[0] and r["remaining"] == 58


def test_tuck_16_the_second_drawing_wins_only_when_it_mended_something_else(use, caplog):
    pieces = [{**TEE, "tuck": "in"}, JEANS]
    with caplog.at_level(logging.WARNING, logger="sensea.tryon"):
        assert use(Fal(*SHOTS), _tucked(_report("colour", "")), _tucked(_report("", "")))(pieces)[0] == SHOTS[1]
    assert "still has the top outside after a redraw" in caplog.text
    # a right waist isn't given up for a better colour
    assert use(Fal(*SHOTS), _report("colour", ""), _tucked(_report("", "")))(pieces)[0] == SHOTS[0]


WAISTS = {"in": {"waistband": "visible", "hem": "none"}, "out": {"waistband": "covered", "hem": "hanging"},
          "partly": {"waistband": "partly", "hem": "partly"}, "hidden": {"waistband": "unclear", "hem": "unclear"}}


@pytest.mark.parametrize("waistband,hem,read", [
    ("visible", "none", "in"), ("partly", "none", "in"), ("covered", "hanging", "out"), ("visible", "hanging", "in"), ("visible", "partly", ""), ("covered", "none", ""),
    ("partly", "partly", ""), ("partly", "hanging", ""), ("unclear", "hanging", ""), (None, None, "")])
def test_tuck_both_things_seen_at_the_waist_have_to_fit(waistband, hem, read):
    assert llm._tucked({"waistband": waistband, "hem": hem}) == read


def _dots():
    return [{"x": 200 + 100 * i, "y": 500} for i in range(5)]


@pytest.mark.parametrize("waistband", ["visible", "partly", "covered", "unclear"])
@pytest.mark.parametrize("hem", ["blousing", "partly"])
def test_tuck_a_blousing_or_partly_tucked_top_is_not_wrong_inside(monkeypatch, waistband, hem):
    """A full blouse in a skirt was read as hanging outside and redrawn for nothing (first real trials, Dec 2026)."""
    look = {"waistband": waistband, "hem": hem}
    monkeypatch.setitem(WAISTS, "puffed", look)
    blouse, skirt = {**TEE, "type": "blouse"}, {**JEANS, "type": "skirt"}
    r, _, told = _waist(monkeypatch, "in", "puffed", "puffed", pieces=(blouse, skirt))
    assert r["tuck"] == "" and tryon._faults(r) == [] and r["pieces"][0]["verdict"] == "ok"
    assert "puffing over the waistband" in told
    # only one that clearly falls free over the skirt is wrong
    r, _, _ = _waist(monkeypatch, "in", "out", "out", pieces=(blouse, skirt))
    assert "tuck its whole hem" in r["tuck"]


@pytest.mark.parametrize("wanted, drawn, note", [
    ("#1A1A1A", "#3A3A3C", "Siyahı antrasit gibi çıktı"), ("#1A1A1A", "#222224", ""), ("#1A1A1A", "#2C2C2E", ""),
    ("#FFFFFF", "#F2E8D0", "Beyazı tam beyaz çıkmadı"), ("#FFFFFF", "#C8C8C8", "Beyazı tam beyaz çıkmadı"),
    ("#FFFFFF", "#E4E4E6", ""), ("#363636", "#4A4A4C", ""), ("#F2E8D0", "#E6DABC", "")])
@pytest.mark.parametrize("claude", [{}, {"verdict": "wrong", "broken": "colour", "note": "Rengi farklı"}])
def test_a_faded_black_or_white_is_told_but_never_redrawn(monkeypatch, wanted, drawn, note, claude):
    p = _check(monkeypatch, _plain(drawn), {**JEANS, "color_hex": wanted}, drawn_points=_dots(), **claude)
    if note:
        assert (p["verdict"], p["broken"]) == ("minor", "none")
        assert p["note"] == claude.get("note", note)
    elif claude:  # nearly black is never redrawn either, whatever the comparison says; other colours are
        assert p["broken"] == ("none" if wanted in ("#1A1A1A", "#FFFFFF") else "colour")
    else:
        assert (p["verdict"], p["note"]) == ("ok", "")


def test_a_black_piece_in_another_colour_is_still_a_serious_fault(monkeypatch):
    claude = {"verdict": "wrong", "broken": "colour", "note": "Mavi çıktı", "drawn_points": _dots()}
    for drawn in ("#2A4080", "#909090", "#7A3020"):
        assert _check(monkeypatch, _plain(drawn), JEANS, **claude)["broken"] == "colour"
    faded = {**claude, "broken": "missing"}
    assert _check(monkeypatch, _plain("#3A3A3C"), JEANS, **faded)["broken"] == "missing"


def test_a_faded_colour_joins_another_small_difference(monkeypatch):
    p = _check(monkeypatch, _plain("#3A3A3C"), JEANS, drawn_points=_dots(), verdict="minor", broken="cut", note="Paça daha dar")
    assert (p["verdict"], p["note"]) == ("minor", "Siyahı antrasit gibi çıktı. Paça daha dar")


@pytest.mark.parametrize("verdict", ["wrong", "minor", "ok"])
def test_an_invented_label_is_told_but_never_redrawn(use, monkeypatch, verdict):
    p = _check(monkeypatch, SHOTS[0], TEE, verdict=verdict, broken="added_label")
    assert p["broken"] == "none" and p["verdict"] == "minor"
    assert p["note"] == "Fotoğrafta olmayan bir etiket eklendi"
    assert _check(monkeypatch, SHOTS[0], TEE, verdict="wrong", broken="wrong_logo")["broken"] == "wrong_logo"
    assert "added_label" not in tryon.SERIOUS
    # it hides nothing else: a jacket in another hue is still redrawn
    p = _check(monkeypatch, _plain("#655135"), {**COAT, "color_hex": "#533C2C"}, drawn_points=_dots(), verdict=verdict, broken="added_label")
    assert p["broken"] == "colour"


def test_the_prompt_names_black_and_white_plainly_and_forbids_labels():
    said = _said([{**TEE, "color_hex": "#FFFFFF"}, {**JEANS, "color_hex": "#1E1E1E"}])
    assert "the black jeans, main colour #1E1E1E, deep black, not charcoal or grey" in said
    assert "the white tshirt, main colour #FFFFFF, clean white, not cream" in said
    assert "Do not add any label, tag, logo or lettering that its photo does not show" in said
    grey = _said([{**TEE, "color_hex": "#F2E8D0"}, {**JEANS, "color_hex": "#363636"}])
    assert "deep black" not in grey and "clean white" not in grey


def test_tuck_a_loose_top_is_named_first_and_what_it_covers_is_not_told():
    ps = _asked([TEE, JEANS], "out")
    said = tryon.build_prompt(ps, tryon._groups(ps), ["crew neck", "black, belt with metal buckle, high waistband, straight leg"])
    assert said.index("hangs loose over the hips, untucked") < said.index("Image 2") and "grey tank top hangs over the shorts" in said
    assert "(black, straight leg)" in said and "buckle" not in said
    ps = _asked([TEE, JEANS], "in")
    assert "belt with metal buckle, high waistband" in tryon.build_prompt(
        ps, tryon._groups(ps), ["crew neck", "black, belt with metal buckle, high waistband, straight leg"])


def _waist(monkeypatch, tuck, *looks, pieces=(TEE, JEANS), front="unclear", **drawn):
    """The report of a drawing whose waist reads as `looks`, one after the other; and how often it was looked at."""
    row = {"front_photo": "closed", "front_drawn": "closed", "worn_open": False, "drawn_points": [], "problem": "none",
           "broken": "none", "verdict": "ok", "note": ""}
    left, told = list(looks), []

    async def fake(**kw):
        if kw["tool"]["name"] == "read_waist":
            a = left.pop(0)
            if isinstance(a, Exception):
                raise a
            return {"seen": "", **WAISTS.get(a, {"waistband": a, "hem": a})}, {}
        if kw["tool"]["name"] == "read_shirt_front":
            return {"between": "", "front": front}, {}
        told.append(kw["content"][-1]["text"])
        return {"sleeves": "normal", "inner_sleeve": "none", "body": "none",
                "pieces": [{**row, "n": n, **drawn.get(p["type"], {})} for n, p in enumerate(pieces, 1)]}, {}
    monkeypatch.setattr(llm, "call_tool", fake)
    image = _plain("#FFFFFF")
    ps = _asked(pieces, tuck)
    r = asyncio.run(llm.check_tryon([image] * len(ps), image, ps, "tr"))
    return r, len(looks) - len(left), told[0]


def test_tuck_16_the_code_decides_from_what_is_seen_at_the_waist(monkeypatch):
    r, looked, told = _waist(monkeypatch, "in", "in")
    assert r["tuck"] == "" and looked == 1 and "tucked in on purpose" in told and tryon._faults(r) == []
    r, looked, _ = _waist(monkeypatch, "in", "out", "out")
    assert looked == 2 and "tuck its whole hem" in r["tuck"] and r["pieces"][0]["note"] == "İçeride olmalıydı, dışarıda çizildi"
    assert r["pieces"][0]["verdict"] == "wrong" and tryon._faults(r) == [r["tuck"]]
    r, _, told = _waist(monkeypatch, "out", "in", "in")
    assert "must hang loose" in r["tuck"] and r["pieces"][0]["note"] == "Dışarıda olmalıydı, içeride çizildi" and "tucked in on purpose" not in told and "hangs over the waist on purpose" in told
    assert _waist(monkeypatch, None)[1] == 0  # no choice: not asked at all


@pytest.mark.parametrize("second", ["in", "partly", "hidden", "unclear", RuntimeError("down")])
def test_tuck_two_looks_that_disagree_never_cause_a_redraw(monkeypatch, second):
    r, looked, _ = _waist(monkeypatch, "in", "out", second)
    assert looked == 2 and r["tuck"] == "" and tryon._faults(r) == [] and r["pieces"][0]["verdict"] == "ok"


@pytest.mark.parametrize("seen", ["hidden", "partly", "unclear", "something else", RuntimeError("down")])
def test_tuck_17_a_waist_that_is_not_seen_is_no_fault(monkeypatch, seen):
    r, looked, _ = _waist(monkeypatch, "in", seen, pieces=(TEE, JEANS, COAT))
    assert looked == 1 and r["tuck"] == "" and tryon._faults(r) == []


def test_tuck_17_no_redraw_without_a_fault(use):
    assert use(Fal(SHOTS[0]), _tucked(_report("", ""), False))([{**TEE, "tuck": "in"}, JEANS])[2] == 1


def test_tuck_18_a_failed_drawing_gives_the_month_back_but_not_the_attempt(use):
    use(Fal(500, 500))
    r = client.post("/v1/wardrobe/tryon", json={"pieces": [TEE, JEANS], "fit": "menswear", "tuck": "in"},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": "tuck-18"})
    assert r.status_code == 502
    assert [asyncio.run(m.usage().used("tuck-18", k)) for k in ("tryon_day", "tryon_month", "render_month")] == [1, 0, 0]


@pytest.mark.parametrize("tuck", [None, "in", "out"])
def test_tuck_19_the_other_checks_say_the_same(monkeypatch, tuck):
    def broken(pieces=(TEE, JEANS), **drawn):
        r, _, _ = _waist(monkeypatch, tuck, tuck or "in", pieces=pieces, **drawn)
        return [p["broken"] for p in r["pieces"]]

    assert broken() == ["none", "none"]
    assert broken(jeans={"broken": "colour", "verdict": "wrong"}) == ["none", "colour"]
    assert broken((TEE, {**JEANS, "color_hex": "#B02020"}), jeans={"drawn_points": [{"x": 200 + 100 * i, "y": 500} for i in range(5)]})[0] == "none"
    assert broken((OVER, JEANS), shirt={"front_photo": "full_opening", "front_drawn": "full_opening", "worn_open": True}) == ["closure", "none"]
    assert broken((TEE, OPEN, JEANS), shirt={"front_photo": "full_opening", "front_drawn": "full_opening"}) == ["none", "closure", "none"]
    assert broken(tshirt={"broken": "wrong_logo", "verdict": "wrong"}) == ["wrong_logo", "none"]
    # a fault of the waist doesn't cover up another one
    if tuck:
        other = "out" if tuck == "in" else "in"
        r, _, _ = _waist(monkeypatch, tuck, other, other, tshirt={"broken": "colour", "verdict": "wrong"})
        assert len(tryon._faults(r)) == 2


def test_a_buttoned_shirt_is_not_called_a_pullover_drawn_open(monkeypatch):
    """First real trial of the tuck: the shirt was right, its photo had been read as closed."""
    r, _, _ = _waist(monkeypatch, None, pieces=(SHIRT, JEANS), front="buttoned", shirt={"front_photo": "closed"})
    assert r["pieces"][0]["broken"] == "none"
    r, _, _ = _waist(monkeypatch, None, pieces=(SHIRT, JEANS), front="open", shirt={"front_photo": "closed"})
    assert r["pieces"][0]["broken"] == "closure" and "button it up" in r["pieces"][0]["problem"]


def test_tuck_a_wide_belt_the_top_hangs_over_is_not_missing(monkeypatch):
    belt = {**BELT, "type": "wide_belt"}
    gone = {"broken": "missing", "verdict": "wrong", "note": "Kemer yok"}
    p = _waist(monkeypatch, "out", "out", pieces=(TEE, JEANS, belt), wide_belt=gone)[0]["pieces"][2]
    assert (p["verdict"], p["broken"], p["note"]) == (None, "none", "")
    assert _waist(monkeypatch, "in", "in", pieces=(TEE, JEANS, belt), wide_belt=gone)[0]["pieces"][2]["broken"] == "missing"


def test_tuck_11_lists_and_default_are_the_same_as_in_the_app():
    twin = json.loads((Path(__file__).parents[2] / "mobile" / "tests" / "tryonLayers.json").read_text(encoding="utf-8"))
    assert set(twin["noTuck"]) == NO_TUCK
    tops, bottoms = ([t for t, x in twin["layers"].items() if x in layers] for layers in (("base", "shirt"), ("bottom",)))
    inside = {(t, b) for t in tops for b in bottoms if tuck_default(t, b) == "in"}
    assert inside == set(itertools.product(twin["tuckIn"]["tops"], twin["tuckIn"]["bottoms"]))


def test_tuck_the_enlarged_waist_is_cut_from_the_middle_of_the_picture():
    im = Image.open(io.BytesIO(base64.b64decode(llm._waist_crop(_plain("#336699")).split(",", 1)[1])))
    assert im.size == (360, 320)  # 60% x 40% of 300 x 400, twice as large


def test_tuck_the_choice_is_counted_by_name_only():
    assert "tryon_tuck_change" in m.EVENTS


def test_tuck_the_paid_trial_asks_only_for_looks_the_server_takes():
    from evals.tryon_models import tuck_looks

    read = {"photo": "x.jpg", "color_hex": "#FFFFFF"}
    for types in (("shirt", "chinos", "tshirt", "jeans", "blouse", "skirt"), ("jacket", "jeans", "polo", "trousers", "tshirt", "dress")):
        looks = tuck_looks(*({**read, "slot": "top", "type": t} for t in types))
        reqs = [TryOnRequest(pieces=[{**p, "id": str(n), "image_b64": PHOTO} for n, p in enumerate(x["pieces"])], tuck=x["tuck"]) for x in looks]
        assert [r.tuck for r in reqs] == ["in", "out", "in", "out", "in", "in"]
        assert [next(p.type for p in r.pieces if p.tuck) for r in reqs[2:5]] == ["tshirt"] * 3 and looks[-1]["fit"] == "womenswear"
    assert len(tuck_looks(*({**read, "slot": "top", "type": t} for t in types[:4]))) == 5
