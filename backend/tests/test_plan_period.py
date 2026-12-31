"""Monthly quotas follow the billing period, a store trial gets fewer images, and failed images have a daily ceiling."""
import asyncio
import time
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from tests.agreed import AGREED

from app import entitlements as ent
from app import main

client = TestClient(main.app)
OUTFIT = {"title": "t", "vibe": "v", "why": "w", "tip": "t", "items": [
    {"slot": "top", "type": "tshirt", "name": "Tee", "color_hex": "#FFFFFF", "color_name": "White"},
    {"slot": "bottom", "type": "jeans", "name": "Jeans", "color_hex": "#223355", "color_name": "Blue"},
    {"slot": "shoes", "type": "sneakers", "name": "Sneakers", "color_hex": "#EEEEEE", "color_name": "White"}]}


def _iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _account(monkeypatch, plan):
    """A signed-in account whose store plan is whatever `plan` holds at the time of the request."""
    r = client.post("/v1/auth/register", json={**AGREED, "email": f"p{time.time_ns()}@example.com",
                                               "password": "correct horse"}).json()

    async def resolve(user_id, dev_tier=None):
        return plan["v"]

    monkeypatch.setattr(main, "resolve_plan", resolve)
    return r["user"]["id"], {"Authorization": f"Bearer {r['token']}"}


def _draw(h):
    return client.post("/v1/render", json={"outfit": OUTFIT, "fit": "menswear"}, headers=h)


def _left(h):
    return client.get("/v1/me", headers=h).json()["renders_left"]


def test_images_renew_with_the_subscription_not_with_the_month(monkeypatch):
    now = datetime.now(timezone.utc)
    plan = {"v": ent.StorePlan("premium", now - timedelta(days=20))}
    _, h = _account(monkeypatch, plan)
    assert _draw(h).json()["remaining"] == 29 and _left(h) == 29

    class NextMonth(datetime):  # the calendar month turns, the billing period doesn't
        @classmethod
        def now(cls, tz=None):
            return now + timedelta(days=11)

    monkeypatch.setattr(ent, "datetime", NextMonth)
    assert _left(h) == 29
    plan["v"] = ent.StorePlan("premium", now + timedelta(days=11))  # renewed
    assert _left(h) == 30


def test_trial_has_ten_images_and_a_paid_period_starts_fresh(monkeypatch):
    now = datetime.now(timezone.utc)
    plan = {"v": ent.StorePlan("premium", now - timedelta(days=6), trial=True)}
    _, h = _account(monkeypatch, plan)
    monkeypatch.setattr(main, "BURST_LIMIT", 1000)
    assert [_draw(h).json()["remaining"] for _ in range(10)] == list(range(9, -1, -1))
    assert _draw(h).json()["detail"] == "RENDER_LIMIT"
    plan["v"] = ent.StorePlan("premium", now)
    assert _left(h) == 30


def test_failed_images_have_a_daily_ceiling(monkeypatch):
    uid, h = _account(monkeypatch, {"v": ent.StorePlan("premium", datetime.now(timezone.utc))})
    monkeypatch.setattr(main, "RENDER_ATTEMPTS_DAY", 2)

    async def broken(*a, **k):
        raise RuntimeError("no image")

    monkeypatch.setattr(main.images, "render", broken)
    assert [_draw(h).status_code for _ in range(2)] == [502, 502]
    r = _draw(h)
    assert r.status_code == 429 and r.json()["detail"] == "RENDER_DAILY_LIMIT"
    assert _left(h) == 30  # failed ones don't use up the plan


def test_a_used_up_plan_says_so_without_counting_an_attempt(monkeypatch):
    uid, h = _account(monkeypatch, {"v": ent.StorePlan("premium", datetime.now(timezone.utc))})
    monkeypatch.setitem(main.LIMITS["premium"], "render_month", 1)
    assert _draw(h).status_code == 200
    assert _draw(h).json()["detail"] == "RENDER_LIMIT"
    assert asyncio.run(main.usage().used(f"u:{uid}", "render_day")) == 1


def test_an_earned_month_is_one_period():
    now = time.time()
    day = 86400
    keys = {ent.granted_cycle(int(now + left * day)).key for left in (29.5, 15, 1)}
    assert len(keys) == 3  # three different end dates, three periods
    until = int(now + 45 * day)
    start = datetime.fromtimestamp(until - 60 * day, timezone.utc)
    assert ent.granted_cycle(until).key == start.strftime("%Y-%m-%dT%H:%M")
    assert ent.granted_cycle(None).key is None  # no end: calendar months


def test_long_periods_count_on_in_steps_of_thirty_days():
    now = datetime.now(timezone.utc)
    recent = now - timedelta(days=31)
    assert ent.store_cycle(ent.StorePlan("plus", recent)).key == recent.strftime("%Y-%m-%dT%H:%M")  # a 31-day month
    old = now - timedelta(days=100)
    assert ent.store_cycle(ent.StorePlan("plus", old)).key == (old + timedelta(days=90)).strftime("%Y-%m-%dT%H:%M")


def test_store_answer_gives_period_start_and_trial(monkeypatch):
    start = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(days=2)
    pid = "sensea_premium_monthly"
    sub = {"purchase_date": _iso(start), "period_type": "trial", "is_sandbox": False}
    body = {"subscriber": {"subscriptions": {pid: sub}, "entitlements": {"premium": {
        "expires_date": "2099-01-01T00:00:00Z", "product_identifier": pid, "purchase_date": _iso(start)}}}}

    class Client:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, headers=None):
            return type("R", (), {"status_code": 200, "json": lambda self: body})()

    monkeypatch.setattr(ent.httpx, "AsyncClient", Client)
    monkeypatch.setattr(ent, "RC_SECRET", "test")
    ask = lambda: asyncio.run(ent.resolve_plan(f"acct-{time.time_ns()}"))  # noqa: E731
    end = datetime(2099, 1, 1, tzinfo=timezone.utc)
    plan = ask()
    assert plan == ent.StorePlan("premium", start, True, until=end, known=True, sub=plan.sub) and plan.sub
    sub["period_type"] = "normal"
    assert ask().trial is False
    sub["is_sandbox"] = True
    assert ask().since is None
