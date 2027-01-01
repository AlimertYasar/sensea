"""The owner's panel: who gets in, emails, the queue, accounts, spending, limits and the numbers.
The numbered headings are the list in the request for this panel."""
import asyncio
import json
import sqlite3
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main  # first: the other parts build on it
from app import accounts as acc
from app import admin, admin_alerts, admin_api, admin_auth, admin_ops, d1, discover_api
from app.entitlements import StorePlan, Usage
from tests.test_accounts import _auth, _register, client
from tests.test_discover import SECRET, post, shared
from tests.test_load import Cloudflare

KEY = "test-panel-key-5f1c"
PANEL = {"X-Requested-By": "panel"}
TODAY = time.strftime("%Y-%m-%d", time.gmtime())
TABLES = ("discover_shares", "share_reports", "share_bans", "reports", "events", "admin_audit", "activity", "usage")


def db(sql, *params):
    return asyncio.run(main.accounts().q(sql, params))


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "ADMIN_KEY", KEY)
    monkeypatch.setenv("SENSEA_MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setattr(discover_api, "_discover", None)
    monkeypatch.setattr(admin_auth, "_wrong", {})
    monkeypatch.setattr(admin_auth, "_ended", None)
    monkeypatch.setattr(admin_api, "_alerts", None)
    monkeypatch.setattr(admin_ops, "_last_known", {})
    asyncio.run(main.usage()._ensure())
    asyncio.run(discover_api.store().q("SELECT 1"))
    for t in TABLES:
        db(f"DELETE FROM {t}")
    db("DELETE FROM settings WHERE key LIKE 'admin%' OR key LIKE 'review:%'")
    db("UPDATE users SET store_tier=NULL, store_until=NULL, store_trial=NULL, granted_tier=NULL, granted_until=NULL, seen_day=NULL")


def panel(key=KEY):
    """A browser that signed in. https, because the cookie is only sent there."""
    c = TestClient(main.app, base_url="https://testserver", headers=PANEL)
    r = c.post("/admin/api/login", json={"key": key})
    assert r.status_code == 204, r.text
    return c


def person(name="Ali"):
    email, r = _register(name=name)
    return {"email": email, "token": r["token"], "id": r["user"]["id"], "h": _auth(r["token"])}


def report_text(u, note="", reason="broken"):
    r = client.post("/v1/report", headers=u["h"], json={"target": "text", "reason": reason, "note": note, "title": "Uyumlu Ton",
                                                        "items": ["Tişört"], "text": SECRET})
    assert r.status_code == 201, r.text
    return db("SELECT id FROM reports ORDER BY rowid DESC LIMIT 1")[0]["id"]


def report_share(sid, reason="spam", people=1):
    for _ in range(people):
        assert post(person()["h"], f"{sid}/report", {"reason": reason}).status_code < 300


def audit():
    return [(r["action"], r["target"]) for r in db("SELECT action, target FROM admin_audit ORDER BY ts, rowid")]


class Clock:
    def __init__(self, monkeypatch):
        self.t = int(time.time())
        monkeypatch.setattr(admin_alerts, "now", lambda: self.t)
        monkeypatch.setattr(admin_ops.time, "time", lambda: float(self.t))

    def on(self, **span):
        self.t += int(timedelta(**span).total_seconds())


@pytest.fixture
def mail(monkeypatch):
    """The emails that would have left, as Resend gets them."""
    sent = []

    def resend(request):
        sent.append({**json.loads(request.content), "once": request.headers["Idempotency-Key"]})
        return httpx.Response(200, json={"id": "1"})

    real = httpx.AsyncClient
    monkeypatch.setattr(admin_alerts.httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(resend)))
    monkeypatch.setattr(admin_alerts, "TO", "sahip@example.com")
    monkeypatch.setattr(acc, "RESEND_KEY", "re_test")
    return sent


def digest():
    return asyncio.run(admin_api.alerts().digest())


# ---------------------------------------------------------------- 1. the key
GETS = ("stats", "activity", "audit", "queue", "reports", "discover", "discover/switch", "invites/switch", "photos/move", "maintenance", "points")
POSTS = {"queue": {"action": "approve", "items": [{"kind": "report", "id": "x"}]}, "reports/resolve": {"id": "x"},
         "discover/share": {"id": "x", "action": "remove"}, "discover/ban": {"id": "x", "banned": True}, "users/find": {"email": "ali"},
         "users/open": {"id": "x"}, "users/plan": {"id": "x", "tier": "plus"}, "block": {"id": "x", "blocked": True}, "block/many": {"ids": ["x"]},
         "block/device": {"id": "x", "device": "y"}, "users/delete": {"id": "x", "word": "SİL"}, "traces/find": {"email": "ali@example.com"},
         "traces/lift": {"who": "x:1"},
         "users/name": {"id": "x", "hidden": True}, "users/points": {"id": "x", "n": 1, "reason": "test"}, "discover/switch": {"on": True}, "invites/switch": {"on": True}, "photos/move": {"on": True}, "points": {"on": True},
         "maintenance": {"on": True}, "review-account": {}, "logout": {}}


def test_no_or_wrong_key_is_404_everywhere_and_the_right_one_opens():
    paths = {(r.path, m) for r in admin_api.router.routes if r.path != "/admin" for m in r.methods}
    assert paths == {(f"/admin/api/{p}", "GET") for p in GETS} | {(f"/admin/api/{p}", "POST") for p in [*POSTS, "login"]}
    for p in GETS:
        assert client.get(f"/admin/api/{p}").status_code == 404, p
        assert client.get(f"/admin/api/{p}", headers={"X-Admin-Key": "wrong"}).status_code == 404, p
        admin_auth._wrong.clear()
        assert client.get(f"/admin/api/{p}", headers={"X-Admin-Key": KEY}).status_code == 200, p
    for p, body in POSTS.items():
        assert client.post(f"/admin/api/{p}", json=body, headers=PANEL).status_code == 404, p
    assert client.post("/admin/api/login", json={"key": "wrong"}, headers=PANEL).status_code == 404
    assert audit() == []
    c = panel()
    assert all(c.get(f"/admin/api/{p}").status_code == 200 for p in GETS)


