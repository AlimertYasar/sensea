"""Wardrobe photos: synced exactly as before, but kept in the private picture storage."""
import asyncio
import base64
import io
import json
import time
import zipfile

import httpx
import pytest

from app import main  # first: the others build on it
from app import accounts as acc
from app import admin_alerts, admin_api, admin_ops, d1, discover_api, maintenance, storage, wardrobe_photos
from tests.test_accounts import client
from tests.test_admin import KEY, mail, panel  # noqa: F401
from tests.test_consent import way_in
from tests.test_discover import fresh, user  # noqa: F401  (fresh: an own picture folder)


@pytest.fixture(autouse=True)
def clean(fresh, monkeypatch):  # noqa: F811
    monkeypatch.setattr(main, "ADMIN_KEY", KEY)
    monkeypatch.setattr(admin_ops, "_stored", {})
    sql("DELETE FROM user_data WHERE k LIKE 'p:%'")
    sql("DELETE FROM wardrobe_trash")
    sql("DELETE FROM settings WHERE key IN ('move_photos', 'storage_used')")
    maintenance.move_photos._read_at = None
    yield
    sql("DELETE FROM user_data WHERE k LIKE 'p:%'")


def sql(q, params=()):
    return asyncio.run(main.accounts().q(q, params))


def photos():
    return main.accounts().photos


def photo(n=1):
    return {"photo": "/9j/" + base64.b64encode(f"photo {n} ".encode() * 300).decode(), "cutout": "iVBORw0K" + "GgoA" * 50, "clean": None}


def push(h, *items):
    return client.post("/v1/sync", headers=h, json={"items": [{"k": k, "v": v, "mtime": m} for k, v, m in items]})


def pulled(h, since=0):
    r = client.get(f"/v1/sync?since={since}", headers=h)
    assert r.status_code == 200, r.text
    return {i["k"]: i["v"] for i in r.json()["items"]}


def files(root):
    return sorted(root.glob("wardrobe/*")) if root.exists() else []


def old_row(uid, k="p:a", n=1, rev=5):
    """A photo from before: in the database itself."""
    sql("INSERT INTO user_data (user_id, k, v, mtime, rev) VALUES (?, ?, ?, 1, ?)", (uid, k, json.dumps(photo(n), separators=(",", ":")), rev))


class Down:
    name = "r2"

    async def _no(self, *_):
        raise storage.StorageError("R2 unreachable")
    put = get = delete = used = _no


def test_devices_get_back_what_was_sent_and_the_database_keeps_a_marker(fresh):  # noqa: F811
    h, uid = user()
    assert push(h, ("p:a", photo(), 1), ("w:a", {"name": "Kazak"}, 1)).json() == {"stored": 2}
    assert pulled(h) == {"p:a": photo(), "w:a": {"name": "Kazak"}}
    v = sql("SELECT v FROM user_data WHERE user_id=? AND k='p:a'", (uid,))[0]["v"]
    assert wardrobe_photos.mark_of(v) and len(v) < 110 and len(files(fresh)) == 1
    assert not sql("SELECT * FROM wardrobe_trash")
    other, _ = user("Can")
    assert pulled(other) == {}
    name = files(fresh)[0].name
    assert client.get(f"/v1/discover/media/wardrobe/{name}").status_code == 404
    assert client.get(f"/v1/discover/media/wardrobe/{name}", headers=h).status_code == 404


def test_a_device_cannot_send_a_marker(fresh):  # noqa: F811
    h, _ = user()
    push(h, ("p:a", photo(), 1))
    stolen = sql("SELECT v FROM user_data WHERE k='p:a'")[0]["v"]
    other, _ = user("Can")
    push(other, ("p:b", stolen, 1), ("w:b", stolen, 1))
    assert pulled(other) == {"p:b": stolen, "w:b": stolen}  # its own text, not the picture


def test_change_deletion_and_older_versions(fresh):  # noqa: F811
    h, _ = user()
    push(h, ("p:a", photo(1), 5))
    first = files(fresh)
    push(h, ("p:a", photo(1), 6))
    assert files(fresh) == first  # the same photo isn't stored again
    assert push(h, ("p:a", photo(2), 3)).json() == {"stored": 0} and files(fresh) == first and pulled(h)["p:a"] == photo(1)
    push(h, ("p:a", photo(2), 7))
    assert len(files(fresh)) == 1 and files(fresh) != first and pulled(h)["p:a"] == photo(2)
    push(h, ("p:a", None, 8))
    assert files(fresh) == [] and pulled(h) == {"p:a": None} and not sql("SELECT * FROM wardrobe_trash")


