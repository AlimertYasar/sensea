"""Blocked accounts: what stops at once, who can't come back, what comes back when the block is taken off, and what is kept.
Headings A1-A5 follow the request for this work."""
import asyncio
import io
import sqlite3
import time
import uuid
import zipfile

import httpx
import pytest

from app import main  # first: the other parts build on it
from app import accounts as acc
from app import admin_api, admin_ops, blocks, discover, retention
from app.entitlements import StorePlan, Usage
from tests.agreed import AGREED
from tests.test_accounts import _auth, _email, _outfit, _register, client, fake_google  # noqa: F401  (a fixture)
from tests.test_admin import KEY, audit, db, fresh, panel, person  # noqa: F401  (a fixture)
from tests.test_discover import ids, picture, post, shared
from tests.test_load import Cloudflare

DEVICE = "X-Device-Id"
PHONE = "3f0c9f0e-0b1c-4a55-9d0e-6b8f0a7f1c11"  # what an iPhone would send
NET = "True-Client-IP"
PW = "correct horse"


@pytest.fixture(autouse=True)
def on(monkeypatch):
    """The key and the device part are set, as they would be on the server."""
    monkeypatch.setattr(blocks, "KEY", "test-trace-key")
    monkeypatch.setattr(blocks, "DEVICE", True)
    monkeypatch.setattr(blocks, "_now", set())
    monkeypatch.setattr(blocks, "_stopped", {})
    db("DELETE FROM block_traces")
    db("UPDATE users SET blocked=0, blocked_at=NULL WHERE blocked=1")


def sign_up(email=None, **headers):
    return client.post("/v1/auth/register", headers=headers, json={**AGREED, "email": email or _email(), "password": PW})


def log_in(email, **headers):
    return client.post("/v1/auth/login", headers=headers, json={"email": email, "password": PW})


def with_device(phone=PHONE, net=None):
    return {DEVICE: phone, **({NET: net} if net else {})}


def someone(email=None, **headers):
    """An account opened with these headers."""
    r = sign_up(email, **headers)
    assert r.status_code == 200, r.text
    u = r.json()
    return {"email": u["user"]["email"], "id": u["user"]["id"], "token": u["token"], "h": _auth(u["token"])}


def block(*people, on=True, reason=""):
    c = panel()
    for u in people:
        assert c.post("/admin/api/block", json={"id": u["id"], "blocked": on, "reason": reason}).status_code == 200


def unblock(*people):
    block(*people, on=False)


def invited(code):
    r = client.post("/v1/auth/register", json={**AGREED, "email": f"{uuid.uuid4().hex}@example.com", "password": PW, "invite": code}).json()
    return r["user"]["id"], r["token"]


def account(uid):
    return db("SELECT * FROM users WHERE id=?", uid)[0]


def tried(uid, n, code):
    """n invited friends who made their first outfit, as the server counts them."""
    for _ in range(n):
        asyncio.run(main.accounts().qualify(invited(code)[0]))


# ---------------------------------------------------------------- A1. at once: sessions, running requests, kept answers
def test_every_session_ends():
    u = someone()
    second = log_in(u["email"]).json()["token"]
    block(u)
    for token in (u["token"], second):
        assert client.get("/v1/account", headers=_auth(token)).status_code == 401
    assert db("SELECT COUNT(*) AS n FROM sessions WHERE user_id=?", u["id"])[0]["n"] == 0


def at_once(during, **headers):
    """An outfit is asked for; `during` runs while the server is still making it."""
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(main.app), base_url="http://test", headers=headers) as c:
            return await c.post("/v1/recommend", json={"text": "bugün çok mutluyum", "style": "casual", "locale": "tr"})

    real = main.usage().log

    async def log(user, kind, *rest):
        if kind == "recommend":
            await during()
        return await real(user, kind, *rest)
    main.usage().log = log
    try:
        return asyncio.run(go())
    finally:
        del main.usage().log


