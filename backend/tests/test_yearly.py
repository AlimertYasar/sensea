"""Yearly subscriptions: rights come month by month, twelve times a year, and changing the plan gives no right twice."""
import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest

import app.entitlements as ent
from app import main
from app.entitlements import StorePlan

from .test_quota_rules import expire_cache, me, person, rc  # noqa: F401

DAY = timedelta(days=1)


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def sub(pid, start, end, **more):
    tier = "plus" if "plus" in pid else "premium"
    return {"subscriptions": {pid: {"purchase_date": _iso(start), "period_type": "normal", "is_sandbox": False, "store": "app_store",
                                    "store_transaction_id": uuid.uuid4().hex, **more}},
            "entitlements": {tier: {"expires_date": _iso(end), "product_identifier": pid, "purchase_date": _iso(start)}}}


def at(monkeypatch, t):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return t
    monkeypatch.setattr(ent, "datetime", Clock)


@pytest.mark.parametrize("bought,over", [("2027-01-12", "2028-01-12"), ("2027-01-31", "2028-01-31"), ("2028-02-29", "2029-03-01"),
                                         ("2028-02-29", "2029-02-28")])
@pytest.mark.parametrize("drift", [timedelta(hours=-20), timedelta(0), timedelta(hours=20)], ids=["a little early", "exact", "a little late"])
def test_a_year_has_exactly_twelve_months_of_rights(monkeypatch, bought, over, drift):
    start, end = datetime.fromisoformat(bought + "T10:00:00+00:00"), datetime.fromisoformat(over + "T10:00:00+00:00") + drift
    plan, seen, t = StorePlan("plus", start, until=end, sub="s:a", known=True), {}, start
    while t < end + DAY:  # and the day the last known plan goes on while the store can't be asked
        at(monkeypatch, t)
        seen.setdefault(ent.store_cycle(plan).key, t)
        renews, ends = ent.store_dates(plan)
        if t < end:
            assert ends is None and t.timestamp() < renews <= max(end, t + 32 * DAY).timestamp()
            assert renews <= (t + 32 * DAY).timestamp()
        t += timedelta(hours=6)
    assert len(seen) == 12
    gaps = [b - a for a, b in zip(list(seen.values()), list(seen.values())[1:])]
    assert all(timedelta(days=27) < g < timedelta(days=32) for g in gaps)


def test_the_next_year_starts_its_own_months(monkeypatch):
    start = datetime(2027, 1, 12, 10, tzinfo=timezone.utc)
    last = StorePlan("plus", start, until=datetime(2028, 1, 12, 10, tzinfo=timezone.utc), sub="s:a")
    at(monkeypatch, last.until - DAY)
    before = ent.store_cycle(last).key
    at(monkeypatch, last.until + DAY)
    after = ent.store_cycle(StorePlan("plus", last.until, until=datetime(2029, 1, 12, 10, tzinfo=timezone.utc), sub="s:b")).key
    assert (before, after) == ("2027-12-12T10:00", "2028-01-12T10:00")


def test_an_unpaid_renewal_brings_no_month(monkeypatch):
    start = datetime(2027, 1, 12, 10, tzinfo=timezone.utc)
    for end, key in ((datetime(2028, 3, 12, tzinfo=timezone.utc), "2027-12-12T10:00"), (datetime(2027, 3, 12, 11, tzinfo=timezone.utc), "2027-01-12T10:00")):
        at(monkeypatch, end - DAY)
        assert ent.store_cycle(StorePlan("plus", start, until=end, late=True)).key == key


def test_a_cancelled_year_says_when_it_is_over(monkeypatch):
    start = datetime(2027, 1, 12, 10, tzinfo=timezone.utc)
    end = datetime(2028, 1, 12, 10, tzinfo=timezone.utc)
    at(monkeypatch, start + 40 * DAY)
    assert ent.store_dates(StorePlan("plus", start, until=end, known=True, stops=True)) == (None, int(end.timestamp()))
    assert ent.store_dates(StorePlan("plus", start, until=end, known=True)) == (int(datetime(2027, 3, 12, 10, tzinfo=timezone.utc).timestamp()), None)


