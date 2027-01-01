"""Points and the new plans on the server: nothing counts twice, nothing is lost, and with the switch off all is as before."""
import asyncio
import base64
import hashlib
import hmac
import io
import itertools
import json
import time
import uuid
import zipfile

import httpx
import pytest

from app import main  # first: the other parts build on it
from app import accounts as acc
from app import admin_ops, blocks, consent, entitlements, images, invites, legal, points, points_api, retention, tryon
from app import points_rules as rules
from app.entitlements import LIMITS, NEW_LIMITS, StorePlan, Usage
from tests.test_accounts import _render_body, client
from tests.test_admin import db, fresh, panel  # noqa: F401  (a fixture)
from tests.test_d1 import FakeD1
from tests.test_invites import PW, counted, dbq, delete, person, screen, start  # noqa: F401  (a fixture)
from tests.test_quota_rules import rc  # noqa: F401  (a fixture)
from tests.test_tryon import JEANS, OK, SHOTS, TOP, Fal, _report, use  # noqa: F401  (a fixture)

DAY = 86400
_later = itertools.count()
KNOWS = {points.HEADER: "1"}
SECRET = "whsec-test"
TABLES = ("points", "points_weeks", "points_people", "gift_traces", "image_jobs")


@pytest.fixture(autouse=True)
def clean(start, monkeypatch):  # noqa: F811
    for t in (*TABLES, "credit_purchases", "product_credits"):
        db(f"DELETE FROM {t}")
    db("DELETE FROM settings WHERE key='points'")
    db("DELETE FROM usage WHERE user='all'")
    db("DELETE FROM events WHERE name LIKE 'img_%'")
    monkeypatch.setattr(points, "_config", points.Config())
    monkeypatch.setattr(points, "_read_at", None)
    monkeypatch.setattr(points, "_spent", None)
    monkeypatch.setattr(main, "_old_apps", {})
    monkeypatch.setattr(points_api, "WEBHOOK_SECRET", SECRET)
    yield
    db("DELETE FROM settings WHERE key='points'")
    points._read_at = None


@pytest.fixture
def drawn(monkeypatch):
    """Images are made, or not, without asking anybody."""
    state = {"fail": False, "n": 0}

    async def render(*a, **k):
        state["n"] += 1
        if state["fail"]:
            raise RuntimeError("no image")
        return "data:image/png;base64,AA==", "test", 1
    monkeypatch.setattr(main.images, "render", render)
    return state


def run(coro):
    return asyncio.run(coro)


def switch(**change):
    points._spent = None
    return run(points.configure(dbq(), **change))


def plan(u, tier):
    db("UPDATE users SET granted_tier=?, granted_until=NULL WHERE id=?", tier, u["id"])


def gift(u, n=1, kind="gift"):
    db("INSERT INTO points (id, user, kind, n, why, created, given) VALUES (?, ?, ?, ?, 'test', ?, ?)", uuid.uuid4().hex, u["id"], kind, n, int(time.time()), int(time.time()))


def has(u):
    b = run(points.balance(dbq(), u["id"]))
    return b.gift, b.bought


def draw(u, aware=True, key=None, **more):
    return client.post("/v1/render", json={**_render_body(), **more}, headers={**u["h"], **(KNOWS if aware else {}), **({"X-Request-Key": key} if key else {})})


def me(u, **h):
    return client.get("/v1/me", headers={**u["h"], **KNOWS, **h}).json()


def page(u):
    r = client.get("/v1/points", headers={**u["h"], **KNOWS})
    assert r.status_code == 200, r.text
    return r.json()


def put(u, key, value):
    r = client.post("/v1/sync", json={"since": 0, "items": [{"k": key, "v": value, "mtime": int(time.time() * 1000) + next(_later)}]}, headers=u["h"])
    assert r.status_code == 200, r.text


def outfit(u):
    r = client.post("/v1/recommend", json={"text": "bugün mutluyum", "style": "casual", "locale": "tr"}, headers=u["h"])
    assert r.status_code == 200, r.text


def settled(u, days=30):
    db("UPDATE users SET created=? WHERE id=?", int(time.time()) - days * DAY, u["id"])


# ---------------------------------------------------------------- spending
def test_a_gift_goes_first_and_only_with_a_yes(drawn):
    switch(on=True)
    u = person()
    gift(u), gift(u, 1, "bought")
    r = draw(u)
    assert (r.status_code, r.json()["detail"]) == (402, "POINTS_NEEDED") and has(u) == (1, 1) and not drawn["n"]
    assert draw(u, points=True).json()["points_left"] == 1 and has(u) == (0, 1)
    assert draw(u, points=True).status_code == 200 and has(u) == (0, 0)
    assert draw(u, points=True).json()["detail"] == "NO_POINTS"


