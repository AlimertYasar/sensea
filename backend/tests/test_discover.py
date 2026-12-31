"""Discover: what is shared (and never is), limits, reports, deletion, the feed's order, the admin's part."""
import asyncio
import base64
import io

import pytest
from PIL import Image

from app import main  # first: discover_api builds on it
from app import discover_api, discover_feed, llm, storage
from tests.test_accounts import _auth, _register, client

SECRET = "Annem hastanede, çok kaygılıyım"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    """Every test starts with an empty feed and its own picture folder."""
    monkeypatch.setattr(discover_api, "_discover", None)
    monkeypatch.setenv("SENSEA_MEDIA_DIR", str(tmp_path / "media"))
    st = discover_api.store()
    asyncio.run(st.q("SELECT 1"))
    for t in ("discover_shares", "share_likes", "share_saves", "share_wears", "share_hidden", "share_reports", "share_blocks",
              "share_mutes", "share_bans", "share_trash"):
        asyncio.run(st.q(f"DELETE FROM {t}"))
    st._pool = None
    return tmp_path / "media"


def files(root):
    return sorted(p.name for p in root.rglob("*.webp")) if root.exists() else []


def picture(color="#884422", size=(900, 1200), mode="RGB", fmt="JPEG", **save):
    out = io.BytesIO()
    Image.new(mode, size, color).save(out, fmt, **save)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(out.getvalue()).decode()


def outfit(**over):
    return {"title": "Sıcak Tonlar", "items": [
        {"slot": "top", "type": "knit", "name": "Örme kazak", "color_hex": "#AA3322", "color_name": "Kiremit"},
        {"slot": "bottom", "type": "jeans", "name": "Düz kot", "color_hex": "#2F4A6B", "color_name": "Lacivert"},
        {"slot": "shoes", "type": "boots", "name": "Deri bot", "color_hex": "#1C1C1E", "color_name": "Siyah"}],
        "emotions": [{"key": "excited", "score": 0.7}, {"key": "tired", "score": 0.3}], "styles": ["casual"],
        "occasion": "everyday", "fit": "womenswear", "weather": {"temp_c": 8.4, "condition": "rain"}, "locale": "tr", **over}


def user(name="Ali"):
    _, r = _register(name=name)
    return _auth(r["token"]), r["user"]["id"]


def post(h, path, body=None):
    return client.post(f"/v1/discover/{path}", json=body or {}, headers=h)


def shared(h, **over):
    r = post(h, "share", outfit(**over))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def feed(h, **f):
    r = post(h, "feed", f)
    assert r.status_code == 200, r.text
    return r.json()


def ids(h, **f):
    return [s["id"] for s in feed(h, **f)["shares"]]


# ---------------------------------------------------------------- privacy
@pytest.mark.parametrize("extra", [{"text": SECRET}, {"why": SECRET}, {"why_colors": SECRET}, {"location": "41.0,29.0"},
                                   {"lat": 41.0}, {"entry_id": "x"}, {"mood_summary": SECRET}])
def test_feeling_text_why_and_location_are_refused(extra):
    h, _ = user()
    assert post(h, "share", {**outfit(), **extra}).status_code == 422
    assert post(h, "share", outfit(weather={"temp_c": 8, "condition": "rain"}, items=[{**outfit()["items"][0], **extra}])).status_code == 422
    assert feed(h)["shares"] == []


def test_only_the_listed_fields_are_stored_and_returned():
    h, uid = user("Zeynep Gizli")
    items = outfit()["items"]
    items[0] = {**items[0], "own": True, "name": "Teyzemin ördüğü kazak"}
    sid = shared(h, items=items)
    other, _ = user()
    row = asyncio.run(discover_api.store().q("SELECT * FROM discover_shares"))[0]
    listed, detail, mine = feed(other), client.get(f"/v1/discover/{sid}", headers=other).json(), client.get("/v1/discover/mine", headers=h).json()
    assert "Teyzemin" not in str(row)  # what someone typed for their own clothes stays with them
    for answer in (listed, detail, mine):
        assert "Teyzemin" not in str(answer) and uid not in str(answer) and "Zeynep" not in str(answer)
    assert set(detail) == {"id", "created", "title", "author", "mine", "emotions", "styles", "occasion", "fit", "locale", "weather",
                           "season", "image", "thumb", "items", "likes", "saves", "wears", "liked", "saved", "wearing"}
    assert detail["weather"] == {"temp_c": 8, "condition": "rain"} and detail["author"] is None and not detail["mine"]


