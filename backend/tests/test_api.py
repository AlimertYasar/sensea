import os

os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ["SENSEA_RATE_LIMIT"] = "100000"
os.environ["SENSEA_FREE_DAILY"] = "100000"
os.environ["SENSEA_IP_DAILY"] = "100000"
os.environ["SENSEA_IP_SWAPS"] = "100000"
os.environ["SENSEA_IP_RATE_LIMIT"] = "100000"
os.environ["SENSEA_DEV_TIERS"] = "1"
os.environ["SENSEA_REQUIRE_AUTH"] = "0"  # the AI tests below call without signing in; test_accounts covers sign-in
import tempfile  # noqa: E402

os.environ["SENSEA_DB"] = os.path.join(tempfile.mkdtemp(), "usage.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.catalog import GARMENTS  # noqa: E402
from app.main import app  # noqa: E402
from app.postprocess import finalize  # noqa: E402
from app.schemas import RecommendRequest  # noqa: E402

client = TestClient(app)


def post(**kw):
    body = {"text": "çok yorgunum ama biraz da heyecanlıyım", "style": "casual", "fit": "unisex", "locale": "tr", **kw}
    return client.post("/v1/recommend", json=body)


def test_health():
    assert client.get("/health").json()["engine"] == "fallback"


def test_mixed_turkish_emotions_are_proportional():
    r = post()
    assert r.status_code == 200, r.text
    data = r.json()
    scores = {e["key"]: e["score"] for e in data["emotions"]}
    assert abs(sum(scores.values()) - 1) < 1e-6
    top2 = {e["key"] for e in data["emotions"][:2]}
    assert top2 == {"tired", "excited"}


def test_negation():
    data = post(text="hiç mutlu değilim, çok üzgünüm").json()
    assert data["dominant"] == "sad"


def test_english_and_single_word():
    assert post(text="so anxious about tomorrow", locale="en").json()["dominant"] == "anxious"
    assert post(text="Özgüvenli").json()["dominant"] == "confident"


def test_outfits_are_complete_and_valid():
    for style in ["casual", "sporty", "old_money", "classic", "minimal", "streetwear"]:
        for fit in ["menswear", "womenswear", "unisex"]:
            for w in [None, {"temp_c": 3, "condition": "rain"}, {"temp_c": 30, "condition": "clear"}]:
                body = {"style": style, "fit": fit}
                if w:
                    body["weather"] = w
                data = post(**body).json()
                assert len(data["outfits"]) == 2
                for o in data["outfits"]:
                    slots = [i["slot"] for i in o["items"]]
                    assert "shoes" in slots
                    assert "one_piece" in slots or ("top" in slots and "bottom" in slots)
                    for i in o["items"]:
                        assert i["type"] in GARMENTS
                        if fit == "menswear":
                            assert i["type"] not in {"dress", "skirt", "heels", "blouse", "necklace"}
                    if w and w["temp_c"] <= 5:
                        assert "outer" in slots


def test_two_outfits_differ():
    data = post().json()
    a = {i["type"] for i in data["outfits"][0]["items"]}
    b = {i["type"] for i in data["outfits"][1]["items"]}
    assert a != b


def test_crisis_flag():
    assert post(text="artık yaşamak istemiyorum").json()["wellbeing_concern"] is True
    assert post(text="harika bir gün").json()["wellbeing_concern"] is False


def test_validation():
    assert post(text="   ").status_code == 422
    assert post(text="x" * 601).status_code == 422
    assert post(style="goth").status_code == 422


def test_finalize_repairs_bad_llm_output():
    req = RecommendRequest(text="hi", fit="menswear", locale="en")
    raw = {
        "emotions": {"happy": 3, "sad": 1, "angry": "x"},
        "intensity": 7,
        "mood_summary": "ok",
        "palette": [{"hex": "fff", "name": "white"}, {"hex": "nope", "name": "bad"}],
        "outfits": [
            {"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [
                {"slot": "top", "type": "tshirt", "name": "Tee", "color_hex": "#123456", "color_name": "c"},
                {"slot": "bottom", "type": "skirt", "name": "Skirt", "color_hex": "#123456", "color_name": "c"},
                {"slot": "bottom", "type": "jeans", "name": "Jeans", "color_hex": "zzz", "color_name": "c"},
                {"slot": "hat", "type": "fedora", "name": "Hat", "color_hex": "#123456", "color_name": "c"},
            ]},
            {"title": "B", "vibe": "v", "why": "w", "tip": "t", "items": [
                {"slot": "top", "type": "tshirt", "name": "Tee", "color_hex": "#123456", "color_name": "c"},
            ]},
        ],
    }
    rec = finalize(raw, req, source="ai", rec_id="x")
    assert rec.dominant == "happy" and rec.emotions[0].score == 0.75
    assert rec.intensity == 1
    assert len(rec.palette) == 5 and len(rec.lift_palette) == 5 and rec.color_notes
    assert len(rec.outfits) == 1  # second outfit was incomplete
    types = [i.type for i in rec.outfits[0].items]
    assert "skirt" not in types and "fedora" not in types and any(i.slot == "shoes" for i in rec.outfits[0].items)


def test_rate_limit():
    import app.main as m
    old = m.BURST_LIMIT
    m.BURST_LIMIT = 2
    try:
        h = {"X-Install-Id": "rl-test"}
        body = {"text": "mutluyum"}
        codes = [client.post("/v1/recommend", json=body, headers=h).status_code for _ in range(3)]
        assert codes == [200, 200, 429]
    finally:
        m.BURST_LIMIT = old


