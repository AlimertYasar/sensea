"""Wardrobe first (app/wardrobe_first.py): owned pieces that fit are used, suggestions fill only the gaps."""

import os

os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.setdefault("SENSEA_REQUIRE_AUTH", "0")
os.environ.setdefault("SENSEA_DEV_TIERS", "1")

from fastapi.testclient import TestClient  # noqa: E402

from app.fallback import recommend_fallback, swap_fallback  # noqa: E402
from app.main import app  # noqa: E402
from app.postprocess import finalize, swap_candidates, validate_swap  # noqa: E402
from app.schemas import RecommendRequest, SwapRequest  # noqa: E402

client = TestClient(app)

# calm palettes: in tune ['#78A1BE', '#90C5AA', '#534F46', '#E9E7E2', '#2F2B23'], lift starts '#6FA2C8'
BLUE_TEE = {"id": "t1", "slot": "top", "type": "tshirt", "name": "Mavi tişörtüm", "color_hex": "#7AA3C0", "color_name": "Mavi"}
GREY_KNIT = {"id": "t2", "slot": "top", "type": "knit", "name": "Gri trikom", "color_hex": "#9A9AA0", "color_name": "Gri"}
JEANS = {"id": "b1", "slot": "bottom", "type": "jeans", "name": "Jeanim", "color_hex": "#3B5B8C", "color_name": "Denim"}
CHINOS = {"id": "b2", "slot": "bottom", "type": "trousers", "name": "Bej pantolonum", "color_hex": "#D8C7A8", "color_name": "Bej"}
SNEAKERS = {"id": "s1", "slot": "shoes", "type": "sneakers", "name": "Beyaz sneakerım", "color_hex": "#F4F4F4", "color_name": "Beyaz"}
LOAFERS = {"id": "s2", "slot": "shoes", "type": "loafers", "name": "Kahve loaferım", "color_hex": "#6B4A34", "color_name": "Kahve"}
NEON_TOP = {"id": "n1", "slot": "top", "type": "tshirt", "name": "Neon tişörtüm", "color_hex": "#FF1493", "color_name": "Neon pembe"}
HOODIE = {"id": "h1", "slot": "top", "type": "hoodie", "name": "Kapüşonlum", "color_hex": "#9A9AA0", "color_name": "Gri"}
CREAM_KNIT = {"id": "t3", "slot": "top", "type": "knit", "name": "Krem trikom", "color_hex": "#EFE6D2", "color_name": "Krem"}
SHORTS = {"id": "sh", "slot": "bottom", "type": "shorts", "name": "Şortum", "color_hex": "#D8C7A8", "color_name": "Bej"}


def req(wardrobe, temp=None, **kw):
    w = {"weather": {"temp_c": temp, "condition": "clear"}} if temp is not None else {}
    return RecommendRequest(text="sakinim", locale="tr", wardrobe=wardrobe, **w, **kw)


def item(t, s, c="#78A1BE", wid=None):
    return {"slot": s, "type": t, "name": f"Öneri {t}", "color_hex": c, "color_name": "Mavi", "wardrobe_id": wid}


def raw(*outfits):
    return {"emotions": {"calm": 1}, "intensity": 0.4, "mood_summary": "ok", "outfits": [
        {"title": f"K{n}", "vibe": "v", "why_colors": "renkler " * 4, "why_pieces": "parçalar " * 4, "tip": "bir ipucu ver",
         "items": list(items)} for n, items in enumerate(outfits)]}


def run(r, *outfits):
    return finalize(raw(*outfits), r, source="ai", rec_id="x", tier="plus", wardrobe=r.wardrobe)


def slots(o):
    return {i.slot: i for i in o.items}


def complete(o):
    s = {i.slot for i in o.items}
    return "shoes" in s and ("one_piece" in s or {"top", "bottom"} <= s)