def test_the_name_is_shown_only_when_asked_for():
    h, _ = user("Zeynep")
    shared(h, named=True)
    assert feed(user()[0])["shares"][0]["author"] == "Zeynep"
    nameless, _ = user("")
    assert post(nameless, "share", outfit(named=True)).json()["detail"] == "NAME_MISSING"


def test_an_unsuitable_name_opens_an_account_but_is_not_shared():
    h, _ = user("S1kt1r Git")
    r = post(h, "share", outfit(named=True))
    assert (r.status_code, r.json()["detail"]) == (422, "NAME_NOT_ALLOWED")
    shared(h)  # without the name it goes
    assert feed(user()[0])["shares"][0]["author"] is None


def test_a_new_name_reaches_what_was_shared_under_the_old_one():
    h, uid = user("Zeynep")
    named, plain = shared(h, named=True), shared(h, title="Adsız")
    other, _ = user()

    def names():
        return [client.get(f"/v1/discover/{s}", headers=other).json()["author"] for s in (named, plain)]
    n = iter(range(1, 9))

    def rename(name):  # the settings only change the profile, which arrives with the sync
        client.post("/v1/sync", headers=h, json={"items": [{"k": "profile", "v": {"name": name}, "mtime": next(n)}]})
        return names()
    assert rename("Ada") == ["Ada", None]
    assert rename("0rospu") == [None, None]  # unsuitable: anonymous
    assert rename("Derya") == ["Derya", None]  # and back with a proper one
    assert rename("") == ["Derya", None]
    client.post("/v1/account", headers=h, json={"name": "Ece"})
    assert names() == ["Ece", None]


def test_blocking_holds_while_the_name_is_hidden_and_says_no_bad_name():
    h, uid = user("Zeynep")
    sid = shared(h, named=True)
    other, _ = user()
    assert post(other, f"{sid}/block").status_code == 204
    client.post("/v1/account", headers=h, json={"name": "amk"})
    assert ids(other) == []
    assert client.get("/v1/discover/mine", headers=other).json()["blocked"][0]["name"] == ""


def test_a_bad_name_from_before_the_check_is_not_shown():
    h, uid = user("Zeynep")
    sid = shared(h, named=True)
    asyncio.run(discover_api.store().q("UPDATE discover_shares SET author='orospu' WHERE id=?", (sid,)))
    discover_api.store()._pool = None
    assert feed(user()[0])["shares"][0]["author"] is None


def test_the_vote_page_shows_only_a_suitable_name():
    page = {"title": "t", "emotion": "e", "color": "#ffffff", "items": [{"name": "a", "color_hex": "#ffffff"}]}

    def share(h, **kw):
        return client.post("/v1/share", headers=h, json={**page, **kw})
    h, _ = user("Zeynep Kaya")
    sid = share(h, name="Zeynep Kaya", named=True).json()["id"]
    assert "Zeynep" in client.get(f"/s/{sid}").text and "Kaya" not in client.get(f"/s/{sid}").text
    client.post("/v1/account", headers=h, json={"name": "s i k t i r"})
    text = client.get(f"/s/{sid}").text
    assert "Zeynep" not in text and "s i k" not in text and client.get(f"/s/{sid}").status_code == 200
    r = share(h, name="s i k t i r", named=True)
    assert (r.status_code, r.json()["detail"]) == (422, "NAME_NOT_ALLOWED")
    assert share(h, name="s i k t i r", named=False).status_code < 300
    old = share(h, name="s i k t i r")  # an older app can't offer the choice: anonymous
    assert old.status_code < 300 and "s i k" not in client.get(f"/s/{old.json()['id']}").text


def test_sign_in_is_needed():
    assert post({}, "feed").status_code == 401 and post({}, "share", outfit()).status_code == 401


