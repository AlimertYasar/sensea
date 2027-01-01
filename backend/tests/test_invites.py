"""Invites: when one counts, what it brings, and what is left when somebody leaves. Headings B1-B10 follow the request for this work."""
import asyncio
import io
import json
import time
import uuid
import zipfile
from datetime import datetime, timedelta, timezone

import pytest

from app import main  # first: the other parts build on it
from app import accounts as acc
from app import admin_api, blocks, images, invites, retention
from app.entitlements import StorePlan, Usage
from tests.agreed import AGREED
from tests.test_accounts import _auth, _outfit, _render_body, client, fake_google  # noqa: F401  (a fixture)
from tests.test_admin import audit, db, fresh, panel  # noqa: F401  (a fixture)
from tests.test_d1 import FakeD1
from tests.test_tryon import TOP

DAY = 86400
PW = "correct horse"
FIRST, SECOND, THIRD = "2027-01-04", "2027-01-05", "2027-01-06"


@pytest.fixture(autouse=True)
def start(monkeypatch):
    """Keys and the device part as they could be on the server; no plan in the store."""
    monkeypatch.setattr(blocks, "KEY", "test-trace-key")
    monkeypatch.setattr(blocks, "DEVICE", True)
    monkeypatch.setattr(blocks, "_now", set())
    monkeypatch.setattr(blocks, "_stopped", {})
    monkeypatch.setattr(invites, "rewards", invites.Switch("invite_rewards"))
    monkeypatch.setattr(acc, "RESEND_KEY", "test")
    for table in ("referrals", "invite_rewards", "invite_traces", "extra_images", "block_traces", "retired_codes"):
        db(f"DELETE FROM {table}")


@pytest.fixture
def day(monkeypatch):
    """Which day it is for the invites."""
    now = [FIRST]
    monkeypatch.setattr(invites, "today", lambda: now[0])

    def go(d):
        now[0] = d
    return go


@pytest.fixture
def store(monkeypatch):
    """What the store says about each account."""
    plans = {}

    async def resolve(uid, dev_tier=None):
        return plans.get(uid, StorePlan(known=True))
    monkeypatch.setattr(main, "resolve_plan", resolve)
    return plans


def q(coro):
    return asyncio.run(coro)


def dbq():
    return main.accounts().q


def headers(device=None, net=None):
    return {**({"X-Device-Id": device} if device else {}), "True-Client-IP": net or f"85.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"}


def person(code=None, email=None, proven=True, device=None, net=None):
    """Somebody with an account. `proven`: their address is confirmed."""
    r = client.post("/v1/auth/register", headers=headers(device, net), json={
        **AGREED, "email": email or f"{uuid.uuid4().hex}@example.com", "password": PW, **({"invite": code} if code is not None else {})})
    assert r.status_code == 200, r.text
    r = r.json()
    if proven:
        db("UPDATE users SET email_verified=1 WHERE id=?", r["user"]["id"])
    return {"id": r["user"]["id"], "email": r["user"]["email"], "h": _auth(r["token"]), "token": r["token"], "user": r["user"]}


def screen(u, **h):
    r = client.get("/v1/invite", headers={**u["h"], **h})
    assert r.status_code == 200, r.text
    return r.json()


def outfits(u, days=2):
    """Outfits on that many days, up to now."""
    db("UPDATE referrals SET days=?, last_day='2026-01-01' WHERE invitee=?", days - 1, u["id"])
    q(invites.outfit_made(dbq(), u["id"]))


def counted(inviter, n):
    code = screen(inviter)["code"]
    out = []
    for _ in range(n):
        out.append(person(code))
        outfits(out[-1])
    return out


def extra(u):
    return client.get("/v1/me", headers=u["h"]).json()["extra_images"]


def tier(u):
    return client.get("/v1/me", headers=u["h"]).json()["tier"]


def rewards(u):
    return [(r["kind"], r["n"]) for r in db("SELECT kind, n FROM invite_rewards WHERE user=? AND given IS NOT NULL ORDER BY rowid", u["id"])]


def block(u, on=True):
    assert panel().post("/admin/api/block", json={"id": u["id"], "blocked": on}).status_code == 200


def delete(u):
    assert client.post("/v1/account/delete", headers=u["h"]).status_code == 204


def pause(on):
    assert panel().post("/admin/api/invites/switch", json={"on": on}).json() == {"on": on}


