"""Monthly rights, packs and plans: what one payment brings, and what happens while the store or the database has trouble."""
import asyncio
import time
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app import entitlements as ent
from app import main
from tests.test_accounts import _auth, _register, client
from tests.test_plan_period import OUTFIT, _iso

PID = "sensea_plus_monthly"


@pytest.fixture
def rc(monkeypatch):
    """A pretend RevenueCat: `state["reply"]` is what it answers, `asked` the addresses the server called."""
    state = {"status": 200, "subs": {}, "asked": []}

    class Client:
        def __init__(self, *a, **k): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False

        async def get(self, url, headers=None):
            state["asked"].append(url)
            body = {"subscriber": state["subs"].get(url.rsplit("/", 1)[1], {})}
            return httpx.Response(state["status"], json=body)

    monkeypatch.setattr(ent, "RC_SECRET", "test")
    monkeypatch.setattr(ent.httpx, "AsyncClient", Client)
    monkeypatch.setattr(ent, "_cache", {})
    return state


def plus(start=None, until="2099-01-01T00:00:00Z", **sub):
    start = _iso(start or datetime.now(timezone.utc) - timedelta(days=2))
    return {"subscriptions": {PID: {"purchase_date": start, "period_type": "normal", "is_sandbox": False, "store": "app_store",
                                    "store_transaction_id": uuid.uuid4().hex, **sub}},
            "entitlements": {"plus": {"expires_date": until, "product_identifier": PID, "purchase_date": start}}}


def person():
    _, r = _register()
    return r["user"]["id"], _auth(r["token"])


def me(h):
    return client.get("/v1/me", headers=h).json()


def expire_cache():
    for k, (at, plan) in list(ent._cache.items()):
        ent._cache[k] = (at - 3600, plan)


def together(n, path, body, h):
    """The real AsyncClient is patched in some tests; this one is made before that."""
    async def go():
        async with REAL(transport=httpx.ASGITransport(main.app), base_url="http://t", headers=h) as c:
            return await asyncio.gather(*(c.post(path, json=body) for _ in range(n)))
    return [r.status_code for r in asyncio.run(go())]


REAL = httpx.AsyncClient


# ---------------------------------------------------------------- trouble
@pytest.mark.parametrize("status", [429, 500, 503])
def test_a_paying_user_keeps_the_plan_while_revenuecat_has_trouble(rc, status):
    uid, h = person()
    rc["subs"][uid] = plus()
    assert me(h)["tier"] == "plus"
    expire_cache()  # five minutes later
    rc["status"] = status
    assert me(h)["tier"] == "plus"


def test_also_right_after_the_server_restarted(rc):
    """The database remembers the store plan (users.store_tier), but it isn't asked."""
    uid, h = person()
    rc["subs"][uid] = plus(until=_iso(datetime.now(timezone.utc) + timedelta(days=20)))
    assert me(h)["tier"] == "plus"
    ent._cache.clear()
    rc["status"] = 503
    assert me(h)["tier"] == "plus"


def test_a_bought_pack_is_not_lost_when_the_second_write_fails(monkeypatch):
    uid, h = person()
    tx = uuid.uuid4().hex

    async def bought(_):
        return [(tx, "sensea_products_30")]
    monkeypatch.setattr(main, "rc_pack_purchases", bought)
    real, failed = main.usage()._q, []

    async def shaky(sql, params=(), alone=False):
        if "INSERT INTO product_credits" in sql and not failed:
            failed.append(1)
            raise RuntimeError("database busy")
        return await real(sql, params, alone)
    monkeypatch.setattr(main.usage(), "_q", shaky)
    p = {**h, "X-Dev-Tier": "plus"}
    try:
        client.post("/v1/wardrobe/credits", headers=p)
    except RuntimeError:
        pass
    assert failed
    client.post("/v1/wardrobe/credits", headers=p)  # the app asks again whenever the wardrobe opens
    assert asyncio.run(main.usage().credits(f"u:{uid}")) == 30


