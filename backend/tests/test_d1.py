"""The live database (Cloudflare D1) is stricter than SQLite. Tests run on SQLite, so it has to follow the same rules."""
import asyncio
import json
import sqlite3

import httpx
import pytest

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
