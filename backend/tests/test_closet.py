"""Outfits from the user's own clothes, with and without a feeling (app/closet.py)."""

import asyncio
import json
import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import closet, consent, images, llm, main, outfit_text, tryon
from app.catalog import GARMENTS, OCCASIONS
from app.color_validation import tones
from app.fallback import recommend_fallback
from app.schemas import OutfitItem, RecommendRequest
from tests.agreed import AGREED
from tests.test_accounts import _auth, _email

client = TestClient(main.app)
PLUS = {"X-Dev-Tier": "plus"}
SEASONS = ["winter", "spring", "summer", "autumn"]
FEELING_WORDS = outfit_text._FEELING

W, K, G, N, S, D, BR, OL, RED = "#F4F4F2 #1C1C22 #9A9AA0 #1F2A44 #C9B79A #465D82 #6B4A34 #5E6144 #C8323C".split()


def own(*rows):
    out = []
    for n, (t, c, *rest) in enumerate(rows):
        warmth = rest[0] if rest else "medium"
        out.append({"id": f"{t}{n}", "slot": GARMENTS[t], "type": t, "name": f"Benim {t}", "color_hex": c, "color_name": "Gri", "warmth": warmth,
                    **(rest[1] if len(rest) > 1 else {})})
    return out


TEE, JEANS = ("tshirt", W, "light"), ("jeans", D)
MEN = own(("tshirt", W, "light"), ("tshirt", K, "light"), ("shirt", W, "light"), ("hoodie", G), ("knit", N, "warm"), ("jeans", D), ("chinos", S),
          ("trousers", G), ("joggers", G), ("shorts", S, "light"), ("sneakers", W), ("boots", K, "warm"), ("loafers", BR), ("jacket", N), ("coat", K, "warm"), ("belt", BR))
WOMEN = own(("tshirt", W, "light"), ("blouse", S, "light"), ("knit", G, "warm"), ("shirt", W, "light"), ("sweatshirt", G), ("jeans", D), ("trousers", K), ("skirt", S),
            ("leggings", K), ("dress", K, "light"), ("knit_dress", BR, "warm"), ("sneakers", W), ("boots", K, "warm"), ("coat", S, "warm"), ("bag", K))


def req(wardrobe, **kw):
    return RecommendRequest(**{"locale": "tr", "own_only": True, "wardrobe": wardrobe, "season": "spring", "fit": "menswear", **kw})


def ask(wardrobe, headers=PLUS, **kw):
    body = {"locale": "tr", "own_only": True, "wardrobe": wardrobe, "season": "spring", "fit": "menswear", "types_version": 3, "all_types": True, **kw}
    return client.post("/v1/recommend", json=body, headers={"X-Install-Id": uuid.uuid4().hex, **headers})


def slots(o):
    return {i["slot"] for i in o["items"]}


def all_text(o):
    return " ".join(o[k] or "" for k in ("title", "vibe", "why", "why_colors", "why_pieces", "tip"))


# ---------------------------------------------------------------- what is accepted
def test_empty_text_needs_a_wardrobe():
    with pytest.raises(ValidationError):
        RecommendRequest(text="  ")
    assert RecommendRequest(text="  ", wardrobe=[]).plain
    assert client.post("/v1/recommend", json={"text": "", "style": "casual"}, headers={**PLUS, "X-Install-Id": "x" * 12}).status_code == 422
    assert client.post("/v1/recommend", json={"style": "casual"}, headers={**PLUS, "X-Install-Id": "x" * 12}).status_code == 422


def test_without_plus_the_feeling_stays_required():
    r = ask(MEN, headers={})
    assert (r.status_code, r.json()["detail"]) == (402, "PLUS_REQUIRED")
    r = ask(MEN, headers={}, text="mutluyum")  # as before: the wardrobe is left out
    assert r.status_code == 200 and not r.json()["uses_wardrobe"] and not r.json()["plain"] and r.json()["emotions"]