def test_the_key_is_never_part_of_an_address():
    assert client.get("/admin/api/stats", params={"key": KEY, "x-admin-key": KEY}).status_code == 404
    form, page = client.get("/admin").text, panel().get("/admin").text
    assert 'method="post"' in form and "name=" not in form.split("<form")[1].split("</form>")[0]  # nothing a form could put there
    assert "JSON.stringify({key:" in form and "location.search" not in form + page and "?key=" not in form + page
    assert KEY not in form + page


def test_without_a_key_on_the_server_there_is_no_panel(monkeypatch):
    monkeypatch.setattr(main, "ADMIN_KEY", "")
    assert client.get("/admin").status_code == 404
    assert client.post("/admin/api/login", json={"key": ""}, headers=PANEL).status_code == 404
    assert client.get("/admin/api/stats", headers={"X-Admin-Key": ""}).status_code == 404


# ---------------------------------------------------------------- 2. wrong tries
def test_ten_wrong_keys_close_the_door_to_that_network_for_ten_minutes(monkeypatch):
    at = [1000.0]
    monkeypatch.setattr(admin_auth.time, "monotonic", lambda: at[0])
    login = lambda key, ip: client.post("/admin/api/login", json={"key": key}, headers={**PANEL, "True-Client-IP": ip}).status_code  # noqa: E731
    for _ in range(9):
        assert login("wrong", "203.0.113.7") == 404
    assert login(KEY, "203.0.113.7") == 204  # nine are forgiven
    assert client.get("/admin/api/stats", headers={"X-Admin-Key": "wrong", "True-Client-IP": "203.0.113.7"}).status_code == 404  # counted too
    assert login(KEY, "203.0.113.7") == 404  # the same plain 404, now also for the right key
    assert login(KEY, "198.51.100.4") == 204  # another network is not affected
    at[0] += admin_auth.WINDOW_S + 1
    assert login(KEY, "203.0.113.7") == 204


def test_an_open_session_survives_somebody_elses_guessing():
    c = panel()
    for _ in range(12):
        client.post("/admin/api/login", json={"key": "wrong"}, headers=PANEL)
    assert c.get("/admin/api/audit").status_code == 200


# ---------------------------------------------------------------- approval 1: the session
def test_the_cookie_is_signed_locked_and_does_not_hold_the_key():
    c = TestClient(main.app, base_url="https://testserver", headers=PANEL)
    head = c.post("/admin/api/login", json={"key": KEY}).headers["set-cookie"]
    for flag in ("HttpOnly", "Secure", "SameSite=strict", "Path=/admin", "Max-Age=2592000"):
        assert flag in head
    value = c.cookies[admin_auth.COOKIE]
    import hashlib
    for h in ("md5", "sha1", "sha256", "sha512"):
        assert getattr(hashlib, h)(KEY.encode()).hexdigest() not in value
    assert KEY not in value
    end, sid, sig = value.split(".")
    for bad in (f"{int(end) + 9}.{sid}.{sig}", f"{end}.{sid}x.{sig}", f"{end}.{sid}.{'0' * 64}", "a.b.c", ""):
        assert client.get("/admin/api/audit", headers={"Cookie": f"{admin_auth.COOKIE}={bad}"}).status_code == 404


def test_a_session_ends_by_time_by_signing_out_and_by_a_new_key(monkeypatch):
    c = panel()
    copy = {"Cookie": f"{admin_auth.COOKIE}={c.cookies[admin_auth.COOKIE]}"}
    ok = lambda: client.get("/admin/api/audit", headers=copy).status_code == 200  # noqa: E731
    assert ok()
    with monkeypatch.context() as m:
        m.setattr(main, "ADMIN_KEY", "a-new-key")
        assert not ok()
    with monkeypatch.context() as m:
        later = time.time() + admin_auth.SESSION_S + 1
        m.setattr(admin_auth.time, "time", lambda: later)
        assert not ok()
    assert ok()
    assert "Çıkış yap" in c.get("/admin").text
    assert c.post("/admin/api/logout").status_code == 204
    assert admin_auth.COOKIE not in c.cookies and not ok()  # a copy of the cookie is dead too
    admin_auth._ended = None  # after a restart
    assert not ok()
    assert audit() == [("login", ""), ("logout", "")]


def test_another_site_cannot_trigger_a_change():
    c, u = panel(), person()
    bare = {"Cookie": f"{admin_auth.COOKIE}={c.cookies[admin_auth.COOKIE]}"}
    body = {"id": u["id"], "blocked": True}
    for extra in ({}, {**PANEL, "Origin": "https://evil.example"}, {**PANEL, "Origin": "null"}, {**PANEL, "Sec-Fetch-Site": "cross-site"},
                  {**PANEL, "Sec-Fetch-Site": "same-site"}):
        assert client.post("/admin/api/block", json=body, headers={**bare, **extra}).status_code == 404, extra
    assert not db("SELECT blocked FROM users WHERE id=?", u["id"])[0]["blocked"]
    assert c.post("/admin/api/block", json=body, headers={"Origin": "https://testserver", "Sec-Fetch-Site": "same-origin"}).status_code == 200
    # the panel is not among the addresses other sites may read (CORS): the header can't be added from there
    r = client.options("/admin/api/block", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST",
                                                    "Access-Control-Request-Headers": "x-requested-by"})
    assert r.headers.get("access-control-allow-origin") != "https://evil.example" or "access-control-allow-credentials" not in r.headers


