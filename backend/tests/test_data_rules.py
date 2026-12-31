"""Personal data: what is written down, for how long, and what is left after a deletion."""
import asyncio
import io
import json
import re
import time
import uuid
import zipfile

import pytest

from app import main  # first: the others are parts of it
from app import admin_api, consent, images, legal, llm
from tests.agreed import AGREED
from tests.test_consent import PIC, PLUS, client, db, join, spy, way_in  # noqa: F401
from tests.test_plan_period import OUTFIT

VOTE = {"title": "Akşam", "emotion": "Huzurlu", "color": "#ffffff", "items": [{"name": "Kazak", "color_hex": "#ffffff"}]}


def rows_of(*words):
    out = {}
    for t in db("SELECT name FROM sqlite_master WHERE type='table'"):
        n = sum(any(isinstance(v, str) and any(w in v for w in words) for v in r.values()) for r in db(f"SELECT * FROM {t['name']}"))
        if n:
            out[t["name"]] = n
    return out


# ---------------------------------------------------------------- rules
def test_an_address_typed_by_someone_without_an_account_is_not_stored():
    email = f"{uuid.uuid4().hex}@example.com"
    client.post("/v1/auth/login", json={"email": email, "password": "whatever 1"})
    client.post("/v1/auth/forgot", json={"email": email, "locale": "tr"})
    assert rows_of(email) == {}
    from app.entitlements import sign_in_key
    keys = [sign_in_key(k, email) for k in ("login", "reset")]
    assert set(rows_of(*keys)) == {"usage"}
    db("UPDATE usage SET period='2026-01-01' WHERE user >= 'login:' AND user < 'reset;'")
    asyncio.run(main.usage().expire())
    assert rows_of(*keys) == {}  # the tries of a day are gone the day after


def test_an_account_without_an_address_leaves_nothing_either():
    """Apple can hide the address. Asking for the download writes a counter under the account's ID, and deleting misses it."""
    _, u, h = join()
    db("UPDATE users SET email='' WHERE id=?", u["id"])
    client.post("/v1/account/export/pass", json={"password": "correct horse"}, headers=h)
    assert client.post("/v1/account/delete", headers=h).status_code == 204
    assert rows_of(u["id"], u["id"].lower()) == {}


def test_reports_and_vote_pages_go_by_themselves_when_their_time_is_up():
    """The texts say 90 and 30 days. The hourly job doesn't look at these two: they wait until somebody makes a new one."""
    _, u, h = join()
    client.post("/v1/report", headers=h, json={"target": "text", "reason": "other"})
    client.post("/v1/share", headers=h, json=VOTE)
    for t in ("reports", "shares"):
        db(f"UPDATE {t} SET created=? WHERE user_id=?", int(time.time()) - 200 * 86400, u["id"])

    async def an_hour():
        real = asyncio.sleep
        n = 0

        async def quick(_):
            nonlocal n
            n += 1
            if n > 1:
                raise asyncio.CancelledError
            await real(0)
        admin_api.asyncio.sleep = quick
        try:
            await admin_api.clock()
        except asyncio.CancelledError:
            pass
        finally:
            admin_api.asyncio.sleep = real
    asyncio.run(an_hour())
    left = {t: db(f"SELECT COUNT(*) AS n FROM {t} WHERE user_id=?", u["id"])[0]["n"] for t in ("reports", "shares")}
    assert left == {"reports": 0, "shares": 0}


@pytest.mark.parametrize("lang,page,start", [("tr", "KVKK", "Paylaşılan kombinler:"), ("tr", "PRIVACY", "Arkadaşına sor"),
                                             ("en", "KVKK", "Outfits shared for votes:"), ("en", "PRIVACY", "Ask a friend")])
def test_the_texts_say_that_the_picture_and_the_feeling_are_on_the_vote_page(lang, page, start):
    text = getattr(legal, page).split(start, 1)[1]
    text = re.split(r"</li>|</p>", text)[0].lower()
    assert ("fotoğraf" in text or "görsel" in text) if lang == "tr" else ("photo" in text or "image" in text or "picture" in text)
    assert ("duygu" if lang == "tr" else "feeling") in text