def use(h, rc, uid, n):  # noqa: F811
    """Uses `n` images the way an image request does."""
    async def go():
        plan = await ent.resolve_plan(uid)
        ent.cycle.set(ent.store_cycle(plan))
        for _ in range(n):
            assert await main.usage().take(f"u:{uid}", "render_month", ent.LIMITS[plan.tier]["render_month"])
    me(h)  # the account has seen this plan
    asyncio.run(go())


def left(h):
    return me(h)["renders_left"]


def change(rc, uid, new):  # noqa: F811
    rc["subs"][uid] = new
    expire_cache()


PREMIUM, PLUS = ent.LIMITS["premium"]["render_month"], ent.LIMITS["plus"]["render_month"]


@pytest.mark.parametrize("old,new,limit", [("sensea_premium_monthly", "sensea_premium_yearly", PREMIUM),
                                           ("sensea_premium_monthly", "sensea_plus_monthly", PLUS),
                                           ("sensea_premium_yearly", "sensea_plus_yearly", PLUS)])
def test_rights_used_on_the_first_day_are_not_given_again(rc, old, new, limit):  # noqa: F811
    now = datetime.now(timezone.utc).replace(microsecond=0)
    year = lambda pid, t: t + (365 if "yearly" in pid else 30) * DAY  # noqa: E731
    uid, h = person()
    start = now - timedelta(hours=2)
    rc["subs"][uid] = sub(old, start, year(old, start))
    use(h, rc, uid, PREMIUM)
    assert left(h) == 0
    change(rc, uid, sub(new, now, year(new, now)))
    assert left(h) == limit - PREMIUM
    assert left(h) == limit - PREMIUM  # asked again: taken off once


def test_only_the_rights_of_the_days_the_store_takes_off_are_carried(rc):  # noqa: F811
    now = datetime.now(timezone.utc).replace(microsecond=0)
    uid, h = person()
    start = now - 20 * DAY
    end = ent._months_on(start, 1)
    rc["subs"][uid] = sub("sensea_premium_monthly", start, end)
    use(h, rc, uid, PREMIUM)
    change(rc, uid, sub("sensea_premium_yearly", now, ent._months_on(now, 12)))
    assert left(h) == PREMIUM - (PREMIUM - round(PREMIUM * (20 * DAY / (end - start))))


def test_less_used_than_was_paid_for_carries_nothing(rc):  # noqa: F811
    now = datetime.now(timezone.utc).replace(microsecond=0)
    uid, h = person()
    rc["subs"][uid] = sub("sensea_premium_monthly", now - 20 * DAY, now + 10 * DAY)
    use(h, rc, uid, 5)
    change(rc, uid, sub("sensea_premium_yearly", now, ent._months_on(now, 12)))
    assert left(h) == PREMIUM


def test_a_plan_that_had_ended_carries_nothing(rc):  # noqa: F811
    now = datetime.now(timezone.utc).replace(microsecond=0)
    uid, h = person()
    start = now - 31 * DAY
    rc["subs"][uid] = sub("sensea_premium_monthly", start, now + timedelta(hours=1))
    use(h, rc, uid, PREMIUM)
    change(rc, uid, sub("sensea_premium_yearly", now, ent._months_on(now, 12)))
    assert left(h) == PREMIUM


def test_images_of_a_free_trial_count_in_the_plan_it_is_changed_to(rc):  # noqa: F811
    now = datetime.now(timezone.utc).replace(microsecond=0)
    uid, h = person()
    rc["subs"][uid] = sub("sensea_premium_monthly", now - DAY, now + 2 * DAY + timedelta(hours=1), period_type="trial")
    use(h, rc, uid, 4)
    change(rc, uid, sub("sensea_plus_yearly", now, ent._months_on(now, 12)))
    assert left(h) == PLUS - 4


def test_a_trial_that_turned_into_a_paid_month_starts_it_full(rc):  # noqa: F811
    now = datetime.now(timezone.utc).replace(microsecond=0)
    uid, h = person()
    rc["subs"][uid] = sub("sensea_premium_monthly", now - 3 * DAY, now + timedelta(minutes=1), period_type="trial")
    use(h, rc, uid, 4)
    change(rc, uid, sub("sensea_premium_monthly", now, ent._months_on(now, 1)))
    assert left(h) == PREMIUM