# ---------------------------------------------------------------- approval 2: the sign-in form
def test_the_form_says_nothing_about_what_it_opens():
    r = client.get("/admin")
    text = r.text.lower()
    assert not [w for w in ("sensea", "admin", "panel", "yönetim") if w in text.replace("/admin/api/login", "").replace("'x-requested-by':'panel'", "")]
    assert "noindex" in r.headers["x-robots-tag"] and '<meta name="robots" content="noindex' in r.text
    assert r.headers["cache-control"] == "no-store" and r.headers["x-frame-options"] == "DENY"


# ---------------------------------------------------------------- 3. the emails
def test_new_reports_come_as_one_summary_an_hour(mail, monkeypatch):
    t = Clock(monkeypatch)
    sid = shared(person()["h"])
    report_share(sid, "inappropriate")
    report_text(person())
    t.on(minutes=2)
    assert digest() and len(mail) == 1
    assert mail[0]["to"] == ["sahip@example.com"] and mail[0]["from"] == acc.MAIL_FROM and mail[0]["subject"] == "2 yeni bildirim"
    assert "1 Keşfet paylaşımı, 1 içerik bildirimi" in mail[0]["text"] and "1 uygunsuz" in mail[0]["text"] and "/admin" in mail[0]["text"]

    report_text(person())
    t.on(minutes=30)
    assert not digest() and len(mail) == 1  # not twice in an hour
    db("UPDATE reports SET created=? WHERE created=(SELECT MAX(created) FROM reports) AND rowid=(SELECT MAX(rowid) FROM reports)", t.t)
    t.on(minutes=31)
    assert digest() and "0 Keşfet paylaşımı, 1 içerik bildirimi" in mail[1]["text"] and "Toplam bekleyen: 3" in mail[1]["text"]


def test_the_same_share_is_not_announced_again(mail, monkeypatch):
    t = Clock(monkeypatch)
    sid = shared(person()["h"])
    report_share(sid)
    t.on(minutes=2)
    assert digest()
    t.on(hours=2)
    report_share(sid)  # a second person, the same share
    db("UPDATE share_reports SET created=? WHERE rowid=(SELECT MAX(rowid) FROM share_reports)", t.t)
    t.on(minutes=2)
    assert not digest() and len(mail) == 1


def test_a_hidden_share_is_announced_at_once(mail, monkeypatch):
    sid = shared(person()["h"])
    with TestClient(main.app) as live:  # keeps the loop on which the email is sent
        for _ in range(3):
            assert live.post(f"/v1/discover/{sid}/report", json={"reason": "spam"}, headers=person()["h"]).status_code < 300
        for _ in range(50):
            if mail:
                break
            time.sleep(0.02)
    assert [m["subject"] for m in mail] == ["Bir paylaşım gizlendi"] and "3 kişi" in mail[0]["text"] and "3 spam" in mail[0]["text"]
    t = Clock(monkeypatch)
    t.on(minutes=5)
    assert not digest()  # the summary doesn't repeat it


def test_a_failed_email_is_made_up_for(mail, monkeypatch):
    t = Clock(monkeypatch)
    sid = shared(person()["h"])
    report_share(sid)
    t.on(minutes=2)
    assert digest()
    with monkeypatch.context() as m:
        async def down(*a):
            return False
        m.setattr(admin_alerts, "send", down)
        report_share(sid, people=2)
        asyncio.run(admin_api.alerts().hidden(sid))
        t.on(hours=2)
        assert not digest()
    t.on(minutes=11)
    assert digest() and len(mail) == 2
    t.on(hours=2)
    report_text(person())
    db("UPDATE reports SET created=?", t.t - 60)
    assert digest() and "0 Keşfet paylaşımı" in mail[2]["text"]


def test_without_an_address_nothing_is_sent_and_nothing_fails(mail, monkeypatch):
    monkeypatch.setattr(admin_alerts, "TO", "")
    sid = shared(person()["h"])
    report_share(sid, people=3)
    report_text(person())
    asyncio.run(admin_api.alerts().hidden(sid))
    assert not digest() and asyncio.run(admin_api.alerts().check_limits()) == []
    asyncio.run(admin_api.alerts().tick())
    assert not asyncio.run(admin_alerts.send("x", ["x"], "x", "x")) and mail == []


# ---------------------------------------------------------------- 4. what is in the emails
def test_the_emails_hold_no_user_text_picture_or_key(mail, monkeypatch):
    t = Clock(monkeypatch)
    owner, reader = person("Zeynep"), person()
    sid = shared(owner["h"], title="Gizli başlık")
    report_text(reader, note="Bana yazın: not@example.com")
    report_share(sid, people=3)
    mail.clear()  # said from the background or not, depending on the test client
    asyncio.run(admin_api.alerts().hidden(sid))
    t.on(minutes=2)
    assert digest() and len(mail) == 2
    for m in mail:
        body = json.dumps(m, ensure_ascii=False)
        for word in (SECRET, "Bana yazın", "not@example.com", "Gizli başlık", "Uyumlu Ton", "Zeynep", owner["email"], reader["email"],
                     owner["id"], KEY, "re_test", ".webp", "<img", "X-Amz"):
            assert word not in body, word
        links = [x for x in m["text"].split() if x.startswith("http")]
        assert links == [f"{main.PUBLIC_API_URL}/admin"]