def test_one_subscription_gives_one_monthly_quota_when_it_moves_to_another_account(rc, monkeypatch):
    """RevenueCat's default setting moves a restored subscription to the account that restores it."""
    monkeypatch.setitem(ent.LIMITS["plus"], "render_month", 2)
    a, ha = person()
    b, hb = person()
    sub = plus()
    draw = lambda h: client.post("/v1/render", json={"outfit": OUTFIT, "fit": "menswear"}, headers=h).status_code  # noqa: E731
    rc["subs"][a] = sub
    assert [draw(ha), draw(ha), draw(ha)] == [200, 200, 429]
    rc["subs"] = {b: sub}  # "restore purchases" on the second account
    assert draw(hb) == 429


def test_a_plan_in_the_stores_extra_days_goes_on_without_new_images(rc):
    """The payment failed and the store keeps the subscription open while it tries again (day 33 of a paid month)."""
    start = datetime.now(timezone.utc) - timedelta(days=33)
    ago, ahead = (_iso(datetime.now(timezone.utc) + timedelta(days=d)) for d in (-2, 5))
    late = plus(start, until=ago, billing_issues_detected_at=ago)
    late["entitlements"]["plus"]["grace_period_expires_date"] = ahead
    moved = plus(start, until=ahead, billing_issues_detected_at=ago)  # the store moved the end date itself
    for n, sub in enumerate((late, moved)):
        rc["subs"][f"late-{n}"] = sub
        plan = asyncio.run(ent.resolve_plan(f"late-{n}"))
        assert plan.tier == "plus" and ent.store_cycle(plan).key == start.strftime("%Y-%m-%dT%H:%M")
    late["entitlements"]["plus"]["grace_period_expires_date"] = ago  # the extra days are over too
    ent._cache.clear()
    assert asyncio.run(ent.resolve_plan("late-0")).tier == "free"


def test_test_purchases_bring_one_pack_however_many_there_are(rc):
    uid, h = person()
    test = lambda: {"id": uuid.uuid4().hex, "is_sandbox": True}  # noqa: E731
    rc["subs"][uid] = {**plus(), "non_subscriptions": {"sensea_products_100": [test(), test(), test()]}}
    assert [client.post("/v1/wardrobe/credits", headers=h).json()["added"] for _ in range(2)] == [100, 0]
    rc["subs"][uid]["non_subscriptions"]["sensea_products_100"].append({"id": uuid.uuid4().hex, "is_sandbox": False})
    assert client.post("/v1/wardrobe/credits", headers=h).json()["credits"] == 200


def test_a_balance_from_before_keeps_what_was_used_and_takes_new_packs(tmp_path):
    from app.entitlements import Usage
    u = Usage(str(tmp_path / "old.db"))
    u._db.execute("INSERT INTO credit_purchases VALUES ('old', 'u:a', 'sensea_products_30', 30, 1)")
    u._db.execute("INSERT INTO product_credits (user, n) VALUES ('u:a', 12)")

    async def go():
        assert await u.add_credits("u:a", "new", "sensea_products_30", 30)
        await u.settle_credits("u:a")
        return await u.credits("u:a")
    assert asyncio.run(go()) == 42


def test_the_kept_plan_counts_in_the_same_month_and_ends(rc, monkeypatch):
    uid, h = person()
    rc["subs"][uid] = plus(until=_iso(datetime.now(timezone.utc) + timedelta(days=20)))
    assert client.post("/v1/render", json={"outfit": OUTFIT, "fit": "menswear"}, headers=h).json()["remaining"] == 59
    ent._cache.clear()
    rc["status"] = 503
    assert me(h)["renders_left"] == 59
    asyncio.run(main.accounts().q("UPDATE users SET store_until=? WHERE id=?", (int(time.time()) - 3 * 86400, uid)))
    ent._cache.clear()
    assert me(h)["tier"] == "free"


# ---------------------------------------------------------------- races, months of different lengths, packs
def _limits(monkeypatch, tier, **kw):
    for k, v in kw.items():
        monkeypatch.setitem(ent.LIMITS[tier], k, v)


