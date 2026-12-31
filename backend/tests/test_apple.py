"""Apple's server side: the weather, and ending "Sign in with Apple" when an account is deleted. Apple itself is played here."""
import asyncio
import time
from urllib.parse import parse_qs

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app import accounts, apple, main, weather
from app.main import app

from .agreed import AGREED

client = TestClient(app)
KEY = ec.generate_private_key(ec.SECP256R1())
PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()


@pytest.fixture
def key(monkeypatch):
    for name, value in (("TEAM_ID", "TEAM123456"), ("KEY_ID", "KEY1234567"), ("PRIVATE_KEY", PEM)):
        monkeypatch.setattr(apple, name, value)


@pytest.fixture
def net(monkeypatch):
    """Requests to Apple: `net.answer(request)` answers them, `net.asked` holds them."""
    class Net:
        asked: list = []
        answer = staticmethod(lambda r: httpx.Response(500))
    n = Net()
    n.asked = []

    def handle(request):
        n.asked.append(request)
        return n.answer(request)
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handle), **kw))
    weather._kept.clear()
    weather._day[:] = ["", 0]
    main._hits.clear()
    return n


SKY = {"currentWeather": {"temperature": 7.6, "conditionCode": "MostlyCloudy", "windSpeed": 12.0},
       "forecastDaily": {"days": [
           {"forecastStart": "2026-12-30T21:00:00Z", "conditionCode": "HeavyRain", "temperatureMax": 9.4, "temperatureMin": 4.0},
           {"forecastStart": "2026-12-31T21:00:00Z", "conditionCode": "Clear", "temperatureMax": 12, "temperatureMin": 3}]}}


# ---------------------------------------------------------------- weather
def test_the_weather_of_a_rounded_place_is_asked_once(key, net):
    net.answer = lambda r: httpx.Response(200, json=SKY)
    here = {"lat": 41.0151, "lon": 28.9795, "tz": "Europe/Istanbul"}
    r = client.post("/v1/weather", json=here)
    assert r.json() == {"now": {"temp_c": 8, "condition": "cloudy"}, "days": {
        "2026-12-31": {"temp_c": 7, "condition": "rain"}, "2027-01-01": {"temp_c": 8, "condition": "clear"}}}  # the place's own days
    assert client.post("/v1/weather", json={**here, "lat": 40.98}).json() == r.json()  # the same 10 km
    [q] = net.asked
    assert q.url.path == "/api/v1/weather/en/41.0/29.0" and q.url.params["timezone"] == "Europe/Istanbul"
    token = q.headers["authorization"].removeprefix("Bearer ")
    assert jwt.get_unverified_header(token) == {"alg": "ES256", "typ": "JWT", "kid": "KEY1234567", "id": f"TEAM123456.{weather.SERVICE_ID}"}
    claims = jwt.decode(token, KEY.public_key(), algorithms=["ES256"])
    assert set(claims) == {"iss", "iat", "exp", "sub"} and claims["sub"] == weather.SERVICE_ID and claims["iss"] == "TEAM123456"


def test_without_a_key_or_an_answer_there_is_no_weather(net, monkeypatch, caplog):
    here = {"lat": 41.0151, "lon": 28.9795}
    assert client.post("/v1/weather", json=here).status_code == 503 and not net.asked
    for name, value in (("TEAM_ID", "T"), ("KEY_ID", "K"), ("PRIVATE_KEY", PEM)):
        monkeypatch.setattr(apple, name, value)
    for answer in (httpx.Response(401), httpx.Response(200, json={}), httpx.Response(200, text="?")):
        net.answer = lambda r, a=answer: a
        r = client.post("/v1/weather", json=here)
        assert (r.status_code, r.json()["detail"]) == (503, "NO_WEATHER")
    assert "41.0" not in caplog.text and "29.0" not in caplog.text  # a place is in no log
    assert client.post("/v1/weather", json={"lat": 91, "lon": 0}).status_code == 422
    asked = len(net.asked)
    monkeypatch.setattr(weather, "PER_DAY", 0)
    assert client.post("/v1/weather", json=here).status_code == 503 and len(net.asked) == asked


def test_people_in_one_place_share_one_question(key, net):
    net.answer = lambda r: httpx.Response(200, json=SKY)

    async def many():
        return await asyncio.gather(*(weather.at(weather.PlaceIn(lat=39.9, lon=32.9, tz="nowhere/else")) for _ in range(5)))
    assert len({str(x) for x in asyncio.run(many())}) == 1 and len(net.asked) == 1
    assert net.asked[0].url.params["timezone"] == "UTC"


@pytest.mark.parametrize("code,said", [
    ("Clear", "clear"), ("MostlyClear", "clear"), ("Hot", "clear"), ("Frigid", "clear"), ("PartlyCloudy", "cloudy"), ("Cloudy", "cloudy"),
    ("Drizzle", "rain"), ("SunShowers", "rain"), ("FreezingRain", "rain"), ("Hail", "rain"), ("Flurries", "snow"), ("SunFlurries", "snow"),
    ("BlowingSnow", "snow"), ("WintryMix", "snow"), ("Sleet", "snow"), ("Blizzard", "snow"), ("Foggy", "fog"), ("Haze", "fog"), ("Smoky", "fog"),
    ("Windy", "wind"), ("BlowingDust", "wind"), ("Breezy", "clear"), ("IsolatedThunderstorms", "storm"), ("StrongStorms", "storm"),
    ("TropicalStorm", "storm"), ("Hurricane", "storm"), ("SomethingNew", "clear")])
