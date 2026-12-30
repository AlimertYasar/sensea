"""The live database (Cloudflare D1) is stricter than SQLite. Tests run on SQLite, so it has to follow the same rules."""
import asyncio
import json
import sqlite3

import httpx
import pytest

from app.accounts import ADDED_COLUMNS, Accounts
from app.discover import Discover, FeedIn
from app.entitlements import Usage


def run(u, sql, params=()):
    return asyncio.run(u._q(sql, params))


def test_the_local_database_refuses_what_d1_refuses(tmp_path):
    u = Usage(str(tmp_path / "a.db"))
    assert len(run(u, " UNION ALL ".join(["SELECT 1 AS n"] * 5))) == 5
    with pytest.raises(sqlite3.OperationalError):
        run(u, " UNION ALL ".join(["SELECT 1 AS n"] * 6))
    # numbers arrive as text, as on D1
    assert run(u, "SELECT typeof(?) AS t", (3,)) == [{"t": "text"}]


def test_none_is_null_in_both_databases(tmp_path):
    sql, params = "SELECT ? AS a, ? AS b, ? AS c", (1, None, "x")
    u = Usage(str(tmp_path / "a.db"))
    assert run(u, sql, params) == [{"a": "1", "b": None, "c": "x"}]
    sent = []

    def d1(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"success": True, "result": [{"results": []}]})

    u.d1, u._http = ("https://d1.test/query", "t"), httpx.AsyncClient(transport=httpx.MockTransport(d1))
    run(u, sql, params)
    assert sent == [{"sql": "SELECT ? AS a, NULL AS b, ? AS c", "params": ["1", "x"]}]


class FakeD1:
    """D1's query endpoint over a real SQLite file: many statements in one request, one result for each."""

    def __init__(self, path):
        self.db, self.requests = sqlite3.connect(path, check_same_thread=False, isolation_level=None), []
        self.db.row_factory = sqlite3.Row

    def __call__(self, request):
        body = json.loads(request.content)
        sent = body.get("batch") or [body]
        self.requests.append(";\n".join(s["sql"] for s in sent))
        out = []
        for s in sent:
            for stmt in s["sql"].split(";\n"):
                out.append({"results": [dict(r) for r in self.db.execute(stmt, s.get("params") or []).fetchall()]})
        return httpx.Response(200, json={"success": True, "result": out})


def awake(tmp_path):
    """The server right after it woke up, on D1."""
    d1 = FakeD1(tmp_path / "live.db")
    u = Usage(str(tmp_path / "unused.db"))
    u.d1, u._http, u._ready = ("https://d1.test/query", "t"), httpx.AsyncClient(transport=httpx.MockTransport(d1)), False
    return d1, Accounts(u)


async def _first_feed(a):
    await a.db._ensure()
    return await Discover(a, None).feed("u1", FeedIn(), 20)


def test_waking_up_takes_few_database_requests(tmp_path):
    d1, a = awake(tmp_path)  # an empty database: every table and column is made
    asyncio.run(_first_feed(a))
    cols = {r["name"] for r in d1.db.execute("SELECT name FROM pragma_table_info('users')")}
    assert {c.split()[0] for c in ADDED_COLUMNS} <= cols

    d1, a = awake(tmp_path)  # the same database after a sleep
    assert asyncio.run(_first_feed(a))[0] == []
    assert not [s for s in d1.requests if s.startswith("ALTER")]
    assert len(d1.requests) <= 10  # one by one it was over 40: each is a round trip while someone waits


def test_a_missing_column_is_still_added(tmp_path):
    d1, a = awake(tmp_path)
    d1.db.execute("CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT UNIQUE, pw TEXT, name TEXT, created INTEGER, ref_code TEXT)")
    asyncio.run(a._ensure())
    assert [s for s in d1.requests if "ADD COLUMN blocked" in s] and not [s for s in d1.requests if "ADD COLUMN ref_code" in s]
