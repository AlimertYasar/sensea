"""What people agree to, the gate in front of the AI providers, taking an account's data along, and what a deleted account leaves."""

import asyncio
import io
import json
import time
import zipfile
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main  # before discover_api, which it brings in
from app import consent, discover_api, images, llm
from tests.agreed import AGREED
from tests.test_accounts import _auth, _email

client = TestClient(main.app)
del client.headers[consent.GUEST_HEADER]  # nobody here has allowed anything yet
PLUS = {"X-Dev-Tier": "plus"}
NEEDED = {k: v for k, v in AGREED.items() if not k.startswith("ai")}
PIC = "data:image/jpeg;base64," + "A" * 200


def db(sql, *params):
    return asyncio.run(main.accounts().q(sql, params))


def join(**boxes):
    email = _email()
    r = client.post("/v1/auth/register", json={"email": email, "password": "correct horse", "name": "Ada", **(boxes or NEEDED)})
    assert r.status_code == 200, r.text
    return email, r.json()["user"], _auth(r.json()["token"])


@pytest.fixture
def spy(monkeypatch):
    """Real keys, and a list of everything that would have left the server."""
    sent = []

    class Fake:
        class messages:
            @staticmethod
            async def create(**kw):
                sent.append(("anthropic", str(kw["messages"])))
                raise RuntimeError("no answer in tests")

    async def post(self, url, **kw):
        sent.append((url, str(kw.get("json"))))
        return httpx.Response(500, request=httpx.Request("POST", url))

    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(llm, "_get_client", lambda: Fake)
    monkeypatch.setattr(images, "FAL_KEY", "x")
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return sent


# ---------------------------------------------------------------- the boxes
@pytest.mark.parametrize("missing", ["terms", "notice"])
def test_each_of_the_two_boxes_is_needed(missing):
    r = client.post("/v1/auth/register", json={"email": _email(), "password": "correct horse", **NEEDED, missing: False})
    assert (r.status_code, r.json()["detail"]) == (400, "CONSENT_REQUIRED")


def test_an_account_opens_without_allowing_ai_and_every_text_is_written_down():
    _, u, h = join()
    assert u["ai"] is None
    rows = db("SELECT * FROM consents WHERE user_id=?", u["id"])
    assert {(r["kind"], r["version"], r["given"], r["via"]) for r in rows} == {
        (k, consent.TEXTS_VERSION, 1, "signup") for k in ("terms", "notice")}
    assert all(abs(r["at"] - time.time()) < 60 for r in rows)


def test_allowing_and_taking_back_keeps_both_in_the_record():
    _, u, h = join()

    def say(ai):
        r = client.post("/v1/account/consent", json={"ai": ai, "ai_version": consent.AI_VERSION}, headers=h)
        assert r.status_code == 200
        return r.json()["account"]

    a = say(True)
    assert a["ai"] is True and abs(a["ai_at"] - time.time()) < 60
    a = say(False)
    assert a["ai"] is False and a["ai_at"] is None
    assert [r["given"] for r in db("SELECT given FROM consents WHERE user_id=? AND kind='ai' ORDER BY rowid", u["id"])] == [1, 0]
    assert client.get("/v1/account", headers=h).json()["email"]  # the account stays


def test_not_now_as_a_guest_moves_to_the_account_too():
    _, u, _ = join(**NEEDED, ai_refused=True)
    assert u["ai"] is False
    assert db("SELECT via, given FROM consents WHERE user_id=? AND kind='ai'", u["id"]) == [{"via": "guest", "given": 0}]


def test_what_a_guest_allowed_moves_to_the_account_with_its_time():
    at = int(time.time()) - 3600
    _, u, _ = join(**{**AGREED, "ai_at": at})
    assert u["ai"] is True and u["ai_at"] == at
    assert db("SELECT via, at FROM consents WHERE user_id=? AND kind='ai'", u["id"]) == [{"via": "guest", "at": at}]
    _, u, _ = join(**{**AGREED, "ai_at": int(time.time()) + 9999})  # a phone with a wrong clock
    assert u["ai_at"] <= time.time()


