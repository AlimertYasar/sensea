import asyncio
import time

import jwt  # noqa: E402
import pytest  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import accounts as acc  # noqa: E402
from app import main  # noqa: E402

client = TestClient(main.app)


def _email() -> str:
    return f"user{time.time_ns()}@example.com"


def _register(email=None, pw="correct horse", name="Ali"):
    email = email or _email()
    r = client.post("/v1/auth/register", json={"consent": True, "email": email, "password": pw, "name": name})
    assert r.status_code == 200, r.text
    return email, r.json()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_login_and_me():
    email, reg = _register()
    assert reg["created"] and reg["user"]["email"] == email and reg["user"]["has_password"]
    assert client.get("/v1/account", headers=_auth(reg["token"])).json()["name"] == "Ali"
    r = client.post("/v1/auth/login", json={"consent": True, "email": email.upper(), "password": "correct horse"})
    assert r.status_code == 200 and r.json()["user"]["id"] == reg["user"]["id"]
    assert client.post("/v1/auth/login", json={"consent": True, "email": email, "password": "wrong pass"}).json()["detail"] == "LOGIN_FAILED"
    assert client.post("/v1/auth/login", json={"consent": True, "email": "nobody@x.io", "password": "whatever1"}).status_code == 401


def test_register_rules():
    email, _ = _register()
    assert client.post("/v1/auth/register", json={"consent": True, "email": email, "password": "another pw"}).json()["detail"] == "EMAIL_TAKEN"
    assert client.post("/v1/auth/register", json={"consent": True, "email": "not-an-email", "password": "12345678"}).json()["detail"] == "EMAIL_INVALID"
    assert client.post("/v1/auth/register", json={"consent": True, "email": _email(), "password": "short"}).json()["detail"] == "PASSWORD_SHORT"


def test_password_is_hashed():
    email, reg = _register(pw="s3cret-pass")
    import asyncio
    row = asyncio.run(main.accounts().user(reg["user"]["id"]))
    assert row["pw"].startswith("scrypt$") and "s3cret-pass" not in row["pw"]


def test_ai_needs_sign_in_when_required(monkeypatch):
    monkeypatch.setattr(main, "REQUIRE_AUTH", True)
    body = {"text": "bugün çok mutluyum", "style": "casual", "locale": "tr"}
    assert client.post("/v1/recommend", json=body).json()["detail"] == "AUTH_REQUIRED"
    _, reg = _register()
    r = client.post("/v1/recommend", json=body, headers=_auth(reg["token"]))
    assert r.status_code == 200 and r.json()["outfits"]
    assert client.get("/v1/me", headers=_auth(reg["token"])).status_code == 200
    assert client.post("/v1/events", json={"name": "app_open"}).status_code == 204  # anonymous counters still work


def test_logout_and_delete():
    email, reg = _register()
    tok = reg["token"]
    client.post("/v1/sync", json={"items": [{"k": "profile", "v": {"name": "Ali"}, "mtime": 1}]}, headers=_auth(tok))
    assert client.post("/v1/auth/logout", headers=_auth(tok)).status_code == 204
    assert client.get("/v1/account", headers=_auth(tok)).status_code == 401
    tok = client.post("/v1/auth/login", json={"consent": True, "email": email, "password": "correct horse"}).json()["token"]
    assert client.post("/v1/account/delete", headers=_auth(tok)).status_code == 204
    assert client.get("/v1/account", headers=_auth(tok)).status_code == 401
    assert client.post("/v1/auth/login", json={"consent": True, "email": email, "password": "correct horse"}).status_code == 401
    # the address can be used again
    _register(email=email)


def test_sync_newest_wins_and_tombstones():
    _, reg = _register()
    h = _auth(reg["token"])
    items = [{"k": "profile", "v": {"name": "A"}, "mtime": 100}, {"k": "e:one", "v": {"id": "one", "t": "x"}, "mtime": 100},
             {"k": "w:shirt", "v": {"id": "shirt"}, "mtime": 100}]
    assert client.post("/v1/sync", json={"items": items}, headers=h).json()["stored"] == 3
    # an older write from another phone loses, a newer one wins
    assert client.post("/v1/sync", json={"items": [{"k": "profile", "v": {"name": "old"}, "mtime": 50}]}, headers=h).json()["stored"] == 0
    assert client.post("/v1/sync", json={"items": [{"k": "profile", "v": {"name": "B"}, "mtime": 200},
                                                   {"k": "w:shirt", "v": None, "mtime": 200}]}, headers=h).json()["stored"] == 2
    data = client.get("/v1/sync", headers=h).json()
    got = {i["k"]: i["v"] for i in data["items"]}
    assert got["profile"] == {"name": "B"} and got["w:shirt"] is None and got["e:one"]["t"] == "x"
    # pulling from the last rev returns nothing new
    assert client.get(f"/v1/sync?since={data['rev']}", headers=h).json()["items"] == []
    # other users can't see it
    _, other = _register()
    assert client.get("/v1/sync", headers=_auth(other["token"])).json()["items"] == []