def test_llm_path_with_fake_client(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    import app.llm as llm

    payload = {
        "emotions": {"happy": 0.1, "excited": 0.5, "calm": 0, "confident": 0, "tired": 0.4, "sad": 0, "anxious": 0, "angry": 0},
        "intensity": 0.7,
        "mood_summary": "Yorgun ama heyecanlı.",
        "palette": [{"hex": "#FF6A3D", "name": "Mercan"}, {"hex": "#A7A3B8", "name": "Lavanta"}, {"hex": "#F4F4F5", "name": "Kırık beyaz"}, {"hex": "#1E1B4B", "name": "Gece"}],
        "outfits": [
            {"title": "Yumuşak Enerji", "vibe": "rahat ama canlı", "why": "w", "tip": "t", "items": [
                {"slot": "top", "type": "knit", "name": "Triko", "color_hex": "#A7A3B8", "color_name": "Lavanta"},
                {"slot": "bottom", "type": "jeans", "name": "Jean", "color_hex": "#1E1B4B", "color_name": "Gece"},
                {"slot": "shoes", "type": "sneakers", "name": "Sneaker", "color_hex": "#F4F4F5", "color_name": "Beyaz"},
                {"slot": "accessory", "type": "bag", "name": "Çanta", "color_hex": "#FF6A3D", "color_name": "Mercan"},
            ]},
            {"title": "Akşam Kıvılcımı", "vibe": "parlak", "why": "w", "tip": "t", "items": [
                {"slot": "one_piece", "type": "dress", "name": "Elbise", "color_hex": "#FF6A3D", "color_name": "Mercan"},
                {"slot": "shoes", "type": "heels", "name": "Topuklu", "color_hex": "#1E1B4B", "color_name": "Gece"},
                {"slot": "outer", "type": "jacket", "name": "Ceket", "color_hex": "#1E1B4B", "color_name": "Gece"},
            ]},
        ],
        "wellbeing_concern": False,
    }

    class FakeMessages:
        async def create(self, **kw):
            assert kw["tool_choice"]["name"] == "submit_recommendation"
            assert "<user_text>" in kw["messages"][0]["content"]
            return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=payload)])

    monkeypatch.setattr(llm, "_get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    req = RecommendRequest(text="yorgunum ama heyecanlıyım", fit="womenswear")
    rec = asyncio.run(llm.recommend_with_llm(req))
    assert rec.source == "ai" and rec.dominant == "excited"
    assert len(rec.outfits) == 2 and rec.outfits[1].items[0].slot == "outer"


# ------------------------------------------------------------------ colour science
def test_palettes_follow_research_rules():
    from app.color_science import hex_to_hls, in_tune_palette, lift_palette

    red_h, _, red_s = hex_to_hls(in_tune_palette([("angry", 1.0)], "en")[0].hex)
    assert (red_h < 15 or red_h > 345) and red_s > 0.6          # anger -> saturated red
    yellow_h, _, _ = hex_to_hls(in_tune_palette([("happy", 1.0)], "en")[0].hex)
    assert 35 <= yellow_h <= 60                                    # joy -> yellow
    _, sad_l, _ = hex_to_hls(in_tune_palette([("sad", 1.0)], "en")[0].hex)
    _, lift_l, _ = hex_to_hls(lift_palette([("sad", 1.0)], "en")[0].hex)
    assert lift_l > sad_l                                          # lift = lighter (valence)
    _, _, calm_s = hex_to_hls(in_tune_palette([("calm", 1.0)], "en")[0].hex)
    _, _, exc_s = hex_to_hls(in_tune_palette([("excited", 1.0)], "en")[0].hex)
    assert exc_s > calm_s                                          # arousal -> saturation
    _, _, anx_s = hex_to_hls(in_tune_palette([("anxious", 1.0)], "en")[1].hex)
    assert anx_s <= 0.45                                           # anxious stays muted


def test_recommendation_has_research_notes():
    data = post(text="çok sinirliyim").json()
    assert data["dominant"] == "angry"
    assert any("Jonauskaite" in n for n in data["color_notes"])
    assert len(data["lift_palette"]) == 5


# ------------------------------------------------------------------ tiers & quotas
def test_free_daily_limit():
    import app.main as m

    old = m.LIMITS["free"]["recommend_day"]
    m.LIMITS["free"]["recommend_day"] = 2
    try:
        h = {"X-Install-Id": "daily-test"}
        codes = [client.post("/v1/recommend", json={"text": "mutluyum"}, headers=h).status_code for _ in range(3)]
        assert codes == [200, 200, 429]
        r = client.post("/v1/recommend", json={"text": "mutluyum"}, headers=h)
        assert r.json()["detail"] == "DAILY_LIMIT"
    finally:
        m.LIMITS["free"]["recommend_day"] = old


def _outfit():
    return post().json()["outfits"][0]


def test_render_requires_premium_and_counts_quota():
    body = {"outfit": _outfit(), "fit": "womenswear", "dominant": "tired"}
    assert client.post("/v1/render", json=body, headers={"X-Install-Id": "r1"}).status_code == 402
    h = {"X-Install-Id": "r2", "X-Dev-Tier": "premium"}
    r = client.post("/v1/render", json=body, headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["image"].startswith("data:image/jpeg;base64,") and j["provider"] == "demo"
    me = client.get("/v1/me", headers=h).json()
    assert me["tier"] == "premium" and me["renders_left"] == j["remaining"]
    assert j["pieces"] == []


def test_render_with_piece_shots_costs_one_render():
    h = {"X-Install-Id": "r3", "X-Dev-Tier": "premium"}
    o = _outfit()
    r = client.post("/v1/render", json={"outfit": o, "fit": "menswear", "pieces": True}, headers=h).json()
    assert len(r["pieces"]) == len(o["items"]) and all(p.startswith("data:image/jpeg;base64,") for p in r["pieces"])
    r2 = client.post("/v1/render", json={"outfit": o, "fit": "menswear"}, headers=h).json()
    assert r2["remaining"] == r["remaining"] - 1


def test_render_prompt_mentions_pieces_and_refs():
    from app.garment_looks import look
    from app.images import build_prompt
    from app.schemas import Outfit

    o = Outfit(**_outfit())
    p = build_prompt(o, "menswear", "sad", with_refs=True)
    assert look(o.items[0].type, worn=True) in p and "reference photos" in p and "a young adult man" in p and "studio" in p
    from app.images import piece_prompt
    pp = piece_prompt("leather_belt", "#4A4540", "menswear", "accessory")
    assert "white #FFFFFF background" in pp and "one men's leather belt" in pp and "No shoes" in pp
    sp = piece_prompt("loafers", "#E8E2D6", "menswear", "shoes")
    assert "single men's matte leather penny loafer, leather upper, thin dark brown sole (just ONE shoe" in sp and "No second shoe" in sp
    from app.images import _whiten
    from PIL import Image
    im = Image.new("RGB", (8, 8), (240, 238, 236)); im.putpixel((0, 0), (80, 60, 40))
    w = _whiten(im)
    assert w.getpixel((4, 4)) == (255, 255, 255) and w.getpixel((0, 0)) == (80, 60, 40)


def _png_b64(color):
    import base64
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (200, 260), color).save(buf, "JPEG")
    return base64.b64encode(buf.getvalue()).decode()


def test_wardrobe_tagging_is_plus_only():
    body = {"image_b64": _png_b64((200, 30, 40)), "locale": "tr"}
    assert client.post("/v1/wardrobe/tag", json=body, headers={"X-Dev-Tier": "premium"}).status_code == 402
    r = client.post("/v1/wardrobe/tag", json=body, headers={"X-Dev-Tier": "plus", "X-Install-Id": "t1"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["needs_review"] is True
    from app.color_science import color_distance
    assert color_distance(j["color_hex"], "#C81E28") < 60


WARDROBE = [
    {"id": "w1", "slot": "top", "type": "knit", "name": "Gri triko", "color_hex": "#9A9AA0", "color_name": "Gri"},
    {"id": "w2", "slot": "top", "type": "tshirt", "name": "Sarı tişört", "color_hex": "#F2C230", "color_name": "Sarı"},
    {"id": "w3", "slot": "bottom", "type": "jeans", "name": "Mavi jean", "color_hex": "#3B5B8C", "color_name": "Mavi"},
    {"id": "w4", "slot": "bottom", "type": "trousers", "name": "Siyah pantolon", "color_hex": "#1C1C22", "color_name": "Siyah"},
    {"id": "w5", "slot": "shoes", "type": "sneakers", "name": "Beyaz sneaker", "color_hex": "#F4F4F4", "color_name": "Beyaz"},
    {"id": "w6", "slot": "shoes", "type": "boots", "name": "Kahve bot", "color_hex": "#5A3B28", "color_name": "Kahve"},
]


def test_outfits_from_wardrobe_for_plus_only():
    body = {"text": "çok mutluyum", "wardrobe": WARDROBE}
    plus = client.post("/v1/recommend", json=body, headers={"X-Dev-Tier": "plus", "X-Install-Id": "p1"}).json()
    assert plus["uses_wardrobe"] is True
    first = plus["outfits"][0]["items"]
    tops = [i for i in first if i["slot"] == "top"]
    assert tops and tops[0]["wardrobe_id"] == "w2"     # yellow tee is closest to the joy palette
    ids = [i["wardrobe_id"] for o in plus["outfits"] for i in o["items"] if i["wardrobe_id"]]
    assert len(ids) == len(set(ids))                    # no piece reused across outfits
    r = client.post("/v1/recommend", json=body, headers={"X-Dev-Tier": "premium", "X-Install-Id": "p2"})
    assert r.status_code == 200, r.text
    prem = r.json()
    assert prem["uses_wardrobe"] is False


def test_llm_wardrobe_ids_are_mapped_to_real_items():
    # no shoes in this wardrobe, so the invented id's piece can only stay a suggestion
    req = RecommendRequest(text="x", wardrobe=[w for w in WARDROBE if w["slot"] != "shoes"], locale="tr")
    raw = {
        "emotions": {"happy": 1},
        "outfits": [{"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [
            {"wardrobe_id": "w2", "slot": "top", "type": "shirt", "name": "wrong name", "color_hex": "#000000", "color_name": "x"},
            {"wardrobe_id": "w3", "slot": "bottom", "type": "jeans", "name": "Jean", "color_hex": "#000000", "color_name": "x"},
            {"wardrobe_id": "nope", "slot": "shoes", "type": "loafers", "name": "Loafer önerisi", "color_hex": "#7A4E2D", "color_name": "Taba"},
        ]}],
    }
    rec = finalize(raw, req, source="ai", rec_id="x", tier="plus", wardrobe=req.wardrobe)
    items = {i.slot: i for i in rec.outfits[0].items}
    assert items["top"].name == "Sarı tişört" and items["top"].type == "tshirt" and items["top"].color_hex == "#F2C230"
    assert items["shoes"].wardrobe_id is None and items["shoes"].type == "loafers"   # unknown id -> suggestion
    assert items["shoes"].source == "ai" and items["top"].source == "wardrobe"


def test_wardrobe_mode_suggests_at_most_one_missing_piece():
    body = {"text": "mutluyum", "wardrobe": WARDROBE}
    for i in range(5):
        r = client.post("/v1/recommend", json={**body, "text": f"mutluyum {i}"},
                        headers={"X-Dev-Tier": "plus", "X-Install-Id": "s1"}).json()
        for o in r["outfits"]:
            assert sum(1 for it in o["items"] if not it["wardrobe_id"]) <= 1


# ------------------------------------------------------------------ preferences
def test_avoided_colours_and_types_never_appear():
    from app.color_science import family_of

    prefs = {"avoid_colors": ["yellow", "orange", "pink"], "avoid_types": ["tshirt", "sneakers", "jeans"]}
    for i in range(6):
        r = post(text=f"çok mutluyum {i}", style="casual", prefs=prefs).json()
        for sw in r["palette"] + r["lift_palette"]:
            assert family_of(sw["hex"]) not in prefs["avoid_colors"], sw
        for o in r["outfits"]:
            for it in o["items"]:
                assert it["type"] not in prefs["avoid_types"], it
                assert family_of(it["color_hex"]) not in prefs["avoid_colors"], it


def test_llm_output_is_filtered_by_prefs():
    req = RecommendRequest(text="x", locale="en", prefs={"avoid_colors": ["red"], "avoid_types": ["skirt"]})
    raw = {"emotions": {"angry": 1}, "outfits": [{"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [
        {"slot": "top", "type": "shirt", "name": "Red shirt", "color_hex": "#D02020", "color_name": "Red"},
        {"slot": "bottom", "type": "skirt", "name": "Skirt", "color_hex": "#222222", "color_name": "x"},
        {"slot": "bottom", "type": "trousers", "name": "Trousers", "color_hex": "#222222", "color_name": "x"},
    ]}]}
    rec = finalize(raw, req, source="ai", rec_id="x")
    types = [i.type for i in rec.outfits[0].items]
    assert "skirt" not in types and "trousers" in types
    from app.color_science import family_of
    assert all(family_of(i.color_hex) != "red" for i in rec.outfits[0].items)
    assert all(family_of(s.hex) != "red" for s in rec.palette)


def test_prompt_includes_preferences():
    from app.llm import _user_prompt
    req = RecommendRequest(text="x", prefs={"avoid_colors": ["orange"], "liked_types": ["blazer"]})
    p = _user_prompt(req)
    assert "NEVER use these colour families: orange" in p and "blazer" in p


def test_anonymous_events_and_protected_stats():
    import app.main as m
    assert client.post("/v1/events", json={"name": "recommend"}, headers={"X-Install-Id": "e1"}).status_code == 204
    assert client.post("/v1/events", json={"name": "not_allowed"}).status_code == 204  # silently ignored
    assert client.get("/v1/stats").status_code == 404
    m.ADMIN_KEY = "secret"
    try:
        rows = client.get("/v1/stats", headers={"X-Admin-Key": "secret"}).json()
        names = {r["name"] for r in rows}
        assert "recommend" in names and "not_allowed" not in names
        assert all(set(r) == {"day", "name", "tier", "count"} for r in rows)
    finally:
        m.ADMIN_KEY = ""


def test_multiple_styles_are_blended():
    from app.fallback import WARDROBE
    from app.llm import _user_prompt

    req = RecommendRequest(text="mutluyum", style="minimal", styles=["streetwear", "classic"])
    assert req.style_mix == ["streetwear", "classic"]
    assert "Style: streetwear + classic (blend" in _user_prompt(req)
    r = post(text="mutluyum ve enerjik", styles=["streetwear", "classic"], fit="menswear").json()
    names = {i["name"] for o in r["outfits"] for i in o["items"]}
    street = {p[2] for ps in WARDROBE["streetwear"].values() for p in ps}
    classic = {p[2] for ps in WARDROBE["classic"].values() for p in ps}
    assert names & street and names & classic          # first outfit leads streetwear, second classic
    assert post(styles=["a"]).status_code == 422
    assert post(styles=["casual", "sporty", "minimal", "classic"]).status_code == 422


def _swap_body(rec, index, **extra):
    o = rec["outfits"][0]
    body = {"outfit": o, "index": index, "dominant": rec["dominant"], "palette": rec["palette"],
            "style": "casual", "fit": "unisex", "locale": "tr", "seed": 1}
    body.update(extra)
    return body


def test_swap_replaces_one_piece_in_same_slot():
    rec = post().json()
    o = rec["outfits"][0]
    for idx, piece in enumerate(o["items"]):
        r = client.post("/v1/swap", json=_swap_body(rec, idx), headers={"X-Install-Id": f"sw{idx}"})
        assert r.status_code == 200, r.text
        new = r.json()["item"]
        assert new["slot"] == piece["slot"]
        assert (new["name"], new["color_hex"]) != (piece["name"], piece["color_hex"])
        assert GARMENTS[new["type"]] == piece["slot"]


def test_swap_respects_avoided_types_and_bad_index():
    rec = post().json()
    o = rec["outfits"][0]
    idx = next(i for i, it in enumerate(o["items"]) if it["slot"] == "shoes")
    prefs = {"avoid_types": ["boots", "loafers", "sandals"]}
    for seed in range(5):
        r = client.post("/v1/swap", json=_swap_body(rec, idx, prefs=prefs, seed=seed), headers={"X-Install-Id": "sw-av"})
        assert r.status_code == 200, r.text
        assert r.json()["item"]["type"] not in prefs["avoid_types"]
    r = client.post("/v1/swap", json=_swap_body(rec, 6), headers={"X-Install-Id": "sw-bad"})
    assert r.status_code == 422


def test_swap_uses_wardrobe_for_plus():
    body = {"text": "mutluyum", "wardrobe": WARDROBE}
    h = {"X-Dev-Tier": "plus", "X-Install-Id": "sw-p"}
    rec = client.post("/v1/recommend", json=body, headers=h).json()
    o = rec["outfits"][0]
    idx = next(i for i, it in enumerate(o["items"]) if it["slot"] == "top")
    r = client.post("/v1/swap", json=_swap_body(rec, idx, wardrobe=WARDROBE), headers=h)
    item = r.json()["item"]
    assert item["wardrobe_id"] and item["wardrobe_id"] != o["items"][idx]["wardrobe_id"]


def test_anchor_piece_is_in_every_outfit():
    body = {"text": "çok mutluyum", "wardrobe": WARDROBE, "anchor_ids": ["w4"]}
    rec = client.post("/v1/recommend", json=body, headers={"X-Dev-Tier": "plus", "X-Install-Id": "an1"}).json()
    for o in rec["outfits"]:
        assert any(i["wardrobe_id"] == "w4" for i in o["items"])


def test_recently_worn_pieces_are_deprioritised():
    wr = [dict(w) for w in WARDROBE]
    wr[1]["days_since_worn"] = 1   # yellow tee worn yesterday
    wr[1]["wear_count"] = 9
    wr[0]["days_since_worn"] = 40
    rec = client.post("/v1/recommend", json={"text": "çok mutluyum", "wardrobe": wr},
                      headers={"X-Dev-Tier": "plus", "X-Install-Id": "rc1"}).json()
    top = next(i for i in rec["outfits"][0]["items"] if i["slot"] == "top")
    assert top["wardrobe_id"] != "w2"


def test_tag_has_no_cutout_without_fal_key():
    r = client.post("/v1/wardrobe/tag", json={"image_b64": _png_b64((20, 30, 200)), "locale": "en"},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": "t9"})
    assert r.status_code == 200 and r.json()["cutout"] is None


def test_rotating_install_ids_hit_the_ip_cap(monkeypatch):
    import app.main as m
    monkeypatch.setitem(m.IP_FREE_DAILY, "recommend_day", 3)
    h = lambda i: {"X-Install-Id": f"rot{i}", "True-Client-IP": "203.0.113.7"}
    codes = [client.post("/v1/recommend", json={"text": "iyiyim"}, headers=h(i)).status_code for i in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    # paid tiers are verified by RevenueCat, so the IP ceiling doesn't apply to them
    r = client.post("/v1/recommend", json={"text": "iyiyim"},
                    headers={"X-Install-Id": "rot-paid", "True-Client-IP": "203.0.113.7", "X-Dev-Tier": "premium"})
    assert r.status_code == 200


def test_forged_forwarded_for_is_ignored(monkeypatch):
    import app.main as m
    monkeypatch.setitem(m.IP_FREE_DAILY, "recommend_day", 2)
    # X-Forwarded-For is client-controlled on Render: rotating it must not reset the per-IP cap
    h = lambda i: {"X-Install-Id": f"fw{i}", "True-Client-IP": "198.51.100.9", "X-Forwarded-For": f"10.0.0.{i}"}
    codes = [client.post("/v1/recommend", json={"text": "iyiyim"}, headers=h(i)).status_code for i in range(3)]
    assert codes == [200, 200, 429]


def test_long_wardrobe_names_are_shortened_not_rejected():
    w = [dict(x) for x in WARDROBE]
    w[0]["name"] = "Çok uzun bir parça adı " * 6
    w[0]["color_name"] = "Çok uzun bir renk adı " * 3
    r = client.post("/v1/recommend", json={"text": "iyiyim", "wardrobe": w},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": "long1"})
    assert r.status_code == 200, r.text


def test_failing_ai_tagger_says_so_instead_of_guessing(monkeypatch):
    import asyncio

    import app.main as m

    async def boom(*a, **k):
        raise RuntimeError("api down")

    monkeypatch.setattr(m, "llm_enabled", lambda: True)
    monkeypatch.setattr(m, "tag_with_llm", boom)
    r = client.post("/v1/wardrobe/tag", json={"image_b64": _png_b64((200, 30, 30)), "locale": "tr"},
                    headers={"X-Dev-Tier": "plus", "X-Install-Id": "cut1"})
    assert r.status_code == 503 and r.json()["detail"] == "TAG_BUSY"  # not "a red T-shirt"
    assert asyncio.run(m.usage().used("cut1", "tag_month")) == 0


def test_bad_colour_from_ai_tagger_falls_back_to_photo(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    import app.llm as llm

    class FakeMessages:
        async def create(self, **kw):
            return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input={
                "is_garment": True, "type": "jeans", "name": "Mavi jean", "color_hex": "blue", "color_name": "Mavi",
                "warmth": "medium"})])

    monkeypatch.setattr(llm, "_get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    res = asyncio.run(llm.tag_with_llm(_png_b64((20, 40, 200)), "tr"))
    assert res.type == "jeans" and res.color_hex.startswith("#") and len(res.color_hex) == 7


def test_no_trusted_ip_header_skips_ip_cap(monkeypatch):
    # without True-Client-IP every request would look like Render's proxy: don't lump users together
    import app.main as m
    monkeypatch.setitem(m.IP_FREE_DAILY, "recommend_day", 1)
    codes = [client.post("/v1/recommend", json={"text": "iyiyim"}, headers={"X-Install-Id": f"nh{i}"}).status_code
             for i in range(3)]
    assert codes == [200, 200, 200]


def test_tag_skips_server_cutout_when_phone_did_it(monkeypatch):
    import app.main as m
    calls = []

    async def cut(*a, **k):
        calls.append(1)
        return "data:image/png;base64,AAAA"

    monkeypatch.setattr(m.images, "remove_background", cut)
    body = {"image_b64": _png_b64((20, 200, 30)), "locale": "tr", "remove_bg": False}
    r = client.post("/v1/wardrobe/tag", json=body, headers={"X-Dev-Tier": "plus", "X-Install-Id": "cut2"})
    assert r.status_code == 200 and r.json()["cutout"] is None and calls == []
    body["remove_bg"] = True
    r = client.post("/v1/wardrobe/tag", json=body, headers={"X-Dev-Tier": "plus", "X-Install-Id": "cut2"})
    assert r.json()["cutout"] == "data:image/png;base64,AAAA" and calls == [1]


def test_call_tool_forces_tool_only_where_supported(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    import app.llm as llm

    seen = []

    class FakeMessages:
        async def create(self, **kw):
            seen.append(kw)
            return SimpleNamespace(
                content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="tool_use", input={"ok": True})],
                usage=SimpleNamespace(input_tokens=100, output_tokens=20, cache_read_input_tokens=0,
                                      cache_creation_input_tokens=0))

    monkeypatch.setattr(llm, "_get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    tool = {"name": "t", "input_schema": {"type": "object"}}
    out, stats = asyncio.run(llm.call_tool(model="claude-haiku-5-5", system="S", tool=tool, content="x", max_tokens=10))
    assert out == {"ok": True} and stats["output_tokens"] == 20
    assert seen[0]["tool_choice"] == {"type": "tool", "name": "t"}
    assert seen[0]["system"][0]["cache_control"] == {"type": "ephemeral"}
    # Sonnet / Opus 5.5 reject a forced tool_choice: auto + instruction, thinking blocks skipped
    asyncio.run(llm.call_tool(model="claude-sonnet-5-5", system="S", tool=tool, content="x", max_tokens=10, effort="low"))
    assert seen[1]["tool_choice"] == {"type": "auto"} and "calling the t tool" in seen[1]["system"][0]["text"]
    assert seen[1]["extra_body"] == {"output_config": {"effort": "low"}}


def test_eval_raw_checks_catch_prompt_violations():
    from evals.run import make_request, raw_checks

    case = {"text": "x", "locale": "tr", "context": {"fit": "menswear", "weather": {"temp_c": 3, "condition": "clear"},
                                                     "prefs": {"avoid_types": ["boots"]}}}
    req = make_request(case)
    item = lambda t, c="#336699": {"type": t, "slot": "x", "name": "Keten gömlek", "color_hex": c, "color_name": "Mavi"}  # noqa: E731
    raw = {"mood_summary": "Bugün güzel", "outfits": [
        {"title": "Şık", "why": "çünkü", "tip": "katla", "items": [item("shirt"), item("jeans"), item("boots"), item("skirt")]},
        {"title": "Şık", "why": "çünkü", "tip": "katla", "items": [item("shirt"), item("jeans"), item("sneakers"), item("coat")]},
    ]}
    res = raw_checks(case, req, raw)
    joined = " ".join(res["raw_problems"])
    assert not res["raw_ok"]
    assert "menswear" in joined and "avoided type" in joined and "cold but no outer" in joined


def _mock_http(monkeypatch, handler):
    import httpx

    import evals.providers as pv

    real = httpx.AsyncClient

    class Mocked(real):
        def __init__(self, *a, **k):
            k["transport"] = httpx.MockTransport(handler)
            super().__init__(*a, **k)

    monkeypatch.setattr(pv.httpx, "AsyncClient", Mocked)


def test_eval_openai_compatible_provider(monkeypatch):
    import asyncio
    import json as _json

    import httpx

    from evals.providers import call_structured

    sent = []

    def handler(req: httpx.Request):
        body = _json.loads(req.content)
        sent.append((str(req.url), req.headers["authorization"], body))
        return httpx.Response(200, json={
            "choices": [{"message": {"tool_calls": [{"function": {"name": "t", "arguments": '{"ok": 1}'}}]}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 50, "prompt_tokens_details": {"cached_tokens": 200}}})

    _mock_http(monkeypatch, handler)
    monkeypatch.setenv("COMPAT_BASE_URL", "https://api.example.com/v1/")
    monkeypatch.setenv("COMPAT_API_KEY", "k")
    tool = {"name": "t", "description": "d", "input_schema": {"type": "object"}}
    out, stats = asyncio.run(call_structured("compat/glm-5.3-flash", system="S", tool=tool, content="hi", max_tokens=10))
    url, auth, body = sent[0]
    assert out == {"ok": 1} and url == "https://api.example.com/v1/chat/completions" and auth == "Bearer k"
    assert body["messages"][0] == {"role": "system", "content": "S"} and body["tool_choice"]["function"]["name"] == "t"
    assert stats["input_tokens"] == 800 and stats["cache_read_input_tokens"] == 200 and stats["model"] == "glm-5.3-flash"


def test_eval_gemini_provider_falls_back_to_openapi_schema(monkeypatch):
    import asyncio
    import json as _json

    import httpx

    from evals.providers import call_structured

    bodies = []

    def handler(req: httpx.Request):
        body = _json.loads(req.content)
        bodies.append(body)
        decl = body["tools"][0]["functionDeclarations"][0]
        if "parametersJsonSchema" in decl:
            return httpx.Response(400, json={"error": "unsupported"})
        return httpx.Response(200, json={
            "candidates": [{"content": {"parts": [{"functionCall": {"name": "t", "args": {"ok": 2}}}]}}],
            "usageMetadata": {"promptTokenCount": 900, "candidatesTokenCount": 40, "thoughtsTokenCount": 60}})

    _mock_http(monkeypatch, handler)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    tool = {"name": "t", "input_schema": {"type": "object", "properties": {"w": {"type": ["string", "null"]}}}}
    out, stats = asyncio.run(call_structured("gemini/gemini-3.5-flash-lite", system="S", tool=tool, content="hi",
                                             max_tokens=10))
    assert out == {"ok": 2} and stats["output_tokens"] == 100
    schema = bodies[1]["tools"][0]["functionDeclarations"][0]["parameters"]
    assert schema["properties"]["w"] == {"type": "string", "nullable": True}
    assert bodies[1]["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"


def test_d1_storage_backend(monkeypatch):
    """The D1 store sends plain SQL to Cloudflare's REST API; simulate D1 with an in-memory SQLite."""
    import asyncio
    import json as _json
    import sqlite3

    import httpx

    from app.entitlements import Usage

    db = sqlite3.connect(":memory:", isolation_level=None)
    calls = []

    def handler(req: httpx.Request):
        body = _json.loads(req.content)
        calls.append((str(req.url), req.headers["authorization"]))
        result = []
        for sql in body["sql"].split(";\n"):  # D1 takes several statements at once
            cur = db.execute(sql, body["params"])
            cols = [c[0] for c in cur.description] if cur.description else []
            result.append({"results": [dict(zip(cols, r)) for r in cur.fetchall()], "success": True})
        return httpx.Response(200, json={"success": True, "result": result})

    monkeypatch.setenv("CF_ACCOUNT_ID", "acc")
    monkeypatch.setenv("CF_D1_DATABASE_ID", "db1")
    monkeypatch.setenv("CF_API_TOKEN", "tok")

    async def go():
        u = Usage()
        u._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        assert u.backend == "d1"
        got = [await u.take("a", "recommend_day", 2) for _ in range(3)]
        await u.give_back("a", "recommend_day")
        left = await u.left("a", "recommend_day", 2)
        await u.count_event("recommend", "free")
        stats = await u.event_stats(7)
        return got, left, stats

    got, left, stats = asyncio.run(go())
    assert got == [True, True, False] and left == 1
    assert stats[0]["name"] == "recommend" and stats[0]["count"] == 1
    assert calls[0] == ("https://api.cloudflare.com/client/v4/accounts/acc/d1/database/db1/query", "Bearer tok")


def test_ip_is_hashed_before_storage(monkeypatch):
    import app.main as m

    monkeypatch.setitem(m.IP_FREE_DAILY, "recommend_day", 5)
    client.post("/v1/recommend", json={"text": "iyiyim"}, headers={"X-Install-Id": "hash1", "True-Client-IP": "192.0.2.55"})
    rows = m.usage()._db.execute("SELECT user FROM usage WHERE user LIKE 'ip:%'").fetchall()
    assert rows and all("192.0.2.55" not in r[0] for r in rows)


def test_finalize_completes_outfits_and_fills_text():
    req = RecommendRequest(text="meh", locale="tr")
    item = lambda t, s: {"slot": s, "type": t, "name": t, "color_hex": "#445566", "color_name": "c"}  # noqa: E731
    raw = {"emotions": {"tired": 1}, "intensity": 0.3, "mood_summary": "ok", "outfits": [
        # alias types + missing bottom + empty why/tip (all seen in the Dec 2026 eval)
        {"title": "A", "vibe": "v", "why": "", "tip": "", "items": [
            item("overshirt", "outer"), item("tee", "top"), item("trainers", "shoes")]},
    ]}
    rec = finalize(raw, req, source="ai", rec_id="x")
    o = rec.outfits[0]
    types = {i.type for i in o.items}
    assert {"jacket", "tshirt", "sneakers"} <= types
    bottom = next(i for i in o.items if i.slot == "bottom")  # completed with a specific piece, not a "plain basic"
    assert bottom.source == "ai" and bottom.name not in ("Düz pantolon", "Basic tişört")
    assert o.why and o.tip


def test_finalize_accepts_outfits_returned_as_json_string():
    import json as _json

    req = RecommendRequest(text="iyiyim", locale="tr")
    outfit = {"title": "A", "vibe": "v", "why": "neden bu kombin", "tip": "kollari kivir", "items": [
        {"slot": "top", "type": "shirt", "name": "Gomlek", "color_hex": "#445566", "color_name": "c"},
        {"slot": "bottom", "type": "trousers", "name": "Pantolon", "color_hex": "#223344", "color_name": "c"},
        {"slot": "shoes", "type": "loafers", "name": "Loafer", "color_hex": "#111111", "color_name": "c"}]}
    raw = {"emotions": {"calm": 1}, "intensity": 0.4, "mood_summary": "ok", "outfits": _json.dumps([outfit])}
    rec = finalize(raw, req, source="ai", rec_id="x")
    assert len(rec.outfits) == 1 and len(rec.outfits[0].items) == 3


def test_colour_names_match_what_you_see():
    from app.color_science import lower_first, name_fits, name_for

    assert name_for("#2A2117", "tr") == "Espresso"  # not "Koyu turuncu"
    assert name_for("#5A3E2B", "tr") == "Koyu kahve"
    assert name_for("#EEE8E0", "tr") == "Kırık beyaz"  # not "Açık turuncu"
    assert name_for("#1C2540", "en") == "Navy"
    assert not name_fits("Lacivert", "#E9A23B")
    assert name_fits("Bal kehribarı", "#E9A23B")
    assert name_fits("Espresso", "#3B2A20")
    assert lower_first("Işık mavi", "tr") == "ışık mavi"


def test_single_feeling_is_not_watered_down():
    from app.postprocess import normalise_emotions

    got = dict(normalise_emotions({"happy": 0.8, "excited": 0.1, "calm": 0.1}))
    assert got["happy"] == 1.0 and got["excited"] == 0.0
    # real mixed feelings stay mixed
    mixed = dict(normalise_emotions({"tired": 0.5, "excited": 0.4, "calm": 0.1}))
    assert mixed["tired"] > 0.5 and mixed["excited"] > 0.4 and mixed["calm"] == 0.0
    assert abs(sum(mixed.values()) - 1) < 0.01


def test_render_with_gemini(monkeypatch):
    import base64 as b64
    import io

    import httpx
    from PIL import Image

    from app import images

    buf = io.BytesIO()
    Image.new("RGB", (300, 400), "#335577").save(buf, "PNG")
    png = b64.b64encode(buf.getvalue()).decode()
    seen = []

    async def fake_post(self, url, json=None, headers=None, **kw):
        seen.append((url, json, headers))
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"inlineData": {
            "mimeType": "image/png", "data": png}}]}}]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(images, "GEMINI_KEY", "test-key")
    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    h = {"X-Install-Id": "g1", "X-Dev-Tier": "premium"}
    o = _outfit()
    r = client.post("/v1/render", json={"outfit": o, "fit": "menswear", "pieces": True}, headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["provider"] == "gemini" and j["image"].startswith("data:image/jpeg;base64,")
    assert len(j["pieces"]) == len(o["items"]) and all(j["pieces"])
    models = [u.split("/models/")[1] for u, _, _ in seen]
    assert models.count("gemini-nano-banana-2.1:generateContent") == 1
    assert models.count("gemini-3.1-flash-lite-image:generateContent") == len(o["items"])
    assert all(hd["x-goog-api-key"] == "test-key" for _, _, hd in seen)
    body = next(b for u, b, _ in seen if "nano-banana" in u)
    assert body["generationConfig"]["imageConfig"]["aspectRatio"] == "3:4"


def test_piece_check_redraws_then_drops(monkeypatch):
    import asyncio
    from app import images
    from app.schemas import OutfitItem
    monkeypatch.setattr(images, "FAL_KEY", "x")
    calls = {"n": 0}

    async def fake_fal(client, prompt, seed, strong=False):
        calls["n"] += 1
        calls["strong"] = strong
        return f"data:image/jpeg;base64,{seed}"

    monkeypatch.setattr(images, "_fal_piece", fake_fal)
    item = OutfitItem(slot="shoes", type="loafers", name="Süet loafer", color_hex="#E8E2D6", color_name="Yulaf")
    verdicts = iter([False, True])

    async def check(uri, garment, color):
        return next(verdicts)

    shot = asyncio.run(images.render_piece(None, item, "menswear", check))
    assert shot and calls["n"] == 2  # the first (bad) shot was redrawn

    async def never(uri, garment, color):
        return False

    calls["n"] = 0
    assert asyncio.run(images.render_piece(None, item, "menswear", never)) is None and calls["n"] == 3
    assert calls["strong"] is True  # the last try used the stronger model
    pp = images.piece_prompt("trousers", "#3E342E", "menswear", "bottom", "Pleated wool trousers")
    assert "pleated wool trousers" in pp


def test_swap_returns_rewritten_why_and_tip(monkeypatch):
    from app import main as m
    o = _outfit()

    async def fake_llm(req):
        t = req.outfit.items[req.index]
        alt = "#1F2A44" if t.color_hex.upper() != "#1F2A44" else "#F4F2EE"
        return {"slot": t.slot, "type": t.type, "name": "Lacivert örgü", "color_hex": alt, "color_name": "Lacivert",
                "why": "Lacivert örgü yorgun günde sakinlik veriyor.", "tip": "Kollarını hafifçe kıvır."}

    monkeypatch.setattr(m, "llm_enabled", lambda: True)
    monkeypatch.setattr(m, "swap_with_llm", fake_llm)
    body = {"outfit": o, "index": 0, "dominant": "tired", "palette": [{"hex": "#1F2A44", "name": "x"}]}
    r = client.post("/v1/swap", json=body, headers={"X-Install-Id": "sw-why", "X-Dev-Tier": "premium"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["why"].startswith("Lacivert örgü") and j["tip"] == "Kollarını hafifçe kıvır."


def test_swap_returns_both_why_parts(monkeypatch):
    from app import main as m
    o = _outfit()

    async def fake_llm(req):
        t = req.outfit.items[req.index]
        alt = "#1F2A44" if t.color_hex.upper() != "#1F2A44" else "#F4F2EE"
        return {"slot": t.slot, "type": t.type, "name": "Lacivert örgü", "color_hex": alt, "color_name": "Lacivert",
                "why_colors": "Yumuşak, az doygun tonlar yorgunlukla ortalamada daha uyumlu bulunur.",
                "why_pieces": "Lacivert örgü yağmurlu günde sıcak ve rahat.", "tip": "Kollarını hafifçe kıvır."}

    monkeypatch.setattr(m, "llm_enabled", lambda: True)
    monkeypatch.setattr(m, "swap_with_llm", fake_llm)
    body = {"outfit": o, "index": 0, "dominant": "tired", "palette": [{"hex": "#1F2A44", "name": "x"}]}
    r = client.post("/v1/swap", json=body, headers={"X-Install-Id": "sw-why2", "X-Dev-Tier": "premium"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["why_colors"].startswith("Yumuşak") and j["why_pieces"].startswith("Lacivert örgü")
    assert j["why"] == f"{j['why_colors']} {j['why_pieces']}" and j["tip"] == "Kollarını hafifçe kıvır."


def test_outfit_keeps_two_why_parts_and_cleans_leaks():
    from app.postprocess import finalize
    from app.schemas import RecommendRequest
    req = RecommendRequest(text="yorgunum", locale="tr")
    items = [{"slot": "top", "type": "sweater", "name": "Örgü kazak", "color_hex": "#9A9AA0", "color_name": "Gri"},
             {"slot": "bottom", "type": "jeans", "name": "Düz jean", "color_hex": "#2B3A55", "color_name": "Lacivert"},
             {"slot": "shoes", "type": "sneakers", "name": "Sneaker", "color_hex": "#F4F2EE", "color_name": "Kırık beyaz"}]
    o1 = {"title": "A", "vibe": "v", "items": items, "tip": "Kolları kıvır.",
          "why_colors": 'Yumuşak tonlar yorgunlukla eşleşir.</why_colors> <parameter name="why_pieces">Kazak rahat.',
          "why_pieces": ""}
    o2 = {"title": "B", "vibe": "v", "items": items, "tip": "", "why_colors": "Açık tonlar daha hoş bulunur.",
          "why_pieces": 'Jean rahat.</why_pieces><parameter name="tip">Kazağı öne sok.'}
    raw = {"emotions": {"tired": 1.0}, "intensity": 0.5, "mood_summary": "Yorgunsun.", "outfits": [o1, o2],
           "wellbeing_concern": False}
    rec = finalize(raw, req, source="ai", rec_id="x")
    a, b = rec.outfits
    assert a.why_colors == "Yumuşak tonlar yorgunlukla eşleşir." and a.why_pieces == "Kazak rahat."
    assert a.why == "Yumuşak tonlar yorgunlukla eşleşir. Kazak rahat."
    assert b.why_pieces == "Jean rahat." and b.tip == "Kazağı öne sok."


def test_fallback_writes_both_why_parts():
    r = client.post("/v1/recommend", json={"text": "yorgunum", "locale": "tr", "weather": {"temp_c": 8, "condition": "rain"}},
                    headers={"X-Install-Id": "why-fb"})
    assert r.status_code == 200, r.text
    for o in r.json()["outfits"]:
        assert len(o["why_colors"]) > 20 and len(o["why_pieces"]) > 20
        assert "8°C" in o["why_pieces"]
    a, b = r.json()["outfits"]
    assert "daha hoş" in b["why_colors"]


def test_leaked_tool_markup_is_cleaned():
    from app.postprocess import clean_text, split_leak
    why = ('Yumuşak camel tonundaki Oxford gömlek sakin bir görünüm yaratır.</why>\n'
           '<parameter name="tip">Gömleğin üst düğmesini açık bırak.</tip')
    w, t = split_leak(why, "")
    assert w == "Yumuşak camel tonundaki Oxford gömlek sakin bir görünüm yaratır."
    assert t == "Gömleğin üst düğmesini açık bırak."
    assert clean_text("Kolları kıvır.</parameter>") == "Kolları kıvır."
    # a real tip is kept, the leak is just removed from why
    w2, t2 = split_leak(why, "Ayrı ipucu.")
    assert t2 == "Ayrı ipucu." and "<" not in w2


def test_render_only_some_pieces():
    h = {"X-Install-Id": "r-only", "X-Dev-Tier": "premium"}
    o = _outfit()
    r = client.post("/v1/render", json={"outfit": o, "fit": "menswear", "pieces": True, "piece_indexes": [1]},
                    headers=h).json()
    assert [p is not None for p in r["pieces"]] == [i == 1 for i in range(len(o["items"]))]


def _cold_raw(*items):
    it = lambda t, s: {"slot": s, "type": t, "name": t, "color_hex": "#445566", "color_name": "c"}  # noqa: E731
    return {"emotions": {"calm": 1}, "intensity": 0.4, "mood_summary": "ok", "outfits": [
        {"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [it(t, s) for t, s in items]}]}


def test_cold_weather_forces_outer_layer_and_closed_shoes():
    req = RecommendRequest(text="iyiyim", locale="tr", weather={"temp_c": 4, "condition": "cloudy"})
    raw = _cold_raw(("tshirt", "top"), ("shorts", "bottom"), ("sandals", "shoes"))
    o = finalize(raw, req, source="ai", rec_id="x").outfits[0]
    types = [i.type for i in o.items]
    assert o.items[0].slot == "outer" and types[0] in {"coat", "puffer", "jacket"}
    assert "sandals" not in types and "shorts" not in types
    assert len([i for i in o.items if i.slot == "outer"]) == 1


def test_freezing_upgrades_a_cardigan_and_respects_avoided_types():
    req = RecommendRequest(text="iyiyim", locale="en", weather={"temp_c": -2, "condition": "snow"},
                           prefs={"avoid_types": ["puffer"]})
    raw = _cold_raw(("cardigan", "outer"), ("knit", "top"), ("jeans", "bottom"), ("boots", "shoes"))
    o = finalize(raw, req, source="ai", rec_id="x").outfits[0]
    outer = [i for i in o.items if i.slot == "outer"]
    assert len(outer) == 1 and outer[0].type == "coat"  # casual in snow prefers a puffer, but it's avoided


def test_mild_weather_keeps_outfit_as_is():
    req = RecommendRequest(text="iyiyim", locale="tr", weather={"temp_c": 18, "condition": "clear"})
    raw = _cold_raw(("tshirt", "top"), ("jeans", "bottom"), ("sneakers", "shoes"))
    o = finalize(raw, req, source="ai", rec_id="x").outfits[0]
    assert not any(i.slot == "outer" for i in o.items)


def test_cold_weather_uses_my_own_coat_first():
    req = RecommendRequest(text="iyiyim", locale="tr", weather={"temp_c": 5, "condition": "rain"}, wardrobe=[
        {"id": "c1", "slot": "outer", "type": "coat", "name": "Benim kabanım", "color_hex": "#222222", "warmth": "warm"},
        {"id": "c2", "slot": "outer", "type": "jacket", "name": "İnce ceket", "color_hex": "#333333", "warmth": "light"}])
    raw = _cold_raw(("tshirt", "top"), ("jeans", "bottom"), ("boots", "shoes"))
    o = finalize(raw, req, source="ai", rec_id="x", wardrobe=req.wardrobe).outfits[0]
    assert o.items[0].wardrobe_id == "c1"


def test_cold_fallback_outfits_always_have_outer():
    from app.fallback import recommend_fallback

    for style in ("casual", "sporty", "classic", "streetwear"):
        for text in ("yorgunum", "mutluyum", "gerginim"):
            req = RecommendRequest(text=text, style=style, locale="tr", weather={"temp_c": 1, "condition": "snow"})
            for o in recommend_fallback(req).outfits:
                types = {i.type for i in o.items}
                assert types & {"coat", "puffer", "jacket"}, (style, text, types)
                assert not types & {"sandals", "shorts"}


def test_terms_page_and_plus_render_limit():
    from app.entitlements import LIMITS
    r = client.get("/terms")
    assert r.status_code == 200 and "Kullanım Koşulları" in r.text
    assert "otomatik olarak yenilenir" in r.text and "sağlık uygulaması değildir" in r.text
    assert "CONTACT_EMAIL" not in r.text
    assert LIMITS["plus"]["render_month"] == 60 and LIMITS["premium"]["render_month"] == 30


def test_data_requests_and_support_have_their_own_addresses(monkeypatch):
    monkeypatch.setenv("SENSEA_CONTACT_EMAIL", "help@example.com")
    pages = {p: client.get(p).text for p in ("/kvkk", "/privacy", "/terms", "/account-deletion")}
    for path, html in pages.items():
        assert "DATA_EMAIL" not in html and "CONTACT_EMAIL" not in html, path
        assert "help@example.com" in html, path
    assert "adresinden kvkk@sensea.style adresine gönderebilirsin" in pages["/kvkk"]
    assert "Kişisel veri başvuruları: kvkk@sensea.style" in pages["/privacy"]
    assert "Personal data requests: kvkk@sensea.style" in pages["/privacy"]


def test_links_people_share_open_the_new_domain():
    from app import billing
    assert billing.WEB_URL == "https://sensea.style"
    assert 'href="https://sensea.style' in client.get("/s/doesnotexist").text