def test_storage_down_loses_nothing(fresh, monkeypatch):  # noqa: F811
    h, _ = user()
    push(h, ("p:a", photo(1), 1))
    with monkeypatch.context() as m:
        m.setattr(discover_api.store(), "store", Down())
        r = push(h, ("p:a", photo(2), 2), ("e:1", {"id": "1"}, 2))
        assert r.status_code == 503 and r.json()["detail"] == "SERVER_BUSY"
        assert client.get("/v1/sync", headers=h).status_code == 503  # not a page with the photo missing
    got = pulled(h)
    assert got["p:a"] == photo(1) and got["e:1"] == {"id": "1"}  # what was written got in
    assert push(h, ("p:a", photo(2), 2)).status_code == 200 and pulled(h)["p:a"] == photo(2)
    sql("UPDATE wardrobe_trash SET created=1")
    asyncio.run(photos().sweep())
    assert len(files(fresh)) == 1 and not sql("SELECT * FROM wardrobe_trash") and pulled(h)["p:a"] == photo(2)


def test_a_photo_that_was_stored_wrong_is_not_trusted(fresh, monkeypatch):  # noqa: F811
    h, _ = user()
    push(h, ("p:a", photo(1), 1))
    real = storage.Folder.put

    async def half(self, key, data):
        await real(self, key, data[:50])
    with monkeypatch.context() as m:
        m.setattr(storage.Folder, "put", half)
        assert push(h, ("p:a", photo(2), 2)).status_code == 503
    assert pulled(h)["p:a"] == photo(1)
    files(fresh)[0].write_bytes(b"broken"), files(fresh)[-1].write_bytes(b"broken")
    assert client.get("/v1/sync", headers=h).status_code == 503


def test_database_failing_after_the_upload_keeps_whichever_photo_is_in_the_row(fresh, monkeypatch):  # noqa: F811
    """The answer of a write can get lost: the row may or may not have changed. Neither file may be deleted blindly."""
    h, uid = user()
    push(h, ("p:a", photo(1), 1))
    a, real = main.accounts(), acc.Accounts.q

    async def lost(self, q, params=(), alone=False):
        rows = await real(self, q, params, alone)
        if q.startswith("INSERT INTO user_data"):
            raise d1.DatabaseBusy("no answer")
        return rows
    with monkeypatch.context() as m:
        m.setattr(acc.Accounts, "q", lost)
        m.setattr(a.photos, "q", a.q)
        assert push(h, ("p:a", photo(2), 2)).status_code == 503
    assert len(files(fresh)) == 2 and pulled(h)["p:a"] == photo(2)
    asyncio.run(photos().sweep())
    assert len(files(fresh)) == 2  # not yet: the request might still be running
    sql("UPDATE wardrobe_trash SET created=1")
    asyncio.run(photos().sweep())
    assert len(files(fresh)) == 1 and pulled(h)["p:a"] == photo(2)


def test_without_storage_photos_stay_in_the_database(fresh, monkeypatch):  # noqa: F811
    monkeypatch.setattr(discover_api.store(), "store", None)
    h, _ = user()
    push(h, ("p:a", photo(), 1))
    assert pulled(h) == {"p:a": photo()} and files(fresh) == []
    assert panel().post("/admin/api/photos/move", json={"on": True}).status_code == 409


def test_pages_are_as_big_as_the_photos_really_are(monkeypatch):
    monkeypatch.setattr(acc, "PAGE_CHARS", 3000)
    h, _ = user()
    push(h, *[(f"p:{n}", photo(n), 1) for n in range(3)])
    got, since, pages = {}, 0, 0
    while True:
        r = client.get(f"/v1/sync?since={since}", headers=h).json()
        got |= {i["k"]: i["v"] for i in r["items"]}
        since, pages = r["rev"], pages + 1
        if not r["more"]:
            break
    assert pages == 3 and got == {f"p:{n}": photo(n) for n in range(3)}


