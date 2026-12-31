"""More about blocked accounts: other mailboxes, picture links, and what runs at the moment of the block."""
import asyncio
import time

import pytest

from app import blocks, main
from tests.test_accounts import client
from tests.test_admin import fresh as panel_key  # noqa: F401
from tests.test_block import block, on, sign_up, someone, unblock, with_device  # noqa: F401
from tests.test_discover import fresh, ids, picture, shared, user  # noqa: F401


@pytest.mark.parametrize("domain", ["outlook.com", "icloud.com", "yandex.com"])
def test_a_plus_sign_is_no_way_back_in_other_mailboxes_either(domain):
    """name+anything@ is the same inbox at these too; dots count there."""
    name = f"x{time.time_ns()}"
    block(someone(f"{name}@{domain}"))
    assert sign_up(f"{name}+1@{domain}").status_code == 403


def test_the_same_moment_counts_as_blocked_and_a_request_after_the_block_was_taken_back_works(monkeypatch):
    """The clock of the live server (Linux) moves in billionths of a second. Windows moves in steps of about 16 ms, so there
    'blocked' and 'asked again' can fall on the same tick; then the request is refused, never let through."""
    ticks = [time.monotonic() for _ in range(20000)]
    assert len(set(ticks)) > 19000
    for n in range(300):
        blocks.stop("u_x")
        blocks.resume("u_x")
        assert not blocks.refused(["u_x"], time.monotonic())
    monkeypatch.setattr(blocks.time, "monotonic", lambda: 5.0)
    blocks.stop("u_y")
    blocks.resume("u_y")
    assert blocks.refused(["u_y"], 5.0)


def test_twenty_requests_running_while_the_block_falls_take_nothing_more():
    u = someone()

    async def go():
        await main.accounts().set_blocked(u["id"], True)
        return await asyncio.gather(*(main.usage().take(f"u:{u['id']}", "recommend_day", 100) for _ in range(20)))
    assert not any(asyncio.run(go()))


def test_everything_visible_goes_and_returns_and_the_neighbour_keeps_working():
    a = someone(**with_device("11111111-aaaa-4bbb-8ccc-000000000001", "7.7.7.7"))
    b = someone(**with_device("22222222-aaaa-4bbb-8ccc-000000000002", "7.7.7.7"))
    hc, _ = user()
    sid = shared(a["h"])
    vote = client.post("/v1/share", headers=a["h"], json={"title": "t", "emotion": "e", "color": "#ffffff", "items": [{"name": "a", "color_hex": "#ffffff"}]}).json()["id"]
    code = client.get("/v1/invite", headers=a["h"]).json()["code"]
    works = lambda: client.post("/v1/invite/check", json={"code": code}).text  # noqa: E731
    before = works()
    block(a)
    assert sid not in ids(hc) and client.get(f"/v1/discover/{sid}", headers=hc).status_code == 404
    assert client.get(f"/s/{vote}").status_code == 404 and works() != before
    assert client.get("/v1/me", headers=b["h"]).status_code == 200
    unblock(a)
    assert sid in ids(hc) and client.get(f"/s/{vote}").status_code == 200 and works() == before


def test_a_picture_link_from_before_the_block_stops_at_once(monkeypatch):
    """The feed hands out links that open without a sign-in, so the pictures themselves move."""
    from app import discover_api
    a, (h, _) = someone(), user()
    sid = shared(a["h"], image=picture())
    d = discover_api.store()
    s = asyncio.run(d.share(sid))
    from app.discover import keys_of
    old = keys_of(sid, s)
    block(a)
    new = keys_of(sid, asyncio.run(d.share(sid)))
    assert not set(old) & set(new)
    assert [asyncio.run(d.store.get(k)) for k in old] == [None] * len(old) and all(asyncio.run(d.store.get(k)) for k in new)
    unblock(a)
    assert client.get(client.get(f"/v1/discover/{sid}", headers=h).json()["image"]).status_code == 200

    async def full(*_):
        raise RuntimeError("storage full")
    monkeypatch.setattr(d.store, "put", full)
    block(a)  # can't be moved: nothing is lost
    unblock(a)
    monkeypatch.undo()
    assert all(asyncio.run(d.store.get(k)) for k in new)
