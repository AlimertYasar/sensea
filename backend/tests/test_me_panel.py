"""What Profile's panel is told: what is left of what, when the plan renews or ends, and whether an invite still brings images."""
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app import invites, main
from app.entitlements import LIMITS, TRIAL_RENDERS, StorePlan
from tests.test_accounts import _auth, _register, client
from tests.test_admin import db, fresh, panel  # noqa: F401  (a fixture)
from tests.test_invites import pause
from tests.test_quota_rules import expire_cache, plus, rc  # noqa: F401  (a fixture)

NOW = datetime.now(timezone.utc).replace(microsecond=0)
SINCE, UNTIL = NOW - timedelta(days=10), NOW + timedelta(days=20)
AT = int(UNTIL.timestamp())
DATES = ("renews_at", "ends_at")


@pytest.fixture(autouse=True)
def own_switch(monkeypatch):
    monkeypatch.setattr(invites, "rewards", invites.Switch("invite_rewards"))


def person():
    _, r = _register()
    return r["user"]["id"], _auth(r["token"])


def me(h):
    r = client.get("/v1/me", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def dates(h):
    return tuple(me(h)[k] for k in DATES)


def store(monkeypatch, plan):
    async def resolve(user_id, dev_tier=None):
        return plan
    monkeypatch.setattr(main, "resolve_plan", resolve)


def paid(tier="premium", **more):
    return StorePlan(tier, SINCE, **{"until": UNTIL, "known": True, **more})


def test_free_says_its_daily_and_weekly_limits_and_no_date():
    _, h = person()
    m = me(h)
    assert (m["daily_left"], m["daily_limit"]) == (LIMITS["free"]["recommend_day"],) * 2
    assert (m["renders_left"], m["renders_limit"]) == (LIMITS["free"]["render_week"],) * 2
    assert m["products_limit"] is None and dates(h) == (None, None)


def test_paid_plans_say_their_monthly_limits_and_when_they_renew(monkeypatch):
    _, h = person()
    store(monkeypatch, paid())
    m = me(h)
    assert m["daily_limit"] is None and m["renders_limit"] == LIMITS["premium"]["render_month"] and m["products_limit"] is None
    assert dates(h) == (AT, None)
    store(monkeypatch, paid("plus"))
    m = me(h)
    assert m["renders_limit"] == LIMITS["plus"]["render_month"] and m["products_limit"] == LIMITS["plus"]["product_month"]


def test_a_trial_has_its_own_limit(monkeypatch):
    _, h = person()
    store(monkeypatch, paid(trial=True))
    assert me(h)["renders_limit"] == me(h)["renders_left"] == TRIAL_RENDERS


def test_a_cancelled_plan_ends_instead_of_renewing(rc):  # noqa: F811
    uid, h = person()
    end = UNTIL.strftime("%Y-%m-%dT%H:%M:%SZ")
    rc["subs"][uid] = plus(until=end)
    assert dates(h) == (AT, None)
    rc["subs"][uid] = plus(until=end, unsubscribe_detected_at="2026-12-30T00:00:00Z")
    expire_cache()
    assert dates(h) == (None, AT)
    rc["subs"][uid] = plus(until=end, store="promotional")  # given in RevenueCat: nobody pays for a next month
    expire_cache()
    assert dates(h) == (None, AT)


@pytest.mark.parametrize("plan", [
    paid(late=True), paid(known=False), paid(until=None), paid(until=NOW - timedelta(hours=1)), StorePlan("plus", None, until=UNTIL, known=True)],
    ids=["payment late", "only remembered", "no end", "just over", "test purchase"])
def test_no_date_when_it_is_not_certain(monkeypatch, plan):
    _, h = person()
    store(monkeypatch, plan)
    assert dates(h) == (None, None)


def test_a_gift_ends_on_its_day_and_one_without_an_end_says_nothing(monkeypatch):
    uid, h = person()
    db("UPDATE users SET granted_tier='plus', granted_until=? WHERE id=?", AT, uid)
    assert dates(h) == (None, AT)
    store(monkeypatch, paid("plus"))  # also paid in the store: it goes on after the gift
    assert dates(h) == (None, None)
    store(monkeypatch, StorePlan(known=True))
    db("UPDATE users SET granted_until=NULL WHERE id=?", uid)
    assert me(h)["tier"] == "plus" and dates(h) == (None, None)
    db("UPDATE users SET granted_tier=NULL, stripe_tier='plus', stripe_until=? WHERE id=?", AT, uid)
    assert me(h)["tier"] == "plus" and dates(h) == (None, None)


def test_an_earned_month_ends(monkeypatch):
    uid, h = person()
    db("INSERT INTO invite_rewards (id, user, kind, n, created, given, started, until) VALUES (?, ?, 'plus', 30, ?, ?, ?, ?)",
       f"{uid}:plus", uid, int(time.time()), int(time.time()), int(SINCE.timestamp()), AT)
    store(monkeypatch, paid("premium"))  # goes on underneath
    assert me(h)["tier"] == "plus" and dates(h) == (None, AT)


def test_extra_images_are_on_top_of_the_limit():
    uid, h = person()
    db("INSERT INTO invite_rewards (id, user, kind, n, created, given) VALUES (?, ?, 'images', 2, 1, 1)", f"{uid}:images:1", uid)
    m = me(h)
    assert m["renders_left"] == m["renders_limit"] + 2


def test_the_invite_is_on_offer_as_the_invite_screen_says(fresh):  # noqa: F811
    uid, h = person()
    def both():
        said = me(h)["invite_offer"], client.get("/v1/invite", headers=h).json()["offer"]
        assert said[0] == said[1]
        return said[0]
    assert both() is True
    pause(False)
    try:
        assert both() is False
    finally:
        pause(True)
    assert both() is True
    for n in range(invites.IMAGE_INVITES):
        db("INSERT INTO referrals (invitee, inviter, created, qualified, seq) VALUES (?, ?, 1, 1, ?)", uuid.uuid4().hex, uid, n + 1)
    assert both() is False


def test_asking_does_not_use_up_the_requests_people_make_by_hand(monkeypatch):
    _, h = person()
    h = {**h, "True-Client-IP": "7.7.7.7"}
    monkeypatch.setattr(main, "BURST_LIMIT", 5)
    monkeypatch.setattr(main, "IP_BURST_LIMIT", 5)
    monkeypatch.setattr(main, "SYNC_BURST_LIMIT", 20)
    assert [client.get("/v1/me", headers=h).status_code for _ in range(21)] == [200] * 20 + [429]  # its own ceiling
    body = {"text": "mutlu", "style": "casual", "fit": "menswear", "locale": "tr", "occasion": "everyday"}
    assert client.post("/v1/recommend", json=body, headers=h).status_code == 200