@pytest.mark.parametrize("key", [{}, {"X-Request-Key": "abcdefgh12345678"}])
def test_an_answer_that_was_being_made_is_not_delivered(key):
    u = someone()
    seen = []

    async def during():
        seen.append(1)
        await main.accounts().set_blocked(u["id"], True)
    r = at_once(during, **u["h"], **key)
    assert seen and r.status_code == 401 and r.json() == {"detail": "AUTH_REQUIRED"}


def test_a_request_that_is_still_running_takes_no_new_right():
    u = someone()
    who = f"u:{u['id']}"
    asyncio.run(main.usage().take(who, "render_month", 60))  # taken before the block: not given back
    block(u)
    assert asyncio.run(main.usage().take(who, "render_month", 60)) is False
    assert asyncio.run(main.usage().spend_credit(who)) is False
    assert asyncio.run(main.usage().used(who, "render_month")) == 1
    unblock(u)
    assert asyncio.run(main.usage().take(who, "render_month", 60)) is True


def test_a_kept_answer_is_not_given_to_a_blocked_account():
    u = someone()
    h = {**u["h"], "X-Request-Key": uuid.uuid4().hex}
    body = {"text": "bugün çok mutluyum", "style": "casual", "locale": "tr"}
    first = client.post("/v1/recommend", headers=h, json=body)
    assert first.status_code == 200
    assert client.post("/v1/recommend", headers=h, json=body).json()["id"] == first.json()["id"]  # kept for a lost connection
    block(u)
    assert client.post("/v1/recommend", headers=h, json=body).status_code == 401
    unblock(u)  # the same key and the same old session: still nothing
    assert client.post("/v1/recommend", headers=h, json=body).status_code == 401


# ---------------------------------------------------------------- A1. invites
def test_the_code_stops_working_and_works_again():
    u = someone()
    code = client.get("/v1/invite", headers=u["h"]).json()["code"]
    block(u)
    friend, _ = invited(code)  # the friend's account opens as usual
    assert db("SELECT * FROM referrals WHERE invitee=?", friend) == []
    unblock(u)
    friend, _ = invited(code)
    assert db("SELECT inviter FROM referrals WHERE invitee=?", friend)[0]["inviter"] == u["id"]


def test_a_pending_reward_waits_for_the_block_to_end_and_comes_once():
    u = someone()
    code = client.get("/v1/invite", headers=u["h"]).json()["code"]
    friends = [invited(code) for _ in range(3)]
    for _, token in friends[:2]:
        _outfit(token)
    block(u)
    _outfit(friends[2][1])  # the third friend arrives while the inviter is blocked
    assert account(u["id"])["granted_tier"] is None and not account(u["id"])["ref_rewards"]
    unblock(u)
    got = account(u["id"])
    assert got["granted_tier"] == "premium" and got["ref_rewards"] == "3"
    assert 29 * 86400 < got["granted_until"] - time.time() <= 30 * 86400
    block(u)
    unblock(u)
    assert account(u["id"])["granted_until"] == got["granted_until"]


def test_friends_arriving_at_the_same_moment_give_one_reward():
    u = someone()
    code = client.get("/v1/invite", headers=u["h"]).json()["code"]
    friends = [invited(code)[0] for _ in range(6)]

    async def go():
        await asyncio.gather(*(main.accounts().qualify(f) for f in friends))
    asyncio.run(go())
    got = account(u["id"])
    assert got["ref_rewards"] == "3" and got["granted_until"] - time.time() <= 30 * 86400


def test_a_block_that_crosses_a_reward_lets_nothing_through(monkeypatch):
    """The inviter is read as open, then blocked, then the reward is written."""
    u = someone()
    code = client.get("/v1/invite", headers=u["h"]).json()["code"]
    tried(u["id"], 2, code)
    last, _ = invited(code)
    a = main.accounts()
    real = a.invite_stats

    async def stats(uid):
        out = await real(uid)
        await a.q("UPDATE users SET blocked=1 WHERE id=?", (uid,))
        return out
    monkeypatch.setattr(a, "invite_stats", stats)
    asyncio.run(a.qualify(last))
    assert account(u["id"])["granted_tier"] is None and not account(u["id"])["ref_rewards"]