def test_an_older_app_gets_what_it_always_got():
    body = {"text": "sakinim", "wardrobe": own(TEE, JEANS), "fit": "menswear"}  # no new fields
    r = client.post("/v1/recommend", json=body, headers={**PLUS, "X-Install-Id": uuid.uuid4().hex}).json()
    assert r["dominant"] == "calm" and r["emotions"] and r["plain"] is False and r["own_only"] is False and r["gaps"] == []
    assert all("shoes" in slots(o) for o in r["outfits"])
    assert any(i["source"] == "ai" for o in r["outfits"] for i in o["items"])


# ---------------------------------------------------------------- enough pieces or not
def used_today(install):
    return asyncio.run(main.usage().used(install, "recommend_day"))


@pytest.mark.parametrize("wardrobe, detail", [
    ([], {"code": "WARDROBE_MISSING", "missing": ["top", "bottom"]}),
    (own(TEE), {"code": "WARDROBE_MISSING", "missing": ["bottom"]}),
    (own(JEANS, ("sneakers", W)), {"code": "WARDROBE_MISSING", "missing": ["top"]}),
    (own(TEE, ("linen_pants", W, "light")), {"code": "WARDROBE_UNFIT", "slot": "bottom", "why": "thin"}),
])
def test_a_warning_takes_nothing(wardrobe, detail):
    install = uuid.uuid4().hex
    before = used_today(install)
    r = ask(wardrobe, headers={**PLUS, "X-Install-Id": install}, season="winter")
    assert (r.status_code, r.json()["detail"]) == (409, detail)
    assert used_today(install) == before
    ok = ask(own(TEE, JEANS), headers={**PLUS, "X-Install-Id": install})
    assert ok.status_code == 200 and used_today(install) == before + 1


def test_the_reason_is_told_apart():
    say = lambda w, **kw: closet.warning(req(w, **kw))  # noqa: E731
    assert say(own(TEE, JEANS), occasion="sport") == {"code": "WARDROBE_UNFIT", "slot": "bottom", "why": "occasion"}
    assert say(own(("knit", G, "warm"), ("shorts", S, "light")), season="summer") == {"code": "WARDROBE_UNFIT", "slot": "top", "why": "warm"}
    assert say(own(("dress", K, "light")), season="winter", fit="womenswear") == {"code": "WARDROBE_UNFIT", "slot": "one_piece", "why": "thin"}
    assert say(own(("dress", K, "light"), TEE), season="spring", fit="womenswear") is None


@pytest.mark.parametrize("kw", [{"season": "winter"}, {"occasion": "sport"}])
def test_create_it_anyway(kw):
    r = ask(own(TEE, ("tailored_shorts", S, "light")), anyway=True, **kw)
    assert r.status_code == 200, r.text
    o = r.json()["outfits"][0]
    assert {"top", "bottom"} <= slots(o)
    assert "°C" not in all_text(o) and "kışa" not in all_text(o)  # it doesn't claim to suit the day


def test_filling_the_gaps_is_a_request_without_the_switch():
    r = ask(own(TEE), own_only=False).json()
    assert r["plain"] and not r["own_only"]
    for o in r["outfits"]:
        assert {"top", "bottom", "shoes"} <= slots(o)
        assert not FEELING_WORDS.search(all_text(o)), all_text(o)


# ---------------------------------------------------------------- what comes out
def test_top_and_bottom_are_enough():
    r = ask(own(TEE, JEANS)).json()
    assert len(r["outfits"]) == 1  # one combination: no second one is forced
    o = r["outfits"][0]
    assert slots(o) == {"top", "bottom"}
    assert r["gaps"] == [{"slot": "shoes", "why": "none"}]
    assert not outfit_text._PLACES["shoes"].search(all_text(o))


def test_a_dress_alone_is_an_outfit():
    r = ask(own(("dress", K, "light")), fit="womenswear").json()
    assert [slots(o) for o in r["outfits"]] == [{"one_piece"}]