def test_a_subscriber_s_month_comes_first(drawn, monkeypatch):
    switch(on=True)
    monkeypatch.setitem(NEW_LIMITS["premium"], "render_month", 1)
    u = person()
    plan(u, "premium"), gift(u)
    assert draw(u, points=True).status_code == 200 and has(u) == (1, 0)
    assert draw(u).json()["detail"] == "POINTS_NEEDED" and has(u) == (1, 0)
    assert draw(u, points=True).status_code == 200 and has(u) == (0, 0)


@pytest.mark.parametrize("kind", ["gift", "bought"])
def test_a_failed_image_gives_the_point_back_to_where_it_came_from(drawn, kind):
    switch(on=True)
    u = person()
    gift(u, 1, kind)
    before, drawn["fail"] = has(u), True
    assert draw(u, points=True).status_code == 502 and has(u) == before
    assert run(main.usage().used("all", "free_render_day")) == 0
    drawn["fail"] = False
    assert draw(u, points=True).status_code == 200 and has(u) == (0, 0)


def test_two_at_once_can_t_spend_the_same_point():
    u = person()
    gift(u)

    async def both():
        return await asyncio.gather(*(points.spend(dbq(), u["id"], "image") for _ in range(8)))
    assert sum(s is not None for s in run(both())) == 1 and has(u) == (0, 0)


def test_a_repeated_request_pays_once(drawn):
    switch(on=True)
    u = person()
    gift(u, 3)
    key = uuid.uuid4().hex
    assert draw(u, key=key, points=True).json() == draw(u, key=key, points=True).json()
    assert has(u) == (2, 0) and drawn["n"] == 1
    # the server lost the answer before the image was there: the same request goes on with the same point
    a = run(points.spend(dbq(), u["id"], "image", "k1"))
    assert run(points.spend(dbq(), u["id"], "image", "k1")) == a and has(u) == (1, 0)
    run(points.give_back(dbq(), a)), run(points.give_back(dbq(), a))
    assert has(u) == (2, 0)
    assert run(points.spend(dbq(), u["id"], "image", "k1")).id != a.id  # a key that was given back isn't a free image


def test_the_day_s_attempts_count_for_points_too(drawn, monkeypatch):
    switch(on=True)
    monkeypatch.setattr(main, "RENDER_ATTEMPTS_DAY", 1)
    u = person()
    gift(u, 2, "bought")
    assert draw(u, points=True).status_code == 200
    assert draw(u, points=True).json()["detail"] == "RENDER_DAILY_LIMIT" and has(u) == (0, 1)


def test_the_free_budget_stops_gifts_but_never_a_bought_point(drawn, monkeypatch):
    switch(on=True, budget=0)
    monkeypatch.setattr(main, "FREE_RENDERS_DAILY_BUDGET", 0)
    u = person()
    gift(u)
    assert draw(u, points=True).json()["detail"] == "FREE_RENDERS_PAUSED" and has(u) == (1, 0)
    gift(u, 1, "bought")
    assert draw(u, points=True).status_code == 200 and has(u) == (1, 0)


def test_a_try_on_uses_the_same_right(use):  # noqa: F811
    switch(on=True)
    use(Fal(*SHOTS[:2]), OK, OK)
    u = person()
    gift(u)
    ask = lambda **m: client.post("/v1/wardrobe/tryon", json={"pieces": [TOP, JEANS], "fit": "menswear", "locale": "tr", **m}, headers={**u["h"], **KNOWS})  # noqa: E731
    assert ask().json()["detail"] == "POINTS_NEEDED"
    r = ask(points=True)
    assert r.status_code == 200 and r.json()["points_left"] == 0 and r.json()["image_id"], r.text
    plan(u, "plus")
    assert ask().json()["remaining"] == 49 == me(u)["renders_left"]


# ---------------------------------------------------------------- studio photos
def shots(monkeypatch, result="data:image/png;base64,AA=="):
    async def product(*a, **k):
        return result, 0
    monkeypatch.setattr(main, "_product_on", lambda: True)
    monkeypatch.setattr(images, "product_photo", product)


def studio(u, **more):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (40, 40), "red").save(b, "JPEG")
    return client.post("/v1/wardrobe/product", headers={**u["h"], **KNOWS}, json={
        "image_b64": base64.b64encode(b.getvalue()).decode(), "type": "tshirt", "color_hex": "#FF0000", "color_name": "red", "details": "plain", **more})


def test_two_presents_then_a_point_brings_three(monkeypatch):
    switch(on=True)
    shots(monkeypatch)
    u = person()
    assert me(u)["studio_left"] == 2
    assert [studio(u).status_code for _ in range(3)] == [200, 200, 402]
    gift(u)
    r = studio(u, points=True)
    assert r.status_code == 200 and (r.json()["studio_left"], r.json()["points_left"]) == (2, 0), r.text
    assert studio(u).json()["studio_left"] == 1


def test_a_failed_studio_photo_keeps_the_three(monkeypatch):
    switch(on=True)
    shots(monkeypatch, None)
    u = person(proven=False)
    gift(u)
    assert studio(u, points=True).json()["product_failed"]
    assert run(points.balance(dbq(), u["id"])).studio == 3