def test_a_deleted_inviter_is_nobodys_problem():
    u = someone()
    code = client.get("/v1/invite", headers=u["h"]).json()["code"]
    friend, token = invited(code)
    block(u)
    assert panel().post("/admin/api/users/delete", json={"id": u["id"], "word": "SİL"}).status_code == 200
    _outfit(token)  # the friend's first outfit works
    assert client.get("/v1/me", headers=_auth(token)).status_code == 200
    assert db("SELECT * FROM referrals WHERE inviter=?", u["id"]) == []
    assert db("SELECT * FROM users WHERE id=?", u["id"]) == []


# ---------------------------------------------------------------- A1. Discover
def test_shares_leave_the_feed_the_link_and_the_saved_page_but_copies_stay():
    u, other = person(), person()
    sid = shared(u["h"], image=picture())
    photo = client.get(f"/v1/discover/{sid}", headers=other["h"]).json()["image"]
    copy = {"k": "e:kopya", "v": {"id": "kopya", "discover": {"id": sid, "how": "saved"}}, "mtime": 1}
    client.post("/v1/sync", headers=other["h"], json={"items": [copy]})
    assert ids(other["h"]) == [sid] and client.get(photo).status_code == 200
    block(u)
    assert ids(other["h"]) == []
    assert client.get(f"/v1/discover/{sid}", headers=other["h"]).status_code == 404
    assert client.get(photo).status_code == 404
    assert post(other["h"], f"{sid}/like").status_code == 404
    kept = client.get("/v1/sync", headers=other["h"]).json()["items"]
    assert [i["v"]["discover"]["id"] for i in kept if i["k"] == "e:kopya"] == [sid]
    unblock(u)
    assert ids(other["h"]) == [sid] and client.get(photo).status_code == 200


def test_their_likes_saves_and_wears_stop_counting():
    owner, bad, good = person(), person(), person()
    sid = shared(owner["h"])
    for who in (bad, good):
        for what in ("like", "save", "wear"):
            assert post(who["h"], f"{sid}/{what}").status_code < 300
    n = lambda: tuple(db("SELECT likes, saves, wears FROM discover_shares WHERE id=?", sid)[0].values())  # noqa: E731
    assert n() == (2, 2, 2)
    block(bad)
    assert n() == (1, 1, 1)
    post(good["h"], f"{sid}/like", {"on": False})
    assert n()[0] == 0  # counted anew without the blocked one
    unblock(bad)
    assert n() == (1, 2, 2)


def queue():
    return [i for i in panel().get("/admin/api/queue").json()["items"] if i["kind"] == "share"]


def test_a_share_hidden_only_with_their_report_is_looked_at_again():
    owner, bad = person(), person()
    sid = shared(owner["h"])
    for who in (person(), person(), bad):
        post(who["h"], f"{sid}/report", {"reason": "spam"})
    db("UPDATE share_reports SET created=created-90000")  # a day and more ago
    assert db("SELECT status FROM discover_shares WHERE id=?", sid)[0]["status"] == "pending"
    assert not queue()[0]["short"]
    block(bad)
    [item] = queue()
    assert item["id"] == sid and item["short"] and time.time() - item["since"] < 60  # its 24 hours start with the block
    assert db("SELECT status FROM discover_shares WHERE id=?", sid)[0]["status"] == "pending"  # not shown by itself
    unblock(bad)
    assert not queue()[0]["short"]


def test_their_reports_dont_count_until_the_block_ends():
    owner, bad = person(), person()
    sid = shared(owner["h"])
    post(bad["h"], f"{sid}/report", {"reason": "spam"})
    block(bad)
    assert queue() == []
    for who in (person(), person()):
        post(who["h"], f"{sid}/report", {"reason": "spam"})
    assert db("SELECT status FROM discover_shares WHERE id=?", sid)[0]["status"] == "live"  # two count, not three
    unblock(bad)
    assert db("SELECT status FROM discover_shares WHERE id=?", sid)[0]["status"] == "pending"