# ---------------------------------------------------------------- pictures
def test_try_ons_and_model_photos_with_own_clothes_are_refused(fresh):
    h, _ = user()
    assert post(h, "share", outfit(kind="tryon")).json()["detail"] == "SHARE_OWN_PHOTO"
    own = [{**i, "own": True} for i in outfit()["items"]]
    assert post(h, "share", outfit(items=own, image=picture())).json()["detail"] == "SHARE_OWN_PHOTO"
    assert files(fresh) == [] and feed(h)["shares"] == []
    # the pieces themselves may be shown
    own[0]["image"] = picture(size=(500, 500))
    sid = shared(h, items=own)
    assert files(fresh) == ["p0.webp"] and client.get(f"/v1/discover/{sid}", headers=h).json()["image"] is None


def test_pictures_are_made_small_and_lose_their_metadata(fresh):
    h, _ = user()
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"
    items = outfit()["items"]
    items[0]["image"] = picture((10, 20, 30, 0), (900, 900), "RGBA", "PNG")
    sid = shared(h, image=picture(exif=exif), items=items)
    assert files(fresh) == ["model.webp", "p0.webp", "thumb.webp"]
    im = Image.open(next(fresh.rglob("model.webp")))
    assert im.format == "WEBP" and im.width == 720 and not im.getexif()
    assert all(b"SecretCam" not in p.read_bytes() for p in fresh.rglob("*.webp"))
    assert Image.open(next(fresh.rglob("thumb.webp"))).width == 360
    assert Image.open(next(fresh.rglob("p0.webp"))).mode == "RGBA"  # see-through stays see-through
    url = client.get(f"/v1/discover/{sid}", headers=h).json()["thumb"]
    r = client.get("/v1/discover/" + url.split("/v1/discover/")[1])
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp"
    assert client.get(f"/v1/discover/media/discover/{sid}/other.webp").status_code == 404


def test_broken_pictures_are_refused_and_cost_nothing(fresh):
    h, _ = user()
    for bad in ("data:image/jpeg;base64,AAAA", "not base64 at all!", picture(size=(8, 8))):
        assert post(h, "share", outfit(image=bad)).json()["detail"] == "IMAGE_INVALID"
    assert client.get("/v1/discover/mine", headers=h).json()["left"] == discover_api.SHARES_PER_DAY


def test_without_a_place_for_pictures_only_drawings_are_shared(monkeypatch):
    h, _ = user()
    monkeypatch.setattr(discover_api.store(), "store", None)
    assert post(h, "share", outfit(image=picture())).json()["detail"] == "SHARING_OFF"
    assert post(h, "share", outfit()).status_code == 201


# ---------------------------------------------------------------- Claude's look
def test_claude_says_wrong(monkeypatch, fresh):
    h, _ = user()
    answer = {"problem": "x", "broken": "not_dressed", "verdict": "wrong"}
    seen = {}

    async def fake(**kw):
        seen.update(kw)
        if isinstance(answer, Exception):
            raise answer
        return answer, {}

    monkeypatch.setattr(llm, "llm_enabled", lambda: True)
    monkeypatch.setattr(llm, "call_tool", fake)
    assert post(h, "share", outfit(image=picture())).json()["detail"] == "SHARE_REJECTED_IMAGE"
    assert any(c["type"] == "image" for c in seen["content"])
    answer = {"problem": "x", "broken": "bad_words", "verdict": "wrong"}
    assert post(h, "share", outfit()).json()["detail"] == "SHARE_REJECTED_TEXT"
    answer = {"problem": "x", "broken": "deformed_body", "verdict": "minor"}  # contradicts itself: the stricter reading
    assert post(h, "share", outfit(image=picture())).json()["detail"] == "SHARE_REJECTED_IMAGE"
    answer = RuntimeError("down")  # no look, no sharing
    assert post(h, "share", outfit(image=picture())).json()["detail"] == "SHARE_FAILED"
    assert files(fresh) == [] and feed(h)["shares"] == []
    assert client.get("/v1/discover/mine", headers=h).json()["left"] == discover_api.SHARES_PER_DAY
    answer = {"problem": "soft fingers", "broken": "small_flaw", "verdict": "minor"}
    assert post(h, "share", outfit(image=picture())).status_code == 201