def test_shoes_that_dont_suit_the_weather_stay_home():
    r = ask(own(("knit", G, "warm"), JEANS, ("sandals", BR)), season="winter").json()
    assert {"slot": "shoes", "why": "weather"} in r["gaps"] and {"slot": "outer", "why": "none"} in r["gaps"]
    assert "shoes" not in slots(r["outfits"][0])
    no_coat = ask(own(("knit", G, "warm"), JEANS), season="winter", prefs={"outerwear": False}).json()
    assert [g["slot"] for g in no_coat["gaps"]] == ["shoes"]
    assert [g["slot"] for g in ask(own(TEE, JEANS), season="summer").json()["gaps"]] == ["shoes"]


def test_pieces_far_from_every_palette_are_worn():
    r = ask(own(("tshirt", RED, "light"), ("jeans", K))).json()
    assert {i["color_hex"] for i in r["outfits"][0]["items"]} == {RED, K}


@pytest.mark.parametrize("fit, wardrobe", [("menswear", MEN), ("womenswear", WOMEN)])
@pytest.mark.parametrize("season", SEASONS)
@pytest.mark.parametrize("occasion", OCCASIONS)
def test_only_own_pieces_for_every_day(fit, wardrobe, season, occasion):
    mine = {w["id"]: w for w in wardrobe}
    for text in ("", "bugün çok mutluyum"):
        r = ask(wardrobe, fit=fit, season=season, occasion=occasion, text=text)
        assert r.status_code == 200, (r.text, text)
        d = r.json()
        assert d["plain"] is (not text) and d["own_only"] and bool(d["emotions"]) is bool(text)
        for o in d["outfits"]:
            assert {"top", "bottom"} <= slots(o) or "one_piece" in slots(o)
            assert all(i["source"] == "wardrobe" and mine[i["wardrobe_id"]]["color_hex"] == i["color_hex"] for i in o["items"])
            assert len(tones([OutfitItem(**i) for i in o["items"]])) <= 3
            if not text:
                assert not FEELING_WORDS.search(all_text(o)), all_text(o)
        if not text:
            assert not d["mood_summary"] and not d["color_notes"]
            for o in d["outfits"]:
                types = {i["type"] for i in o["items"]}
                if occasion in ("date", "night_out"):
                    assert not types & {"hoodie", "joggers", "sweatshirt", "leggings"}, types
                assert "shoes" in slots(o)
                assert season != "winter" or occasion == "sport" or "outer" in slots(o)  # no coat goes to the gym
        if len(d["outfits"]) == 2:
            a, b = ({i["wardrobe_id"] for i in o["items"] if i["slot"] in ("top", "bottom", "one_piece")} for o in d["outfits"])
            assert a != b


def test_english_without_a_feeling():
    for own_only in (True, False):
        d = ask(WOMEN, fit="womenswear", locale="en", own_only=own_only).json()
        assert not [FEELING_WORDS.search(all_text(o)) for o in d["outfits"] if FEELING_WORDS.search(all_text(o))]
        assert [o["title"] for o in d["outfits"]][0] == "Suits your day"


# ---------------------------------------------------------------- quality
def _recent(look, **more):
    return {"pieces": [{"type": i.type, "color_hex": i.color_hex, "id": i.wardrobe_id} for i in look.items], **more}


def test_the_last_outfits_come_back_last_and_the_longest_unworn_first():
    wardrobe = own(TEE, ("shirt", W, "light"), JEANS, ("chinos", S))
    everything = closet.looks(req(wardrobe))
    assert len(everything) == 4
    seen = [_recent(x) for x in everything[:3]]
    assert closet.looks(req(wardrobe, recent=seen))[0].main == everything[3].main
    # all four were suggested: the one worn yesterday is last, an unworn one is first
    seen = [_recent(everything[0]), _recent(everything[1], worn_days=1), _recent(everything[2], worn_days=9), _recent(everything[3], worn_days=1)]
    order = [x.main for x in closet.looks(req(wardrobe, recent=seen))]
    assert order[0] == everything[0].main and order.index(everything[2].main) < order.index(everything[1].main)