# ---------------------------------------------------------------- A1. "ask your friends"
def test_the_vote_page_its_picture_and_voting_close_and_open_again():
    u = person()
    s = client.post("/v1/share", headers=u["h"], json={"title": "T", "emotion": "Mutlu", "color": "#AA3322", "image": picture(),
                                                        "items": [{"name": "Kazak", "color_hex": "#AA3322"}]}).json()
    page, image, votes = f"/s/{s['id']}", f"/s/{s['id']}/img.jpg", f"/s/{s['id']}/vote"
    r = client.get(image)
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=300"
    block(u)
    gone = client.get(page)
    assert gone.status_code == 404 and "30 gün" not in gone.text and "engel" not in gone.text.lower()
    assert client.get(image).status_code == 404
    assert client.post(votes, json={"v": "up"}, headers={NET: "10.1.1.1"}).status_code == 404
    unblock(u)
    assert client.get(page).status_code == client.get(image).status_code == 200
    assert client.post(votes, json={"v": "up"}, headers={NET: "10.1.1.1"}).json()["up"] == 1


# ---------------------------------------------------------------- A2. no second account
def test_the_same_address_in_any_spelling():
    name = f"ayse.yilmaz{uuid.uuid4().hex[:8]}"
    u = someone(f"{name}@gmail.com")
    block(u)
    for again in (f"{name.replace('.', '')}@gmail.com", f"{name}+yeni@gmail.com", f"{name.upper()}+2@googlemail.com"):
        r = sign_up(again)
        assert (r.status_code, r.json()["detail"]) == (403, "SIGNUP_REFUSED"), again
    assert sign_up(f"{name}x@gmail.com").status_code == 200
    unblock(u)
    assert sign_up(f"{name}+yeni@gmail.com").status_code == 200


def test_only_gmail_ignores_dots_and_plus():
    name = uuid.uuid4().hex[:10]
    block(someone(f"{name}.a@example.com"))
    assert sign_up(f"{name}a@example.com").status_code == 200
    assert sign_up(f"{name}.a+x@example.com").status_code == 200


def test_the_same_google_account_after_its_address_changed(fake_google):  # noqa: F811
    sub = uuid.uuid4().hex
    go = lambda email: client.post("/v1/auth/google", json={**AGREED, "id_token": fake_google(sub, email)})  # noqa: E731
    u = go(_email()).json()["user"]
    block(u)
    r = go(_email())
    assert (r.status_code, r.json()["detail"]) == (403, "ACCOUNT_BLOCKED")
    asyncio.run(main.delete_everything(u["id"]))
    r = go(_email())  # the account is gone, the ID is still known
    assert (r.status_code, r.json()["detail"]) == (403, "SIGNUP_REFUSED")


def test_the_same_device_can_neither_sign_up_nor_try():
    block(someone(**with_device()))
    r = sign_up(**with_device())
    assert (r.status_code, r.json()["detail"]) == (403, "SIGNUP_REFUSED")
    guest = {**with_device(), "X-Install-Id": uuid.uuid4().hex}
    assert client.get("/v1/trial", headers=guest).json() == {"eligible": False, "refused": True}
    r = client.post("/v1/trial", headers=guest, json={"text": "Bugün gerginim", "locale": "tr"})
    assert (r.status_code, r.json()["detail"]) == (403, "TRIAL_REFUSED")
    assert sign_up(**with_device(str(uuid.uuid4()))).status_code == 200


def test_google_sign_up_on_the_same_device(fake_google):  # noqa: F811
    block(someone(**with_device()))
    r = client.post("/v1/auth/google", headers=with_device(), json={**AGREED, "id_token": fake_google(uuid.uuid4().hex, _email())})
    assert (r.status_code, r.json()["detail"]) == (403, "SIGNUP_REFUSED")


def test_an_existing_account_on_that_device_still_signs_in():
    sister = someone(**with_device())
    block(someone(**with_device()))
    assert log_in(sister["email"], **with_device()).status_code == 200