def test_images_asked_for_at_once_never_pass_the_limit(monkeypatch):
    _limits(monkeypatch, "plus", render_month=5)
    monkeypatch.setattr(main, "BURST_LIMIT", 1000)
    _, h = person()
    codes = together(20, "/v1/render", {"outfit": OUTFIT, "fit": "menswear"}, {**h, "X-Dev-Tier": "plus"})
    assert codes.count(200) == 5 and codes.count(429) == 15


def test_free_images_asked_for_at_once_never_pass_the_week(monkeypatch):
    _, h = person()
    codes = together(10, "/v1/render", {"outfit": OUTFIT, "fit": "menswear"}, {**h, "True-Client-IP": f"9.9.{uuid.uuid4().int % 200}.7"})
    assert codes.count(200) == 1


def test_outfits_asked_for_at_once_never_pass_the_day(monkeypatch):
    _limits(monkeypatch, "free", recommend_day=3)
    _, h = person()
    assert together(12, "/v1/recommend", {"text": "bugün mutluyum"}, h).count(200) == 3


def test_a_guest_pressing_ten_times_at_once_gets_one_outfit():
    h = {"X-Install-Id": uuid.uuid4().hex, "True-Client-IP": f"8.8.{uuid.uuid4().int % 200}.{uuid.uuid4().int % 200}", main.consent.GUEST_HEADER: main.consent.AI_VERSION}
    assert together(10, "/v1/trial", {"text": "bugün mutluyum"}, h).count(200) == 1


def test_product_shots_taken_at_once_never_pass_the_month_and_the_pack(monkeypatch):
    _limits(monkeypatch, "plus", product_month=3, product_try_month=6, product_day=100)
    who = f"u:{uuid.uuid4().hex}"
    asyncio.run(main.usage().add_credits(who, uuid.uuid4().hex, "sensea_products_30", 2))

    async def go():
        return await asyncio.gather(*(main._take_product(who, "plus") for _ in range(20)))
    got = asyncio.run(go())
    assert (got.count("month"), got.count("credit"), got.count("limit")) == (3, 2, 15)
    assert asyncio.run(main.usage().credits(who)) == 0


def test_one_purchase_reported_by_many_requests_and_two_accounts_is_credited_once(monkeypatch):
    tx = uuid.uuid4().hex

    async def bought(_):
        return [(tx, "sensea_products_30")]
    monkeypatch.setattr(main, "rc_pack_purchases", bought)
    a, ha = person()
    b, hb = person()
    together(8, "/v1/wardrobe/credits", {}, {**ha, "X-Dev-Tier": "plus"})
    together(3, "/v1/wardrobe/credits", {}, {**hb, "X-Dev-Tier": "plus"})
    assert [asyncio.run(main.usage().credits(f"u:{u}")) for u in (a, b)] == [30, 0]


@pytest.mark.parametrize("bought,ends", [("2027-01-31", "2027-02-28"), ("2028-01-31", "2028-02-29"), ("2027-03-31", "2027-04-30"),
                                         ("2027-04-30", "2027-05-30"), ("2027-12-31", "2028-01-31")])
def test_a_month_of_any_length_is_one_period(monkeypatch, bought, ends):
    start, end = (datetime.fromisoformat(d + "T10:00:00+00:00") for d in (bought, ends))
    keys = set()

    class Clock(datetime):
        at = start

        @classmethod
        def now(cls, tz=None):
            return cls.at
    monkeypatch.setattr(ent, "datetime", Clock)
    t = start
    while t < end:
        Clock.at = t
        keys.add(ent.store_cycle(ent.StorePlan("plus", start)).key)
        t += timedelta(hours=6)
    assert len(keys) == 1


def test_a_trial_that_was_cancelled_ends_the_plan(rc):
    uid, h = person()
    rc["subs"][uid] = plus(until=_iso(datetime.now(timezone.utc) - timedelta(minutes=1)), period_type="trial")
    assert me(h)["tier"] == "free"


def test_the_higher_of_store_and_gift_wins(rc):
    uid, h = person()
    asyncio.run(main.accounts().q("UPDATE users SET granted_tier='premium', granted_until=? WHERE id=?", (int(time.time()) + 86400, uid)))
    assert me(h)["tier"] == "premium"
    rc["subs"][uid] = plus()
    ent._cache.clear()
    assert me(h)["tier"] == "plus"