def test_presses_in_a_row_go_round_the_wardrobe():
    wardrobe = own(TEE, ("shirt", W, "light"), ("polo", N, "light"), JEANS, ("chinos", S))
    recent, seen = [], []
    for _ in range(3):
        found = closet.looks(req(wardrobe, recent=recent[:10]))[:2]
        recent = [_recent(x) for x in found] + recent
        seen += [x.main for x in found]
    assert len(set(seen)) == 6


def test_an_avoided_type_only_when_nothing_else_is_left():
    wardrobe = own(TEE, JEANS, ("chinos", S))
    for x in closet.looks(req(wardrobe, prefs={"avoid_types": ["jeans"]})):
        assert "jeans" not in {i.type for i in x.items}
    only = closet.looks(req(own(TEE, JEANS), prefs={"avoid_types": ["jeans"]}))
    assert len(only) == 1 and not only[0].good


def test_no_good_combination_gives_the_least_bad_one():
    wardrobe = own(("tshirt", "#FF6A00", "light"), ("shirt", "#D4008F", "light"), ("chinos", "#00A651"))
    found = closet.looks(req(wardrobe))
    assert len(found) == 1 and not found[0].good
    assert ask(wardrobe).status_code == 200


def test_a_chosen_piece_is_in_every_outfit():
    pick = next(w["id"] for w in MEN if w["type"] == "joggers")
    d = ask(MEN, occasion="work", anchor_ids=[pick]).json()
    assert all(pick in {i["wardrobe_id"] for i in o["items"]} for o in d["outfits"])


def test_a_big_wardrobe_is_quick():
    import time

    big = [{**w, "id": f"{w['id']}-{n}"} for n in range(16) for w in WOMEN][:250]
    start = time.perf_counter()
    assert len(closet.looks(req(big, fit="womenswear"))) == closet.SHOWN
    assert time.perf_counter() - start < 1.5


# ---------------------------------------------------------------- replacing a piece
def swap(rec, wardrobe, index, seed=0, **kw):
    return client.post("/v1/swap", headers={**PLUS, "X-Install-Id": uuid.uuid4().hex}, json={
        "outfit": rec["outfits"][0], "index": index, "palette": rec["palette"], "wardrobe": wardrobe, "fit": "menswear", "season": "spring", "locale": "tr",
        "seed": seed, "plain": True, "own_only": True, **kw})


def test_replacing_shows_only_own_pieces():
    wardrobe = own(TEE, ("shirt", W, "light"), ("polo", N, "light"), ("knit", G), JEANS)
    rec = ask(wardrobe).json()
    n = next(k for k, i in enumerate(rec["outfits"][0]["items"]) if i["slot"] == "top")
    got = [swap(rec, wardrobe, n, seed).json() for seed in range(6)]
    assert {g["item"]["source"] for g in got} == {"wardrobe"} and len({g["item"]["wardrobe_id"] for g in got}) == 3
    for g in got:
        assert not outfit_text._PLACES["shoes"].search(g["why"]) and not FEELING_WORDS.search(g["why"])


def test_nothing_else_to_replace_it_with():
    wardrobe = own(TEE, JEANS)
    rec = ask(wardrobe).json()
    r = swap(rec, wardrobe, 0)
    assert (r.status_code, r.json()["detail"]) == (422, "NO_OWN_ALTERNATIVE")


# ---------------------------------------------------------------- permission and the stylist
@pytest.fixture
def account():
    needed = {k: v for k, v in AGREED.items() if not k.startswith("ai")}
    r = client.post("/v1/auth/register", json={"email": _email(), "password": "correct horse", "name": "Ada", **needed})
    return {**PLUS, **_auth(r.json()["token"]), consent.GUEST_HEADER: ""}