# ---------------------------------------------------------------- 5. the queue
def test_the_queue_is_one_list_oldest_first_with_its_marks():
    now, u = int(time.time()), person()
    ages = {"r1": 25 * 3600, "s1": 24 * 3600, "r2": 20 * 3600, "s2": 20 * 3600 - 60, "r3": 60}
    ids = {}
    for name, age in ages.items():
        if name[0] == "r":
            ids[name] = report_text(u)
            db("UPDATE reports SET created=? WHERE id=?", now - age, ids[name])
        else:
            ids[name] = shared(person()["h"], title=name)
            report_share(ids[name], people=2)
            db("UPDATE share_reports SET created=? WHERE share_id=?", now - age, ids[name])
    d = panel().get("/admin/api/queue").json()
    assert [i["id"] for i in d["items"]] == [ids[n] for n in ("r1", "s1", "r2", "s2", "r3")]
    assert [i["level"] for i in d["items"]] == ["late", "late", "soon", "ok", "ok"]
    assert (d["waiting"], d["late"]) == (5, 2) and d["items"][1]["reasons"] == {"spam": 2}


# ---------------------------------------------------------------- 6. many at once
def test_approving_and_removing_many_changes_those_and_is_recorded():
    c, u = panel(), person()
    good, bad, hidden, other = (shared(person()["h"], title=f"p{i}") for i in range(4))
    for sid, n in ((good, 1), (bad, 1), (hidden, 3), (other, 1)):
        report_share(sid, people=n)
    text, kept = report_text(u), report_text(u)
    status = lambda sid: db("SELECT status FROM discover_shares WHERE id=?", sid)[0]["status"]  # noqa: E731
    assert status(hidden) == "pending"
    r = c.post("/admin/api/queue", json={"action": "approve", "items": [{"kind": "share", "id": good}, {"kind": "share", "id": hidden},
                                                                        {"kind": "report", "id": text}, {"kind": "report", "id": "yok"}]})
    assert r.json() == {"done": 3} and status(good) == status(hidden) == "live"
    # "take down" is for shares: with a content report among them nothing happens at all
    items = [{"kind": "share", "id": bad}, {"kind": "report", "id": kept}]
    assert c.post("/admin/api/queue", json={"action": "remove", "items": items}).status_code == 422 and status(bad) == "live"
    assert c.post("/admin/api/queue", json={"action": "remove", "items": items[:1] * 2}).json() == {"done": 1} and status(bad) == "removed"
    assert {i["id"] for i in c.get("/admin/api/queue").json()["items"]} == {other, kept}
    assert audit()[1:] == [("share_approve", good), ("share_approve", hidden), ("report_resolve", text), ("share_remove", bad)]


def test_every_change_is_recorded_for_a_year():
    c, u = panel(), person()
    db("INSERT INTO admin_audit (ts, action, kind, target, detail) VALUES (?, 'login', '', '', ''), (?, 'logout', '', '', '')",
       int(time.time()) - 366 * 86400, int(time.time()) - 364 * 86400)
    c.post("/admin/api/discover/ban", json={"id": u["id"], "banned": True})
    c.post("/admin/api/discover/ban", json={"id": u["id"], "banned": False})
    c.post("/admin/api/maintenance", json={"on": False})
    c.post("/admin/api/review-account", json={})
    rows = c.get("/admin/api/audit").json()["audit"]
    assert [r["action"] for r in rows] == ["review_account", "maintenance_off", "unban", "ban", "login", "logout"]  # newest first; the oldest is gone
    assert rows[3]["target"] == u["email"]
    # a deleted account leaves the record, without the person
    assert client.post("/v1/account/delete", headers=u["h"]).status_code == 204
    rows = c.get("/admin/api/audit").json()["audit"]
    assert rows[3]["action"] == "ban" and rows[3]["target"] == "silinmiş hesap"
    assert not db("SELECT 1 AS n FROM admin_audit WHERE target=?", u["id"])


# ---------------------------------------------------------------- 7. accounts
def test_finding_an_account_by_its_address():
    c, u = panel(), person()
    find = lambda t: [x["id"] for x in c.post("/admin/api/users/find", json={"email": t}).json()["users"]]  # noqa: E731
    assert find(u["email"].upper()) == [u["id"]] and u["id"] in find(u["email"].split("@")[0])
    assert find(u["email"][1:]) == [] and find("%") == [] and find("a") == [] and find("%%%") == []


def test_giving_and_taking_back_a_plan_and_blocking():
    c, u = panel(), person()
    page = lambda: c.post("/admin/api/users/open", json={"id": u["id"]}).json()  # noqa: E731
    tier = lambda: client.get("/v1/me", headers=u["h"]).json()["tier"]  # noqa: E731
    assert page()["plan"]["tier"] == "free" and page()["granted"] is None
    assert c.post("/admin/api/users/plan", json={"id": u["id"], "tier": "plus", "days": 30}).status_code == 200
    p = page()["plan"]
    assert (p["tier"], p["source"]) == ("plus", "gift") and abs(p["until"] - time.time() - 30 * 86400) < 60 and tier() == "plus"
    assert c.post("/admin/api/users/plan", json={"id": u["id"], "tier": "premium", "days": None}).status_code == 200
    assert page()["plan"]["until"] is None and tier() == "premium"
    assert c.post("/admin/api/users/plan", json={"id": u["id"], "tier": None}).status_code == 200 and tier() == "free"
    assert c.post("/admin/api/block", json={"id": u["id"], "blocked": True}).status_code == 200
    assert client.get("/v1/account", headers=u["h"]).status_code == 401 and page()["blocked"]
    assert c.post("/admin/api/block", json={"id": u["id"], "blocked": False}).status_code == 200 and not page()["blocked"]
    for path, body in (("users/open", {}), ("users/plan", {"tier": "plus"}), ("block", {"blocked": True})):
        assert c.post(f"/admin/api/{path}", json={"id": "u_yok", **body}).status_code == 404
    assert audit()[1:] == [(a, u["id"]) for a in ("plan_give", "plan_give", "plan_take", "block", "unblock")]
    assert [r["detail"] for r in db("SELECT detail FROM admin_audit WHERE action='plan_give' ORDER BY rowid")] == ["plus · 30 gün", "premium · süresiz"]


