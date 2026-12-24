"""Pictures of someone's outfits in their account: private, and gone after a week unless hearted."""
import asyncio
import json
import time

import pytest

from app import main  # noqa: F401  first: look_photos builds on it
from app import look_photos, storage
from tests.test_accounts import client
from tests.test_discover import files, fresh, picture, user  # noqa: F401  (fresh: an own picture folder)


@pytest.fixture(autouse=True)
def empty(fresh):  # noqa: F811
    asyncio.run(look_photos.store().q("DELETE FROM look_photos"))


def entry(h, eid="e1", mtime=1, **over):
    v = {"id": eid, "createdAt": 1, "rec": {}, "favorite": None, **over}
    assert client.post("/v1/sync", json={"items": [{"k": f"e:{eid}", "v": v, "mtime": mtime}]}, headers=h).status_code == 200


def send(h, eid="e1", index=0, **over):
    return client.post("/v1/photos", headers=h, json={"entry": eid, "index": index, "look": "abc", "image": picture(),
                                                      "pieces": [picture(size=(300, 300)), None], **over})


def listed(h):
    return client.get("/v1/photos", headers=h).json()["photos"]


def age(days):
    asyncio.run(look_photos.store().q("UPDATE look_photos SET seen=?", (int(time.time() - days * 86400),)))


def test_picture_comes_back_only_for_its_owner(fresh):  # noqa: F811
    h, _ = user()
    entry(h)
    pid = send(h).json()["id"]
    assert listed(h) == [{"id": pid, "entry": "e1", "index": 0, "look": "abc", "pieces": [True, False], "gone": False}]
    assert files(fresh) == ["model.webp", "p0.webp"]
    r = client.get(f"/v1/photos/{pid}/model.webp", headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp" and "no-store" in r.headers["cache-control"]
    assert client.get(f"/v1/photos/{pid}/p1.webp", headers=h).status_code == 404
    other, _ = user("Can")
    assert client.get(f"/v1/photos/{pid}/model.webp", headers=other).status_code == 404
    assert client.get(f"/v1/photos/{pid}/model.webp").status_code == 401
    assert client.get(f"/v1/discover/media/photos/{pid}/model.webp").status_code == 404
    assert listed(other) == []


def test_new_picture_replaces_the_old_one(fresh):  # noqa: F811
    h, _ = user()
    entry(h)
    a, b = send(h).json()["id"], send(h, pieces=[]).json()["id"]
    assert a != b and [p["id"] for p in listed(h)] == [b] and files(fresh) == ["model.webp"]


def test_without_a_heart_only_the_picture_goes_after_a_week(fresh):  # noqa: F811
    h, _ = user()
    entry(h, feedback={"1": "like"}, favorite=1)
    send(h), send(h, index=1)
    age(6)
    assert not any(p["gone"] for p in listed(h))
    age(8)
    assert {p["index"]: p["gone"] for p in listed(h)} == {0: True, 1: False}
    assert files(fresh) == ["model.webp", "p0.webp"]  # the hearted one's
    items = client.get("/v1/sync", headers=h).json()["items"]
    assert [i["k"] for i in items if i["v"]] == ["e:e1"]
    assert send(h).status_code == 201 and not any(p["gone"] for p in listed(h))  # drawn again


def test_taking_the_heart_back_starts_a_new_week():
    h, _ = user()
    entry(h, feedback={"0": "like"})
    send(h)
    age(30)
    assert not listed(h)[0]["gone"]
    entry(h, mtime=2, feedback={})
    assert not listed(h)[0]["gone"]
    age(8)
    assert listed(h)[0]["gone"]


def test_the_week_ends_for_people_who_stay_away(fresh):  # noqa: F811
    away, _ = user()
    entry(away)
    send(away)
    entry(away, "loved", favorite=0)
    send(away, "loved")
    age(8)
    look_photos.store()._swept = None
    other, _ = user("Can")
    listed(other)
    rows = asyncio.run(look_photos.store().q("SELECT entry_id, gone FROM look_photos ORDER BY entry_id"))
    assert [(r["entry_id"], r["gone"]) for r in rows] == [("e1", 1), ("loved", 0)]
    assert files(fresh) == ["model.webp", "p0.webp"]


def test_pictures_go_with_the_outfit_and_the_account(fresh):  # noqa: F811
    h, _ = user()
    entry(h), entry(h, "e2")
    send(h), send(h, "e2")
    client.post("/v1/sync", json={"items": [{"k": "e:e1", "v": None, "mtime": 5}]}, headers=h)
    assert [p["entry"] for p in listed(h)] == ["e2"]
    assert client.post("/v1/photos/remove", json={"entry": "e2", "index": 0}, headers=h).status_code == 204
    assert files(fresh) == [] and listed(h) == []
    send(h, "e2")
    assert client.post("/v1/account/delete", headers=h).status_code == 204
    assert files(fresh) == []


def test_refused_uploads(monkeypatch, fresh):  # noqa: F811
    h, _ = user()
    assert send(h).status_code == 404  # no such outfit in the account
    entry(h)
    assert send(h, image="data:image/png;base64,AAAA").status_code == 422
    assert client.post("/v1/photos", json={}).status_code in (401, 422)
    monkeypatch.setattr(look_photos, "UPLOADS_PER_DAY", 1)
    client_h, _ = user("Can")
    entry(client_h)
    assert [send(client_h).status_code, send(client_h).status_code] == [201, 429]

    async def broken(self, key, data):
        raise storage.StorageError("down")
    monkeypatch.setattr(look_photos, "UPLOADS_PER_DAY", 9)
    monkeypatch.setattr(storage.Folder, "put", broken)
    assert send(h).status_code == 502 and listed(h) == []


def test_off_without_storage(monkeypatch):
    h, _ = user()
    entry(h)
    monkeypatch.setattr(look_photos.store()._shares, "store", None)
    assert client.get("/v1/photos", headers=h).json() == {"on": False, "photos": []}
    assert send(h).status_code == 503


def test_heart_rule_matches_the_app():
    row = lambda fb, fav, idx=0: {"feedback": json.dumps(fb) if fb is not None else None, "favorite": fav, "idx": idx}  # noqa: E731
    assert look_photos.hearted(row({"0": "like"}, None)) and look_photos.hearted(row(None, 0))
    assert not look_photos.hearted(row({"0": "dislike"}, None)) and not look_photos.hearted(row({}, 1))