def test_the_innocent_neighbour_is_never_refused_only_shown():
    net = "81.2.3.4"
    bad = someone(**with_device(net=net))
    block(bad)
    neighbour = someone(**with_device("another-phone-0001", net))
    guest = {NET: net, DEVICE: "another-phone-0002", "X-Install-Id": uuid.uuid4().hex}
    assert client.get("/v1/trial", headers=guest).json() == {"eligible": True}
    assert client.post("/v1/trial", headers=guest, json={"text": "Bugün gerginim", "locale": "tr"}).status_code == 200
    page = panel().post("/admin/api/users/open", json={"id": bad["id"]}).json()
    assert [x["id"] for x in page["linked"]["network"]] == [neighbour["id"]] and page["linked"]["device"] == []


def test_the_device_becomes_known_when_the_blocked_person_signs_in():
    u = someone()  # signed up before devices were known
    block(u)
    assert sign_up(**with_device()).status_code == 200
    wrong = client.post("/v1/auth/login", headers=with_device("not-the-owner-1"), json={"email": u["email"], "password": "yanlis sifre"})
    assert wrong.status_code == 401 and sign_up(**with_device("not-the-owner-1")).status_code == 200  # a stranger's phone isn't caught
    assert log_in(u["email"], **with_device()).json()["detail"] == "ACCOUNT_BLOCKED"
    assert sign_up(**with_device()).json()["detail"] == "SIGNUP_REFUSED"


def test_the_device_can_be_let_go_alone():
    u = someone(**with_device())
    block(u)
    c = panel()
    [d] = c.post("/admin/api/users/open", json={"id": u["id"]}).json()["devices"]
    assert not d["free"] and c.post("/admin/api/block/device", json={"id": u["id"], "device": d["id"]}).status_code == 200
    assert c.post("/admin/api/users/open", json={"id": u["id"]}).json()["devices"][0]["free"]
    assert log_in(u["email"], **with_device()).status_code == 403  # the account itself stays blocked and doesn't catch the phone again
    assert sign_up(**with_device()).status_code == 200
    assert sign_up(u["email"]).status_code != 200
    assert ("device_free", u["id"]) in audit()


@pytest.mark.parametrize("by", ["themselves", "owner"])
def test_deleting_the_account_keeps_a_trace_that_names_nobody(by):
    u = someone(**with_device())
    block(u, reason="spam")
    if by == "owner":
        assert panel().post("/admin/api/users/delete", json={"id": u["id"], "word": "SİL"}).status_code == 200
    else:
        asyncio.run(main.delete_everything(u["id"]))
    assert sign_up(u["email"]).json()["detail"] == "SIGNUP_REFUSED"
    assert sign_up(**with_device()).json()["detail"] == "SIGNUP_REFUSED"
    rows = db("SELECT * FROM block_traces")
    assert {r["kind"] for r in rows} == {"email", "device"} and all(r["who"].startswith("x:") for r in rows)
    for secret in (u["id"], u["email"], PHONE, "spam"):
        assert secret not in str(rows)


def test_deleting_an_account_that_is_not_blocked_leaves_no_trace():
    u = someone(**with_device())
    asyncio.run(main.delete_everything(u["id"]))
    assert db("SELECT * FROM block_traces") == [] and sign_up(u["email"], **with_device()).status_code == 200


# ---------------------------------------------------------------- A3. what the blocked person hears, and the way back
def test_the_sign_in_says_closed_and_whether_the_store_still_charges(monkeypatch):
    u = someone()
    block(u)
    r = log_in(u["email"])
    assert (r.status_code, r.json()) == (403, {"detail": "ACCOUNT_BLOCKED", "subscription": False})

    async def paying(*_a, **_k):
        return StorePlan("plus", known=True)
    monkeypatch.setattr(main, "resolve_plan", paying)
    assert log_in(u["email"]).json() == {"detail": "ACCOUNT_BLOCKED", "subscription": True}

    async def silent(*_a, **_k):
        return StorePlan()
    monkeypatch.setattr(main, "resolve_plan", silent)  # the store doesn't answer: what it said last counts
    assert log_in(u["email"]).json()["subscription"] is False
    db("UPDATE users SET store_tier='premium', store_until=? WHERE id=?", int(time.time()) + 86400, u["id"])
    assert log_in(u["email"]).json()["subscription"] is True
    assert client.post("/v1/auth/login", json={"email": u["email"], "password": "yanlis sifre"}).json() == {"detail": "LOGIN_FAILED"}