def test_words_of_an_older_version_are_not_accepted():
    r = client.post("/v1/auth/register", json={"email": _email(), "password": "correct horse", **NEEDED, "version": "2020-01-01"})
    assert (r.status_code, r.json()["detail"]) == (409, "TEXTS_CHANGED")
    _, _, h = join()
    r = client.post("/v1/account/consent", json={"ai": True, "ai_version": "2020-01-01"}, headers=h)
    assert (r.status_code, r.json()["detail"]) == (409, "TEXTS_CHANGED")
    assert client.post("/v1/account/consent", json={"ai": True}, headers=h).status_code == 409


def test_the_old_single_box_opens_an_account_but_allows_no_ai():
    _, u, h = join(consent=True)
    assert u["consent"] and u["ai"] is None
    assert client.post("/v1/account/consent", headers=h).json()["account"]["ai"] is None  # the old one-tap card
    assert client.get("/v1/account", headers=h).status_code == 200  # and it goes on as before


def test_a_new_text_asks_again(monkeypatch):
    _, _, h = join(**AGREED)
    monkeypatch.setattr(consent, "AI_OK", {"2099-01-01"})
    assert client.get("/v1/account", headers=h).json()["ai"] is None


# ---------------------------------------------------------------- nothing leaves without permission
OUTFIT = {"title": "t", "vibe": "v", "why": "w", "tip": "t", "items": [
    {"slot": "top", "type": "tshirt", "name": "Tişört", "color_hex": "#ffffff", "color_name": "Beyaz"},
    {"slot": "bottom", "type": "jeans", "name": "Jean", "color_hex": "#223344", "color_name": "Mavi"}]}
CLOSED = [
    ("/v1/recommend", {"text": "Bugün mutluyum"}),
    ("/v1/swap", {"outfit": OUTFIT, "index": 0, "dominant": "sad", "palette": [{"hex": "#223344", "name": "Mavi"}], "seed": 1}),
    ("/v1/render", {"outfit": OUTFIT}), ("/v1/wardrobe/tag", {"image_b64": PIC}),
    ("/v1/wardrobe/product", {"image_b64": PIC, "type": "tshirt", "color_hex": "#ffffff", "color_name": "Beyaz"}),
    ("/v1/wardrobe/cutout", {"image_b64": PIC}),
    ("/v1/wardrobe/tryon", {"pieces": [{"id": "a", "type": "tshirt", "slot": "top", "name": "Tişört", "color_hex": "#ffffff", "image_b64": PIC}]}),
    ("/v1/discover/share", {"kind": "outfit", "title": "t", "fit": "womenswear", "locale": "tr", "styles": ["casual"], "occasion": "everyday",
                            "emotions": [{"key": "calm", "score": 1}], "items": OUTFIT["items"]}),
]


@pytest.mark.parametrize("path,body", CLOSED, ids=[p for p, _ in CLOSED])
@pytest.mark.parametrize("who", ["never asked", "taken back", "old app"])
def test_features_that_need_ai_say_so_and_take_nothing(spy, path, body, who):
    _, u, h = join(**{"never asked": NEEDED, "taken back": AGREED, "old app": {"consent": True}}[who])
    if who == "taken back":
        client.post("/v1/account/consent", json={"ai": False}, headers=h)
    r = client.post(path, json=body, headers={**h, **PLUS, consent.GUEST_HEADER: consent.AI_VERSION})  # a guest's header is no use to an account
    assert (r.status_code, r.json()["detail"]) == (403, "AI_CONSENT_REQUIRED"), r.text
    assert spy == [] and db("SELECT * FROM usage WHERE user=?", f"u:{u['id']}") == []


def test_a_guest_needs_permission_too_and_keeps_their_try(spy):
    install = f"guest-{time.time_ns()}"

    def one(headers):
        return client.post("/v1/trial", json={"text": "mutluyum"}, headers={"X-Install-Id": install, **headers})
    for headers in ({}, {consent.GUEST_HEADER: "2020-01-01"}):
        r = one(headers)
        assert (r.status_code, r.json()["detail"]) == (403, "AI_CONSENT_REQUIRED") and spy == []
    r = one({consent.GUEST_HEADER: consent.AI_VERSION})  # allowed afterwards: today's try is still there
    assert r.status_code == 200 and len(r.json()["outfits"]) == 1 and {s[0] for s in spy} == {"anthropic"}