def test_an_answer_without_a_verdict_is_asked_again(monkeypatch):
    """A cut-off answer from Claude used to refuse the share outright."""
    h, _ = user()
    answers = [{"problem": "a long description that was cut"}, {"problem": "none", "broken": "none", "verdict": "ok"}]
    room = []

    async def look(**k):
        room.append(k["max_tokens"])
        return answers.pop(0), {}

    monkeypatch.setattr(llm, "llm_enabled", lambda: True)
    monkeypatch.setattr(llm, "call_tool", look)
    assert post(h, "share", outfit(image=picture())).status_code == 201
    assert len(room) == 2 and min(room) >= 400
    answers[:] = [{"problem": "x"}, {"problem": "x"}]
    assert post(h, "share", outfit(title="Başka", image=picture())).json()["detail"] == "SHARE_FAILED"


def test_real_pictures_need_someone_to_look_at_them(monkeypatch):
    h, _ = user()
    monkeypatch.setattr(discover_api.images, "render_enabled", lambda: True)
    assert post(h, "share", outfit(image=picture())).json()["detail"] == "SHARING_OFF"


@pytest.mark.parametrize("title", ["www.site.com", "Bana yaz @ayse", "Ara 0532 123 45 67", "https://x.y"])
def test_no_contact_details_in_the_title(title):
    assert post(user()[0], "share", outfit(title=title)).json()["detail"] == "SHARE_REJECTED_TEXT"


# ---------------------------------------------------------------- limits
def test_ten_shares_a_day():
    h, _ = user()
    for n in range(discover_api.SHARES_PER_DAY):
        shared(h, title=f"Kombin {n}")
    r = post(h, "share", outfit(title="Bir fazla"))
    assert r.status_code == 429 and r.json()["detail"] == "SHARE_LIMIT"
    assert len(client.get("/v1/discover/mine", headers=h).json()["shares"]) == discover_api.SHARES_PER_DAY


def test_refused_tries_are_limited_too(monkeypatch):
    h, _ = user()
    monkeypatch.setattr(discover_api, "SHARE_TRIES_PER_DAY", 2)
    codes = [post(h, "share", outfit(image="data:image/jpeg;base64,AAAA")).status_code for _ in range(3)]
    assert codes == [422, 422, 429]


def test_the_same_outfit_is_shared_once():
    h, _ = user()
    assert shared(h) == shared(h)
    assert len(ids(h)) == 1 and client.get("/v1/discover/mine", headers=h).json()["left"] == discover_api.SHARES_PER_DAY - 1


# ---------------------------------------------------------------- what viewers do
def test_like_save_wear_count_once_and_can_be_taken_back():
    h, _ = user()
    sid = shared(h)
    a, b = user()[0], user()[0]
    for who in (a, a, b):
        assert post(who, f"{sid}/like").status_code == 200
    assert post(a, f"{sid}/save").json() == {"likes": 2, "saves": 1, "wears": 0}
    assert post(b, f"{sid}/wear").json() == {"likes": 2, "saves": 1, "wears": 1}
    s = feed(a)["shares"][0]
    assert (s["liked"], s["saved"], s["wearing"]) == (True, True, False)
    assert post(a, f"{sid}/like", {"on": False}).json()["likes"] == 1
    assert post(a, f"{sid}/like", {"on": False}).json()["likes"] == 1
    assert post(h, f"{sid}/like").json()["detail"] == "OWN_SHARE"
    mine = client.get("/v1/discover/mine", headers=h).json()["shares"][0]
    assert (mine["likes"], mine["saves"], mine["wears"]) == (1, 1, 1)


def test_less_like_this_changes_only_that_persons_feed():
    h, _ = user()
    sid, a, b = shared(h), user()[0], user()[0]
    assert post(a, f"{sid}/hide").status_code == 204
    assert ids(a) == [] and ids(b) == [sid] and ids(h) == [sid]
    assert "hid" not in str(client.get("/v1/discover/mine", headers=h).json()["shares"])