# ---------------------------------------------------------------- purchases
def bought(rc, u, *txs, pid="sensea_points_10"):  # noqa: F811
    rc["subs"][u["id"]] = {"non_subscriptions": {pid: [{"id": f"rc-{t}", "store_transaction_id": t, "is_sandbox": False} for t in txs]}}


def load(u):
    return client.post("/v1/points/load", headers={**u["h"], **KNOWS}).json()


def hook(kind, u, tx, secret=SECRET, at=None, env="PRODUCTION", pid="sensea_points_10"):
    body = json.dumps({"event": {"type": kind, "app_user_id": u["id"], "product_id": pid, "transaction_id": tx, "environment": env}}).encode()
    at = at or int(time.time())
    sig = hmac.new(secret.encode(), f"{at}.".encode() + body, hashlib.sha256).hexdigest()
    return client.post("/v1/store/webhook", content=body, headers={"X-RevenueCat-Webhook-Signature": f"t={at},v1={sig}"}).status_code


@pytest.mark.parametrize("on", [True, False])
def test_a_purchase_is_added_once_also_with_points_off(rc, on):  # noqa: F811
    switch(on=on)
    u, tx = person(), uuid.uuid4().hex
    bought(rc, u, tx)
    assert load(u)["added"] == 10 and load(u)["added"] == 0 and hook("NON_RENEWING_PURCHASE", u, tx) == 200
    assert has(u) == (0, 10)
    other = person()
    bought(rc, other, tx)
    assert load(other)["added"] == 0  # the same payment for a second account


@pytest.mark.parametrize("spent", [0, 4])
def test_a_refund_takes_what_is_left_and_once(rc, spent):  # noqa: F811
    u, tx = person(), uuid.uuid4().hex
    bought(rc, u, tx)
    load(u)
    for _ in range(spent):
        run(points.spend(dbq(), u["id"], "image"))
    gift(u)
    assert hook("CANCELLATION", u, tx) == hook("CANCELLATION", u, tx) == 200
    assert has(u) == (1, 0) and load(u)["added"] == 0
    hook("REFUND_REVERSED", u, tx), hook("REFUND_REVERSED", u, tx)
    assert has(u) == (1, 10 - spent)


def test_a_refund_that_comes_before_the_purchase(rc):  # noqa: F811
    u, tx = person(), uuid.uuid4().hex
    bought(rc, u, tx)
    assert hook("CANCELLATION", u, tx) == 200 and load(u)["added"] == 0 and has(u) == (0, 0)
    hook("REFUND_REVERSED", u, tx)
    assert has(u) == (0, 10)


def test_a_notification_must_be_signed(rc, monkeypatch):  # noqa: F811
    u, tx = person(), uuid.uuid4().hex
    bought(rc, u, tx)
    load(u)
    assert hook("CANCELLATION", u, tx, secret="other") == 401 and hook("CANCELLATION", u, tx, at=int(time.time()) - 400) == 401
    assert client.post("/v1/store/webhook", json={}).status_code == 401
    monkeypatch.setattr(points_api, "WEBHOOK_SECRET", "")
    assert hook("CANCELLATION", u, tx, secret="") == 401
    monkeypatch.setattr(points_api, "WEBHOOK_SECRET", SECRET)
    assert hook("CANCELLATION", u, tx, env="SANDBOX") == 200 and has(u) == (0, 10)


def test_a_purchase_told_for_an_unknown_id_stays_free_for_its_owner(rc):  # noqa: F811
    u, tx = person(), uuid.uuid4().hex
    bought(rc, {"id": "$RCAnonymousID:1"}, tx), bought(rc, u, tx)
    assert hook("NON_RENEWING_PURCHASE", {"id": "$RCAnonymousID:1"}, tx) == 200
    assert load(u)["added"] == 10


def test_only_open_packs_are_offered():
    u = person()
    assert page(u)["packs"] == []
    switch(on=True)
    assert [p["id"] for p in page(u)["packs"]] == ["sensea_points_10", "sensea_points_50", "sensea_points_100"]
    switch(sell=False)
    assert page(u)["packs"] == []


# ---------------------------------------------------------------- old rights
def test_old_rights_move_once(drawn):
    u = person()
    counted(u, 1)
    run(main.usage().add_credits(f"u:{u['id']}", uuid.uuid4().hex, "sensea_products_30", 30))
    run(main.usage().spend_credit(f"u:{u['id']}")), run(main.usage().spend_credit(f"u:{u['id']}"))
    switch(on=True)

    async def twice():
        await asyncio.gather(*(points.move_old(dbq(), u["id"]) for _ in range(5)))
    run(twice()), run(twice())
    assert has(u) == (2, 10)  # 28 credits make ten points
    assert run(invites.images_left(dbq(), u["id"])) == 0 and run(main.usage().credits(f"u:{u['id']}")) == 0
    switch(on=False)
    m = me(u)
    assert (m["extra_images"], m["product_credits"], m["points"]) == (0, 0, 12)
    assert draw(u).status_code == 200 and draw(u).json()["detail"] == "POINTS_NEEDED"  # the week's own image first
    assert draw(u, points=True).status_code == 200 and has(u) == (1, 10)