def test_an_address_that_has_an_account_is_told_so_as_always():
    u = someone()
    block(u)
    assert sign_up(u["email"]).json()["detail"] == "EMAIL_TAKEN"


def test_unblocking_brings_everything_back():
    u = someone(**with_device())
    client.post("/v1/sync", headers=u["h"], json={"items": [{"k": "e:1", "v": {"id": "1"}, "mtime": 1}]})
    block(u, reason="deneme")
    assert account(u["id"])["block_reason"] == "deneme" and account(u["id"])["blocked_at"]
    unblock(u)
    assert account(u["id"])["block_reason"] is None and account(u["id"])["blocked_at"] is None
    assert db("SELECT * FROM block_traces") == []
    assert client.get("/v1/account", headers=u["h"]).status_code == 401  # they sign in again
    back = log_in(u["email"], **with_device())
    assert back.status_code == 200
    got = client.get("/v1/sync", headers=_auth(back.json()["token"])).json()["items"]
    assert [i["k"] for i in got] == ["e:1"]
    assert sign_up(**with_device()).status_code == 200


def test_deleting_from_the_panel_needs_the_word_and_is_recorded_without_the_person():
    u = someone()
    block(u)
    c = panel()
    assert c.post("/admin/api/users/delete", json={"id": u["id"], "word": "evet"}).status_code == 422
    assert account(u["id"])
    assert c.post("/admin/api/users/delete", json={"id": u["id"], "word": "SİL"}).status_code == 200
    assert db("SELECT * FROM users WHERE id=?", u["id"]) == []
    assert "user_delete" in [a for a, _ in audit()] and u["id"] not in str(db("SELECT * FROM admin_audit"))
    assert c.post("/admin/api/users/delete", json={"id": u["id"], "word": "SİL"}).status_code == 404


def test_an_appeal_after_the_account_was_deleted():
    u = someone(**with_device())
    block(u)
    asyncio.run(main.delete_everything(u["id"]))
    c = panel()
    [t] = c.post("/admin/api/traces/find", json={"email": u["email"]}).json()["traces"]
    assert t["deleted"] and t["devices"] == 1 and t["expires"] - t["created"] == 365 * 86400
    assert c.post("/admin/api/traces/lift", json={"who": u["id"]}).status_code == 404
    assert c.post("/admin/api/traces/lift", json={"who": t["who"]}).status_code == 200
    assert sign_up(u["email"], **with_device()).status_code == 200


# ---------------------------------------------------------------- A4. the device: hashed, short-lived, one switch
def everything_stored():
    path = main.usage()._db.execute("PRAGMA database_list").fetchone()[2]
    con = sqlite3.connect(path)
    return "\n".join(con.iterdump())


def test_neither_the_device_nor_the_address_is_stored_as_sent():
    net = "88.77.66.55"
    u = someone(**with_device(net=net))
    log_in(u["email"], **with_device(net=net))
    client.post("/v1/trial", headers={**with_device(net=net), "X-Install-Id": uuid.uuid4().hex}, json={"text": "Bugün gerginim", "locale": "tr"})
    block(u)
    log_in(u["email"], **with_device(net=net))
    rows = db("SELECT DISTINCT kind, device FROM activity WHERE device IS NOT NULL")
    assert {r["kind"] for r in rows} == {"signup", "login", "trial"} and {r["device"] for r in rows} == {blocks.device_hash(PHONE)}
    dump = everything_stored()
    assert blocks.device_hash(PHONE) in dump and PHONE not in dump and net not in dump


def test_the_device_is_only_read_where_it_is_announced():
    u = someone()
    client.post("/v1/recommend", headers={**u["h"], **with_device()}, json={"text": "mutluyum", "style": "casual", "locale": "tr"})
    client.get("/v1/account", headers={**u["h"], **with_device()})
    assert db("SELECT * FROM activity WHERE device IS NOT NULL") == []