def test_three_people_hide_a_share_and_the_admin_decides(monkeypatch, fresh):
    monkeypatch.setattr(main, "ADMIN_KEY", "k")
    admin = {"X-Admin-Key": "k"}
    h, uid = user()
    sid = shared(h, image=picture())
    people = [user()[0] for _ in range(6)]
    seen_by = user()[0]
    for p in people[:2]:
        assert post(p, f"{sid}/report", {"reason": "spam"}).status_code == 201
        post(p, f"{sid}/report", {"reason": "spam"})  # the same person again counts once
    assert ids(seen_by) == [sid] and ids(people[0]) == []  # the reporter doesn't see it any more
    post(people[2], f"{sid}/report", {"reason": "inappropriate"})
    assert ids(seen_by) == [] and client.get(f"/v1/discover/{sid}", headers=seen_by).status_code == 404
    assert client.get("/v1/discover/mine", headers=h).json()["shares"][0]["status"] == "pending"

    assert client.get("/admin/api/discover").status_code == 404
    listed = client.get("/admin/api/discover", headers=admin).json()
    assert listed["reported"][0]["reasons"] == {"spam": 2, "inappropriate": 1} and listed["reported"][0]["user_id"] == uid
    client.post("/admin/api/discover/share", headers=admin, json={"id": sid, "action": "approve"})
    assert ids(seen_by) == [sid]
    for p in people[3:5]:
        post(p, f"{sid}/report", {"reason": "spam"})
    assert ids(seen_by) == [sid]  # it takes three new people again
    client.post("/admin/api/discover/share", headers=admin, json={"id": sid, "action": "remove"})
    assert ids(seen_by) == [] and files(fresh) == []
    assert client.get("/v1/discover/mine", headers=h).json()["shares"][0]["status"] == "removed"
    assert post(h, "share", outfit(image=picture())).json()["detail"] == "SHARE_REMOVED"
    assert post(h, f"{sid}/remove").status_code == 403


def test_a_banned_or_blocked_account_disappears(monkeypatch):
    monkeypatch.setattr(main, "ADMIN_KEY", "k")
    admin = {"X-Admin-Key": "k"}
    h, uid = user()
    sid, a = shared(h), user()[0]
    client.post("/admin/api/discover/ban", headers=admin, json={"id": uid, "banned": True})
    assert ids(a) == [] and post(h, "share", outfit(title="Yeni")).json()["detail"] == "SHARE_BANNED"
    client.post("/admin/api/discover/ban", headers=admin, json={"id": uid, "banned": False})
    assert ids(a) == [sid]
    client.post("/admin/api/block", headers=admin, json={"id": uid, "blocked": True})
    discover_api.store()._pool = None  # (up to 30 s old otherwise)
    assert ids(a) == []


def test_blocking_an_anonymous_share_hides_only_the_anonymous_ones():
    h, uid = user("Zeynep")
    named, anon, other, a = shared(h, named=True), shared(h, title="Adsız"), shared(h, title="Adsız 2"), user()[0]
    stranger = shared(user()[0], title="Başkası")
    assert post(h, f"{anon}/block").json()["detail"] == "NOT_ALLOWED"  # one's own
    assert post(a, f"{anon}/block").status_code == 204 and post(a, f"{other}/block").status_code == 204
    assert set(ids(a)) == {named, stranger}  # a missing named share would tell who is behind the anonymous ones
    d = client.get("/v1/discover/mine", headers=a).json()
    assert [b["name"] for b in d["blocked"]] == [""] and uid not in str(d) and "Zeynep" not in str(d)
    assert post(a, f"{named}/block").status_code == 204 and ids(a) == [stranger]
    blocked = client.get("/v1/discover/mine", headers=a).json()["blocked"]
    assert sorted(b["name"] for b in blocked) == ["", "Zeynep"]
    n = next(b["n"] for b in blocked if not b["name"])
    assert post(user()[0], "unblock", {"n": n}).status_code == 204 and ids(a) == [stranger]  # not somebody else's to undo
    assert post(a, "unblock", {"n": n}).status_code == 204 and set(ids(a)) == {anon, other, stranger}


def test_blocking_a_named_share_leaves_the_anonymous_ones():
    h, uid = user("Zeynep")
    named, anon, a = shared(h, named=True), shared(h, title="Adsız"), user()[0]
    assert post(a, f"{named}/block").status_code == 204
    assert ids(a) == [anon] and set(ids(user()[0])) == {named, anon}
    blocked = client.get("/v1/discover/mine", headers=a).json()["blocked"]
    assert [b["name"] for b in blocked] == ["Zeynep"] and uid not in str(blocked)
    assert post(a, "unblock", {"n": blocked[0]["n"]}).status_code == 204 and named in ids(a)