def test_an_old_app_still_finds_its_extra_images(drawn):
    u = person()
    counted(u, 1)
    switch(on=True)
    assert client.get("/v1/me", headers=u["h"]).json()["extra_images"] == 2
    assert draw(u, aware=False).status_code == 200 and run(invites.images_left(dbq(), u["id"])) == 1


# ---------------------------------------------------------------- plans
def test_what_each_plan_has():
    switch(on=True)
    u = person()
    m = me(u)
    assert (m["points_on"], m["daily_limit"], m["outfits_limit"], m["renders_limit"], m["pieces_limit"]) == (True, 10, 100, 0, 15)
    plan(u, "premium")
    m = me(u)
    assert (m["outfits_limit"], m["renders_limit"], m["pieces_limit"], m["products_limit"]) == (None, 30, 50, 10)
    plan(u, "plus")
    m = me(u)
    assert (m["renders_limit"], m["pieces_limit"], m["products_limit"]) == (50, 400, 60)


def test_free_outfits_end_after_the_month_s_hundred(monkeypatch):
    switch(on=True)
    monkeypatch.setitem(NEW_LIMITS["free"], "recommend_month", 1)
    u = person()
    outfit(u)
    ask = lambda h: client.post("/v1/recommend", json={"text": "mutluyum", "style": "casual", "locale": "tr"}, headers={**u["h"], **h}).json()["detail"]  # noqa: E731
    assert ask(KNOWS) == "MONTHLY_LIMIT" and ask({}) == "DAILY_LIMIT" and me(u)["outfits_left"] == 0


def test_the_sixteenth_piece_is_refused_but_never_by_sync():
    switch(on=True)
    u = person()
    for n in range(15):
        put(u, f"w:{n}", {})
    room = lambda: client.get("/v1/wardrobe/room", headers=u["h"]).json()  # noqa: E731
    assert room() == {"pieces": 15, "limit": 15, "left": 0}
    tag = lambda: client.post("/v1/wardrobe/tag", json={"image_b64": "A" * 200, "remove_bg": True}, headers=u["h"])  # noqa: E731
    r = tag()
    assert (r.status_code, r.json()["detail"]) == (403, "WARDROBE_FULL") and run(main.usage().used(f"u:{u['id']}", "tag_month")) == 0
    for n in range(15, 20):  # a plan that ended, or another device: what is there stays
        put(u, f"w:{n}", {})
    assert room() == {"pieces": 20, "limit": 15, "left": 0}
    put(u, "w:3", None)
    plan(u, "premium")
    assert room() == {"pieces": 19, "limit": 50, "left": 31} and tag().status_code != 403


def test_the_wardrobe_is_open_to_all_but_cutting_out_isn_t():
    switch(on=True)
    u = person()
    r = client.post("/v1/wardrobe/cutout", json={"image_b64": "A" * 200}, headers=u["h"])
    assert r.json()["detail"] == "PREMIUM_REQUIRED"
    own = [{"id": "a", "slot": "top", "type": "tshirt", "name": "Tişört", "color_hex": "#FFFFFF"}, {"id": "b", "slot": "bottom", "type": "jeans", "name": "Kot", "color_hex": "#223355"}]
    r = client.post("/v1/recommend", json={"text": "", "style": "casual", "locale": "tr", "wardrobe": own, "own_only": True, "anyway": True}, headers=u["h"])
    assert r.status_code == 200 and {i["wardrobe_id"] for i in r.json()["outfits"][0]["items"]} == {"a", "b"}, r.text


def test_an_old_app_is_asked_to_update_instead_of_an_error(drawn):
    switch(on=True)
    u, net = person(), {"True-Client-IP": "85.1.2.3"}
    r = client.post("/v1/render", json=_render_body(), headers={**u["h"], **net})
    assert (r.status_code, r.json()["detail"]) == (503, "MAINTENANCE")
    s = client.get("/v1/status", headers=net).json()
    assert s["maintenance"] and "güncelle" in s["message"]["tr"]
    assert not client.get("/v1/status", headers={"True-Client-IP": "85.1.2.4"}).json()["maintenance"]
    assert not client.get("/v1/status", headers={**net, **KNOWS}).json()["maintenance"]
    main._old_apps.clear()
    assert not client.get("/v1/status", headers=net).json()["maintenance"]