def test_without_permission_nothing_is_sent(account, monkeypatch):
    sent = []

    class Fake:
        class messages:
            @staticmethod
            async def create(**kw):
                sent.append(kw)
                raise RuntimeError("no answer in tests")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(llm, "_get_client", lambda: Fake)
    for own_only in (True, False):
        r = ask(MEN, headers=account, own_only=own_only)
        assert r.status_code == 200 and r.json()["plain"], r.text
    rec = ask(MEN, headers=account).json()
    r = client.post("/v1/swap", headers=account, json={"outfit": rec["outfits"][0], "index": [i["slot"] for i in rec["outfits"][0]["items"]].index("top"), "palette": rec["palette"], "wardrobe": MEN, "fit": "menswear",
                                                       "season": "spring", "plain": True, "own_only": True})
    assert r.status_code == 200
    assert sent == []
    r = ask(MEN, headers=account, text="mutluyum")  # a feeling still needs it
    assert (r.status_code, r.json()["detail"]) == (403, "AI_CONSENT_REQUIRED")


def _stylist(monkeypatch, answer):
    asked = []

    async def call_tool(**kw):
        asked.append(kw)
        return answer, {}

    monkeypatch.setattr(llm, "call_tool", call_tool)
    return asked


def test_the_stylist_only_picks(monkeypatch):
    said = {"title": "Sakin ton", "vibe": "Mutlu bir gün", "why_colors": "Beyaz ve gri birbirini dengeliyor. Bu renkler moralini yükseltir.",
            "why_pieces": "Tişört hafif. Beyaz sneaker rahat.", "tip": "Paçaları bir kez kıvır."}
    wardrobe = own(("tshirt", W, "light"), ("shirt", G, "light"), ("jeans", G), ("chinos", S))
    asked = _stylist(monkeypatch, {"outfits": [{"number": 2, **said}, {"number": 99, **said}]})
    r = req(wardrobe)
    rec = asyncio.run(llm.recommend_with_llm(r, "plus"))
    found = closet.looks(r)
    assert [closet.main_ids(o.items) for o in rec.outfits] == [found[1].main, found[0].main]  # an unknown number: our best one
    o = rec.outfits[0]
    assert "moral" not in o.why and "sneaker" not in o.why_pieces and o.why_pieces.startswith("Tişört") and "Mutlu" not in o.vibe
    prompt = asked[0]["content"]
    assert "Outfits:" in prompt and "feel" not in prompt and json.dumps("Benim jeans") in prompt


def test_a_feeling_with_only_own_pieces(monkeypatch):
    piece = lambda t: {"slot": GARMENTS[t], "type": t, "name": f"Öneri {t}", "color_hex": "#F2C230", "color_name": "Sarı"}  # noqa: E731
    look = {"title": "Güneşli", "vibe": "neşeli", "why_colors": "Sarı mutluluğu çağrıştırır, insanlar öyle eşleştirir.", "why_pieces": "Deri ayakkabı günü toparlar.",
            "tip": "Ceketi omzuna at.", "items": [piece(t) for t in ("tshirt", "trousers", "sneakers", "jacket")]}
    _stylist(monkeypatch, {"emotions": {"happy": 1}, "intensity": 0.7, "mood_summary": "Neşelisin.", "outfits": [look, look], "wellbeing_concern": False})
    rec = asyncio.run(llm.recommend_with_llm(req(own(TEE, JEANS), text="mutluyum"), "plus"))
    assert rec.dominant == "happy" and rec.emotions and not rec.plain and len(rec.outfits) == 1
    o = rec.outfits[0]
    assert all(i.wardrobe_id for i in o.items)
    assert "ayakkabı" not in o.why and "Ceket" not in o.tip and "Sarı" not in o.why


def test_the_model_photo_has_no_invented_shoes():
    def asked(o):
        ps = [tryon.TryOnPiece(id=str(n), slot=i.slot, type=i.type, color_hex=i.color_hex, image_b64="x" * 100) for n, i in enumerate(o.items)]
        return tryon.build_prompt(ps, tryon._groups(ps, photos=4), person="a man")

    rec = recommend_fallback(req(own(TEE, JEANS)), "plus")
    prompt = asked(rec.outfits[0])
    assert "above the ankles" in prompt and "below the feet" not in prompt and "Full-body" not in prompt
    full = recommend_fallback(req(MEN), "plus")
    assert "below the feet" in asked(full.outfits[0])