def test_sync_rejects_bad_keys():
    _, reg = _register()
    r = client.post("/v1/sync", json={"items": [{"k": "../etc", "v": 1, "mtime": 1}]}, headers=_auth(reg["token"]))
    assert r.status_code == 422


def test_password_reset(monkeypatch):
    sent = {}

    async def fake_mail(email, code, locale):
        sent["code"] = code

    monkeypatch.setattr(acc, "RESEND_KEY", "test")
    monkeypatch.setattr(acc, "send_reset_mail", fake_mail)
    email, reg = _register(pw="old password")
    assert client.post("/v1/auth/forgot", json={"consent": True, "email": email}).status_code == 204
    assert client.post("/v1/auth/forgot", json={"consent": True, "email": "nobody@example.com"}).status_code == 204  # same answer
    assert client.post("/v1/auth/reset", json={"consent": True, "email": email, "code": "000000", "password": "new password"}).json()["detail"] == "CODE_INVALID"
    r = client.post("/v1/auth/reset", json={"consent": True, "email": email, "code": sent["code"], "password": "new password"})
    assert r.status_code == 200
    assert client.get("/v1/account", headers=_auth(reg["token"])).status_code == 401  # old sessions ended
    assert client.post("/v1/auth/login", json={"consent": True, "email": email, "password": "new password"}).status_code == 200
    # a used code can't be used again
    assert client.post("/v1/auth/reset", json={"consent": True, "email": email, "code": sent["code"], "password": "x" * 9}).status_code == 400


