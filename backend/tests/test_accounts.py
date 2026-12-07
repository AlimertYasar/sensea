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
    r = client.post("/v1/auth/register", json={"email": email, "password": pw, "name": name})
    assert r.status_code == 200, r.text
    return email, r.json()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_login_and_me():
    email, reg = _register()
    assert reg["created"] and reg["user"]["email"] == email and reg["user"]["has_password"]
    assert client.get("/v1/account", headers=_auth(reg["token"])).json()["name"] == "Ali"
    r = client.post("/v1/auth/login", json={"email": email.upper(), "password": "correct horse"})
    assert r.status_code == 200 and r.json()["user"]["id"] == reg["user"]["id"]
    assert client.post("/v1/auth/login", json={"email": email, "password": "wrong pass"}).json()["detail"] == "LOGIN_FAILED"
    assert client.post("/v1/auth/login", json={"email": "nobody@x.io", "password": "whatever1"}).status_code == 401


def test_register_rules():
    email, _ = _register()
    assert client.post("/v1/auth/register", json={"email": email, "password": "another pw"}).json()["detail"] == "EMAIL_TAKEN"
    assert client.post("/v1/auth/register", json={"email": "not-an-email", "password": "12345678"}).json()["detail"] == "EMAIL_INVALID"
    assert client.post("/v1/auth/register", json={"email": _email(), "password": "short"}).json()["detail"] == "PASSWORD_SHORT"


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
    tok = client.post("/v1/auth/login", json={"email": email, "password": "correct horse"}).json()["token"]
    assert client.post("/v1/account/delete", headers=_auth(tok)).status_code == 204
    assert client.get("/v1/account", headers=_auth(tok)).status_code == 401
    assert client.post("/v1/auth/login", json={"email": email, "password": "correct horse"}).status_code == 401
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
    assert client.post("/v1/auth/forgot", json={"email": email}).status_code == 204
    assert client.post("/v1/auth/forgot", json={"email": "nobody@example.com"}).status_code == 204  # same answer
    assert client.post("/v1/auth/reset", json={"email": email, "code": "000000", "password": "new password"}).json()["detail"] == "CODE_INVALID"
    r = client.post("/v1/auth/reset", json={"email": email, "code": sent["code"], "password": "new password"})
    assert r.status_code == 200
    assert client.get("/v1/account", headers=_auth(reg["token"])).status_code == 401  # old sessions ended
    assert client.post("/v1/auth/login", json={"email": email, "password": "new password"}).status_code == 200
    # a used code can't be used again
    assert client.post("/v1/auth/reset", json={"email": email, "code": sent["code"], "password": "x" * 9}).status_code == 400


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
    r = client.post("/v1/auth/google", json={"id_token": fake_google("g-1", email)}).json()
    assert r["created"] and r["user"]["providers"] == ["google"] and r["user"]["name"] == "Gül"
    again = client.post("/v1/auth/google", json={"id_token": fake_google("g-1", email)}).json()
    assert not again["created"] and again["user"]["id"] == r["user"]["id"]
    # an existing password account with the same verified email gets Google linked, not a second account
    email2, reg = _register()
    linked = client.post("/v1/auth/google", json={"id_token": fake_google("g-2", email2)}).json()
    assert linked["user"]["id"] == reg["user"]["id"] and set(linked["user"]["providers"]) == {"password", "google"}
    # wrong audience is refused
    bad = client.post("/v1/auth/google", json={"id_token": fake_google("g-3", _email(), aud="someone-else")})
    assert bad.status_code == 401 and bad.json()["detail"] == "TOKEN_INVALID"


def test_auth_config():
    assert set(client.get("/v1/auth/config").json()) == {"google", "apple", "reset"}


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