# ---------------------------------------------------------------- B1. the rewards
def test_both_get_two_images_for_each_of_the_first_ten():
    me = person()
    friends = counted(me, 11)
    assert extra(me) == 20 and [extra(f) for f in friends] == [2] * 10 + [0]
    s = screen(me)
    assert (s["qualified"], s["extra"], s["offer"]) == (11, 20, False)


def test_three_bring_premium_and_ten_bring_plus():
    me = person()
    counted(me, 2)
    assert tier(me) == "free" and screen(me)["next"] == {"tier": "premium", "need": 3}
    counted(me, 1)
    assert tier(me) == "premium" and screen(me)["next"] == {"tier": "plus", "need": 10}
    counted(me, 6)
    assert tier(me) == "premium"
    counted(me, 1)
    assert tier(me) == "plus" and screen(me)["next"] is None
    counted(me, 11)
    assert [k for k, _ in rewards(me) if k != "images"] == ["premium", "plus"]  # nothing at 20 any more


def test_the_amounts_come_from_the_environment():
    import os
    import subprocess
    import sys
    env = {**os.environ, "SENSEA_INVITE_IMAGES": "5", "SENSEA_INVITE_IMAGE_LIMIT": "4", "SENSEA_INVITE_DAYS": "7",
           "SENSEA_INVITE_PREMIUM_AT": "2", "SENSEA_INVITE_PLUS_AT": "6"}
    out = subprocess.run([sys.executable, "-c", "from app import invites as i, legal; print(i.IMAGES, i.IMAGE_INVITES, i.MONTH_DAYS, i.GOALS); print(legal.SAID['tr']['RULES'])"],
                         env=env, capture_output=True, text=True, check=True).stdout
    assert "5 4 7 {'premium': 2, 'plus': 6}" in out and "İlk 4 geçerli davette iki taraf da 5 ek görsel, 2 davette 7 gün Premium" in out


def test_no_promise_from_the_eleventh_on():
    me = person()
    code = screen(me)["code"]
    ask = lambda c: client.post("/v1/invite/check", json={"code": c}).json()  # noqa: E731
    assert ask(code.lower()) == {"valid": True, "images": 2, "invites": 10, "points": 0}
    counted(me, 10)
    assert ask(code) == {"valid": True, "images": 0, "invites": 10, "points": 0}


def test_an_extra_image_is_used_after_the_week_s_own_and_comes_back_if_drawing_fails(monkeypatch):
    me = person()
    counted(me, 1)
    draw = lambda: client.post("/v1/render", json=_render_body(), headers=me["h"])  # noqa: E731
    assert client.get("/v1/me", headers=me["h"]).json()["renders_left"] == 3
    r = draw().json()
    assert (r["remaining"], r["extra"]) == (0, 2) and extra(me) == 2  # the week's own went first

    async def broken(*a, **k):
        raise RuntimeError("no picture")
    real = images.render
    monkeypatch.setattr(main.images, "render", broken)
    assert draw().status_code == 502 and extra(me) == 2
    monkeypatch.setattr(main.images, "render", real)

    assert [draw().json()["extra"] for _ in range(2)] == [1, 0]
    assert draw().json()["detail"] == "RENDER_LIMIT" and extra(me) == 0


def test_two_requests_at_once_cannot_use_the_last_extra_image_twice():
    me = person()
    counted(me, 1)

    async def go():
        return await asyncio.gather(*(invites.spend_image(dbq(), me["id"]) for _ in range(6)))
    assert sorted(q(go())) == [False] * 4 + [True] * 2 and extra(me) == 0


def test_extra_images_work_on_the_model_too_and_come_back(monkeypatch):
    me = person()
    counted(me, 1)
    db("UPDATE users SET granted_tier='plus', granted_until=? WHERE id=?", int(time.time()) + 20 * DAY, me["id"])
    monkeypatch.setitem(main.LIMITS["plus"], "tryon_month", 1)
    body = {"pieces": [TOP], "fit": "menswear", "locale": "tr"}
    draw = lambda: client.post("/v1/wardrobe/tryon", json=body, headers=me["h"])  # noqa: E731
    assert client.get("/v1/me", headers=me["h"]).json()["tryons_left"] == 3
    first = draw()
    assert first.status_code == 200, first.text
    left = client.get("/v1/me", headers=me["h"]).json()
    assert extra(me) == 2 and draw().status_code == 200 and extra(me) == 1
    after = client.get("/v1/me", headers=me["h"]).json()
    assert after["renders_left"] == left["renders_left"] - 1  # only the earned one was used, not one of the month's as well

    async def nothing(*a, **k):
        raise RuntimeError("no picture")
    monkeypatch.setattr(images, "FAL_KEY", "test")
    monkeypatch.setattr(main.tryon, "try_on", nothing)
    assert draw().status_code == 502 and extra(me) == 1