def test_with_permission_the_text_goes_to_claude(spy):
    _, _, h = join(**AGREED)
    assert client.post("/v1/recommend", json={"text": "Bugün mutluyum"}, headers=h).status_code == 200
    assert "Bugün mutluyum" in spy[0][1]


def test_the_gate_stands_even_if_an_endpoint_forgets(spy):
    async def go():
        consent.allow(False)
        for call in (llm.call_tool(model="claude-haiku-5-5", system=None, tool={"name": "x"}, content="hi", max_tokens=5),
                     images.fal_post(httpx.AsyncClient(), "fal-ai/x", {}), images._fal_upload(httpx.AsyncClient(), b"x", "image/png")):
            with pytest.raises(consent.NoPermission):
                await call
    asyncio.run(go())
    assert spy == []


def test_fal_is_told_not_to_keep_requests(monkeypatch):
    seen = {}

    class Http:
        async def post(self, url, json=None, headers=None):
            seen.update(headers)
            return httpx.Response(200)
    asyncio.run(images.fal_post(Http(), "fal-ai/x", {}))
    assert seen["X-Fal-Store-IO"] == "0"
    assert json.loads(seen["X-Fal-Object-Lifecycle-Preference"]) == {"expiration_duration_seconds": 3600}


def test_no_fal_call_goes_around_the_header():
    """Every request to fal.ai is written in one of two functions, and both send it."""
    app_files = {p.name: p.read_text() for p in Path(images.__file__).parent.rglob("*.py")}
    assert [n for n, code in app_files.items() if "https://fal.run" in code or "FAL_KEY}" in code] == ["images.py"]
    code = app_files["images.py"]
    assert code.count("https://fal.run") == 1 and code.count("Key {FAL_KEY}") == 2 and code.count("**FAL_PRIVATE") == 2


def test_uploads_carry_the_header_too_and_pictures_still_come_back():
    seen = []

    async def fal(request):
        seen.append(request)
        if "auth/token" in str(request.url):
            return httpx.Response(500)  # the second way of uploading
        if "initiate" in str(request.url):
            return httpx.Response(200, json={"upload_url": "https://up.example/x", "file_url": "https://files.example/x.png"})
        return httpx.Response(200)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(fal)) as c:
            return await images._fal_upload(c, b"x", "image/png")
    assert asyncio.run(go()) == "https://files.example/x.png"
    assert all(r.headers["X-Fal-Store-IO"] == "0" for r in seen if r.url.host.endswith("fal.ai")) and len(seen) == 3
    # the answer holds the picture itself (sync_mode), so not keeping the request takes nothing away
    assert images._bg_body("fal-ai/birefnet", "u")["sync_mode"] is True


# ---------------------------------------------------------------- taking the data along
def way_in(h, **proof):
    r = client.post("/v1/account/export/pass", json=proof or {"password": "correct horse"}, headers=h)
    assert r.status_code == 200, r.text
    return {**h, "X-Export-Pass": r.json()["pass"]}


def test_the_download_holds_everything_but_the_keys():
    email, u, h = join(**AGREED)
    pic = "data:image/jpeg;base64,/9j/4AAQ"
    client.post("/v1/sync", headers=h, json={"items": [
        {"k": "e:one", "v": {"text": "Bugün sakinim"}, "mtime": 1}, {"k": "p:w1", "v": {"photo": pic}, "mtime": 1},
        {"k": "e:gone", "v": None, "mtime": 1}]})
    client.post("/v1/recommend", json={"text": "sakinim"}, headers=h)
    _, _, other = join()
    client.post("/v1/sync", headers=other, json={"items": [{"k": "e:theirs", "v": {"text": "baskasinin"}, "mtime": 1}]})

    r = client.get("/v1/account/export", headers=way_in(h))
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip" and r.headers["cache-control"] == "no-store"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    account, data = json.loads(z.read("account.json")), json.loads(z.read("data.json"))
    assert account["email"] == email and {c["text"] for c in account["consents"]} == {"terms", "notice", "ai"}
    assert account["usage_counters"] and account["security_log"]
    assert data["e:one"]["text"] == "Bugün sakinim" and "e:gone" not in data
    assert z.read(data["p:w1"]["photo"])[:3] == b"\xff\xd8\xff"
    everything = b"".join(z.read(n) for n in z.namelist()).decode("utf-8", "ignore")
    row = db("SELECT pw FROM users WHERE id=?", u["id"])[0]
    assert row["pw"] not in everything and "baskasinin" not in everything
    assert db("SELECT token FROM sessions WHERE user_id=?", u["id"])[0]["token"] not in everything