def test_the_account_page_counts_and_holds_nothing_private():
    c, u = panel(), person("Zeynep Özel")
    h = {**u["h"], "True-Client-IP": "203.0.113.9"}
    for _ in range(2):
        assert client.post("/v1/recommend", json={"text": SECRET, "style": "casual", "locale": "tr", "model": False, "temp": None, "condition": None, "season": "winter"}, headers=h).status_code == 200
    client.put("/v1/sync", headers=h, json={"items": [{"key": "e:1", "value": {"text": SECRET}, "updated": 1}]})
    report_text(u, note="kişisel not")
    sid = shared(u["h"], title="Başlığım")
    report_share(sid, people=2)
    r = c.post("/admin/api/users/open", json={"id": u["id"]})
    d = r.json()
    counts = {(x["label"], x["period"]): x["used"] for x in d["counters"]}
    assert counts["Kombin", "bugün"] == 2 and d["activity"]["days"][-1]["n"] >= 2 and len(d["activity"]["days"]) == 30
    assert {k["kind"]: k["n"] for k in d["activity"]["kinds"]}["recommend"] == 2 and d["activity"]["networks"] >= 1
    assert d["shares"] == {"live": 1, "pending": 0, "removed": 0} and d["reports"] == {"sent": 1, "received": 2}
    found = c.post("/admin/api/users/find", json={"email": u["email"]}).text
    row = db("SELECT pw FROM users WHERE id=?", u["id"])[0]
    hashes = [x["ip"] for x in db("SELECT DISTINCT ip FROM activity WHERE user=? AND ip<>''", f"u:{u['id']}")]
    tokens = [x["token"] for x in db("SELECT token FROM sessions WHERE user_id=?", u["id"])]
    assert hashes and tokens
    for secret in (SECRET, "kişisel not", "Başlığım", "Zeynep", "203.0.113.9", row["pw"], u["token"], *hashes, *tokens):
        assert secret not in r.text + found


# ---------------------------------------------------------------- 8. spending
def count(name, n, day=TODAY):
    db("INSERT INTO events (day, name, tier, n) VALUES (?, ?, '', ?) ON CONFLICT(day, name, tier) DO UPDATE SET n=n+excluded.n", day, name, n)


def ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")


def test_spending_follows_the_counters():
    count("srv_recommend", 100)          # 10 TL
    count("srv_render_full", 2)          # 3
    count("product_failed", 1, ago(3))   # 2,80
    count("tryon_done", 4, ago(10))      # 6
    count("srv_swap", 50, ago(29))       # 1
    count("srv_recommend", 999, ago(30))  # out of the 30 days
    count("app_open", 500)               # costs nothing
    d = panel().get("/admin/api/stats").json()["costs"]
    assert (d["today"], d["week"], d["month"]) == (13.0, 15.8, 22.8) and d["estimate"] is True
    assert [x["tl"] for x in d["days"][-4:]] == [2.8, 0, 0, 13.0] and len(d["days"]) == 30
    top = d["items"][0]
    assert (top["key"], top["n7"], top["n30"], top["tl30"]) == ("srv_recommend", 100, 100, 10.0)


def test_the_exchange_rate_comes_from_the_environment():
    import subprocess
    import sys
    run = lambda env: subprocess.run([sys.executable, "-c", "from app import admin_ops as a; print(a.USD_TRY, a.costs([{'day': a.days(1)[0], "  # noqa: E731
                                      "'name': 'srv_recommend', 'n': 100}])['today'])"], env={"PATH": "", **env}, capture_output=True, text=True).stdout.split()
    assert run({}) == ["51.3", "10.0"] and run({"SENSEA_USD_TRY": ""}) == ["51.3", "10.0"]
    assert run({"SENSEA_USD_TRY": "102.6"}) == ["102.6", "20.0"]


def test_what_costs_money_is_counted_on_the_server():
    u = person()
    client.post("/v1/recommend", json={"text": "bugün mutluyum", "style": "casual", "locale": "tr", "model": False, "temp": None, "condition": None, "season": "winter"}, headers=u["h"])
    assert {r["name"]: r["n"] for r in db("SELECT name, n FROM events WHERE name LIKE 'srv_%' OR name='active_user'")} == \
        {"srv_recommend": 1, "active_user": 1}


# approval 5
def test_the_panel_calls_the_spending_an_estimate():
    page = panel().get("/admin").text
    for title in ("Tahmini harcama", "Bugün (tahmini)", "Son 7 gün (tahmini)", "Son 30 gün (tahmini)", "Günlük harcama (tahmini)",
                  "Neye gitti? (tahmini)"):
        assert title in page


# ---------------------------------------------------------------- 9. limits
def limit(key):
    return next(x for x in panel().get("/admin/api/stats").json()["limits"] if x["key"] == key)


def check():
    return asyncio.run(admin_api.alerts().check_limits())