def test_hard_limits_of_an_account(monkeypatch):
    h, _ = user()
    monkeypatch.setattr(wardrobe_photos, "MAX_PHOTOS", 2)
    assert push(h, ("p:a", photo(1), 1), ("p:b", photo(2), 1)).status_code == 200
    r = push(h, ("p:c", photo(3), 1), ("p:a", photo(4), 2), ("w:c", {"n": 1}, 1))
    assert r.status_code == 413 and r.json()["detail"] == "SYNC_FULL"
    got = pulled(h)
    assert got["p:a"] == photo(4) and "p:c" not in got and got["w:c"] == {"n": 1}  # what is there can change, the rest gets in
    push(h, ("p:b", None, 3))
    assert push(h, ("p:c", photo(3), 4)).status_code == 200
    monkeypatch.setattr(wardrobe_photos, "MAX_PHOTOS", 99)
    monkeypatch.setattr(wardrobe_photos, "MAX_PHOTO_CHARS", 3 * len(json.dumps(photo(1))) - 50)
    assert push(h, ("p:d", photo(5), 1)).status_code == 413
    monkeypatch.setattr(acc, "MAX_CHARS_PER_USER", 500)
    assert push(h, ("e:1", {"text": "x" * 600}, 1)).status_code == 413
    assert push(h, ("e:1", {"text": "x" * 100}, 1)).status_code == 200
    assert push(h, ("e:1", {"text": "x" * 1200}, 2)).status_code == 200  # a change goes through, but not for ever
    assert push(h, ("e:1", {"text": "x" * 1300}, 3)).status_code == 413
    assert push(h, ("e:1", None, 4)).status_code == 200 and push(h, ("e:1", {"text": "x" * 100}, 5)).status_code == 200


def test_deleting_the_account_deletes_the_photos(fresh, monkeypatch):  # noqa: F811
    keep, _ = user("Can")
    push(keep, ("p:z", photo(9), 1))
    h, uid = user()
    push(h, ("p:a", photo(1), 1), ("p:b", photo(2), 1))
    assert client.post("/v1/account/delete", headers=h).status_code in (200, 204) or client.delete("/v1/account", headers=h).status_code in (200, 204)
    assert len(files(fresh)) == 1 and pulled(keep) == {"p:z": photo(9)}
    assert not sql("SELECT * FROM wardrobe_trash") and not sql("SELECT * FROM user_data WHERE user_id=?", (uid,))
    # the storage can't be reached: the account still goes, the files follow, and nothing names their owner meanwhile
    h, uid = user()
    push(h, ("p:a", photo(3), 1))
    with monkeypatch.context() as m:
        m.setattr(storage.Folder, "delete", Down._no)
        asyncio.run(main.delete_everything(uid))
    assert [(r["user_id"], r["k"]) for r in sql("SELECT user_id, k FROM wardrobe_trash")] == [("", "")] and len(files(fresh)) == 2
    sql("UPDATE wardrobe_trash SET created=1")
    asyncio.run(photos().sweep())
    assert len(files(fresh)) == 1


def test_the_download_holds_the_photos_as_files(monkeypatch):
    h, _ = user()
    push(h, ("p:a", photo(), 1), ("w:a", {"name": "Kazak"}, 1))
    r = client.get("/v1/account/export", headers=way_in(h))
    z = zipfile.ZipFile(io.BytesIO(r.content))
    data = json.loads(z.read("data.json"))
    assert data["p:a"] == {"photo": "pictures/p-a-photo.jpg", "cutout": "pictures/p-a-cutout.png", "clean": None}
    assert z.read("pictures/p-a-photo.jpg") == base64.b64decode(photo()["photo"])
    way = way_in(h)
    monkeypatch.setattr(discover_api.store(), "store", Down())
    assert client.get("/v1/account/export", headers=way).json()["detail"] == "EXPORT_FAILED"  # rather than one with a gap


# ---------------------------------------------------------------- moving the old ones
def test_moving_goes_on_where_it_stopped_and_devices_notice_nothing(fresh, monkeypatch):  # noqa: F811
    h, uid = user()
    for n in range(5):
        old_row(uid, f"p:{n}", n, rev=n + 1)
    before = pulled(h)
    assert asyncio.run(admin_api.move_photos()) == 0 and files(fresh) == []  # only once the owner says so
    c = panel()
    assert c.post("/admin/api/photos/move", json={"on": True}).json() == {"on": True, "waiting": 5, "storage": True}
    monkeypatch.setattr(wardrobe_photos.WardrobePhotos.move_some, "__defaults__", (2,))
    assert asyncio.run(admin_api.move_photos()) == 2
    with monkeypatch.context() as m:
        m.setattr(storage.Folder, "get", Down._no)  # stored, but can't be read back
        assert asyncio.run(admin_api.move_photos()) == 0
    assert c.get("/admin/api/photos/move").json()["waiting"] == 3 and pulled(h) == before
    assert [asyncio.run(admin_api.move_photos()) for _ in range(3)] == [2, 1, 0]
    assert c.get("/admin/api/photos/move").json() == {"on": False, "waiting": 0, "storage": True}
    assert pulled(h) == before and pulled(h, since=5) == {}  # same revisions: nobody downloads them again
    sql("UPDATE wardrobe_trash SET created=1")
    asyncio.run(photos().sweep())
    assert len(files(fresh)) == 5