def test_the_download_needs_its_owner_and_has_a_daily_limit():
    assert client.get("/v1/account/export").status_code == 401
    _, _, h = join()
    assert [client.get("/v1/account/export", headers=way_in(h)).status_code for _ in range(4)] == [200, 200, 200, 429]


def test_the_download_asks_who_you_are_again():
    _, _, h = join()
    _, _, other = join()

    def get(headers):
        r = client.get("/v1/account/export", headers=headers)
        return r.status_code if r.status_code == 200 else (r.status_code, r.json()["detail"])
    assert get(h) == (403, "PROVE_FIRST")  # an open session is not enough
    r = client.post("/v1/account/export/pass", json={"password": "wrong horse"}, headers=h)
    assert (r.status_code, r.json()["detail"]) == (401, "LOGIN_FAILED")
    assert client.post("/v1/account/export/pass", json={}, headers=h).status_code == 401
    assert client.post("/v1/account/export/pass", json={"password": "correct horse"}).status_code == 401
    mine = way_in(h)
    assert get({**other, "X-Export-Pass": mine["X-Export-Pass"]}) == (403, "PROVE_FIRST")  # somebody else's account
    assert get(mine) == (403, "PROVE_FIRST")  # and that try used it up
    mine = way_in(h)
    assert get(mine) == 200 and get(mine) == (403, "PROVE_FIRST")  # one download each
    main._passes.update({k: (who, 0.0) for k, (who, _) in main._passes.items()})
    late = way_in(h)
    main._passes.update({k: (who, time.monotonic() - 1) for k, (who, _) in main._passes.items()})
    assert get(late) == (403, "PROVE_FIRST")


def test_the_download_takes_a_new_google_or_apple_sign_in(monkeypatch):
    now = {"iat": time.time()}
    monkeypatch.setattr(main, "verify_google", lambda t: {"sub": t, "email": f"{t}@example.com", "name": "A", **now})
    sub = f"g{time.time_ns()}"
    r = client.post("/v1/auth/google", json={"id_token": sub, **AGREED})
    assert r.status_code == 200, r.text
    h = _auth(r.json()["token"])
    assert client.get("/v1/account/export", headers=way_in(h, provider="google", id_token=sub)).status_code == 200

    def why(token):
        r = client.post("/v1/account/export/pass", json={"provider": "google", "id_token": token}, headers=h)
        return r.status_code, r.json()["detail"]
    assert why("someone-else") == (403, "NOT_YOUR_ACCOUNT")
    now["iat"] -= main.FRESH_S + 5
    assert why(sub) == (403, "NOT_YOUR_ACCOUNT")  # a sign-in from this morning


def test_a_long_account_is_read_to_the_end():
    _, _, h = join()
    for start in (0, 50):
        client.post("/v1/sync", headers=h, json={"items": [{"k": f"e:n{n}", "v": {"n": n}, "mtime": 1} for n in range(start, start + 50)]})
    z = zipfile.ZipFile(io.BytesIO(client.get("/v1/account/export", headers=way_in(h)).content))
    assert len(json.loads(z.read("data.json"))) == 100