def test_a_limit_warns_at_80_and_is_full_at_100(monkeypatch):
    monkeypatch.setattr(main, "FREE_RENDERS_DAILY_BUDGET", 50)
    use = lambda n: db("INSERT INTO usage (user, period, kind, n) VALUES ('all', ?, 'free_render_day', ?) ON CONFLICT DO UPDATE SET n=excluded.n", TODAY, n)  # noqa: E731
    for n, level in ((39, "ok"), (40, "warn"), (49, "warn"), (50, "full")):
        use(n)
        got = limit("free_renders")
        assert (got["used"], got["level"]) == (n, level)
    count("d1_write", 80_000)
    assert limit("d1_write") == {"key": "d1_write", "label": "Veritabanı yazma", "used": 80_000, "limit": 100_000, "pct": 80.0, "d1": True, "level": "warn"}
    count("d1_read", 5_000_000)
    assert limit("d1_read")["level"] == "full" and limit("trials")["level"] == "ok"


def test_a_full_limit_is_emailed_once_a_day(mail, monkeypatch):
    monkeypatch.setattr(main, "TRIALS_DAILY_BUDGET", 10)
    use = lambda n: db("INSERT INTO usage (user, period, kind, n) VALUES ('all', ?, 'trial_budget_day', ?) ON CONFLICT DO UPDATE SET n=excluded.n", TODAY, n)  # noqa: E731
    use(9)
    assert check() == []  # a budget at 80% only shows in the panel
    use(10)
    assert check() == ["trials"] and check() == [] and len(mail) == 1 and "Misafir deneme bütçesi: %100 (10 / 10)" in mail[0]["text"]
    admin_api._alerts = None  # a restart
    assert check() == [] and len(mail) == 1
    monkeypatch.setattr(d1, "_today", lambda: "2099-01-01")
    asyncio.run(main.usage()._q("SELECT 1"))
    monkeypatch.setattr(admin_api, "_limits", lambda: _full())
    admin_api._alerts = None
    assert check() == ["trials"] and len(mail) == 2  # the next day


async def _full():
    return [{"key": "trials", "label": "Misafir deneme bütçesi", "used": 10, "limit": 10, "pct": 100.0, "d1": False}]


# approval 4
def test_the_database_alert_works_while_the_database_is_shut(mail, monkeypatch):
    count("d1_write", 85_000)
    assert check() == ["d1_write"] and mail[0]["subject"] == "Günlük sınır dolmak üzere"

    async def shut(*a, **k):
        raise d1.DatabaseError("exceeded its daily row write limit")

    a = admin_api.alerts()
    monkeypatch.setattr(main.usage(), "_q", shut)
    monkeypatch.setattr(main.usage(), "used", shut)
    a.q = shut
    monkeypatch.setattr(main.usage()._d1, "used_up", {"write": TODAY})
    assert check() == ["d1_write"] and mail[1]["subject"] == "Günlük sınır doldu"
    for _ in range(3):
        assert check() == []
    assert len(mail) == 2
    # a restart in the middle of it: memory is empty and the database can't answer. The same key makes Resend drop the copy.
    fresh = admin_alerts.Alerts(shut, admin_api._limits, "x")
    asyncio.run(fresh.check_limits())
    assert mail[-1]["once"] == mail[1]["once"]


def test_a_refused_copy_counts_as_sent(monkeypatch):
    real = httpx.AsyncClient
    answer = httpx.Response(409, json={"name": "invalid_idempotent_request"})
    monkeypatch.setattr(admin_alerts.httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(lambda r: answer)))
    monkeypatch.setattr(admin_alerts, "TO", "a@example.com")
    monkeypatch.setattr(acc, "RESEND_KEY", "k")
    assert asyncio.run(admin_alerts.send("s", ["x"], "l", "k"))


# ---------------------------------------------------------------- 10. the numbers
def test_the_numbers_add_up():
    people = [person() for _ in range(3)]
    db("UPDATE users SET created=?", int(time.time()) - 90 * 86400)  # everyone from other tests is old
    db("UPDATE users SET seen_day=?, created=? WHERE id=?", TODAY, int(time.time()) - 5 * 86400, people[0]["id"])
    db("UPDATE users SET seen_day=?, created=? WHERE id=?", ago(2), int(time.time()) - 2 * 86400, people[1]["id"])
    db("UPDATE users SET seen_day=? WHERE id=?", ago(20), people[2]["id"])
    count("active_user", 1), count("active_user", 2, ago(2)), count("srv_recommend", 4), count("srv_recommend", 6, ago(9))
    for name, n in {"trial_outfit": 10, "trial_signup": 3, "trial_offer_view": 8, "trial_offer_select": 5, "trial_purchase_start": 4,
                    "trial_purchase_done": 3, "trial_converted": 1, "srv_render_full": 2, "srv_render_part": 1, "srv_recommend_wardrobe": 7,
                    "tryon_done": 4, "tryon_redrawn": 1, "tryon_tuck_change": 6, "share_done": 2, "wardrobe_add": 9}.items():
        count(name, n, ago(1))
    d = panel().get("/admin/api/stats").json()
    assert (d["dau"], d["wau"], d["mau"], d["new_7d"], d["new_30d"], d["returning_30d"]) == (1, 2, 3, 2, 2, 2)
    assert (d["outfits_today"], d["outfits_30d"]) == (4, 10)
    assert d["series"][-3] == {"day": ago(2), "signups": 1, "active": 2, "outfits": 0} and d["series"][-1]["active"] == 1
    assert [s["n"] for s in d["funnels"]["guest"]] == [10, 3] and [s["n"] for s in d["funnels"]["offer"]] == [8, 5, 4, 3, 1]
    assert {f["label"]: f["n"] for f in d["features"]} == {"Gerçekçi görsel": 3, "Gardıropla kombin": 7, "Gardıroba parça": 9,
                                                           "Model üzerinde dene": 5, "İçinde / dışında değişikliği": 6, "Keşfet paylaşımı": 2, "Duygusuz kombin": 0}