def test_apples_conditions_in_our_words(code, said):
    assert weather.condition(code) == said
    assert weather.condition("Clear", 40) == "wind" and weather.condition("Rain", 40) == "rain"


# ---------------------------------------------------------------- deleting an account that came with Apple
def with_apple(n: str, monkeypatch, aud: str = "com.alimertyasar.sensea") -> dict:
    """An account linked to Apple's person `sub-<n>`; the ID token "ok" is that person's."""
    r = client.post("/v1/auth/register", json={"email": f"apple{n}@example.com", "password": "password123", **AGREED}).json()
    uid = r["user"]["id"]
    asyncio.run(main.accounts().q("INSERT INTO identities (provider, subject, user_id) VALUES ('apple', ?, ?)", (f"sub-{n}", uid)))

    def verify(token, nonce):
        if token not in ("ok", "other"):
            raise accounts.AuthError("TOKEN_INVALID", 401)
        return {"sub": f"sub-{n}" if token == "ok" else "sub-else", "iat": int(time.time()), "email": None, "name": None, "client": aud}
    monkeypatch.setattr(main, "verify_apple", verify)
    return {"Authorization": f"Bearer {r['token']}"}


def apple_says(sub, revoke=200):
    def answer(r):
        if r.url.path == "/auth/token":
            return httpx.Response(200, json={"refresh_token": "refresh", "id_token": jwt.encode({"sub": sub}, "k" * 32)})
        return httpx.Response(revoke)
    return answer


def form(r):
    return {k: v[0] for k, v in parse_qs(r.content.decode()).items()}


def gone(h):
    return client.get("/v1/account", headers=h).status_code == 401


def test_deleting_ends_the_sign_in_with_apple(key, net, monkeypatch):
    h = with_apple("a", monkeypatch)
    net.answer = apple_says("sub-a")
    r = client.post("/v1/account/delete", headers=h, json={"apple_token": "ok", "apple_code": "code-1"})
    assert r.status_code == 200 and r.json() == {"apple_ended": True} and gone(h)
    first, second = net.asked
    assert (first.url.path, second.url.path) == ("/auth/token", "/auth/revoke")
    f = form(first)
    assert f["client_id"] == "com.alimertyasar.sensea" and f["code"] == "code-1" and "redirect_uri" not in f
    assert jwt.decode(f["client_secret"], KEY.public_key(), algorithms=["ES256"], audience="https://appleid.apple.com")["sub"] == f["client_id"]
    assert form(second)["token"] == "refresh" and form(second)["token_type_hint"] == "refresh_token"


def test_the_website_names_its_return_address(key, net, monkeypatch):
    h = with_apple("w", monkeypatch, accounts.APPLE_WEB_SERVICE_ID)
    net.answer = apple_says("sub-w")
    client.post("/v1/account/delete", headers={**h, "Origin": "https://sensea.style"}, json={"apple_token": "ok", "apple_code": "c"})
    assert form(net.asked[0])["redirect_uri"] == "https://sensea.style/" and form(net.asked[0])["client_id"] == accounts.APPLE_WEB_SERVICE_ID


@pytest.mark.parametrize("n,token,answer", [
    ("b", "ok", lambda r: httpx.Response(400)), ("c", "ok", apple_says("somebody-else")), ("d", "ok", apple_says("sub-d", 503)),
    ("e", "bad", apple_says("sub-e")), ("f", "other", apple_says("sub-else"))])
def test_the_account_goes_even_when_apple_does_not_help(key, net, monkeypatch, n, token, answer):
    h = with_apple(n, monkeypatch)
    net.answer = answer
    r = client.post("/v1/account/delete", headers=h, json={"apple_token": token, "apple_code": "c"})
    assert r.json() == {"apple_ended": False} and gone(h)
    if token != "ok":
        assert not net.asked  # another person's sign-in is not touched


def test_without_the_key_nothing_is_asked(net, monkeypatch):
    assert client.get("/v1/auth/config").json()["apple_ends"] is False
    h = with_apple("g", monkeypatch)
    r = client.post("/v1/account/delete", headers=h, json={"apple_token": "ok", "apple_code": "c"})
    assert r.json() == {"apple_ended": False} and not net.asked and gone(h)
    h = with_apple("h", monkeypatch)
    assert client.post("/v1/account/delete", headers=h).status_code == 204 and gone(h)  # older apps send no body
    assert client.post("/v1/account/delete", headers=with_apple("i", monkeypatch), json={}).status_code == 204


# ---------------------------------------------------------------- what the stores ask for
def test_the_support_page_has_an_address(monkeypatch):
    monkeypatch.delenv("SENSEA_CONTACT_EMAIL", raising=False)
    html = client.get("/support").text
    assert html.count("mailto:destek@sensea.style") == 2 and "CONTACT_EMAIL" not in html and "<hr>" in html
    for path in ("/terms", "/privacy", "/account-deletion"):
        assert f'href="{path}' in html and client.get(path).status_code == 200


def test_a_vote_page_can_be_reported(monkeypatch):
    from app import admin
    monkeypatch.setenv("SENSEA_CONTACT_EMAIL", "help@example.com")
    for lang, words in (("tr", "Bu sayfayı bildir"), ("en", "Report this page")):
        page = admin.share_page({"id": "abc", "locale": lang, "items": []}, "https://sensea.style")
        assert words in page and "mailto:help@example.com?subject=" in page and "abc" in page