# ---------------------------------------------------------------- deleting
def test_taking_a_share_back_deletes_everything(fresh):
    h, _ = user()
    sid = shared(h, image=picture())
    a = user()[0]
    post(a, f"{sid}/like")
    assert post(a, f"{sid}/remove").status_code == 404 and files(fresh)
    assert post(h, f"{sid}/remove").status_code == 204
    st = discover_api.store()
    assert files(fresh) == [] and ids(a) == []
    for t in ("discover_shares", "share_likes", "share_trash"):
        assert asyncio.run(st.q(f"SELECT * FROM {t}")) == []


def test_deleting_the_account_deletes_shares_pictures_and_marks(fresh):
    h, uid = user("Zeynep")
    shared(h, image=picture(), named=True)
    keep, _ = user()
    kept = shared(keep, title="Kalan")
    for act in ("like", "save", "wear"):
        post(h, f"{kept}/{act}")
    assert files(fresh)
    assert client.post("/v1/account/delete", headers=h).status_code == 204
    st = discover_api.store()
    assert files(fresh) == [] and ids(keep) == [kept]
    s = feed(keep)["shares"][0]
    assert (s["likes"], s["saves"], s["wears"]) == (0, 0, 0)
    for t in ("discover_shares", "share_likes", "share_saves", "share_wears", "share_hidden", "share_reports", "share_blocks", "share_mutes"):
        assert uid not in str(asyncio.run(st.q(f"SELECT * FROM {t}")))


def test_a_picture_the_storage_could_not_delete_is_tried_again(monkeypatch, fresh):
    h, _ = user()
    sid, st = shared(h, image=picture()), discover_api.store()
    real = st.store.delete

    async def down(key):
        raise storage.StorageError("down")

    monkeypatch.setattr(st.store, "delete", down)
    assert post(h, f"{sid}/remove").status_code == 204 and files(fresh) == ["model.webp", "thumb.webp"]
    monkeypatch.setattr(st.store, "delete", real)
    assert asyncio.run(st.empty_trash()) == 0 and files(fresh) == []


def test_nothing_stays_behind_when_storing_fails(monkeypatch, fresh):
    h, _ = user()
    st = discover_api.store()
    real = st.store.put

    async def put(key, data):
        if key.endswith("thumb.webp"):
            raise storage.StorageError("full")
        await real(key, data)

    monkeypatch.setattr(st.store, "put", put)
    assert post(h, "share", outfit(image=picture())).json()["detail"] == "SHARE_FAILED"
    assert files(fresh) == [] and ids(h) == []


# ---------------------------------------------------------------- order and filters (pure)
NOW = 1_800_000_000


def s(n, who="a", h=0, **over):
    return {"id": str(n), "user_id": who, "created": NOW - h * 3600, "emotion": "happy", "styles": ["casual"], "occasion": "everyday",
            "fit": "womenswear", "temp": 10, "condition": "clear", "likes": 0, "saves": 0, "wears": 0, **over}


def test_nobody_fills_the_feed():
    many = [s(n, "a", likes=50) for n in range(4)] + [s(n + 10, w) for n, w in enumerate("bcdefg")]
    order = [x["user_id"] for x in discover_feed.rank(many, {}, NOW)]
    assert order[0] == "a" and len(order) == 10
    assert all(order[i] != order[i + 1] for i in range(len(order) - 1))
    assert [x["user_id"] for x in discover_feed.spread([s(1), s(2)])] == ["a", "a"]  # nobody else: still shown


def test_score_likes_saves_wears_and_age():
    sc = lambda **o: discover_feed.score(s(1, **o), NOW)  # noqa: E731
    assert sc(wears=1) > sc(saves=1) > sc(likes=1) > sc()
    assert sc() > sc(h=24) and sc(likes=3, h=6) > sc()


def test_own_styles_lift_and_hidden_styles_lower():
    a, b = s(1, "a", styles=["classic"]), s(2, "b", styles=["sporty"])
    assert discover_feed.rank([a, b], {}, NOW, {"sporty": 1.0})[0] is b
    assert discover_feed.rank([a, b], {}, NOW, None, ["classic"])[0] is b
    assert discover_feed.score(a, NOW, None, ["classic"] * 50) == pytest.approx(discover_feed.score(a, NOW) / 2)