def test_a_person_is_active_once_a_day():
    u = person()
    for _ in range(3):
        assert client.get("/v1/account", headers=u["h"]).status_code == 200
    assert db("SELECT SUM(n) AS n FROM events WHERE name='active_user'")[0]["n"] == 1


# approval 3
def test_the_store_plan_is_written_only_when_it_changes(monkeypatch):
    u, writes = person(), []
    a, end = main.accounts(), datetime(2099, 1, 1, tzinfo=timezone.utc)
    real = a.q

    async def q(sql, params=(), alone=False):
        if "store_tier=?" in sql:
            writes.append(params)
        return await real(sql, params, alone)

    monkeypatch.setattr(a, "q", q)
    says = StorePlan("premium", until=end, known=True)

    async def ask(*_):
        return says

    monkeypatch.setattr(main, "resolve_plan", ask)
    me = lambda: client.get("/v1/me", headers=u["h"]).json()["tier"]  # noqa: E731
    assert [me() for _ in range(3)] == ["premium"] * 3 and len(writes) == 1
    says = StorePlan("plus", until=end, known=True)
    assert me() == "plus" and len(writes) == 2
    says = StorePlan()  # the store couldn't be asked: what is known stays
    assert me() == "free" and len(writes) == 2  # and what the account may do never comes from these columns
    says = StorePlan("free", known=True)
    assert me() == "free" and len(writes) == 3 and db("SELECT store_tier FROM users WHERE id=?", u["id"])[0]["store_tier"] is None
    says = StorePlan("plus", counts=False, known=True)  # a store test purchase
    assert me() == "plus" and len(writes) == 3


def test_paid_trial_and_gift_are_counted_apart():
    now, c = int(time.time()), panel()
    c.post("/admin/api/review-account", json={"email": "baska-inceleme@example.com"})

    def put(**cols):
        u = person()
        db(f"UPDATE users SET {', '.join(f'{k}=?' for k in cols)} WHERE id=?", *cols.values(), u["id"])
        return u

    put(store_tier="premium", store_until=now + 9999)
    put(store_tier="plus", store_until=now + 9999, granted_tier="premium")  # pays and has a gift: once
    put(store_tier="premium", store_until=now - 1)                          # ran out
    put(store_tier="premium", store_until=now + 9999, store_trial=1)
    put(granted_tier="plus")
    put(granted_tier="premium", granted_until=now + 9999)
    put(granted_tier="premium", granted_until=now - 1)
    d = c.get("/admin/api/stats").json()["plans"]
    assert d == {"paid": {"premium": 1, "plus": 1}, "trial": {"premium": 1, "plus": 0}, "gift": {"premium": 1, "plus": 1}}


def test_an_ended_store_plan_gives_nothing():
    u = person()
    db("UPDATE users SET store_tier='plus', store_until=? WHERE id=?", int(time.time()) + 9999, u["id"])
    assert client.get("/v1/me", headers=u["h"]).json()["tier"] == "free"  # only best_tier decides


# ---------------------------------------------------------------- 11. the live database is stricter
class MeteredD1(Cloudflare):
    """D1 also says how many rows each query read and wrote."""

    def __call__(self, request):
        answer = super().__call__(request)
        body = answer.json()
        assert answer.status_code == 200, body  # a query the live database would refuse
        for r in body["result"]:
            r["meta"] = {"rows_read": 5, "rows_written": 1}
        return httpx.Response(200, json=body)


def test_ages_and_sections_are_totals():
    db("DELETE FROM user_data WHERE k='profile'")
    for fit, age in (("womenswear", "25-34"), ("womenswear", "25-34"), ("menswear", "15-17"), ("unisex", None)):
        client.post("/v1/sync", headers=person()["h"], json={"items": [{"k": "profile", "v": {"fit": fit, "age": age}, "mtime": 1}]})
    people = db("SELECT COUNT(*) AS n FROM users")[0]["n"]
    d = panel().get("/admin/api/stats").json()
    assert d["ages"]["answered"] == 3 and d["ages"]["none"] == people - 3
    assert {r["label"]: (r["n"], r["pct"]) for r in d["ages"]["rows"]} == {
        "15–17": (1, 33), "18–24": (0, 0), "25–34": (2, 67), "35–44": (0, 0), "45+": (0, 0)}
    assert d["sections"] == {"womenswear": 2, "menswear": 1, "none": people - 3}


# ---------------------------------------------------------------- Discover's switch, and names
def test_discover_closes_and_opens_without_losing_anything():
    a, b, c = person(), person(), panel()
    sid = shared(a["h"])
    post(b["h"], f"{sid}/like")
    try:
        assert c.post("/admin/api/discover/switch", json={"on": False}).json() == {"on": False}
        assert client.get("/v1/status").json()["discover"] is False
        for r in (post(b["h"], "feed"), post(b["h"], "share", {}), post(b["h"], f"{sid}/like"), client.get("/v1/discover/mine", headers=a["h"]),
                  client.get(f"/v1/discover/{sid}", headers=b["h"])):
            assert (r.status_code, r.json()["detail"]) == (503, "DISCOVER_CLOSED")
        assert c.get("/admin/api/queue").status_code == 200 and c.get("/admin/api/discover").json()["counts"] == {"live": 1}
        assert client.post("/v1/recommend", json={"text": "iyiyim"}, headers=b["h"]).status_code == 200  # the rest goes on
    finally:
        c.post("/admin/api/discover/switch", json={"on": True})
    assert client.get("/v1/status").json()["discover"] is True
    assert client.get(f"/v1/discover/{sid}", headers=b["h"]).json()["likes"] == 1
    assert [x[0] for x in audit()][-2:] == ["discover_off", "discover_on"]


