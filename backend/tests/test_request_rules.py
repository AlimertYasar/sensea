"""What one request, or many at once, may use up, and whose data it may reach."""
import asyncio
import base64
import os
import socket
import struct
import subprocess
import sys
import time
import uuid
import zlib

import httpx
import pytest

from app import entitlements as ent
from app import guard, main
from tests.test_accounts import _auth, _email, _register, client, fake_google  # noqa: F401
from tests.test_quota_rules import person, rc  # noqa: F401
from tests.test_discover import fresh, picture, post, shared  # noqa: F401

ROOT = os.path.dirname(os.path.dirname(__file__))


def bomb(w, h, channels):
    """A tiny PNG file that opens to a huge picture."""
    row = b"\0" * (1 + w * channels)
    c = zlib.compressobj(9)
    data = b"".join(c.compress(row) for _ in range(h)) + c.flush()

    def part(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    kind = {1: 0, 3: 2, 4: 6}[channels]
    raw = b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, kind, 0, 0, 0)) + part(b"IDAT", data) + part(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(raw).decode()


def grows(tmp_path, call, uri, times=1):
    """How many MB of memory the call adds at its highest, in a server process of its own."""
    f = tmp_path / "uri"
    f.write_text(uri)
    code = f"""
import resource, sys
from concurrent.futures import ThreadPoolExecutor
from app import main, discover, garment_color
uri = open({str(f)!r}).read()
peak = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
before = peak()
with ThreadPoolExecutor({times}) as ex:
    jobs = [ex.submit(lambda: {call}) for _ in range({times})]
print([type(j.exception()).__name__ for j in jobs], peak() - before)
"""
    env = {**os.environ, "SENSEA_DB": str(tmp_path / "m.db")}
    out = subprocess.run([sys.executable, "-W", "ignore", "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-500:]
    return int(out.stdout.split()[-1])


# ---------------------------------------------------------------- rules
def test_a_small_file_shared_with_friends_cannot_fill_the_servers_memory(tmp_path):
    uri = bomb(13300, 13300, 1)
    assert len(uri) < 600_000  # what /v1/share accepts
    assert grows(tmp_path, "main._small_jpeg(uri)", uri) < 150


def test_two_pictures_kept_at_once_fit_in_the_servers_memory(tmp_path):
    uri = bomb(6000, 4000, 4)
    assert grows(tmp_path, "discover.prepare(uri, tuple(discover.SIZES)[:2])", uri, 2) < 300


def test_reading_the_colour_of_a_photo(tmp_path):
    uri = bomb(13000, 13000, 3)
    assert len(uri) < 700_000  # what /v1/wardrobe/product accepts
    assert grows(tmp_path, "garment_color.measure(uri, [{'x': 1, 'y': 1}] * 3)", uri) < 150


def test_a_stranger_without_an_account_cannot_send_the_store_any_address(rc):  # noqa: F811
    client.post("/v1/events", json={"name": "app_open"}, headers={"X-Install-Id": "../projects/x?y=1"})
    client.post("/v1/events", json={"name": "app_open"}, headers={"X-Install-Id": "made-up-by-a-stranger"})
    assert rc["asked"] == []


def test_a_stranger_cannot_fill_the_servers_plan_memory(rc):  # noqa: F811
    for n in range(200):
        client.post("/v1/events", json={"name": "app_open"}, headers={"X-Install-Id": f"junk-{n}"})
    assert len(ent._cache) < 50


def test_a_stranger_cannot_use_up_somebody_elses_requests(monkeypatch):
    uid, h = person()
    monkeypatch.setattr(main, "BURST_LIMIT", 30)
    for _ in range(30):
        client.post("/v1/events", json={"name": "app_open"}, headers={"X-Install-Id": f"u:{uid}"})
    assert client.get("/v1/me", headers=h).status_code == 200


def test_answers_kept_for_strangers_do_not_pile_up():
    """Each request with a made-up session and a new key stays in memory for ten minutes, however many there are."""
    app = guard.KeepResults(main.app)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://t") as c:
            for n in range(300):
                await c.post("/v1/events", json={"name": "x"}, headers={"Authorization": "Bearer s_nobody", "X-Request-Key": f"{n:020d}"})
    asyncio.run(go())
    assert len(app._answers) < 50


def test_a_stolen_session_cannot_set_a_password_on_a_google_account(fake_google):  # noqa: F811
    email = _email()
    token = fake_google(uuid.uuid4().hex, email)
    from tests.agreed import AGREED
    r = client.post("/v1/auth/google", json={"id_token": token, **AGREED})
    assert r.status_code == 200, r.text
    h = _auth(r.json()["token"])
    assert client.post("/v1/account/password", json={"password": "thief's password"}, headers=h).status_code != 204


def test_guesses_of_the_current_password_are_limited():
    _, h = person()
    codes = [client.post("/v1/account/password", json={"password": "new password 1", "current": f"guess {n}"}, headers=h).status_code for n in range(40)]
    assert 429 in codes


def test_somebody_elses_tries_do_not_lock_the_owner_out(monkeypatch):
    monkeypatch.setattr(main, "GUESSES", 3)
    monkeypatch.setattr(main, "GUESSES_TOGETHER", 5)
    email = _email()
    from tests.agreed import AGREED
    net = f"3.3.{uuid.uuid4().int % 250}."
    at = lambda n: {"True-Client-IP": f"{net}{n}"}  # noqa: E731
    assert client.post("/v1/auth/register", json={"email": email, "password": "correct horse", "name": "", **AGREED}, headers=at(1)).status_code == 200
    guess = lambda n, pw="wrong one": client.post("/v1/auth/login", json={"email": email, "password": pw}, headers=at(n)).status_code  # noqa: E731
    assert [guess(2) for _ in range(4)] == [401, 401, 401, 429]  # one network
    assert [guess(3) for _ in range(3)] == [401, 401, 429]  # all together
    assert guess(4, "correct horse") == 429  # a network nobody knows
    assert guess(1, "correct horse") == 200  # the owner's


def test_the_owner_of_an_address_does_not_inherit_a_strangers_ai_permission(fake_google):  # noqa: F811
    from app import consent
    email, r = _register()
    client.post("/v1/account/consent", json={"ai": True, "ai_version": consent.AI_VERSION}, headers=_auth(r["token"]))
    client.post("/v1/sync", headers=_auth(r["token"]), json={"items": [{"k": "e:strangers", "v": {"text": "a"}, "mtime": 1}]})
    token = fake_google(uuid.uuid4().hex, email)
    got = client.post("/v1/auth/google", json={"id_token": token}).json()
    assert got["password_removed"] and got["user"]["ai"] is None  # asked again with the next outfit


def test_a_reset_code_proves_the_address_so_ai_is_asked_again_once(monkeypatch):
    from app import accounts, consent
    sent = []

    async def mail(_, code, __):
        sent.append(code)
    monkeypatch.setattr(accounts, "RESEND_KEY", "x")
    monkeypatch.setattr(accounts, "send_code_mail", mail)
    email, r = _register()
    allow = lambda t: client.post("/v1/account/consent", json={"ai": True, "ai_version": consent.AI_VERSION}, headers=_auth(t))  # noqa: E731
    token, seen = r["token"], []
    for _ in range(2):
        allow(token)
        client.post("/v1/auth/forgot", json={"email": email})
        got = client.post("/v1/auth/reset", json={"email": email, "code": sent[-1], "password": "another one"}).json()
        token = got["token"]
        seen.append(got["user"]["ai"])
    assert seen == [None, True]


def test_a_big_request_needs_an_account_and_a_small_one_does_not(monkeypatch):
    monkeypatch.setattr(main, "REQUIRE_AUTH", True)
    _, h = person()
    big = {"image_b64": "A" * 300_000}
    ask = lambda headers: client.post("/v1/wardrobe/tag", json=big, headers=headers)  # noqa: E731
    assert ask(h).status_code == 402  # read, and answered by the feature itself
    assert ask({}).status_code == 413
    ended = ask(_auth("s_ended"))
    assert (ended.status_code, ended.json()["detail"]) == (401, "AUTH_REQUIRED")  # so the app signs out instead of saying "too big"


def test_what_is_held_is_let_go_and_one_account_cannot_take_all(monkeypatch):
    monkeypatch.setattr(guard, "ACCOUNT_TOGETHER", 250_000)
    release, seen = asyncio.Event(), []

    async def app(scope, receive, send):
        seen.append(len((await receive())["body"]))
        await release.wait()
        await guard._refuse(send, 200, "done")

    async def known(token):
        return token.decode() or None
    limit = guard.BodyLimit(app, known)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(limit), base_url="http://t") as c:
            up = lambda who: asyncio.create_task(c.post("/", content=b"x" * 100_000, headers={"Authorization": f"Bearer {who}"}))  # noqa: E731
            first = [up("a"), up("a")]
            await asyncio.sleep(0.05)
            third, other = await up("a"), up("b")
            await asyncio.sleep(0.05)
            release.set()
            return third.status_code, [r.status_code for r in await asyncio.gather(*first, other)]
    assert asyncio.run(go()) == (503, [200, 200, 200]) and len(seen) == 3 and not limit.held


def test_an_upload_that_stops_halfway_is_ended(monkeypatch):
    monkeypatch.setattr(guard, "STALL_S", 0.05)
    out = []

    async def go():
        parts = iter([{"type": "http.request", "body": b"x", "more_body": True}])

        async def receive():
            m = next(parts, None)
            return m or await asyncio.Event().wait()

        async def send(m):
            out.append(m)
        await guard.BodyLimit(None)({"type": "http", "method": "POST", "headers": []}, receive, send)
    asyncio.run(go())
    assert out[0]["status"] == 408


def test_unfinished_uploads_from_strangers_fit_in_the_servers_memory(tmp_path):
    """Thirty strangers without an account each send almost 16 MB and never finish. The server has 512 MB in total."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "critical"],
                         cwd=ROOT, env={**os.environ, "SENSEA_DB": str(tmp_path / "u.db")})

    async def one(hold):
        for _ in range(100):
            try:
                _, w = await asyncio.open_connection("127.0.0.1", port)
                break
            except OSError:
                await asyncio.sleep(0.2)
        w.write(b"POST /v1/recommend HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: 15900000\r\n\r\n")
        for _ in range(158):
            w.write(b"x" * 100_000)
            await w.drain()
        await hold.wait()
        w.close()

    async def go():
        hold = asyncio.Event()
        jobs = [asyncio.create_task(one(hold)) for _ in range(30)]
        await asyncio.sleep(8)
        used = int(next(x for x in open(f"/proc/{p.pid}/status") if x.startswith("VmRSS")).split()[1]) // 1024
        hold.set()
        await asyncio.gather(*jobs, return_exceptions=True)
        return used
    try:
        assert asyncio.run(go()) < 400
    finally:
        p.terminate()
        p.wait()


# ---------------------------------------------------------------- other people's data
def test_nobody_reads_anothers_pictures_entries_or_download():
    a, ha = person()
    b, hb = person()
    client.post("/v1/sync", headers=ha, json={"items": [{"k": "e:mine", "v": {"text": "gizli"}, "mtime": 1}]})
    assert "gizli" not in client.get("/v1/sync", headers=hb).text
    r = client.post("/v1/photos", headers=ha, json={"entry": "e1", "outfit": 0, "look": "x", "kind": "model", "image": picture()})
    if r.status_code == 201:
        got = client.get("/v1/photos", headers=ha).json()
        pid = str(got).split("'id': '")[1].split("'")[0]
        assert client.get(f"/v1/photos/{pid}/model.webp", headers=hb).status_code == 404
        assert client.get(f"/v1/photos/{pid}/model.webp").status_code == 401
        client.post("/v1/photos/remove", headers=hb, json={"entry": "e1", "outfit": 0})
        assert client.get("/v1/photos", headers=ha).json() == got
    p = client.post("/v1/account/export/pass", json={"password": "correct horse"}, headers=ha).json()["pass"]
    assert client.get("/v1/account/export", headers={**hb, "X-Export-Pass": p}).status_code == 403


def test_a_removed_share_is_gone_for_everyone_and_only_its_owner_removes_it():
    _, ha = person()
    _, hb = person()
    sid = shared(ha)
    client.post(f"/v1/discover/{sid}/remove", headers=hb)
    assert client.get(f"/v1/discover/{sid}", headers=hb).status_code == 200
    client.post(f"/v1/discover/{sid}/remove", headers=ha)
    assert client.get(f"/v1/discover/{sid}", headers=hb).status_code == 404


def test_a_kept_answer_is_only_for_the_session_that_asked():
    _, ha = person()
    _, hb = person()
    key = {"X-Request-Key": uuid.uuid4().hex}
    first = client.post("/v1/recommend", json={"text": "bugün mutluyum"}, headers={**ha, **key})
    assert client.post("/v1/recommend", json={"text": "bugün mutluyum"}, headers=key | {"Authorization": "Bearer s_wrong"}).status_code == 401
    other = client.post("/v1/recommend", json={"text": "bugün üzgünüm"}, headers={**hb, **key})
    assert first.status_code == other.status_code == 200 and other.json() != first.json()


# ---------------------------------------------------------------- text that tries to be code
@pytest.mark.parametrize("text", ["<script>alert(1)</script>", "\"><img src=x onerror=alert(1)>", "'); DROP TABLE users;--", "${7*7}{{7*7}}"])
def test_text_stays_text(text):
    _, h = person()
    r = client.post("/v1/share", headers=h, json={"title": text[:60], "emotion": text[:30], "color": "#ffffff", "name": text[:40],
                                                   "items": [{"name": text[:60], "color_hex": "#ffffff"}]})
    assert r.status_code == 200
    page = client.get("/s/" + r.json()["id"]).text
    assert "<script>alert" not in page and "<img src=x" not in page
    client.post("/v1/account", headers=h, json={"name": text[:40]})
    assert client.get("/v1/account", headers=h).status_code == 200  # the tables are still there


@pytest.mark.parametrize("path", ["../../etc/passwd", "..%2f..%2fetc%2fpasswd", "%2e%2e/%2e%2e/sensea.db", "x/../../m.db"])
def test_no_file_outside_the_picture_folder(path):
    assert client.get(f"/v1/discover/media/{path}").status_code in (401, 404, 422)


@pytest.mark.parametrize("raw", [b"<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>", b"GIF89a<script>alert(1)</script>", b"%PDF-1.4", b"\xff\xd8\xff" + b"<html>" * 50])
def test_a_file_that_only_pretends_to_be_a_picture_is_refused(raw):
    from app import discover
    with pytest.raises(discover.DiscoverError):
        discover.prepare("data:image/png;base64," + base64.b64encode(raw).decode(), ("model",) if "model" in discover.SIZES else tuple(discover.SIZES)[:1])


def test_a_body_sent_in_pieces_is_cut_off_at_the_limit():
    async def pieces():
        for _ in range(20):
            yield b"x" * 1024 * 1024

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(main.app), base_url="http://t") as c:
            return await c.post("/v1/recommend", content=pieces(), headers={"Content-Type": "application/json"})
    assert asyncio.run(go()).status_code == 413


def test_the_test_plan_header_does_nothing_unless_it_is_turned_on(monkeypatch):
    monkeypatch.setattr(ent, "DEV_TIERS", False)
    _, h = person()
    assert client.get("/v1/me", headers={**h, "X-Dev-Tier": "plus"}).json()["tier"] == "free"
    blueprint = open(os.path.join(ROOT, "..", "render.yaml")).read()
    assert "SENSEA_DEV_TIERS" not in blueprint and "SENSEA_REQUIRE_AUTH" not in blueprint
