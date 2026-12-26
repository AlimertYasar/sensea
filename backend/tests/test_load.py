"""What keeps the server up when many people use it at once."""
import asyncio
import json
import sqlite3

import httpx
import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from app import d1, guard
from app.accounts import Accounts
from app.d1 import DatabaseBusy, DatabaseError
from app.entitlements import Usage
from tests.test_d1 import FakeD1


class Cloudflare(FakeD1):
    """Also the batch form of the endpoint (one transaction), and answers that go wrong."""

    def __init__(self, path):
        super().__init__(path)
        self.sizes, self.trouble = [], []

    def __call__(self, request):
        if self.trouble:
            t = self.trouble.pop(0)
            if isinstance(t, Exception):
                raise t
            return httpx.Response(t, json={"success": False, "errors": [{"message": "no"}]})
        body = json.loads(request.content)
        if "batch" not in body:
            self.sizes.append(1)
            try:
                return super().__call__(request)
            except sqlite3.Error as e:
                return httpx.Response(400, json={"success": False, "errors": [{"message": str(e)}]})
        self.sizes.append(len(body["batch"]))
        self.db.execute("BEGIN")
        try:
            out = [{"results": [dict(r) for r in self.db.execute(q["sql"], q["params"]).fetchall()]} for q in body["batch"]]
        except Exception as e:
            self.db.execute("ROLLBACK")
            return httpx.Response(400, json={"success": False, "errors": [{"message": str(e)}]})
        self.db.execute("COMMIT")
        return httpx.Response(200, json={"success": True, "result": out})


@pytest.fixture
def live(tmp_path):
    cf = Cloudflare(tmp_path / "live.db")
    u = Usage(str(tmp_path / "unused.db"))
    u.d1, u._http, u._ready = ("https://d1.test/query", "t"), httpx.AsyncClient(transport=httpx.MockTransport(cf)), False
    return cf, u


def test_queries_asked_together_share_a_request(live):
    cf, u = live

    async def go():
        await u._ensure()
        cf.sizes.clear()
        assert all(await asyncio.gather(*[u.take(f"u{n}", "recommend_day", 3) for n in range(60)]))
        assert await asyncio.gather(*[u.used(f"u{n}", "recommend_day") for n in range(60)]) == [1] * 60
    asyncio.run(go())
    assert len(cf.sizes) <= 6  # one is the clean-up that every 500th use starts


def test_never_more_than_cloudflare_allows(live, monkeypatch):
    """A minute of constant demand, with the clock running 100 times faster."""
    cf, u = live
    monkeypatch.setattr(d1, "RATE", d1.RATE * 100)
    monkeypatch.setattr(d1, "BURST", 30)
    u._d1._tokens = 30

    async def person(n):
        for _ in range(20):
            await u._q("SELECT ? AS n", (n,))

    async def go():
        t = asyncio.get_running_loop().time()
        await asyncio.gather(*[person(n) for n in range(150)])
        return asyncio.get_running_loop().time() - t
    took = asyncio.run(go())
    assert sum(cf.sizes) == 3000
    assert len(cf.sizes) <= 30 + took * d1.RATE + 1
    assert d1.MAX_QUERIES >= max(cf.sizes) > 1
    assert 300 + 300 * 2.8 < 1200  # the defaults


def test_one_bad_query_does_not_fail_the_others(live):
    cf, u = live

    async def go():
        await u._ensure()
        return await asyncio.gather(u.take("a", "recommend_day", 3), u._q("SELECT * FROM no_such_table"), u.take("b", "recommend_day", 3),
                                    return_exceptions=True)
    a, bad, b = asyncio.run(go())
    assert a is True and b is True and isinstance(bad, DatabaseError) and not isinstance(bad, DatabaseBusy)
    assert [tuple(r) for r in cf.db.execute("SELECT user, n FROM usage ORDER BY user")] == [("a", 1), ("b", 1)]  # counted once


def test_a_short_database_failure_is_not_noticed_and_nothing_is_counted_twice(live):
    cf, u = live

    async def go():
        await u._ensure()
        cf.trouble = [httpx.ConnectError("x")]
        assert await u.take("a", "recommend_day", 3)      # never arrived: sent again
        cf.trouble = [500]
        assert await u.used("a", "recommend_day") == 1    # reading again is harmless
        cf.trouble = [httpx.ReadTimeout("x")]
        with pytest.raises(DatabaseBusy):                 # may have been written: not repeated
            await u.take("a", "recommend_day", 3)
        cf.trouble = [429]
        with pytest.raises(DatabaseBusy):
            await u.used("a", "recommend_day")
        before = len(cf.sizes)
        with pytest.raises(DatabaseBusy):                 # refused for now: Cloudflare isn't asked again at once
            await u.used("a", "recommend_day")
        assert len(cf.sizes) == before
    asyncio.run(go())