@pytest.fixture
def fake_google(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class Keys:
        def get_signing_key_from_jwt(self, _t):
            return type("K", (), {"key": key.public_key()})()

    monkeypatch.setattr(acc._GOOGLE, "get", lambda: Keys())
    monkeypatch.setattr(acc, "GOOGLE_CLIENT_IDS", ["web-client"])

    def make(sub, email, aud="web-client"):
        now = int(time.time())
        return jwt.encode({"iss": "https://accounts.google.com", "aud": aud, "sub": sub, "email": email,
                           "email_verified": True, "iat": now, "exp": now + 600, "given_name": "Gül"}, key, algorithm="RS256")
    return make


def test_google_sign_in_creates_and_links(fake_google):
    email = _email()
    r = client.post("/v1/auth/google", json={"consent": True, "id_token": fake_google("g-1", email)}).json()
    assert r["created"] and r["user"]["providers"] == ["google"] and r["user"]["name"] == "Gül"
    again = client.post("/v1/auth/google", json={"consent": True, "id_token": fake_google("g-1", email)}).json()
    assert not again["created"] and again["user"]["id"] == r["user"]["id"]
    assert not r["password_removed"] and not again["password_removed"]
    # wrong audience is refused
    bad = client.post("/v1/auth/google", json={"consent": True, "id_token": fake_google("g-3", _email(), aud="someone-else")})
    assert bad.status_code == 401 and bad.json()["detail"] == "TOKEN_INVALID"


def test_apple_on_the_iphone_and_on_the_website_is_one_account(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    keys = type("Keys", (), {"get_signing_key_from_jwt": lambda self, _t: type("K", (), {"key": key.public_key()})()})()
    monkeypatch.setattr(acc._APPLE, "get", lambda: keys)
    email = f"{_email().split('@')[0]}@privaterelay.appleid.com"  # "Hide My Email"

    def token(aud, nonce):
        now = int(time.time())
        return jwt.encode({"iss": "https://appleid.apple.com", "aud": aud, "sub": "apple-1", "email": email, "nonce": acc._sha(nonce),
                           "email_verified": "true", "iat": now, "exp": now + 600}, key, algorithm="RS256")

    phone = client.post("/v1/auth/apple", json={"consent": True, "nonce": "n1", "id_token": token("com.alimertyasar.sensea", "n1")}).json()
    web = client.post("/v1/auth/apple", json={"nonce": "n2", "id_token": token("com.alimertyasar.sensea.web", "n2")}).json()
    assert phone["created"] and not web["created"] and web["user"]["id"] == phone["user"]["id"]
    assert client.get("/v1/account", headers=_auth(phone["token"])).status_code == 200  # the phone stays signed in
    for aud, nonce in (("com.someone.else", "n3"), ("com.alimertyasar.sensea.web", "other")):
        assert client.post("/v1/auth/apple", json={"nonce": "n3", "id_token": token(aud, nonce)}).status_code == 401


def test_google_owner_takes_over_an_unproven_password_account(fake_google):
    # someone opens an account with another person's address; then the real owner signs in with Google
    email, reg = _register(pw="squatter pw")
    linked = client.post("/v1/auth/google", json={"id_token": fake_google("g-own", email)}).json()
    assert linked["user"]["id"] == reg["user"]["id"] and not linked["created"]  # one account per address
    assert linked["password_removed"] and linked["user"]["providers"] == ["google"] and not linked["user"]["has_password"]
    # the first person is out: neither their open session nor their password works any more
    assert client.get("/v1/sync", headers=_auth(reg["token"])).status_code == 401
    assert client.post("/v1/auth/login", json={"email": email, "password": "squatter pw"}).json()["detail"] == "LOGIN_FAILED"
    # the owner stays in, and a password they set themselves survives the next sign-in
    h = _auth(linked["token"])
    assert client.post("/v1/account/password", json={"password": "owner password"}, headers=h).status_code == 204
    again = client.post("/v1/auth/google", json={"id_token": fake_google("g-own", email)}).json()
    assert not again["password_removed"] and set(again["user"]["providers"]) == {"password", "google"}
    assert client.get("/v1/account", headers=h).status_code == 200


def test_linking_keeps_the_password_once_the_address_is_proven(fake_google, monkeypatch):
    sent = {}

    async def fake_mail(email, code, locale):
        sent["code"] = code

    monkeypatch.setattr(acc, "RESEND_KEY", "test")
    monkeypatch.setattr(acc, "send_reset_mail", fake_mail)
    email, _ = _register()
    client.post("/v1/auth/forgot", json={"email": email})
    reset = client.post("/v1/auth/reset", json={"email": email, "code": sent["code"], "password": "new password"}).json()
    linked = client.post("/v1/auth/google", json={"id_token": fake_google("g-proven", email)}).json()
    assert not linked["password_removed"] and set(linked["user"]["providers"]) == {"password", "google"}
    assert client.get("/v1/account", headers=_auth(reset["token"])).status_code == 200  # still signed in
    assert client.post("/v1/auth/login", json={"email": email, "password": "new password"}).status_code == 200


def test_auth_config():
    assert set(client.get("/v1/auth/config").json()) == {"google", "apple", "reset", "billing"}


def test_account_deletion_page():
    r = client.get("/account-deletion")
    assert r.status_code == 200 and "Hesabı sil" in r.text and "Delete account" in r.text


def test_granted_tier_unlocks_premium():
    import asyncio
    _, reg = _register()
    h = _auth(reg["token"])
    assert client.get("/v1/me", headers=h).json()["tier"] == "free"
    asyncio.run(main.accounts().q("UPDATE users SET granted_tier='plus' WHERE id=?", (reg["user"]["id"],)))
    assert client.get("/v1/me", headers=h).json()["tier"] == "plus"
    assert client.get("/v1/account", headers=h).json()["granted_tier"] == "plus"


def _outfit(token):
    r = client.post("/v1/recommend", json={"text": "bugün mutluyum", "style": "casual", "locale": "tr"}, headers=_auth(token))
    assert r.status_code == 200


def test_invites_reward_premium_then_plus():
    _, inviter = _register()
    h = _auth(inviter["token"])
    inv = client.get("/v1/invite", headers=h).json()
    assert len(inv["code"]) == 6 and inv["link"].endswith(inv["code"]) and inv["invited"] == 0
    assert client.get("/v1/invite", headers=h).json()["code"] == inv["code"]  # stable

    friends = []
    for _ in range(3):
        _, f = _register()
        friends.append(f)
    # signing up with the code doesn't count yet ...
    for i in range(3):
        email = f"friend{time.time_ns()}{i}@example.com"
        r = client.post("/v1/auth/register", json={"consent": True, "email": email, "password": "correct horse", "invite": inv["code"].lower()})
        friends[i] = r.json()
    assert client.get("/v1/invite", headers=h).json() | {} and client.get("/v1/invite", headers=h).json()["qualified"] == 0
    assert client.get("/v1/me", headers=h).json()["tier"] == "free"
    # ... their first outfit does; the third one earns a month of Premium
    for f in friends:
        _outfit(f["token"])
        _outfit(f["token"])  # a second outfit doesn't count twice
    stats = client.get("/v1/invite", headers=h).json()
    assert stats["invited"] == 3 and stats["qualified"] == 3
    assert client.get("/v1/me", headers=h).json()["tier"] == "premium"
    acct = client.get("/v1/account", headers=h).json()
    assert acct["granted_tier"] == "premium"

    # 20 qualified invites: a month of Premium Plus
    for i in range(17):
        r = client.post("/v1/auth/register", json={"consent": True, "email": f"more{time.time_ns()}{i}@example.com",
                                                   "password": "correct horse", "invite": inv["code"]}).json()
        _outfit(r["token"])
    assert client.get("/v1/invite", headers=h).json()["qualified"] == 20
    assert client.get("/v1/me", headers=h).json()["tier"] == "plus"
    until = asyncio.run(main.accounts().user(inviter["user"]["id"]))["granted_until"]
    assert 29 * 86400 < int(until) - time.time() <= 30 * 86400


def test_own_or_unknown_invite_code_is_ignored():
    _, me = _register()
    code = client.get("/v1/invite", headers=_auth(me["token"])).json()["code"]
    r = client.post("/v1/auth/register", json={"consent": True, "email": _email(), "password": "correct horse", "invite": "ZZZZZZ"})
    assert r.status_code == 200
    import asyncio
    asyncio.run(main.accounts().attach_invite(me["user"]["id"], code))  # self-invite
    assert client.get("/v1/invite", headers=_auth(me["token"])).json()["invited"] == 0


def test_stripe_webhook_sets_and_clears_web_tier(monkeypatch):
    import hashlib
    import hmac as _hmac
    import json as _json

    from app import billing

    monkeypatch.setattr(billing, "WEBHOOK_SECRET", "whsec_test")
    monkeypatch.setattr(billing, "PRICES", {"premium": "price_p", "plus": "price_pp"})
    _, reg = _register()
    uid, h = reg["user"]["id"], _auth(reg["token"])

    def send(event):
        body = _json.dumps(event).encode()
        ts = int(time.time())
        sig = _hmac.new(b"whsec_test", f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
        return client.post("/v1/billing/webhook", content=body, headers={"stripe-signature": f"t={ts},v1={sig}"})

    sub = {"customer": "cus_1", "status": "active", "metadata": {"user": uid},
           "items": {"data": [{"price": {"id": "price_pp"}, "current_period_end": int(time.time()) + 30 * 86400}]}}
    assert send({"type": "customer.subscription.created", "data": {"object": sub}}).status_code == 204
    assert client.get("/v1/me", headers=h).json()["tier"] == "plus"
    assert client.get("/v1/account", headers=h).json()["web_billing"] is True
    assert send({"type": "customer.subscription.deleted", "data": {"object": {**sub, "status": "canceled"}}}).status_code == 204
    assert client.get("/v1/me", headers=h).json()["tier"] == "free"
    # forged signature is refused
    bad = client.post("/v1/billing/webhook", content=b"{}", headers={"stripe-signature": "t=1,v1=00"})
    assert bad.status_code == 400


def test_admin_stats(monkeypatch):
    monkeypatch.setattr(main, "ADMIN_KEY", "secret-key")
    assert client.get("/admin/api/stats").status_code == 404
    assert client.get("/admin/api/stats", headers={"X-Admin-Key": "wrong"}).status_code == 404
    _, reg = _register()
    _outfit(reg["token"])
    d = client.get("/admin/api/stats", headers={"X-Admin-Key": "secret-key"}).json()
    assert d["users"] >= 1 and d["outfits_today"] >= 1 and len(d["series"]) == 30
    assert "@" not in str(d["invites"]["top"]).replace("…@", "")  # emails are masked
    assert client.get("/admin").status_code == 200  # the sign-in form, tests/test_admin.py


def test_consent_is_required_for_new_accounts(fake_google):
    r = client.post("/v1/auth/register", json={"email": _email(), "password": "correct horse"})
    assert r.status_code == 400 and r.json()["detail"] == "CONSENT_REQUIRED"
    r = client.post("/v1/auth/google", json={"id_token": fake_google("g-c1", _email())})
    assert r.status_code == 400 and r.json()["detail"] == "CONSENT_REQUIRED"
    # an existing account can still sign in with a provider without ticking it again
    email, reg = _register()
    assert reg["user"]["consent"] is True
    ok = client.post("/v1/auth/google", json={"id_token": fake_google("g-c2", email)})
    assert ok.status_code == 200
    # older accounts can give it later
    assert client.post("/v1/account/consent", headers=_auth(ok.json()["token"])).json()["account"]["consent"] is True
    assert "6698" in client.get("/kvkk").text


def test_share_outfit_and_vote():
    _, reg = _register()
    h = _auth(reg["token"])
    body = {"title": "Uyumlu Ton", "emotion": "Sakin", "color": "#9CC9E3", "name": "Ali Veli",
            "items": [{"name": "Beyaz tişört", "color_hex": "#F2F0EC"}, {"name": "Kot", "color_hex": "#3B4F6B"}]}
    r = client.post("/v1/share", json=body, headers=h)
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    page = client.get(f"/s/{sid}").text
    assert "Uyumlu Ton" not in page and "Sakin" in page and "Ali bugün sakin" in page and "Veli" not in page and "?ref=" in page
    assert client.post(f"/s/{sid}/vote", json={"v": "up"}).json() == {"up": 1, "down": 0}
    # the same person can't vote twice the same day
    assert client.post(f"/s/{sid}/vote", json={"v": "down"}).json() == {"up": 1, "down": 0}
    assert client.get(f"/v1/share/{sid}").json() == {"up": 1, "down": 0}
    assert client.get("/s/nope").status_code == 404
    # html is escaped
    bad = {**body, "title": "<script>x</script>"}
    sid2 = client.post("/v1/share", json=bad, headers=h).json()["id"]
    assert "<script>x" not in client.get(f"/s/{sid2}").text


def test_share_page_has_pieces_rail_vote_buttons_and_results():
    _, reg = _register()
    body = {"title": "T", "emotion": "Sakin", "color": "#9CC9E3", "locale": "en",
            "items": [{"name": "White tee", "color_hex": "#F2F0EC"}, {"name": "Jeans", "color_hex": "#3B4F6B"}]}
    sid = client.post("/v1/share", json=body, headers=_auth(reg["token"])).json()["id"]
    page = client.get(f"/s/{sid}").text
    assert page.count('class="pc"') == 2 and 'class="stripes"' in page  # no photo: outfit card + piece cards
    assert "vote('up',this)" in page and "vote('down',this)" in page
    assert 'id="bu"' in page and 'id="bd"' in page and '"{p}%"' in page and "Try it yourself" in page
    assert "prefers-color-scheme:dark" in page


def test_share_with_photo_has_image_and_link_preview():
    import base64, io
    from PIL import Image
    _, reg = _register()
    buf = io.BytesIO(); Image.new("RGB", (768, 1024), "#C08040").save(buf, "JPEG")
    body = {"title": "Sakin Ofis", "emotion": "Yorgun", "color": "#A3A1B0", "name": "Ali",
            "items": [{"name": "Kazak", "color_hex": "#C08040"}],
            "image": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}
    sid = client.post("/v1/share", json=body, headers=_auth(reg["token"])).json()["id"]
    page = client.get(f"/s/{sid}").text
    assert f"/s/{sid}/img.jpg" in page and 'og:image' in page
    img = client.get(f"/s/{sid}/img.jpg")
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(img.content)).size == (720, 960)


def _render_body():
    return {"outfit": {"title": "T", "vibe": "v", "why": "w", "tip": "t", "items": [
        {"slot": "top", "type": "tshirt", "name": "Tişört", "color_hex": "#F2F0EC", "color_name": "Beyaz"},
        {"slot": "bottom", "type": "jeans", "name": "Kot", "color_hex": "#3B4F6B", "color_name": "Lacivert"},
        {"slot": "shoes", "type": "sneakers", "name": "Sneaker", "color_hex": "#EEEEEE", "color_name": "Beyaz"}]},
        "fit": "menswear"}


def test_free_users_get_one_realistic_photo_a_week():
    _, reg = _register()
    h = _auth(reg["token"])
    assert client.get("/v1/me", headers=h).json()["renders_left"] == 1
    r = client.post("/v1/render", json=_render_body(), headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["remaining"] == 0
    assert client.post("/v1/render", json=_render_body(), headers=h).json()["detail"] == "RENDER_LIMIT"


def test_free_photo_daily_budget_and_block(monkeypatch):
    monkeypatch.setattr(main, "FREE_RENDERS_DAILY_BUDGET", 0)
    _, reg = _register()
    r = client.post("/v1/render", json=_render_body(), headers=_auth(reg["token"]))
    assert r.status_code == 503 and r.json()["detail"] == "FREE_RENDERS_PAUSED"

    monkeypatch.setattr(main, "ADMIN_KEY", "secret-key")
    admin = {"X-Admin-Key": "secret-key"}
    uid = reg["user"]["id"]
    _outfit(reg["token"])
    act = client.get("/admin/api/activity", headers=admin).json()
    me = next(u for u in act["users"] if u["id"] == uid)
    assert me["today"]["recommend"] >= 1 and me["total_7d"] >= 1
    assert client.post("/admin/api/block", json={"id": uid, "blocked": True}, headers=admin).json()["ok"]
    # the session is gone and signing in again is refused
    assert client.get("/v1/me", headers=_auth(reg["token"])).status_code == 401
    assert client.post("/v1/auth/login", json={"email": reg["user"]["email"], "password": "correct horse"}).json()[
        "detail"] == "ACCOUNT_BLOCKED"
    client.post("/admin/api/block", json={"id": uid, "blocked": False}, headers=admin)
    assert client.post("/v1/auth/login", json={"email": reg["user"]["email"], "password": "correct horse"}).status_code == 200


def test_disposable_email_is_refused():
    r = client.post("/v1/auth/register", json={"consent": True, "email": "x@mailinator.com", "password": "correct horse"})
    assert r.status_code == 400 and r.json()["detail"] == "EMAIL_INVALID"


def test_report_ai_content_and_admin_resolves(monkeypatch):
    import app.main as m
    monkeypatch.setattr(m, "ADMIN_KEY", "k-test")
    tok = client.post("/v1/auth/register", json={"email": "rep@example.com", "password": "secret-pass-1",
                                                 "name": "R", "consent": True}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    body = {"target": "image", "reason": "broken", "note": " <b>shoe</b> is a boot ", "entry_id": "e1",
            "title": "Soft focus", "emotion": "Calm", "items": ["Linen shirt", "Boots"], "text": "Why text"}
    assert client.post("/v1/report", json=body).status_code == 401
    assert client.post("/v1/report", json={**body, "reason": "spam"}, headers=h).status_code == 422
    r = client.post("/v1/report", json=body, headers=h)
    assert r.status_code == 201
    rid = r.json()["id"]
    assert client.get("/admin/api/reports").status_code == 404
    lst = client.get("/admin/api/reports", headers={"X-Admin-Key": "k-test"}).json()["reports"]
    got = next(x for x in lst if x["id"] == rid)
    assert got["reason"] == "broken" and got["note"] == "<b>shoe</b> is a boot" and not got["resolved"]
    assert got["summary"]["items"] == ["Linen shirt", "Boots"] and got["email"] == "rep@example.com"
    assert client.post("/admin/api/reports/resolve", json={"id": rid}, headers={"X-Admin-Key": "k-test"}).json()["ok"]
    lst = client.get("/admin/api/reports", headers={"X-Admin-Key": "k-test"}).json()["reports"]
    assert next(x for x in lst if x["id"] == rid)["resolved"]
    assert client.post("/admin/api/reports/resolve", json={"id": "nope"}, headers={"X-Admin-Key": "k-test"}).status_code == 404


def test_reports_are_rate_limited(monkeypatch):
    import app.main as m
    monkeypatch.setattr(m, "REPORTS_PER_DAY", 2)
    tok = client.post("/v1/auth/register", json={"email": "rep2@example.com", "password": "secret-pass-1",
                                                 "name": "R", "consent": True}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    body = {"target": "text", "reason": "other"}
    codes = [client.post("/v1/report", json=body, headers=h).status_code for _ in range(3)]
    assert codes == [201, 201, 429]


def test_old_reports_are_deleted_after_90_days():
    import asyncio
    import app.main as m
    acc = m.accounts()
    asyncio.run(acc.q("INSERT INTO reports (id, user_id, created, target, reason, note, summary, resolved) "
                      "VALUES ('old1', 'u', ?, 'text', 'other', '', '{}', 0)", (int(__import__('time').time()) - 91 * 86400,)))
    assert all(r["id"] != "old1" for r in asyncio.run(acc.reports()))


def test_review_account_setup(monkeypatch):
    import app.main as m
    monkeypatch.setattr(m, "ADMIN_KEY", "k-test")
    assert client.post("/admin/api/review-account", json={}).status_code == 404
    r = client.post("/admin/api/review-account", json={"email": "Review@Example.com"}, headers={"X-Admin-Key": "k-test"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["email"] == "review@example.com" and d["tier"] == "plus" and d["entries"] == 6
    tok = client.post("/v1/auth/login", json={"email": "review@example.com", "password": d["password"]}).json()["token"]
    me = client.get("/v1/account", headers={"Authorization": f"Bearer {tok}"}).json()
    assert me["granted_tier"] == "plus" and me["consent"]
    items = client.get("/v1/sync?since=0", headers={"Authorization": f"Bearer {tok}"}).json()["items"]
    entries = [i for i in items if i["k"].startswith("e:review")]
    assert len(entries) == 6 and entries[0]["v"]["rec"]["outfits"]
    # running it again rotates the password and ends old sessions
    d2 = client.post("/admin/api/review-account", json={"email": "review@example.com"}, headers={"X-Admin-Key": "k-test"}).json()
    assert d2["password"] != d["password"]
    assert client.get("/v1/account", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    assert client.post("/v1/auth/login", json={"email": "review@example.com", "password": d["password"]}).status_code == 401


def test_sync_carries_tomorrow_plans_between_devices():
    _, reg = _register()
    h = _auth(reg["token"])
    plan = {"date": "2026-12-10", "activity": "work", "note": "sunum", "updatedAt": 100}
    # phone A saves a plan
    assert client.post("/v1/sync", json={"items": [{"k": "t:2026-12-10", "v": plan, "mtime": 100}]}, headers=h).json()["stored"] == 1
    # phone B sees it, then deletes it; phone A gets the tombstone
    got = {i["k"]: i["v"] for i in client.get("/v1/sync", headers=h).json()["items"]}
    assert got["t:2026-12-10"] == plan
    assert client.post("/v1/sync", json={"items": [{"k": "t:2026-12-10", "v": None, "mtime": 200}]}, headers=h).json()["stored"] == 1
    got = {i["k"]: i["v"] for i in client.get("/v1/sync", headers=h).json()["items"]}
    assert got["t:2026-12-10"] is None
    # other letters stay rejected
    r = client.post("/v1/sync", json={"items": [{"k": "x:2026-12-10", "v": 1, "mtime": 1}]}, headers=h)
    assert r.status_code == 422


def test_wardrobe_batch_has_its_own_rate_limit_for_plus(monkeypatch):
    """Adding many photos at once must not use up the general request limit; other tiers keep the general one."""
    from tests.test_cutout import _photo_b64
    monkeypatch.setattr(main, "BURST_LIMIT", 3)
    monkeypatch.setattr(main, "WARDROBE_BURST_LIMIT", 5)
    _, s = _register()
    h = _auth(s["token"])

    def tag(tier):
        return client.post("/v1/wardrobe/tag", json={"image_b64": _photo_b64(), "locale": "tr", "remove_bg": False},
                           headers={**h, "X-Dev-Tier": tier})

    main._hits.clear()
    assert [tag("plus").status_code for _ in range(6)] == [200] * 5 + [429]
    assert client.get("/v1/me", headers=h).status_code == 200  # the rest of the app still answers
    main._hits.clear()
    assert [tag("free").status_code for _ in range(4)] == [402] * 3 + [429]


def test_background_sync_does_not_use_up_the_request_limit(monkeypatch):
    """Every small change on the phone syncs by itself (a read and a write): that must never block making an outfit."""
    monkeypatch.setattr(main, "BURST_LIMIT", 3)
    monkeypatch.setattr(main, "SYNC_BURST_LIMIT", 12)
    _, s = _register()
    h = _auth(s["token"])
    main._hits.clear()
    item = {"k": "profile", "v": {"name": "Deniz"}, "mtime": 1}
    for _ in range(5):
        assert client.get("/v1/sync?since=0", headers=h).status_code == 200
        assert client.post("/v1/sync", json={"items": [item]}, headers=h).status_code == 200
    assert client.get("/v1/account", headers=h).status_code == 200  # read at every start
    ask = {"text": "Bugün çok mutluyum", "style": "casual", "fit": "unisex", "locale": "tr"}
    codes = [client.post("/v1/recommend", json=ask, headers=h).status_code for _ in range(4)]
    assert codes == [200] * 3 + [429]  # the paid calls keep their own limit
    assert client.get("/v1/sync?since=0", headers=h).status_code == 200
    assert client.get("/v1/sync?since=0", headers=h).status_code == 429  # and sync has one too


def test_changing_the_password_signs_out_the_other_devices():
    email, s = _register()
    other = client.post("/v1/auth/login", json={"email": email, "password": "correct horse"}).json()["token"]
    r = client.post("/v1/account/password", json={"current": "correct horse", "password": "battery staple"},
                    headers=_auth(s["token"]))
    assert r.status_code == 204
    assert client.get("/v1/account", headers=_auth(s["token"])).status_code == 200  # the device it was changed on
    assert client.get("/v1/account", headers=_auth(other)).status_code == 401


def test_a_blocked_account_is_told_so_with_google_too(fake_google, monkeypatch):
    body = {"id_token": fake_google("g-blocked", _email()), "consent": True}
    u = client.post("/v1/auth/google", json=body).json()["user"]
    monkeypatch.setattr(main, "ADMIN_KEY", "k")
    client.post("/admin/api/block", json={"id": u["id"], "blocked": True}, headers={"X-Admin-Key": "k"})
    r = client.post("/v1/auth/google", json=body)
    assert (r.status_code, r.json()["detail"]) == (403, "ACCOUNT_BLOCKED")


def test_sync_pages_end_at_a_size_so_a_new_phone_can_read_a_big_wardrobe(monkeypatch):
    monkeypatch.setattr(acc, "PAGE_CHARS", 1000)
    _, reg = _register()
    h = _auth(reg["token"])
    items = [{"k": f"p:{n}", "v": {"photo": "x" * 400}, "mtime": 1} for n in range(5)] + [{"k": "p:big", "v": {"photo": "x" * 3000}, "mtime": 1}]
    assert client.post("/v1/sync", json={"items": items}, headers=h).json()["stored"] == 6
    seen, rev, pages = [], 0, 0
    while True:
        r = client.get(f"/v1/sync?since={rev}", headers=h).json()
        seen += [i["k"] for i in r["items"]]
        rev, pages = r["rev"], pages + 1
        if not r["more"]:
            break
    assert seen == [i["k"] for i in items]  # every item once, in order
    assert pages == 4  # 2 + 2 + 1 + the big one alone


def test_a_full_account_still_takes_changes_and_deletions(monkeypatch):
    monkeypatch.setattr(acc, "MAX_ITEMS_PER_USER", 2)
    _, reg = _register()
    h = _auth(reg["token"])

    def push(*items):
        return client.post("/v1/sync", json={"items": [{"k": k, "v": v, "mtime": m} for k, v, m in items]}, headers=h)

    assert push(("e:a", 1, 1), ("e:b", 1, 1)).json()["stored"] == 2
    r = push(("e:a", 2, 2), ("e:c", 1, 1))
    assert r.status_code == 413 and r.json()["detail"] == "SYNC_FULL"
    got = {i["k"]: i["v"] for i in client.get("/v1/sync", headers=h).json()["items"]}
    assert got == {"e:a": 2, "e:b": 1}  # the change went in, the new one didn't
    assert push(("e:b", None, 3)).json()["stored"] == 1
    assert push(("e:c", 1, 4)).json()["stored"] == 1  # the deletion made room (it isn't counted itself)


def test_a_sign_in_that_opens_no_account_keeps_the_networks_turn(monkeypatch):
    monkeypatch.setattr(main, "SIGNUPS_PER_IP_DAY", 1)
    monkeypatch.setattr(main, "client_ip", lambda request: "net-provider")
    monkeypatch.setattr(main, "verify_google", lambda token: {"sub": token, "email": f"{token}@example.com", "email_verified": True, "name": "A"})
    sub = f"g{time.time_ns()}"
    for _ in range(3):  # the consent box comes after the first try
        assert client.post("/v1/auth/google", json={"id_token": sub}).json()["detail"] == "CONSENT_REQUIRED"
    assert client.post("/v1/auth/google", json={"id_token": sub, "consent": True}).json()["created"]
    assert client.post("/v1/auth/google", json={"id_token": sub + "b", "consent": True}).status_code == 429


def test_a_failed_free_render_costs_nobody_anything(monkeypatch):
    monkeypatch.setattr(main, "client_ip", lambda request: "net-render")

    async def broken(*a, **k):
        raise RuntimeError("down")

    monkeypatch.setattr(main.images, "render", broken)
    _, reg = _register()
    h = _auth(reg["token"])
    rec = client.post("/v1/recommend", json={"text": "bugün çok mutluyum", "style": "casual", "locale": "tr"}, headers=h).json()
    import asyncio
    before = asyncio.run(main.usage().used("all", "free_render_day"))
    r = client.post("/v1/render", json={"outfit": rec["outfits"][0], "fit": "womenswear", "dominant": rec["dominant"], "locale": "tr"}, headers=h)
    assert r.status_code == 502
    assert asyncio.run(main.usage().used("all", "free_render_day")) == before
    assert asyncio.run(main.usage().used("ip:net-render", "free_render_week")) == 0
    assert asyncio.run(main.usage().used(f"u:{reg['user']['id']}", "render_week")) == 0