def test_the_download_holds_what_is_on_the_vote_pages():
    _, _, h = join()
    client.post("/v1/share", headers=h, json=VOTE)
    z = zipfile.ZipFile(io.BytesIO(client.get("/v1/account/export", headers=way_in(h)).content))
    page, = json.loads(z.read("account.json"))["vote_pages"]
    assert "Akşam" in json.dumps(page, ensure_ascii=False)


def test_a_sync_that_arrives_while_the_account_is_being_deleted_leaves_nothing(monkeypatch):
    _, u, h = join()
    real = main.accounts().push

    async def slow(uid, items):
        await main.accounts().delete_user(uid)  # the deletion on another phone finishes first
        return await real(uid, items)
    monkeypatch.setattr(main.accounts(), "push", slow)
    client.post("/v1/sync", headers=h, json={"items": [{"k": "e:one", "v": {"text": "çok üzgünüm"}, "mtime": 1}]})
    assert rows_of(u["id"]) == {}


def test_taking_the_permission_back_stops_what_is_still_being_made(monkeypatch):
    """A realistic image is several calls over a minute or two. The permission is only looked at when the request starts."""
    _, u, h = join(**AGREED)
    sent = []

    async def step(*a, **k):
        consent.check()
        sent.append(1)
        if len(sent) == 1:
            client.post("/v1/account/consent", json={"ai": False}, headers=h)
        return "data:image/jpeg;base64,AAAA", "fal"

    async def two(*a, **k):
        await step()
        return await step()
    monkeypatch.setattr(images, "render", two)
    client.post("/v1/render", json={"outfit": OUTFIT, "fit": "menswear"}, headers={**h, **PLUS})
    assert len(sent) == 1


# ---------------------------------------------------------------- more
def test_after_taking_it_back_nothing_leaves(spy):  # noqa: F811
    _, _, h = join(**AGREED)
    client.post("/v1/account/consent", json={"ai": False}, headers=h)
    del spy[:]
    p = {**h, **PLUS}
    for path, body in (("recommend", {"text": "bugün üzgünüm"}), ("render", {"outfit": OUTFIT, "fit": "menswear"}),
                       ("wardrobe/tag", {"image_b64": PIC}), ("wardrobe/cutout", {"image_b64": PIC}),
                       ("wardrobe/product", {"image_b64": PIC, "type": "tshirt", "slot": "top", "color_hex": "#ffffff", "color_name": "Beyaz"}),
                       ("wardrobe/tryon", {"pieces": [{"id": "1", "slot": "top", "type": "tshirt", "color_hex": "#ffffff", "image_b64": PIC}]})):
        assert client.post(f"/v1/{path}", json=body, headers=p).status_code == 403, path
    assert spy == []


def test_every_call_to_the_ai_companies_goes_through_the_two_gates():
    import inspect
    import pathlib
    src = {f.name: f.read_text() for f in pathlib.Path(main.__file__).parent.glob("*.py")}
    assert [n for n, s in src.items() if "messages.create" in s] == ["llm.py"] and src["llm.py"].count("messages.create") == 1
    assert "consent.check()" in inspect.getsource(llm.call_tool)
    for gate in (images.fal_post, images._fal_upload):
        assert "consent.check()" in inspect.getsource(gate) and "FAL_PRIVATE" in inspect.getsource(gate)
    assert {n for n, s in src.items() if "fal.run" in s or "fal.ai" in s and "https://" in s} <= {"images.py", "legal.py"}


def test_before_and_after_deleting():
    email, u, h = join(**AGREED)
    client.post("/v1/recommend", json={"text": "sakinim"}, headers=h)
    client.post("/v1/sync", headers=h, json={"items": [{"k": "e:one", "v": {"text": "a"}, "mtime": 1}]})
    client.post("/v1/report", headers=h, json={"target": "text", "reason": "other"})
    client.post("/v1/share", headers=h, json=VOTE)
    client.post("/v1/auth/login", json={"email": email, "password": "correct horse"})
    before = rows_of(u["id"], email)
    assert {"users", "user_data", "sessions", "consents", "usage", "activity", "reports", "shares"} <= set(before)
    print("before", before)
    client.post("/v1/account/delete", headers=h)
    assert rows_of(u["id"], email) == {}