# ---------------------------------------------------------------- what a deleted account leaves
def test_deleting_an_account_leaves_no_trace_of_it_in_any_table():
    email, u, h = join(**AGREED)
    uid = u["id"]
    code = client.get("/v1/invite", headers=h).json()["code"]
    friend = client.post("/v1/auth/register", json={"email": _email(), "password": "correct horse", **AGREED, "invite": code}).json()["user"]
    client.post("/v1/auth/login", json={"email": email, "password": "correct horse"})
    client.post("/v1/recommend", json={"text": "sakinim"}, headers=h)
    client.post("/v1/sync", headers=h, json={"items": [{"k": "e:one", "v": {"text": "a"}, "mtime": 1}]})
    client.post("/v1/report", headers=h, json={"target": "text", "reason": "other"})
    client.post("/v1/share", headers=h, json={"title": "t", "emotion": "e", "color": "#ffffff", "items": [{"name": "a", "color_hex": "#ffffff"}]})
    db("INSERT INTO resets (email, code, expires, tries) VALUES (?, 'x', 1, 0)", email)
    db("INSERT INTO product_credits (user, n) VALUES (?, 5)", f"u:{uid}")
    db("INSERT INTO settings (key, value) VALUES (?, '1')", f"review:{uid}")
    assert db("SELECT invited_by FROM users WHERE id=?", friend["id"]) == [{"invited_by": uid}]
    asyncio.run(discover_api.store().viewer(uid))  # its tables exist

    assert client.post("/v1/account/delete", headers=h).status_code == 204
    left = {}
    for t in db("SELECT name FROM sqlite_master WHERE type='table'"):  # every table there is, new ones too
        for row in db(f"SELECT * FROM {t['name']}"):
            if any(isinstance(v, str) and (uid in v or email in v) for v in row.values()):
                left.setdefault(t["name"], []).append(row)
    assert left == {}


def test_a_pack_bought_before_the_account_was_deleted_gives_nothing_to_a_new_one(monkeypatch):
    async def bought(_):
        return [(f"GPA.{tx}", "sensea_products_30")]
    tx = time.time_ns()
    monkeypatch.setattr(main, "rc_pack_purchases", bought)
    _, _, h = join()
    assert client.post("/v1/wardrobe/credits", headers={**h, **PLUS}).json()["added"] == 30
    assert client.post("/v1/account/delete", headers=h).status_code == 204
    _, _, h = join()  # the store restores the same purchase to the new account
    d = client.post("/v1/wardrobe/credits", headers={**h, **PLUS}).json()
    assert (d["added"], d["credits"]) == (0, 0)


# ---------------------------------------------------------------- the age range
def test_an_old_app_that_still_sends_an_age_changes_nothing(spy):
    _, _, h = join(**AGREED)
    client.post("/v1/recommend", json={"text": "Bugün mutluyum", "age_range": "45+"}, headers=h)
    assert spy and "45+" not in str(spy) and "Age" not in str(spy)


def test_a_friend_who_leaves_still_counts_but_can_no_longer_be_recognised():
    _, u, h = join(**AGREED)
    code = client.get("/v1/invite", headers=h).json()["code"]
    ids = []
    for goes in (True, False):  # one made an outfit, the other never did
        r = client.post("/v1/auth/register", json={"email": _email(), "password": "correct horse", **AGREED, "invite": code}).json()
        ids.append(r["user"]["id"])
        if goes:  # an outfit on two days, and a confirmed address
            db("UPDATE users SET email_verified=1 WHERE id=?", r["user"]["id"])
            db("UPDATE referrals SET days=1, last_day='2026-01-01' WHERE invitee=?", r["user"]["id"])
            client.post("/v1/recommend", json={"text": "sakinim"}, headers=_auth(r["token"]))
        client.post("/v1/account/delete", headers=_auth(r["token"]))
    inv = client.get("/v1/invite", headers=h).json()
    assert (inv["invited"], inv["qualified"]) == (1, 1)
    row, = db("SELECT * FROM referrals WHERE inviter=?", u["id"])
    assert row["invitee"] not in ids and row["created"] is None


def test_more_than_300_shares_go_too():
    _, u, h = join()
    d = discover_api.store()
    asyncio.run(d.viewer(u["id"]))
    payload = json.dumps({"title": "t", "emotions": [{"key": "calm", "score": 1}], "styles": [], "occasion": "everyday", "fit": "womenswear", "locale": "tr", "temp": None,
                          "condition": None, "season": None, "model": False, "items": [{"image": False}]})
    for n in range(305):
        db("INSERT INTO discover_shares (id, user_id, created, status, author, mark, payload, likes, saves, wears) "
           "VALUES (?, ?, ?, 'live', '', ?, ?, 0, 0, 0)", f"s{n}{u['id']}", u["id"], n, f"m{n}{u['id']}", payload)
    assert client.post("/v1/account/delete", headers=h).status_code == 204
    assert db("SELECT COUNT(*) AS n FROM discover_shares WHERE user_id=?", u["id"]) == [{"n": 0}]