def test_missing_kind_is_completed_with_a_suggestion():
    r = req([JEANS, SNEAKERS])  # no tops at all
    rec = run(r, [item("jeans", "bottom", wid="b1"), item("sneakers", "shoes", wid="s1")])
    o = slots(rec.outfits[0])
    assert complete(rec.outfits[0])
    assert o["top"].source == "ai" and o["top"].wardrobe_id is None
    assert o["bottom"].wardrobe_id == "b1" and o["shoes"].wardrobe_id == "s1"
    assert o["bottom"].source == "wardrobe"


def test_owned_piece_in_a_clashing_colour_gives_way():
    r = req([NEON_TOP, JEANS, SNEAKERS])  # a neon pink tee is far from the calm palette
    rec = run(r, [item("tshirt", "top", wid="n1"), item("jeans", "bottom", wid="b1"), item("sneakers", "shoes", wid="s1")])
    top = slots(rec.outfits[0])["top"]
    assert top.wardrobe_id is None and top.source == "ai"
    assert top.color_hex != "#FF1493"  # the suggestion is in a palette colour


def test_owned_piece_that_fits_replaces_the_models_suggestion():
    r = req([BLUE_TEE, JEANS, SNEAKERS])
    rec = run(r, [item("shirt", "top"), item("trousers", "bottom", c="#2F2B23"), item("sneakers", "shoes", wid="s1")])
    o = slots(rec.outfits[0])
    assert o["top"].wardrobe_id == "t1" and o["bottom"].wardrobe_id == "b1"


def test_invented_wardrobe_id_counts_as_a_suggestion():
    r = req([BLUE_TEE, JEANS])  # no shoes owned
    rec = run(r, [item("tshirt", "top", wid="t1"), item("jeans", "bottom", wid="b1"),
                  item("loafers", "shoes", c="#2F2B23", wid="made-up")])
    shoes = slots(rec.outfits[0])["shoes"]
    assert shoes.wardrobe_id is None and shoes.source == "ai" and shoes.type == "loafers"


def test_empty_wardrobe_still_gives_full_outfits():
    r = req([])
    rec = recommend_fallback(r, "plus")
    for o in rec.outfits:
        assert complete(o)
        assert all(i.source == "ai" and i.wardrobe_id is None for i in o.items)
    assert rec.uses_wardrobe is False


def test_empty_wardrobe_over_the_api():
    body = {"text": "sakinim", "wardrobe": []}
    rec = client.post("/v1/recommend", json=body, headers={"X-Dev-Tier": "plus", "X-Install-Id": "wf-empty"}).json()
    for o in rec["outfits"]:
        assert all(i["source"] == "ai" for i in o["items"])
        assert {i["slot"] for i in o["items"]} >= {"shoes"}


def test_two_outfits_do_not_repeat_a_piece_when_there_is_a_choice():
    r = req([BLUE_TEE, GREY_KNIT, JEANS, CHINOS, SNEAKERS, LOAFERS])
    same = [item("tshirt", "top", wid="t1"), item("jeans", "bottom", wid="b1"), item("sneakers", "shoes", wid="s1")]
    rec = run(r, same, same)
    a = {i.wardrobe_id for i in rec.outfits[0].items if i.wardrobe_id}
    b = {i.wardrobe_id for i in rec.outfits[1].items if i.wardrobe_id}
    assert a and b and not (a & b)


def test_the_only_owned_piece_may_appear_in_both():
    r = req([JEANS, SNEAKERS])
    same = [item("tshirt", "top"), item("jeans", "bottom", wid="b1"), item("sneakers", "shoes", wid="s1")]
    rec = run(r, same, same)
    for o in rec.outfits:
        assert slots(o)["bottom"].wardrobe_id == "b1"


def test_fallback_engine_does_not_repeat_pieces_either():
    rec = recommend_fallback(req([BLUE_TEE, GREY_KNIT, JEANS, CHINOS, SNEAKERS, LOAFERS]), "plus")
    ids = [i.wardrobe_id for o in rec.outfits for i in o.items if i.wardrobe_id]
    assert ids and len(ids) == len(set(ids))
    assert all(complete(o) for o in rec.outfits)