def test_everybody_waiting_for_the_server_to_wake_up_sets_it_up_once(live):
    cf, u = live
    a = Accounts(u)

    async def go():
        await asyncio.gather(*[a.session_user(f"s_{n}") for n in range(50)])
    asyncio.run(go())
    assert len([s for s in cf.requests if "CREATE TABLE" in s]) == 2


# ---------------------------------------------------------------- guard
@pytest.fixture
def small(monkeypatch):
    app = FastAPI()
    app.made, app.gate = 0, None

    @app.post("/draw")
    async def draw(r: Request):
        body = await r.json()
        if app.gate:
            await app.gate.wait()
        app.made += 1
        if body.get("fail"):
            raise HTTPException(502, "RENDER_FAILED")
        return {"n": app.made, "got": len(body.get("x", ""))}

    app.add_middleware(guard.KeepResults)
    app.add_middleware(guard.BodyLimit)
    monkeypatch.setattr(guard, "MAX_BODY", 1000)
    return app


KEY = {"X-Request-Key": "k" * 20, "Authorization": "Bearer a"}


def test_too_big_a_request_is_refused(small):
    c = TestClient(small)
    assert c.post("/draw", json={"x": "a" * 900}).json()["got"] == 900
    assert c.post("/draw", json={"x": "a" * 1100}).status_code == 413

    def chunks(n):  # no length announced
        yield b'{"x": "' + b"a" * n
        yield b"a" * n + b'"}'
    assert c.post("/draw", content=chunks(200)).json()["got"] == 400
    r = c.post("/draw", content=chunks(600))
    assert (r.status_code, r.json()["detail"], small.made) == (413, "TOO_LARGE", 2)


def test_the_same_key_gets_the_same_picture(small):
    c = TestClient(small)
    assert [c.post("/draw", json={}, headers=KEY).json()["n"] for _ in range(3)] == [1, 1, 1]
    assert c.post("/draw", json={}, headers={**KEY, "X-Request-Key": "j" * 20}).json()["n"] == 2
    assert c.post("/draw", json={}, headers={**KEY, "Authorization": "Bearer b"}).json()["n"] == 3  # never someone else's
    assert c.post("/draw", json={}, headers={"X-Request-Key": "k" * 20}).json()["n"] == 4           # nor without an account
    assert c.post("/draw", json={}, headers={**KEY, "X-Request-Key": "short"}).json()["n"] == 5


def test_a_failure_is_not_kept(small):
    c = TestClient(small)
    assert [c.post("/draw", json={"fail": 1}, headers=KEY).status_code for _ in range(2)] == [502, 502]
    assert small.made == 2


def test_a_dropped_connection_does_not_lose_the_picture(small):
    async def go():
        small.gate = asyncio.Event()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(small), base_url="http://t") as c:
            first = asyncio.create_task(c.post("/draw", json={}, headers=KEY))
            await asyncio.sleep(0.05)
            first.cancel()  # the phone was locked
            await asyncio.sleep(0.05)
            second = asyncio.create_task(c.post("/draw", json={}, headers=KEY))
            await asyncio.sleep(0.05)
            small.gate.set()
            assert (await second).json()["n"] == 1
    asyncio.run(go())
    assert small.made == 1


def test_waiting_answers_do_not_fill_the_memory(small, monkeypatch):
    monkeypatch.setattr(guard, "KEEP_BYTES", 50)
    c = TestClient(small)
    for n in range(10):
        c.post("/draw", json={}, headers={**KEY, "X-Request-Key": f"key-number-{n:010}"})
    kept = c.post("/draw", json={}, headers={**KEY, "X-Request-Key": "key-number-0000000009"}).json()["n"]
    again = c.post("/draw", json={}, headers={**KEY, "X-Request-Key": "key-number-0000000000"}).json()["n"]
    assert (kept, again) == (10, 11)


def test_the_app_says_the_server_is_busy(monkeypatch):
    from app import main

    async def busy(*a, **k):
        raise DatabaseBusy("x")
    monkeypatch.setattr(main.accounts(), "session_user", busy)
    r = TestClient(main.app).get("/v1/me", headers={"Authorization": "Bearer s_x", "Origin": "https://x.test"})
    assert (r.status_code, r.json()["detail"]) == (503, "SERVER_BUSY")
    assert r.headers["access-control-allow-origin"] == "*"  # the website can read why