def test_with_the_switch_off_everything_is_as_before(drawn):
    u = person()
    m = me(u)
    assert not m["points_on"] and m["renders_limit"] == LIMITS["free"]["render_week"] and m["daily_limit"] == LIMITS["free"]["recommend_day"] and m["pieces_limit"] is None
    assert draw(u).status_code == 200 and draw(u).json()["detail"] == "RENDER_LIMIT"
    for path, body in (("tag", {"image_b64": "A" * 200}), ("cutout", {"image_b64": "A" * 200})):
        assert client.post(f"/v1/wardrobe/{path}", json=body, headers={**u["h"], **KNOWS}).json()["detail"] == "PLUS_REQUIRED"
    outfit(u), put(u, "w:1", {}), put(u, "profile", {"fit": "menswear", "styleWeights": {"casual": 1}})
    p = page(u)
    assert not p["on"] and p["first_steps"] is p["task"] is None and p["packs"] == [] and has(u) == (0, 0)
    counted(u, 3)
    assert me(u)["tier"] == "premium" and me(u)["extra_images"] == 6  # the invite rewards from before


# ---------------------------------------------------------------- earning
def test_the_first_three_steps_bring_three_points_once(drawn):
    switch(on=True)
    u = person()
    assert [s["done"] for s in page(u)["first_steps"]["steps"]] == [False] * 3
    put(u, "profile", {"fit": "unisex", "styleWeights": None})
    assert has(u) == (0, 0)
    put(u, "profile", {"fit": "menswear", "styleWeights": {"casual": 1}})
    assert has(u) == (1, 0)
    outfit(u), put(u, "w:1", {})
    assert has(u) == (3, 0)
    put(u, "w:1", None), put(u, "w:2", {}), outfit(u)
    assert has(u) == (3, 0) and all(s["done"] and s["points"] == 1 for s in page(u)["first_steps"]["steps"])
    assert draw(u, points=True).status_code == 200 and has(u) == (2, 0)
    assert [(h["why"], h["n"]) for h in page(u)["history"]][0] == ("image", -1)


@pytest.mark.parametrize("profile, done", [
    ({"styles": ["casual"], "styleWeights": None}, False),  # what everybody starts with
    ({"styles": ["casual"], "styleWeights": None, "stylePicked": True}, True),
    ({"styles": ["minimal"], "styleWeights": None}, True),
    ({"styles": ["casual"], "styleWeights": {"casual": 1}}, True)])
def test_a_style_chosen_by_hand_completes_the_profile(profile, done):
    switch(on=True)
    u = person()
    put(u, "profile", {"fit": "womenswear", **profile})
    assert has(u) == (int(done), 0)


def test_the_app_hears_whether_points_are_on():
    assert client.get("/v1/status").json()["points"] is False
    switch(on=True)
    assert client.get("/v1/status").json()["points"] is True


def test_gifts_wait_until_the_address_is_confirmed():
    switch(on=True)
    u = person(proven=False)
    outfit(u)
    p = page(u)
    assert (p["total"], p["waiting"], p["proven"]) == (0, 1, False)
    db("UPDATE users SET email_verified=1 WHERE id=?", u["id"])
    assert page(u)["total"] == 1


def test_an_account_from_before_has_no_first_steps():
    switch(on=True)
    u = person()
    settled(u)
    p = page(u)
    assert p["first_steps"] is None and p["task"]["need"] == 1 and has(u) == (0, 0) and p["studio"] == 2
    outfit(u)  # the first one in thirty days: coming back has its own point
    assert has(u) == (1, 0) and page(u)["history"][0]["why"] == "task"


def test_opening_the_account_again_brings_nothing_a_second_time():
    switch(on=True)
    mail = f"{uuid.uuid4().hex}@gmail.com"
    u = person(email=mail)
    outfit(u), page(u)
    assert has(u) == (1, 0)
    delete(u)
    left = db("SELECT who, expires FROM gift_traces")
    assert left and all(r["who"].startswith("gone:") and abs(r["expires"] - time.time() - retention.GIFT_TRACE_DAYS * DAY) < 60 for r in left)
    assert not any(db(f"SELECT 1 AS n FROM {t} WHERE user=?", u["id"]) for t in ("points", "points_weeks", "points_people", "image_jobs"))
    again = person(email=mail.replace("@", "+x@"))  # opens without trouble
    outfit(again)
    p = page(again)
    assert (p["total"], p["waiting"], p["studio"]) == (0, 0, 0)
    db("UPDATE gift_traces SET expires=1")
    run(points.tick(dbq()))
    assert not db("SELECT * FROM gift_traces WHERE who LIKE 'gone:%'")


def test_the_cap_holds_rewards_back_and_says_so(drawn):
    switch(on=True)
    u = person()
    gift(u, 10)
    outfit(u)
    p = page(u)
    assert (p["gift"], p["waiting"], p["cap"]) == (10, 1, 10)
    draw(u, points=True)
    p = page(u)
    assert (p["gift"], p["waiting"]) == (10, 0)
    gift(u, 50, "bought")
    assert page(u)["total"] == 60