def test_old_rewards_stay_and_ten_without_plus_get_it_once():
    old, twenty = person(), person()
    until = int(time.time()) + 9 * DAY
    db("UPDATE users SET granted_tier='premium', granted_until=?, ref_rewards='3' WHERE id=?", until, old["id"])
    db("UPDATE users SET granted_tier='plus', granted_until=?, ref_rewards='3,20' WHERE id=?", until, twenty["id"])
    for who, n in ((old, 12), (twenty, 21)):  # counted under the rules before
        for i in range(n):
            db("INSERT INTO referrals (invitee, inviter, created, qualified) VALUES (?, ?, 1, 1)", f"{who['id']}{i}", who["id"])
    for _ in range(2):
        q(invites.tick(dbq()))
    assert rewards(old) == [("plus", 30)] and rewards(twenty) == []
    assert tier(old) == "plus" and db("SELECT granted_tier, granted_until FROM users WHERE id=?", old["id"]) == [{"granted_tier": "premium", "granted_until": until}]
    assert extra(old) == 0  # no images for invites from before


# ---------------------------------------------------------------- B2. what counts
def test_it_takes_outfits_on_two_days(day):
    me = person()
    friend = person(screen(me)["code"])
    for _ in range(3):
        _outfit(friend["token"])
    f, = screen(me)["friends"]
    assert (f["counted"], f["why"]) == (False, "one") and extra(friend) == 0
    day(SECOND)
    _outfit(friend["token"])
    f, = screen(me)["friends"]
    assert (f["counted"], f["why"], f["images"]) == (True, None, 2) and extra(friend) == 2