def test_hiding_a_name_makes_every_share_of_that_account_anonymous():
    a, b, c = person("Zeynep"), person(), panel()
    named, plain = shared(a["h"], named=True, title="Bir"), shared(a["h"], title="İki")
    report_share(named, "name")
    q = c.get("/admin/api/queue").json()["items"][0]
    assert q["reasons"] == {"name": 1} and q["author"] == "Zeynep" and q["named"] and not q["name_hidden"]
    assert c.post("/admin/api/users/name", json={"id": a["id"], "hidden": True}).status_code == 200

    def author(sid):
        return client.get(f"/v1/discover/{sid}", headers=b["h"]).json()["author"]
    assert author(named) is None and author(plain) is None
    r = post(a["h"], "share", {"x": 1})
    assert r.status_code == 422
    from tests.test_discover import outfit
    assert post(a["h"], "share", outfit(named=True, title="Üç")).json()["detail"] == "NAME_HIDDEN"
    client.post("/v1/account", headers=a["h"], json={"name": "Zeynep Ada"})  # another name doesn't bring it back
    assert author(named) is None
    assert c.post("/admin/api/users/open", json={"id": a["id"]}).json()["name_hidden"] is True
    c.post("/admin/api/users/name", json={"id": a["id"], "hidden": False})
    assert author(named) == "Zeynep Ada" and author(plain) is None
    assert [x for x in audit() if x[0].startswith("name")] == [("name_hide", a["id"]), ("name_show", a["id"])]
    assert c.post("/admin/api/users/name", json={"id": "nobody", "hidden": True}).status_code == 404


def test_every_panel_query_runs_under_the_live_databases_rules(tmp_path, monkeypatch):
    """Numbers arrive as text and at most five SELECTs may be joined; the whole panel is opened on such a database."""
    live = MeteredD1(tmp_path / "live.db")
    u = Usage(str(tmp_path / "unused.db"))
    u.d1, u._http, u._ready = ("https://d1.test/query", "t"), httpx.AsyncClient(transport=httpx.MockTransport(live)), False
    a = acc.Accounts(u)
    monkeypatch.setattr(main, "_usage", u)
    monkeypatch.setattr(main, "_accounts", a)
    monkeypatch.setattr(discover_api, "_discover", None)
    now = int(time.time())

    async def visit():
        await asyncio.gather(u._ensure(), a._ensure())
        await discover_api.store().q("SELECT 1")
        for i, (since, status) in enumerate(((30, "live"), (21, "pending"), (1, "live"))):
            live.db.execute("INSERT INTO discover_shares (id, user_id, created, status, author, mark, payload) VALUES (?, 'u_1', 1, ?, '', ?, ?)",
                            (f"s{i}", status, str(i), json.dumps({"title": "x", "items": [], "emotions": [{"key": "happy", "score": 1}], "styles": [], "occasion": None, "fit": None, "locale": "tr", "model": False, "temp": None, "condition": None, "season": "winter"})))
            live.db.execute("INSERT INTO share_reports (share_id, user_id, reason, created, resolved) VALUES (?, 'u_2', 'spam', ?, 0)",
                            (f"s{i}", now - since * 3600))
        live.db.execute("INSERT INTO users (id, email, created, granted_tier, seen_day) VALUES ('u_1', 'ali@example.com', ?, 'plus', ?)",
                        (now - 86400, TODAY))
        q = a.q
        await admin_ops.audit(q, "ban", "user", "u_1")
        queue = await admin_ops.queue(a, discover_api.store())
        stats = await admin.stats(q)
        await admin.activity(q, 50)
        await discover_api.store().admin_list()
        await a.reports()
        assert [x["id"] for x in await admin_ops.find_users(q, "ali")] == ["u_1"]
        page = await admin_ops.user_page(q, u, "u_1", {"tier": "plus"}, main.LIMITS["plus"])
        assert await admin_ops.set_plan(q, "u_1", None, None) and not await admin_ops.set_plan(q, "yok", "plus", 3)
        assert (await admin_ops.audit_list(q))[0]["target"] == "ali@example.com"
        before = await admin_ops.limits(u, 50, 50)
        await u.save_rows()
        return queue, stats, page, before, await admin_ops.limits(u, 50, 50)

    queue, stats, page, before, after = asyncio.run(visit())
    assert [(i["id"], i["level"]) for i in queue["items"]] == [("s0", "late"), ("s1", "soon"), ("s2", "ok")]
    assert stats["plans"]["gift"]["plus"] == 1 and stats["mau"] == 1 and stats["returning_30d"] == 1 and page["reports"]["received"] == 3
    # the rows D1 reported are counted, and saving them loses none
    used = {x["key"]: x["used"] for x in before}
    assert used["d1_read"] == 5 * used["d1_write"] > 0
    assert {x["key"]: x["used"] for x in after}["d1_read"] >= used["d1_read"]
    assert live.db.execute("SELECT SUM(n) FROM events WHERE name='d1_read'").fetchone()[0] >= used["d1_read"]


def test_the_sql_for_the_live_database_matches_what_the_server_makes(tmp_path):
    """The statements of the pull request, run on a database without them, leave nothing for the server to add."""
    u = Usage(str(tmp_path / "a.db"))
    asyncio.run(acc.Accounts(u)._ensure())
    cols = {r["name"] for r in asyncio.run(u._q("SELECT name FROM pragma_table_info('users')"))}
    assert {"store_tier", "store_until", "store_trial", "seen_day"} <= cols
    assert [r["name"] for r in asyncio.run(u._q("SELECT name FROM pragma_table_info('admin_audit')"))] == ["ts", "action", "kind", "target", "detail"]
    assert sqlite3.connect(tmp_path / "a.db").execute("SELECT 1 FROM sqlite_master WHERE name='admin_audit_ts'").fetchone()