def test_an_invite_brings_each_side_a_point_and_ten_a_month():
    switch(on=True, budget=10_000)
    u = person()
    s = screen(u)
    assert s["points"] == 1 and s["goals"] == [{"need": 10, "tier": "premium", "days": 30}]
    friends = counted(u, 9)
    assert has(u) == (9, 0) and has(friends[0]) == (1, 0) and me(u)["tier"] == "free"
    counted(u, 2)
    assert has(u) == (10, 0) and page(u)["waiting"] == 0 and me(u)["tier"] == "premium"  # the eleventh brings nothing


def test_rewards_earned_before_stay():
    u = person()
    counted(u, 3)
    assert me(u)["tier"] == "premium"
    switch(on=True, budget=10_000)
    counted(u, 7)
    kinds = [r["id"].rsplit(":", 1)[1] for r in db("SELECT id FROM invite_rewards WHERE user=? AND kind<>'images' ORDER BY created, rowid", u["id"])]
    assert kinds == ["premium", "premium10"]


# ---------------------------------------------------------------- the weekly task
@pytest.fixture
def day(monkeypatch):
    now = ["2027-02-01"]
    monkeypatch.setattr(points, "today", lambda: now[0])

    def go(d):
        now[0] = d
    return go


def made(u):
    run(points.outfit_made(dbq(), u["id"]))


def regular(u):
    """Somebody who has been here for long and made an outfit last week."""
    db("UPDATE users SET created=? WHERE id=?", rules.starts("2026-11-01"), u["id"])
    db("INSERT INTO activity (ts, user, kind) VALUES (?, ?, 'recommend')", rules.starts("2027-01-30") + 100, f"u:{u['id']}")


def test_two_weeks_of_three_days_bring_a_point(day):
    switch(on=True)
    u = person()
    regular(u)
    t = page(u)["task"]
    assert (t["need"], t["days"], t["weeks"], t["done"], t["days_left"]) == (3, 0, 2, False, 7)
    for d in ("2027-02-01", "2027-02-01", "2027-02-02"):  # the same day counts once
        day(d), made(u)
    assert page(u)["task"]["days"] == 2
    day("2027-02-07"), made(u)
    assert page(u)["task"]["done"] and has(u) == (0, 0)
    for d in ("2027-02-08", "2027-02-10", "2027-02-11", "2027-02-12"):
        day(d), made(u)
    t = page(u)["task"]
    assert (t["done"], t["weeks"], t["days"]) == (True, 1, 3) and has(u) == (1, 0)
    run(points.settle_weeks(dbq(), u["id"])), run(points.settle_weeks(dbq(), u["id"]))
    assert has(u) == (1, 0)


def test_a_week_s_task_stays_as_shown(day):
    switch(on=True)
    u = person()
    regular(u)
    before = page(u)["task"]
    switch(budget=0)
    client.post("/v1/points/calm", json={"calm": True}, headers=u["h"])
    assert page(u)["task"] == before and page(u)["calm"]
    day("2027-02-15")
    assert page(u)["task"]["weeks"] == 0  # the next ones bring a badge


def test_the_brake_slows_gifts_and_nothing_that_is_paid(day, drawn):
    switch(on=True, budget=20, cost=2)
    giver = person()
    db("INSERT INTO points (id, user, kind, n, why, created, given) VALUES (?, ?, 'gift', 9, 'task', ?, 1)", uuid.uuid4().hex, giver["id"], rules.starts("2027-02-01") + 5)
    points._spent = None
    u = person()
    regular(u)
    assert page(u)["task"]["weeks"] == 0 and not me(u)["invite_offer"]
    new = person()
    first = page(new)["first_steps"]
    assert first["points"] == 1 and [s["points"] for s in first["steps"]] == [1, 1, 1]  # one in all, for whichever comes first
    outfit(new), put(new, "w:1", {})
    assert has(new) == (1, 0) and [s["points"] for s in page(new)["first_steps"]["steps"]] == [0, 1, 0]
    gift(u, 1, "bought")
    assert draw(u, points=True).status_code == 200 and page(u)["packs"]


# ---------------------------------------------------------------- the free redraw
def broken(u, iid, reason="broken"):
    return client.post("/v1/report", headers=u["h"], json={"target": "image", "reason": reason, "title": "x", "image_id": iid}).json()["redraw"]


def test_a_broken_image_is_drawn_again_for_free_once(drawn):
    switch(on=True)
    u = person()
    gift(u, 9, "bought")
    iid = draw(u, points=True).json()["image_id"]
    assert draw(u, redraw=iid).json()["detail"] == "NO_REDRAW"  # not reported
    assert not broken(u, iid, "other") and broken(u, iid)
    other = _render_body()["outfit"]
    other["items"][0]["color_hex"] = "#000000"
    assert draw(u, redraw=iid, outfit=other).status_code == 409  # another look isn't a redraw
    drawn["fail"] = True
    assert draw(u, redraw=iid).status_code == 502
    drawn["fail"] = False
    assert draw(u, redraw=iid).status_code == 200 and has(u) == (0, 8)
    assert draw(u, redraw=iid).status_code == 409 and not broken(u, iid)
    for n in range(3):
        iid = draw(u, points=True).json()["image_id"]
        broken(u, iid)
        assert draw(u, redraw=iid).status_code == (200 if n < 2 else 409)  # three a month