def test_filters():
    ok = lambda f, **o: discover_feed.matches(s(1, **o), f)  # noqa: E731
    assert ok({"emotions": ["happy"]}) and not ok({"emotions": ["sad"]})
    assert ok({"styles": ["casual", "sporty"]}) and not ok({"styles": ["classic"]})
    assert ok({"fit": "menswear"}, fit="unisex") and not ok({"fit": "menswear"}) and ok({"fit": "unisex"})
    w = {"weather": {"temp_c": 14, "condition": "cloudy"}}
    assert ok(w) and not ok(w, temp=20) and not ok(w, condition="rain") and not ok(w, temp=None)
    assert discover_feed.relax([s(1), s(2)], {"emotions": ["sad"], "fit": "womenswear"}) == [{"drop": "emotions", "n": 2}]


def test_filters_and_pages_over_http(monkeypatch):
    monkeypatch.setattr(discover_api, "PAGE", 2)
    a = user()[0]
    for n in range(3):
        shared(user()[0], title=f"Kombin {n}")
    first = feed(a)
    assert first["more"] and len(first["shares"]) == 2
    assert len({*[x["id"] for x in first["shares"]], *ids(a, offset=2)}) == 3
    assert len(feed(a, emotions=["excited"], weather={"temp_c": 10, "condition": "storm"}, fit="womenswear")["shares"]) == 2
    empty = feed(a, emotions=["calm"], looks=["casual"])
    assert empty["shares"] == [] and empty["relax"] == [{"drop": "emotions", "n": 3}]


# ---------------------------------------------------------------- R2
def test_r2_requests_are_signed():
    import httpx
    seen = []

    def answer(req):
        seen.append(req)
        return httpx.Response({"PUT": 200, "GET": 404, "DELETE": 204}[req.method])

    r2 = storage.R2("acc", "bucket", "KEYID", "SECRETKEY", httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    asyncio.run(r2.put("discover/a-b/model.webp", b"x"))
    assert asyncio.run(r2.get("discover/a-b/model.webp")) is None
    asyncio.run(r2.delete("discover/a-b/model.webp"))
    assert str(seen[0].url) == "https://acc.r2.cloudflarestorage.com/bucket/discover/a-b/model.webp"
    assert all("Credential=KEYID/" in q.headers["authorization"] and "SECRETKEY" not in str(q.headers) for q in seen)
    url = r2.url("discover/a-b/model.webp")
    assert url == r2.url("discover/a-b/model.webp") and "X-Amz-Signature=" in url and "SECRETKEY" not in url


def test_signature_matches_the_published_example():
    """AWS's own example for a presigned GET (its docs, "Authenticating Requests: Using Query Parameters"), with this code's
    signing steps; only the region and host differ in real use."""
    import hashlib
    import hmac
    key = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
    canonical = ("GET\n/test.txt\nX-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=AKIAIOSFODNN7EXAMPLE%2F20130524%2Fus-east-1%2Fs3"
                 "%2Faws4_request&X-Amz-Date=20130524T000000Z&X-Amz-Expires=86400&X-Amz-SignedHeaders=host\n"
                 "host:examplebucket.s3.amazonaws.com\n\nhost\nUNSIGNED-PAYLOAD")
    to_sign = "AWS4-HMAC-SHA256\n20130524T000000Z\n20130524/us-east-1/s3/aws4_request\n" + hashlib.sha256(canonical.encode()).hexdigest()
    k = storage._hmac(storage._hmac(storage._hmac(storage._hmac(f"AWS4{key}".encode(), "20130524"), "us-east-1"), "s3"), "aws4_request")
    assert hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest() == "aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404"


def test_storage_from_env(monkeypatch):
    for n in ("BUCKET", "ACCESS_KEY_ID", "SECRET_ACCESS_KEY"):
        monkeypatch.delenv(f"CF_R2_{n}", raising=False)
    assert storage.from_env(None, "x") is None and storage.from_env("/tmp/x.db", "x").name == "folder"
    monkeypatch.setenv("CF_ACCOUNT_ID", "acc")
    for n in ("BUCKET", "ACCESS_KEY_ID", "SECRET_ACCESS_KEY"):
        monkeypatch.setenv(f"CF_R2_{n}", "v")
    assert storage.from_env(None, "x").name == "r2"