def test_a_photo_changed_while_it_moves_wins(fresh):  # noqa: F811
    h, uid = user()
    old_row(uid)
    p, real = photos(), photos()._write

    async def write(text, mark):
        await real(text, mark)
        sql_ = "UPDATE user_data SET v=?, rev=6 WHERE user_id=?"  # as if another server changed it
        await p.q(sql_, (json.dumps(photo(2)), uid))
    p._write = write
    try:
        assert asyncio.run(p.move_some()) == 0
    finally:
        del p._write
    assert pulled(h)["p:a"] == photo(2) and files(fresh) == []


def test_two_changes_at_once_leave_one_file(fresh):  # noqa: F811
    h, uid = user()
    old_row(uid)

    async def both():
        a = main.accounts()
        await asyncio.gather(a.photos.move_some(), *(a.push(uid, [{"k": "p:a", "v": photo(n), "mtime": n}]) for n in (2, 4, 3)))
    asyncio.run(both())
    assert pulled(h)["p:a"] == photo(4) and len(files(fresh)) == 1 and not sql("SELECT * FROM wardrobe_trash")


# ---------------------------------------------------------------- how full
def test_r2_signs_lists_and_keeps_photos_private():
    asked = []

    def r2(req):
        asked.append(req)
        if req.method == "GET":
            more = "" if "continuation-token" in str(req.url) else "<NextContinuationToken>a/b+c&amp;d</NextContinuationToken>"
            return httpx.Response(200, text=f"<Contents><Size>1500</Size></Contents><Contents><Size>500</Size></Contents>{more}")
        return httpx.Response(200)
    s = storage.R2("acc", "b", "id", "secret", httpx.AsyncClient(transport=httpx.MockTransport(r2)))
    assert asyncio.run(s.used()) == 4000
    assert asked[0].url.path == "/b" and asked[1].url.query == b"continuation-token=a%2Fb%2Bc%26d&list-type=2"
    asyncio.run(s.put("wardrobe/x.json.gz", b"1"))
    assert asked[2].headers["content-type"] == "application/gzip"


def test_the_panel_warns_at_70_percent(mail, monkeypatch):  # noqa: F811
    full = {d["key"]: d for d in panel().get("/admin/api/stats").json()["storage"]}
    assert full["d1_size"]["limit"] == 500 and full["r2_size"]["used"] is None and full["d1_size"]["level"] == "ok"

    class Nearly:
        async def used(self):
            return 7_100_000_000
    asyncio.run(admin_ops.measure_storage(main.accounts().q, Nearly(), 60))
    full = {d["key"]: d for d in panel().get("/admin/api/stats").json()["storage"]}
    assert full["r2_size"] == {"key": "r2_size", "label": "Görsel deposu (R2) doluluğu", "used": 7100.0, "limit": 10000, "pct": 71.0, "level": "warn"}
    monkeypatch.setattr(admin_ops, "_stored", {})  # a restart: remembered, not measured again
    asyncio.run(admin_ops.measure_storage(main.accounts().q, Down(), 60))
    assert admin_ops._stored["bytes"] == 7_100_000_000

    sql("DELETE FROM settings WHERE key='admin_alerts'")
    monkeypatch.setattr(admin_api, "_alerts", None)
    asyncio.run(admin_api.alerts().check_limits()), asyncio.run(admin_api.alerts().check_limits())
    assert [m["subject"] for m in mail] == ["Depolama dolmak üzere"] and "%71 (7.100 / 10.000 MB)" in mail[0]["text"]
    later = time.time() + 7 * 86400
    monkeypatch.setattr(admin_alerts, "now", lambda: int(later))
    asyncio.run(admin_api.alerts().check_limits())
    assert len([m for m in mail if "Depolama" in m["subject"]]) == 2
    sql("DELETE FROM settings WHERE key='admin_alerts'")


def test_the_size_of_the_database_comes_with_its_answers():
    async def post(_):
        return httpx.Response(200, json={"success": True, "result": [{"results": [], "meta": {"size_after": 400_000_000}}]})

    async def go():
        db = d1.D1(post)
        await db.query("SELECT 1", [])
        return db.size
    assert asyncio.run(go()) == 400_000_000