# ---------------------------------------------------------------- the rest
def test_the_admin_s_switch():
    p = panel()
    s = p.get("/admin/api/points").json()
    assert not s["on"] and (s["budget"], s["cost"], s["brake"]) == (500, 2, 0) and s["webhook"]
    assert p.post("/admin/api/points", json={"on": True, "sell": False, "open": ["sensea_points_500"]}).json()["sell"] is False
    c = run(points.config(dbq(), fresh=True))
    assert (c.on, c.sell, c.earn, c.open) == (True, False, True, ("sensea_points_500",))
    assert p.post("/admin/api/points", json={"open": ["x"]}).status_code == 422
    u = person()
    assert p.post("/admin/api/users/open", json={"id": u["id"]}).status_code == 200


def test_the_weekly_task_follows_the_panel():
    p = panel()
    assert p.post("/admin/api/points", json={"normal": 4, "hard": 3}).status_code == 422
    for bad in ({"normal": 0}, {"hard": 8}, {"weeks": 3}):
        assert p.post("/admin/api/points", json=bad).status_code == 422
    assert p.post("/admin/api/points", json={"on": True}).json()["normal"] == 3
    u, v = person(), person()
    settled(u), settled(v)
    for x in (u, v):  # somebody who was here lately, so not a week for coming back
        db("INSERT INTO activity (ts, user, kind) VALUES (?, ?, 'recommend')", int(time.time()) - 5 * DAY, f"u:{x['id']}")
    before = page(u)["task"]
    p.post("/admin/api/points", json={"normal": 2, "weeks": 1})
    assert page(u)["task"] == before  # a week that was shown stays
    after = page(v)
    assert before["need"] == 3 and after["task"]["need"] == 2 and after["calm_days"] == 2
    shown = p.get("/admin/api/points").json()["shown"]
    assert [(w["n"], w["done"]) for w in shown] == [(2, 0)]


def test_the_admin_gives_points_with_a_reason():
    p = panel()
    switch(on=True)
    u = person()
    give = lambda n, why="Hata için özür": p.post("/admin/api/users/points", json={"id": u["id"], "n": n, "reason": why})  # noqa: E731
    assert give(3, "").status_code == 422 and give(0).status_code == 422 and give(21).status_code == 422 and has(u) == (0, 0)
    assert p.post("/admin/api/users/points", json={"id": "nobody", "n": 1, "reason": "x y"}).status_code == 404
    assert give(8).json()["gift"] == 8
    assert give(4).json() == {"gift": 10, "bought": 0, "studio": 0, "waiting": 2}  # above ten it waits, like every gift
    assert p.post("/admin/api/users/open", json={"id": u["id"]}).json()["points"]["waiting"] == 2
    log = [x for x in p.get("/admin/api/audit").json()["audit"] if x["action"] == "points_give"]
    assert len(log) == 2 and log[0]["detail"] == "4 puan · Hata için özür"
    assert p.get("/admin/api/points").json()["spent"] == 24  # it is a gift: the month's budget counts it
    delete(u)
    log = [x for x in p.get("/admin/api/audit").json()["audit"] if x["action"] == "points_give"]
    assert {x["detail"] for x in log} == {""}


def test_the_month_s_table(drawn):
    p = panel()
    switch(on=True)
    u = person()
    gift(u, 2), gift(u, 5, "bought")
    assert draw(u, points=True).status_code == 200
    drawn["fail"] = True
    assert draw(u, points=True).status_code >= 500 and has(u) == (1, 5)  # given back: not spent, and not a new gift
    now = int(time.time())
    db("INSERT INTO credit_purchases (tx, user, product, n, ts) VALUES ('a', 'u:gone', 'sensea_points_50', 50, ?)", now)
    db("INSERT INTO credit_purchases (tx, user, product, n, ts) VALUES ('b', 'u:gone', 'sensea_products_30', 30, ?)", now)
    db("INSERT INTO points (id, user, kind, n, why, created, given) VALUES ('r', 'x', 'bought', -4, 'refund', ?, ?)", now, now)
    d = p.get("/admin/api/points").json()
    assert len(d["months"]) == 6 and d["months"][0] == {"month": points.today()[:7], "gifts": 2, "spent": 1, "spent_gifts": 1, "sold": 50, "refunded": 4}
    assert all(not m["spent"] for m in d["months"][1:]) and len({m["month"] for m in d["months"]}) == 6
    assert d["held"] == {"bought": 1, "gift": 1, "waiting": 0}