def test_weather_and_occasion_decide_which_owned_pieces_fit():
    r = req([HOODIE, GREY_KNIT, SHORTS, JEANS, SNEAKERS], temp=4, occasion="work")
    rec = run(r, [item("hoodie", "top", wid="h1"), item("shorts", "bottom", wid="sh"), item("sneakers", "shoes", wid="s1")])
    o = slots(rec.outfits[0])
    assert o["top"].wardrobe_id == "t2"      # no hoodie at work: their knit instead
    assert o["bottom"].wardrobe_id == "b1"   # no shorts at 4°C: their jeans instead
    assert "outer" in o and o["outer"].type in ("coat", "puffer") and o["outer"].source == "ai"


def test_all_neutral_owned_outfit_gets_a_mood_coloured_accessory():
    r = req([CREAM_KNIT, JEANS, SNEAKERS])
    rec = run(r, [item("knit", "top", wid="t3"), item("jeans", "bottom", wid="b1"), item("sneakers", "shoes", wid="s1")])
    o = rec.outfits[0]
    assert all(i.wardrobe_id for i in o.items if i.slot != "accessory")
    acc = [i for i in o.items if i.slot == "accessory"]
    assert acc and acc[0].source == "ai"


def _swap(wardrobe, outfit_items, index, **kw):
    rec = run(req(wardrobe), outfit_items)
    o = rec.outfits[0]
    return SwapRequest(outfit=o, index=index, palette=rec.palette, wardrobe=wardrobe, dominant="calm", **kw), o


def test_swap_tries_owned_pieces_first_then_suggests():
    wardrobe = [BLUE_TEE, GREY_KNIT, JEANS, SNEAKERS]
    sreq, o = _swap(wardrobe, [item("tshirt", "top", wid="t1"), item("jeans", "bottom", wid="b1"),
                               item("sneakers", "shoes", wid="s1")], 0)
    assert [w.id for w in swap_candidates(sreq)] == ["t2"]
    got = validate_swap(swap_fallback(sreq), sreq)
    assert got.wardrobe_id == "t2" and got.source == "wardrobe"
    # no other owned shoes: the swap suggests a piece
    k = next(n for n, i in enumerate(o.items) if i.slot == "shoes")
    sreq2 = SwapRequest(outfit=o, index=k, palette=sreq.palette, wardrobe=wardrobe, dominant="calm")
    assert swap_candidates(sreq2) == []
    got2 = validate_swap(swap_fallback(sreq2), sreq2)
    assert got2.wardrobe_id is None and got2.source == "ai"


def test_swap_endpoint_returns_source():
    body = {"text": "sakinim", "wardrobe": [BLUE_TEE, GREY_KNIT, JEANS, SNEAKERS]}
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "wf-sw"}
    rec = client.post("/v1/recommend", json=body, headers=h).json()
    o = rec["outfits"][0]
    idx = next(i for i, it in enumerate(o["items"]) if it["slot"] == "top")
    r = client.post("/v1/swap", json={"outfit": o, "index": idx, "palette": rec["palette"], "dominant": "calm",
                                      "wardrobe": body["wardrobe"]}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["item"]["source"] in ("wardrobe", "ai")


def test_chosen_top_replaces_a_suggested_dress():
    """"Build an outfit with this piece" keeps its promise even when the model answers with a dress."""
    r = req([BLUE_TEE, JEANS, SNEAKERS], anchor_ids=["t1"], fit="womenswear")
    rec = run(r, [item("dress", "one_piece"), item("sneakers", "shoes", "#F4F4F4")])
    s = slots(rec.outfits[0])
    assert s["top"].wardrobe_id == "t1" and "one_piece" not in s and complete(rec.outfits[0])


def test_dress_and_shoes_are_a_whole_outfit():
    r = RecommendRequest(text="sakinim", locale="tr", fit="womenswear")
    rec = finalize(raw([item("dress", "one_piece"), item("sandals", "shoes")]), r, source="ai", rec_id="x")
    assert {i.slot for i in rec.outfits[0].items} == {"one_piece", "shoes"}
    # and the app can send it back to change a piece
    SwapRequest(outfit=rec.outfits[0], index=0, palette=rec.palette, dominant="calm")