def test_an_older_app_and_an_odd_id_get_no_error():
    u = someone()  # sends nothing
    assert log_in(u["email"]).status_code == 200
    for odd in ("x", "a" * 500, "<script>", "12345678'; DROP"):
        assert log_in(u["email"], **{DEVICE: odd}).status_code == 200
    assert db("SELECT * FROM activity WHERE device IS NOT NULL") == []


def test_the_switch_turns_it_all_off(monkeypatch):
    u = someone(**with_device())
    block(u)
    assert client.get("/v1/auth/config").json()["device"] is True
    monkeypatch.setattr(blocks, "DEVICE", False)
    asyncio.run(blocks.drop_devices(main.accounts().q))
    assert client.get("/v1/auth/config").json()["device"] is False
    assert db("SELECT * FROM activity WHERE device IS NOT NULL") == [] == db("SELECT * FROM block_traces WHERE kind='device'")
    new = someone(**with_device())  # sign-up, sign-in and invites work, and nothing is written
    code = client.get("/v1/invite", headers=new["h"]).json()["code"]
    assert log_in(new["email"], **with_device()).status_code == 200 and invited(code)[0]
    assert db("SELECT * FROM activity WHERE device IS NOT NULL") == []
    assert sign_up(u["email"]).status_code != 200  # the address part stays


def test_without_the_key_blocking_works_and_keeps_no_trace(monkeypatch):
    monkeypatch.setattr(blocks, "KEY", "")
    u = someone(**with_device())
    c = panel()
    r = c.post("/admin/api/block", json={"id": u["id"], "blocked": True}).json()
    assert r["trace"] is False and r["device"] is False  # the panel warns
    assert db("SELECT * FROM block_traces") == [] and log_in(u["email"]).status_code == 403


def test_what_has_run_out_goes_by_itself(monkeypatch):
    old, new = someone(**with_device()), someone(**with_device("another-phone-0001"))
    block(old, new)
    now = int(time.time())
    assert {r["expires"] - r["created"] for r in db("SELECT * FROM block_traces")} == {retention.BLOCK_TRACE_DAYS * 86400}
    db("UPDATE block_traces SET expires=? WHERE who=?", now, old["id"])
    db("UPDATE activity SET ts=? WHERE user=?", now - retention.SECURITY_LOG_DAYS * 86400 - 1, f"u:{old['id']}")
    assert sign_up(**with_device()).status_code == 200  # over, even before it is swept away

    calls = []

    async def soon(_s):
        calls.append(1)
        if len(calls) > 2:
            raise asyncio.CancelledError
    monkeypatch.setattr(admin_api.asyncio, "sleep", soon)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(admin_api.clock())
    assert {r["who"] for r in db("SELECT who FROM block_traces")} == {new["id"]}
    assert db("SELECT * FROM activity WHERE user=?", f"u:{old['id']}") == [] != db("SELECT * FROM activity WHERE user=?", f"u:{new['id']}")
    assert log_in(old["email"]).status_code == 403  # the account itself stays blocked until the owner opens it


def test_a_year_counts_from_the_block_not_from_the_deletion():
    u = someone()
    block(u)
    was = db("SELECT expires FROM block_traces")[0]["expires"]
    block(u, reason="yeni sebep")
    asyncio.run(main.delete_everything(u["id"]))
    assert {r["expires"] for r in db("SELECT expires FROM block_traces")} == {was}
    late = someone()
    block(late)
    db("DELETE FROM block_traces")
    db("UPDATE users SET blocked_at=? WHERE id=?", int(time.time()) - 366 * 86400, late["id"])
    asyncio.run(main.delete_everything(late["id"]))
    assert db("SELECT * FROM block_traces") == []


def test_their_own_data_download_shows_the_device_hash():
    u = someone(**with_device())
    way = client.post("/v1/account/export/pass", json={"password": PW}, headers=u["h"]).json()["pass"]
    z = zipfile.ZipFile(io.BytesIO(client.get("/v1/account/export", headers={**u["h"], "X-Export-Pass": way}).content))
    text = z.read("account.json").decode()
    assert blocks.device_hash(PHONE) in text and PHONE not in text