def test_the_day_is_the_one_in_turkey(monkeypatch):
    class Late(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 1, 4, 22, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(invites, "datetime", Late)
    assert invites.today() == "2027-01-05"


def test_one_phone_counts_once():
    me = person()
    code = screen(me)["code"]
    one, two = person(code, device="phone-of-a-friend"), person(code, device="phone-of-a-friend")
    outfits(one)
    outfits(two)
    assert [f["why"] for f in screen(me)["friends"]] == ["no", None] and extra(two) == 0


def test_the_inviters_own_phone_and_inbox_do_not_count():
    me = person(email=f"ali.{uuid.uuid4().hex}@gmail.com", device="my-own-phone-1")
    code = screen(me)["code"]
    same_phone = person(code, device="my-own-phone-1")
    same_inbox = person(code, email=me["email"].replace("ali.", "ali").replace("@", "+2@"))
    later = person()  # opened the invite screen on a phone that signed in long ago
    code2 = screen(later, **{"X-Device-Id": "phone-seen-late"})["code"]
    third = person(code2, device="phone-seen-late")
    for f in (same_phone, same_inbox, third):
        outfits(f)
    assert screen(me)["qualified"] == 0 and screen(later)["qualified"] == 0


def test_two_people_cannot_invite_each_other():
    a = person()
    b = person(screen(a)["code"])
    r = client.post("/v1/invite/code", json={"code": screen(b)["code"]}, headers=a["h"])
    assert (r.status_code, r.json()["detail"]) == (409, "INVITE_GONE")


def test_one_a_day_from_the_same_network_and_the_rest_the_day_after(day):
    me, other = person(), person()
    code = screen(me)["code"]
    friends = [person(code, net="81.213.5.7") for _ in range(3)] + [person(screen(other)["code"], net="81.213.5.7")]
    for f in friends:
        outfits(f)
    assert screen(me)["qualified"] == 1 and screen(other)["qualified"] == 1  # per inviter: an innocent neighbour isn't touched
    assert [f["why"] for f in screen(me)["friends"]] == ["network", "network", None]
    q(invites.tick(dbq()))
    assert screen(me)["qualified"] == 1
    for d, n in ((SECOND, 2), (THIRD, 3)):
        day(d)
        q(invites.tick(dbq()))  # the server's clock: nobody has to open the app
        assert screen(me)["qualified"] == n
    assert [extra(f) for f in friends] == [2] * 4


def test_without_a_device_id_a_proof_is_needed(fake_google):
    me = person()
    code = screen(me)["code"]
    web, phone = person(code, proven=False), person(code, proven=False, device="some-phone-0001")
    g = client.post("/v1/auth/google", headers=headers(), json={**AGREED, "id_token": fake_google("g-inv", f"{uuid.uuid4().hex}@example.com"), "invite": code}).json()
    for f in (web, phone, g["user"]):
        outfits(f)
    s = screen(me)
    assert [f["why"] for f in s["friends"]] == [None, None, "email"] and s["qualified"] == 2


def test_an_address_confirmed_later_makes_it_count(monkeypatch):
    sent = []

    async def mail(email, code, text):
        sent.append((email, code, text[0]))
    monkeypatch.setattr(acc, "send_code_mail", mail)
    me = person()
    friend = person(screen(me)["code"], proven=False)
    assert friend["user"]["verify_email"] is True and person(proven=False)["user"]["verify_email"] is False
    outfits(friend)
    post = lambda **b: client.post("/v1/account/email", json=b, headers=friend["h"])  # noqa: E731
    assert post(locale="tr").status_code == 200 and sent[0][0] == friend["email"] and "doğrulama" in sent[0][2]
    assert post(code="x").json()["detail"] == "CODE_INVALID" and screen(me)["qualified"] == 0
    r = post(code=sent[0][1])
    assert r.json()["account"]["verify_email"] is False and screen(me)["qualified"] == 1 and extra(friend) == 2
    assert post(code=sent[0][1]).status_code == 400  # used up
    assert [post().status_code for _ in range(5)] == [200] * 4 + [429]


def test_five_wrong_codes_end_it_also_when_sent_together(monkeypatch):
    sent = []

    async def mail(email, code, text):
        sent.append(code)
    monkeypatch.setattr(acc, "send_code_mail", mail)
    friend = person(screen(person())["code"], proven=False)
    client.post("/v1/account/email", json={}, headers=friend["h"])
    for _ in range(5):
        client.post("/v1/account/email", json={"code": "nope"}, headers=friend["h"])
    assert client.post("/v1/account/email", json={"code": sent[0]}, headers=friend["h"]).status_code == 400


# ---------------------------------------------------------------- B3. people who have a plan
def paying(t, days=12):
    now = datetime.now(timezone.utc)
    return StorePlan(t, now - timedelta(days=30 - days), until=now + timedelta(days=days), known=True)


def used(u, kind="render_month"):
    return sum(r["n"] for r in db("SELECT n FROM usage WHERE user=? AND kind=?", f"u:{u['id']}", kind))


def test_a_premium_subscriber_gets_plus_at_once_and_returns_to_their_own_period(store):
    me = person()
    store[me["id"]] = paying("premium")
    counted(me, 3)
    assert tier(me) == "premium" and screen(me)["waiting"] == [{"tier": "premium", "for": "subscription"}]
    client.post("/v1/render", json=_render_body(), headers=me["h"])
    left = lambda: client.get("/v1/me", headers=me["h"]).json()["renders_left"] - extra(me)  # noqa: E731
    assert left() == 29
    counted(me, 7)
    assert tier(me) == "plus" and left() == 60
    client.post("/v1/render", json=_render_body(), headers=me["h"])
    assert left() == 59
    db("UPDATE invite_rewards SET until=? WHERE id=?", int(time.time()) - 1, f"{me['id']}:plus")
    assert tier(me) == "premium" and left() == 29  # their own period went on: nothing was refilled or lost
    assert screen(me)["waiting"] == [{"tier": "premium", "for": "subscription"}]
    del store[me["id"]]  # the subscription ended
    assert client.get("/v1/account", headers=me["h"]).status_code == 200
    assert tier(me) == "premium" and screen(me)["waiting"] == []


def test_a_plus_subscribers_months_wait_and_plus_comes_first(store):
    me = person()
    store[me["id"]] = paying("plus")
    counted(me, 10)
    assert {w["tier"] for w in screen(me)["waiting"]} == {"premium", "plus"}
    assert db("SELECT * FROM invite_rewards WHERE started IS NOT NULL") == []
    del store[me["id"]]
    assert tier(me) == "plus" and [w["tier"] for w in screen(me)["waiting"]] == ["premium"]
    assert screen(me)["waiting"][0]["for"] == "plan"
    db("UPDATE invite_rewards SET until=? WHERE id=?", int(time.time()) - 1, f"{me['id']}:plus")
    assert tier(me) == "premium"


def test_an_earned_premium_month_stops_while_plus_runs_and_keeps_its_images(store):
    me = person()
    counted(me, 3)
    assert tier(me) == "premium"
    client.post("/v1/render", json=_render_body(), headers=me["h"])
    was = db("SELECT started, until FROM invite_rewards WHERE id=?", f"{me['id']}:premium")[0]
    counted(me, 7)
    assert tier(me) == "plus"
    now = db("SELECT started, until FROM invite_rewards WHERE id=?", f"{me['id']}:premium")[0]
    assert now == {"started": was["started"], "until": was["until"] + 30 * DAY}  # what was left of it follows
    db("UPDATE invite_rewards SET until=? WHERE id=?", int(time.time()) - 1, f"{me['id']}:plus")
    me_ = client.get("/v1/me", headers=me["h"]).json()
    assert (me_["tier"], me_["renders_left"] - me_["extra_images"]) == ("premium", 29)  # not refilled


def test_the_month_doesnt_start_while_the_store_cannot_be_asked(store, monkeypatch):
    me = person()
    store[me["id"]] = paying("premium")
    counted(me, 3)
    monkeypatch.setattr(main.entitlements, "RC_SECRET", "k")
    store[me["id"]] = StorePlan()  # unreachable
    tier(me)
    assert db("SELECT * FROM invite_rewards WHERE started IS NOT NULL") == []


def test_an_endless_gift_plan_makes_the_month_wait(store):
    me = person()
    db("UPDATE users SET granted_tier='plus' WHERE id=?", me["id"])
    counted(me, 10)
    tier(me)
    assert {w["for"] for w in screen(me)["waiting"]} == {"plan"} and len(screen(me)["waiting"]) == 2


# ---------------------------------------------------------------- B4. never twice
def test_friends_who_finish_at_the_same_moment_give_each_reward_once():
    me = person()
    code = screen(me)["code"]
    friends = [person(code) for _ in range(12)]
    db("UPDATE referrals SET days=1, last_day='2026-01-01'")

    async def go():
        await asyncio.gather(*(invites.outfit_made(dbq(), f["id"]) for f in friends for _ in range(2)), invites.tick(dbq()))
    q(go())
    q(invites.tick(dbq()))
    got = rewards(me)
    assert sorted(got) == sorted([("images", 2)] * 10 + [("premium", 30), ("plus", 30)])
    assert sorted(r["seq"] for r in db("SELECT seq FROM referrals")) == list(range(1, 13))
    assert sorted(extra(f) for f in friends) == [0, 0] + [2] * 10


def test_the_same_phone_twice_at_the_same_moment_counts_once():
    me = person()
    code = screen(me)["code"]
    friends = [person(code, device="shared-phone-01") for _ in range(4)]
    db("UPDATE referrals SET days=1, last_day='2026-01-01'")

    async def go():
        await asyncio.gather(*(invites.outfit_made(dbq(), f["id"]) for f in friends))
    q(go())
    assert screen(me)["qualified"] == 1


def test_a_month_starts_once(store):
    me = person()
    counted(me, 3)

    async def go():
        waiting = [invites.Month("premium", None, None)]
        return await asyncio.gather(*(invites.start_month(dbq(), me["id"], waiting, 0) for _ in range(5)))
    assert sum(q(go())) == 1


def test_a_block_that_crosses_a_reward_lets_nothing_through():
    me = person()
    counted(me, 2)
    last = person(screen(me)["code"])
    db("UPDATE users SET blocked=1 WHERE id=?", me["id"])
    outfits(last)
    assert [k for k, _ in rewards(me)] == ["images", "images"]
    block(me)
    block(me, on=False)
    assert [k for k, _ in rewards(me)] == ["images", "images", "images", "premium"]
    block(me)
    block(me, on=False)
    assert len(rewards(me)) == 4


# ---------------------------------------------------------------- B5. entering a code
def test_a_forgotten_code_can_be_added_once_within_seven_days():
    me, friend = person(), person()
    code = screen(me)["code"]
    add = lambda c, u=friend: client.post("/v1/invite/code", json={"code": c}, headers=u["h"])  # noqa: E731
    assert screen(friend)["code_days"] == 7
    assert add(screen(friend)["code"]).json()["detail"] == "INVITE_OWN"
    assert add("NOSUCH").json()["detail"] == "INVITE_GONE"
    assert add(f" {code.lower()} ").status_code == 200 and screen(friend)["code_days"] == 0
    assert add(screen(person())["code"]).json()["detail"] == "INVITE_USED"
    late = person()
    db("UPDATE users SET created=created-? WHERE id=?", 6 * DAY + 60, late["id"])
    assert screen(late)["code_days"] == 1
    db("UPDATE users SET created=created-? WHERE id=?", DAY, late["id"])
    assert screen(late)["code_days"] == 0 and add(code, late).json()["detail"] == "INVITE_LATE"


def test_outfits_made_before_the_code_was_added_count():
    me, friend = person(), person()
    now = int(time.time())
    for ago in (0, 60, DAY):
        db("INSERT INTO activity (ts, user, kind) VALUES (?, ?, 'recommend')", now - ago, f"u:{friend['id']}")
    client.post("/v1/invite/code", json={"code": screen(me)["code"]}, headers=friend["h"])
    assert screen(me)["qualified"] == 1 and extra(friend) == 2


# ---------------------------------------------------------------- B6. codes that don't work
def test_every_dead_code_gets_the_same_answer_and_never_stops_a_sign_up():
    blocked, gone = person(), person()
    codes = [screen(blocked)["code"], screen(gone)["code"], "ZZZZZZ"]
    block(blocked)
    delete(gone)
    answers = {json.dumps(client.post("/v1/invite/check", json={"code": c}).json()) for c in codes}
    assert answers == {'{"valid": false, "images": 0, "invites": 10, "points": 0}'}
    for c in codes:
        friend = person(c)  # asserts that the account opened
        assert db("SELECT * FROM referrals WHERE invitee=?", friend["id"]) == []


def test_codes_cannot_be_searched_for(monkeypatch):
    monkeypatch.setattr(main, "CODE_TRIES", 3)
    ask = lambda: client.post("/v1/invite/check", json={"code": "ABCDEF"}, headers={"True-Client-IP": "81.213.6.77"}).status_code  # noqa: E731
    assert [ask() for _ in range(4)] == [200, 200, 200, 429]


# ---------------------------------------------------------------- B7. the inviter leaves
def test_a_deleted_inviters_code_is_dead_for_ever(monkeypatch):
    me = person()
    code = screen(me)["code"]
    friend = person(code)
    counted(me, 3)
    delete(me)
    assert not client.post("/v1/invite/check", json={"code": code}).json()["valid"]
    assert db("SELECT * FROM referrals WHERE inviter=?", me["id"]) == [] == db("SELECT * FROM users WHERE invited_by=?", me["id"])
    assert db("SELECT * FROM invite_rewards WHERE user=?", me["id"]) == [] == db("SELECT * FROM extra_images WHERE user=?", me["id"])
    assert db("SELECT * FROM retired_codes") == [{"code": code}]
    # never given to anyone again, even if the dice say so
    dice, real = iter(code + "QQQQQQ"), acc.secrets.choice
    monkeypatch.setattr(acc.secrets, "choice", lambda a: next(dice, None) or real(a))
    assert screen(friend)["code"] == "QQQQQQ"
    # the same person again: nothing comes back
    again = person(email=me["email"])
    s = screen(again)
    assert (s["invited"], s["extra"], s["waiting"]) == (0, 0, []) and tier(again) == "free"


# ---------------------------------------------------------------- B8. somebody is deleted or blocked in between
@pytest.mark.parametrize("how", [delete, block])
def test_a_friend_who_joined_before_still_gets_their_images(how):
    me = person()
    friend = person(screen(me)["code"])
    how(me)
    outfits(friend)
    assert extra(friend) == 2
    assert rewards(me) == []


def test_the_limit_of_ten_holds_after_the_inviter_left():
    me = person()
    code = screen(me)["code"]
    late = [person(code) for _ in range(2)]
    counted(me, 9)
    delete(me)
    for f in late:
        outfits(f)
    assert [extra(f) for f in late] == [2, 0]


def test_a_blocked_friend_doesnt_count_and_counts_again_afterwards():
    me = person()
    friends = [person(screen(me)["code"]) for _ in range(3)]
    for f in friends[:2]:
        outfits(f)
    block(friends[2])
    db("UPDATE referrals SET days=2 WHERE invitee=?", friends[2]["id"])
    q(invites.tick(dbq()))
    s = screen(me)
    assert s["qualified"] == 2 and s["friends"][0]["why"] == "no" and tier(me) == "free"
    block(friends[2], on=False)
    q(invites.tick(dbq()))
    assert screen(me)["qualified"] == 3 and tier(me) == "premium"
    block(friends[0])  # what was given is not taken back
    assert screen(me)["qualified"] == 2 and tier(me) == "premium" and extra(me) == 6


def test_a_friend_blocked_before_the_months_were_given_holds_them_back():
    me = person()
    counted(me, 2)
    pause(False)
    last, = counted(me, 1)
    block(last)
    pause(True)
    assert rewards(me) == [("images", 2)] * 2 and tier(me) == "free"
    block(last, on=False)
    assert tier(me) == "premium"


# ---------------------------------------------------------------- B9. the screen
def test_the_screen_never_tells_who_a_friend_is():
    me = person()
    friend, = counted(me, 1)
    text = json.dumps(screen(me))
    for secret in (friend["id"], friend["email"], "calm", "@"):
        assert secret not in text
    assert set(screen(me)["friends"][0]) == {"n", "at", "counted", "why", "images", "points"}


def test_an_old_app_gets_the_fields_it_knows():
    me = person()
    client.headers.pop("X-Device-Id", None)
    s = screen(me)
    assert {"code", "link", "invited", "qualified", "goals"} <= set(s) and s["goals"] == [
        {"need": 3, "tier": "premium", "days": 30}, {"need": 10, "tier": "plus", "days": 30}]
    assert s["link"].endswith(f"/?ref={s['code']}")


# ---------------------------------------------------------------- B10. the admin
def test_pausing_stops_new_promises_and_keeps_what_was_earned():
    me = person()
    code = screen(me)["code"]
    before, _ = person(code), counted(me, 2)
    pause(False)
    assert client.post("/v1/invite/check", json={"code": code}).json() == {"valid": True, "images": 0, "invites": 10, "points": 0}
    during = person(code)
    s = screen(me)
    assert s["paused"] and not s["offer"] and s["extra"] == 4  # kept
    for f in (before, during):
        outfits(f)
    assert screen(me)["qualified"] == 4 and tier(me) == "free" and extra(before) == 0  # counted, nothing given
    assert client.post("/v1/render", json=_render_body(), headers=me["h"]).status_code == 200
    pause(True)
    assert tier(me) == "premium" and extra(before) == 2 and extra(during) == 0 and extra(me) == 6  # the promise made before is kept
    assert [a for a, _ in audit() if a != "login"] == ["invites_off", "invites_on"]


def test_the_admin_sees_this_months_rewards_and_their_cost():
    me = person()
    counted(me, 3)
    person(screen(me)["code"])
    i = panel().get("/admin/api/stats").json()["invites"]
    assert (i["total"], i["qualified"], i["pending"], i["images"], i["premium"], i["plus"], i["on"]) == (4, 3, 1, 12, 1, 0, True)
    assert i["cost"] == pytest.approx(42 * 1.5, rel=.1) and me["email"] not in json.dumps(i)
    db("UPDATE invite_rewards SET given=given-?", 40 * DAY)
    assert panel().get("/admin/api/stats").json()["invites"]["images"] == 0


# ---------------------------------------------------------------- what is kept, for how long, and the device setting
def test_traces_end_by_themselves_after_ninety_days(monkeypatch):
    me = person()
    friend = person(screen(me)["code"], device="phone-that-ends-1")
    outfits(friend)
    rows = db("SELECT kind, expires FROM invite_traces WHERE who=?", friend["id"])
    assert {r["kind"] for r in rows} == {"email", "device"}
    assert all(abs(r["expires"] - time.time() - retention.INVITE_TRACE_DAYS * DAY) < 60 for r in rows)
    db("UPDATE invite_traces SET expires=?", int(time.time()) - 1)
    db("UPDATE referrals SET created=created-?", 90 * DAY + 60)
    q(invites.tick(dbq()))
    assert db("SELECT * FROM invite_traces") == [] and db("SELECT net FROM referrals") == [{"net": None}]
    assert screen(me)["qualified"] == 1  # the invite itself stays


def test_nothing_raw_is_stored():
    me = person()
    person(screen(me)["code"], device="raw-device-id-01", net="81.213.5.99")
    everything = json.dumps([db(f"SELECT * FROM {t}") for t in ("invite_traces", "referrals", "activity")])
    assert "raw-device-id-01" not in everything and "81.213.5.99" not in everything
    assert "@" not in json.dumps(db("SELECT * FROM invite_traces"))


def test_a_friend_who_left_cannot_be_counted_again():
    me = person()
    code = screen(me)["code"]
    friend = person(code)
    outfits(friend)
    delete(friend)
    assert friend["id"] not in json.dumps([db("SELECT * FROM referrals"), db("SELECT * FROM invite_traces")])
    back = person(code, email=friend["email"])
    outfits(back)
    assert screen(me)["qualified"] == 1 and extra(back) == 0


def test_with_the_device_setting_off_everything_works(monkeypatch):
    me = person()
    code = screen(me)["code"]
    person(code, device="phone-before-off")
    monkeypatch.setattr(blocks, "DEVICE", False)
    q(invites.drop_devices(dbq()))
    assert db("SELECT * FROM invite_traces WHERE kind='device'") == []
    a, b = person(code, device="phone-0000001"), person(code, proven=False, device="phone-0000002")
    assert client.post("/v1/auth/login", json={"email": a["email"], "password": PW}, headers=headers("phone-0000001")).status_code == 200
    for f in (a, b):
        outfits(f)
    assert [f["why"] for f in screen(me)["friends"]][:2] == ["email", None]  # only a proof counts now
    assert db("SELECT * FROM invite_traces WHERE kind='device'") == []


def test_without_the_key_invites_still_work(monkeypatch):
    monkeypatch.setattr(blocks, "KEY", "")
    me = person()
    counted(me, 1)
    assert screen(me)["qualified"] == 1 and db("SELECT * FROM invite_traces") == []


def test_the_data_download_holds_the_invites():
    me = person()
    counted(me, 1)
    way = client.post("/v1/account/export/pass", json={"password": PW}, headers=me["h"]).json()["pass"]
    z = zipfile.ZipFile(io.BytesIO(client.get("/v1/account/export", headers={**me["h"], "X-Export-Pass": way}).content))
    got = json.loads(z.read("account.json"))
    got = got.get("account", got)["invites"]
    assert got["code"] == screen(me)["code"] and got["extra_images_left"] == 2 and len(got["sent"]) == 1 and "invitee" not in got["sent"][0]


def test_the_clock_runs_it_every_hour(monkeypatch):
    calls = []

    async def tick(_q):
        calls.append(1)

    async def once(_s):
        if len(calls) >= 1:
            raise asyncio.CancelledError
    monkeypatch.setattr(admin_api.invites, "tick", tick)
    monkeypatch.setattr(admin_api.asyncio, "sleep", once)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(admin_api.clock())
        asyncio.run(admin_api.clock())
    assert calls


def test_the_same_statements_run_on_d1(tmp_path, monkeypatch):
    """The live database joins waiting statements and takes its values as text."""
    import httpx
    d1 = FakeD1(tmp_path / "live.db")
    u = Usage(str(tmp_path / "unused.db"))
    u.d1, u._http, u._ready = ("https://d1.test/query", "t"), httpx.AsyncClient(transport=httpx.MockTransport(d1)), False
    a = acc.Accounts(u)

    async def go():
        await u._ensure()
        await a._ensure()
        for i in ("me", "f1", "f2", "f3"):
            await a.q("INSERT INTO users (id, email, created, email_verified, ref_code) VALUES (?, ?, ?, 1, ?)", (i, f"{i}@x.io", int(time.time()), i.upper()))
        for i in ("f1", "f2", "f3"):
            assert await invites.attach(a.q, await a.user(i), "ME", f"net{i}", None) is None
            await a.q("UPDATE referrals SET days=1, last_day='2026-01-01' WHERE invitee=?", (i,))
        await asyncio.gather(*(invites.outfit_made(a.q, i) for i in ("f1", "f2", "f3")))
        await invites.tick(a.q)
        me = await a.user("me")
        assert [m.tier for m in invites.months(me)] == ["premium"]
        assert await invites.start_month(a.q, "me", invites.months(me), 0) and a.server_plan(await a.user("me")).tier == "premium"
        until = a.server_plan(await a.user("me")).until
        assert abs(until - time.time() - 30 * DAY) < 60
        assert await invites.images_left(a.q, "me") == 6 and await invites.spend_image(a.q, "me") and await invites.images_left(a.q, "me") == 5
        assert (await invites.view(a.q, await a.user("me"), False))["qualified"] == 3
    asyncio.run(go())


def test_a_request_running_while_the_account_is_blocked_uses_no_extra_image():
    me = person()
    counted(me, 1)
    blocks.stop(me["id"])
    assert q(invites.spend_image(dbq(), me["id"])) is False
    blocks.resume(me["id"])
    assert extra(me) == 2


def test_a_deleted_inviters_rows_go_once_nobody_needs_them():
    me = person()
    code = screen(me)["code"]
    waiting = person(code)
    counted(me, 1)
    delete(me)
    db("UPDATE referrals SET counted_at=counted_at-?", 90 * DAY + 60)
    q(invites.tick(dbq()))
    assert len(db("SELECT * FROM referrals")) == 2  # one friend can still earn their own images
    outfits(waiting)
    db("UPDATE referrals SET counted_at=?", int(time.time()) - 90 * DAY - 60)
    q(invites.tick(dbq()))
    assert db("SELECT * FROM referrals") == []