def test_drawings_redraws_and_the_second_model_are_counted_apart(use):  # noqa: F811
    wrong = _report("wrong_logo", "", "")

    def made(fal, *reports):
        tryon.made.set(got := [])
        use(fal, *reports)()
        return got
    assert made(Fal(SHOTS[0]), OK) == ["draw"]
    assert made(Fal(SHOTS[0], SHOTS[1]), wrong, OK) == ["draw", "redraw"]
    assert made(Fal(500, SHOTS[1]), OK) == ["fallback"]
    for made_, done in ((["draw"], True), (["draw", "redraw"], True), (["draw"], False), ([], True)):
        run(main._count_drawings(made_, done, "free"))
    d = run(admin_ops.image_cost(dbq()))
    assert (d["draw"], d["redraw"], d["fallback"], d["done"], d["failed"]) == (3, 1, 0, 2, 1)
    assert d["average"] == round((3 * 1.5 + 3.3) * admin_ops.USD_TRY / admin_ops.BASE_RATE / 2, 2)


def test_what_was_accepted_says_whether_the_pages_told_about_points():
    for on, mark in ((False, ""), (True, legal.POINTS_MARK)):
        switch(on=on)
        u = person()
        assert db("SELECT legal_v FROM users WHERE id=?", u["id"])[0]["legal_v"] == consent.TEXTS_VERSION + mark


def test_the_download_holds_the_points():
    switch(on=True)
    u = person()
    gift(u, 2, "bought"), page(u)
    way = client.post("/v1/account/export/pass", json={"password": PW}, headers=u["h"]).json()["pass"]
    z = zipfile.ZipFile(io.BytesIO(client.get("/v1/account/export", headers={**u["h"], "X-Export-Pass": way}).content))
    got = json.loads(z.read("account.json"))
    got = got.get("account", got)["points"]
    assert got["bought"] == 2 and got["studio_photos"] == 2 and got["movements"] and got["gift_hashes"]


def test_the_same_statements_run_on_d1(tmp_path, monkeypatch):
    """The live database joins waiting statements and takes its values as text."""
    d1 = FakeD1(tmp_path / "live.db")
    db_ = Usage(str(tmp_path / "unused.db"))
    db_.d1, db_._http, db_._ready = ("https://d1.test/query", "t"), httpx.AsyncClient(transport=httpx.MockTransport(d1)), False
    a = acc.Accounts(db_)
    monkeypatch.setattr(points, "today", lambda: "2027-02-01")

    async def go():
        await db_._ensure()
        await a._ensure()
        q, uid, now = a.q, "me", int(time.time())
        await q("INSERT INTO users (id, email, created, email_verified, ref_code) VALUES ('me', 'me@x.io', ?, 1, 'ME')", (now,))
        c = await points.configure(q, on=True)
        me_ = await a.user(uid)
        await q("INSERT INTO activity (ts, user, kind) VALUES (?, 'u:me', 'recommend')", (now,))
        assert [s["done"] for s in await points.steps(q, me_, c)] == [False, True, False]
        v = await points.view(q, me_)
        assert (v["gift"], v["studio"]) == (1, 2)
        assert await points.credit(q, uid, [("t1", "sensea_points_10")]) == 10 and await points.credit(q, uid, [("t1", "sensea_points_10")]) == 0
        s = await points.spend(q, uid, "image", "k")
        assert s.kind == "gift" and await points.spend(q, uid, "image", "k") == s
        await points.give_back(q, s)
        assert (await points.balance(q, uid)).total == 11
        await points.refund(q, "t1", "sensea_points_10")
        assert (await points.balance(q, uid)) == points.Balance(1, 0, 2, 0)
        await points.refund_reversed(q, uid, "t1", "sensea_points_10")
        assert (await points.balance(q, uid)).bought == 10
        assert (await points.take_studio(q, uid, False)).kind == "studio"
        await db_.add_credits("u:me", "old", "sensea_products_30", 30)
        await points.move_old(q, uid)
        await points.move_old(q, uid)
        assert (await points.balance(q, uid)).bought == 20 and await db_.credits("u:me") == 0 and not await db_.spend_credit("u:me")
        await q("UPDATE users SET created=? WHERE id='me'", (rules.starts("2026-11-01"),))
        me_ = await a.user(uid)
        assert (await points.view(q, me_))["task"]["need"] in (1, 3)
        await points.outfit_made(q, uid)
        assert (await points.view(q, me_))["task"]["days"] == 1
        iid = await points.note_image(q, uid, "look")
        assert await points.report_image(q, uid, iid) and await points.take_redraw(q, uid, iid, "look") and not await points.take_redraw(q, uid, iid, "look")
        await points.give(q, uid, 2)
        books = await points.panel(q)
        assert books["months"][0]["month"] == "2027-02" and books["held"]["bought"] == 20 and len(books["shown"]) == 1
        await points.for_export(q, uid)
        await points.tick(q)
        await points.leave(q, uid)
        assert await q("SELECT * FROM points") == [] and len(await q("SELECT * FROM gift_traces")) == 1
    run(go())