# ---------------------------------------------------------------- A5. the panel
def test_linked_accounts_are_listed_and_blocked_together_by_choice():
    net = "77.1.2.3"
    a, b = someone(**with_device(net=net)), someone(**with_device())
    far, stranger = someone(**{NET: net}), someone()
    c = panel()
    links = c.post("/admin/api/users/open", json={"id": a["id"]}).json()["linked"]
    assert [x["id"] for x in links["device"]] == [b["id"]] and [x["id"] for x in links["network"]] == [far["id"]]
    block(a)
    assert not account(b["id"])["blocked"] and not account(far["id"])["blocked"]  # nothing happens by itself
    r = c.post("/admin/api/block/many", json={"ids": [b["id"], b["id"], far["id"], "yok"], "reason": "aynı kişi"}).json()
    assert r["done"] == 2 and account(b["id"])["block_reason"] == "aynı kişi" and not account(stranger["id"])["blocked"]
    assert [t for a_, t in audit() if a_ == "block"] == [a["id"], b["id"], far["id"]]


def test_the_store_reviewers_account_is_never_blocked_with_others():
    c = panel()
    email = c.post("/admin/api/review-account", json={}).json()["email"]
    uid = db("SELECT id FROM users WHERE email=?", email)[0]["id"]
    assert c.post("/admin/api/block/many", json={"ids": [uid]}).json()["done"] == 0 and not account(uid)["blocked"]
    block({"id": uid})
    pw = c.post("/admin/api/review-account", json={}).json()["password"]  # making it anew lets it in again
    assert client.post("/v1/auth/login", json={"email": email, "password": pw}).status_code == 200


def test_the_reason_stays_out_of_the_lasting_record():
    u = someone()
    block(u, reason="gizli sebep")
    assert "gizli sebep" not in str(db("SELECT * FROM admin_audit"))
    assert panel().post("/admin/api/users/open", json={"id": u["id"]}).json()["block_reason"] == "gizli sebep"


# ---------------------------------------------------------------- the live database is stricter
def test_blocking_runs_under_the_live_databases_rules(tmp_path):
    """The whole path on D1's rules, starting from the table as it is there today (without the device column)."""
    cf = Cloudflare(tmp_path / "live.db")
    cf.db.execute("CREATE TABLE activity (ts INTEGER, user TEXT, kind TEXT, ip TEXT)")
    u = Usage(str(tmp_path / "unused.db"))
    u.d1, u._http, u._ready = ("https://d1.test/query", "t"), httpx.AsyncClient(transport=httpx.MockTransport(cf)), False
    a = acc.Accounts(u)

    async def go():
        dev = blocks.device_hash(PHONE)
        one = await a.register("ayse@gmail.com", PW, "Ayşe", True, dev)
        await u.log(f"u:{one['id']}", "signup", "ab", dev)
        two = await a.register("ali@example.com", PW, "Ali", True, dev)
        await u.log(f"u:{two['id']}", "signup", "ab", dev)
        assert await a.set_blocked(one["id"], True, "sebep")
        store = discover.Discover(a, None)
        assert await store.blocked_changed(one["id"]) == [] == await store.reported()
        links = await admin_ops.linked(a.q, one["id"])
        assert [x["id"] for x in links["linked"]["device"]] == [two["id"]] and len(links["devices"]) == 1
        for email, d in (("a.yse@gmail.com", None), ("yeni@example.com", dev)):
            with pytest.raises(acc.AuthError) as e:
                await a.register(email, PW, "", True, d)
            assert e.value.code == "SIGNUP_REFUSED"
        assert len(await blocks.find(a.q, "AYSE+1@gmail.com")) == 1
        assert await blocks.free_device(a.q, one["id"], dev)
        await blocks.expire(a.q)
        await blocks.drop_devices(a.q)
        await u.expire()
        assert await a.set_blocked(one["id"], False)
        assert await a.q("SELECT * FROM block_traces") == []
    asyncio.run(go())
