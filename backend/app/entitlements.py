"""Subscription tiers (via RevenueCat) and usage quotas (SQLite).

Tiers
  free     daily outfit limit, illustrated flat-lay only
  premium  unlimited* outfits + realistic AI renders (monthly quota)
  plus     everything in premium + wardrobe (photo tagging, outfits from your clothes,
           renders that use your own pieces as references)

The app identifies users by a random install id which is also the RevenueCat
app_user_id, so entitlements can be checked server-side without accounts.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import sqlite3
import threading
import time
from calendar import monthrange
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from typing import NamedTuple
from urllib.parse import quote

import httpx

from . import blocks, points, retention
from .d1 import D1

log = logging.getLogger("sensea")

RC_SECRET = os.getenv("REVENUECAT_SECRET_KEY", "")
DEV_TIERS = os.getenv("SENSEA_DEV_TIERS", "") == "1"  # lets the X-Dev-Tier header choose a tier (testing only!)

LIMITS = {
    # free: a few outfits a day and a few realistic photos a week, so people see the real thing
    "free": {"recommend_day": int(os.getenv("SENSEA_FREE_DAILY", "3")), "render_month": 0, "tag_month": 0,
             "render_week": int(os.getenv("SENSEA_FREE_RENDERS_WEEK", "1")),
             "swap_day": int(os.getenv("SENSEA_FREE_SWAPS", "15"))},
    "premium": {"recommend_day": int(os.getenv("SENSEA_PREMIUM_DAILY", "60")),
                "render_month": int(os.getenv("SENSEA_PREMIUM_RENDERS", "30")), "tag_month": 0, "swap_day": 300},
    "plus": {"recommend_day": int(os.getenv("SENSEA_PLUS_DAILY", "100")),
             "render_month": int(os.getenv("SENSEA_PLUS_RENDERS", "60")),
             "tag_month": int(os.getenv("SENSEA_PLUS_TAGS", "400")), "swap_day": 300,
             # wardrobe pieces drawn on a model; every drawing also uses one of the month's images (render_month),
             # so this can only lower the total, never add to it
             "tryon_month": int(os.getenv("SENSEA_PLUS_TRYONS", "60")),
             # attempts a day, failed ones too (never given back): caps the cost of photos that keep failing
             "tryon_day": int(os.getenv("SENSEA_TRYON_ATTEMPTS_PER_DAY", "30")),
             # "remove background" retries for wardrobe photos, counted apart from tagging
             "cutout_month": int(os.getenv("SENSEA_PLUS_CUTOUTS", "200")),
             # wardrobe photo -> shop product shot, counted apart from tagging; failed shots are given back
             "product_month": int(os.getenv("SENSEA_PRODUCT_PHOTOS_PER_MONTH", "60")),
             # every product shot attempt (failed ones and "try again" too, never given back). A day has to be enough to
             # photograph a whole wardrobe: at 20 people ran out after 14 pieces (Dec 2026). The month caps the cost.
             "product_day": int(os.getenv("SENSEA_PRODUCT_ATTEMPTS_PER_DAY", "60")),
             "product_try_month": int(os.getenv("SENSEA_PRODUCT_ATTEMPTS_PER_MONTH", "0"))},
}

# Unless set by hand, twice the month's product shots: room for retries, and it follows when that number changes.
LIMITS["plus"]["product_try_month"] = LIMITS["plus"]["product_try_month"] or 2 * LIMITS["plus"]["product_month"]

# A store trial costs nothing yet, so it gets fewer images than a paid month.
TRIAL_RENDERS = int(os.getenv("SENSEA_TRIAL_RENDERS", "10"))
# Realistic images a paid account may start in a day, failed ones too (never given back): the piece shots of a failed
# image are still billed, so without this a photo that keeps failing has no ceiling.
RENDER_ATTEMPTS_DAY = int(os.getenv("SENSEA_RENDER_ATTEMPTS_PER_DAY", "40"))

# The plans that come with points (points.Config.on). Written here only: a limit set on the server for the plans above must not
# change them. Free images come from points, so a free plan has none of its own.
NEW_LIMITS = {
    "free": {"recommend_day": 10, "recommend_month": 100, "render_month": 0, "swap_day": 15, "tag_month": 30, "tryon_day": 30,
             "product_month": 0, "product_day": 10, "product_try_month": 0, "cutout_month": 0, "pieces": 15},
    "premium": {"recommend_day": 60, "render_month": 30, "swap_day": 300, "tag_month": 100, "tryon_day": 30,
                "product_month": 10, "product_day": 30, "product_try_month": 20, "cutout_month": 100, "pieces": 50},
    "plus": {"recommend_day": 100, "render_month": 50, "swap_day": 300, "tag_month": 400, "tryon_day": 30,
             "product_month": 60, "product_day": 60, "product_try_month": 120, "cutout_month": 200, "pieces": 400},
}
# Which of the two goes for this request; set where its account is read (main._context).
new_plans: ContextVar[bool] = ContextVar("new_plans", default=False)


def limits(tier: str) -> dict[str, int]:
    if not new_plans.get():
        return LIMITS[tier]
    if cycle.get().trial:  # nothing is paid yet: no studio photos of its own, and fewer images (render_limit)
        return {**NEW_LIMITS[tier], "product_month": 0, "product_try_month": 0}
    return NEW_LIMITS[tier]


# Extra product shot packs (store consumables, bought on Plus once the month's shots are used up): product id -> shots.
# Credits never expire; they are used after the monthly shots, and the daily attempt cap applies to them too.
PRODUCT_PACKS = {pid.strip(): int(n) for pid, _, n in
                 (p.partition(":") for p in os.getenv("SENSEA_PRODUCT_PACKS",
                                                      "sensea_products_30:30,sensea_products_100:100").split(","))
                 if pid.strip() and n.strip().isdigit()}


async def rc_pack_purchases(user_id: str, packs: dict[str, int] | None = None) -> list[tuple[str, str]]:
    """(transaction id, product id) of every product pack this RevenueCat user bought (consumables are listed under
    non_subscriptions). Empty without a RevenueCat key or when it is unreachable (the app tries again later).
    With `packs` (points) the id is the store's own, because that is the one a refund names."""
    if not user_id or not RC_SECRET:
        return []
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(f"https://api.revenuecat.com/v1/subscribers/{user_id}",
                                 headers={"Authorization": f"Bearer {RC_SECRET}"})
    except httpx.HTTPError:
        return []
    if r.status_code not in (200, 201):
        return []
    out = []
    for pid, txs in (r.json().get("subscriber", {}).get("non_subscriptions") or {}).items():
        if pid not in (PRODUCT_PACKS if packs is None else packs):
            continue
        txs = [t for t in txs or [] if t.get("id") or t.get("store_transaction_id")]
        first, other = ("id", "store_transaction_id") if packs is None else ("store_transaction_id", "id")
        out += [(str(t.get(first) or t.get(other)), pid) for t in txs if not t.get("is_sandbox")]
        if any(t.get("is_sandbox") for t in txs):  # nobody paid: one pack is enough for testers and store reviewers to see it work
            out.append((f"test:{user_id}:{pid}", pid))
    return out


CYCLE_DAYS = 30


class StorePlan(NamedTuple):
    """What the store says: the tier, when the running billing period started, and whether it is a free trial."""
    tier: str = "free"
    since: datetime | None = None
    trial: bool = False
    until: datetime | None = None  # when the paid time ends (None = no end)
    counts: bool = True  # False: a store test purchase or one given in RevenueCat, so nobody paid
    known: bool = False  # the store really answered (not "no key" or "unreachable")
    sub: str | None = None  # whose the monthly counters are: a hash of the store's transaction, the same on every account
    late: bool = False  # the renewal isn't paid yet and the store keeps the plan open while it tries again
    stops: bool = False  # cancelled, or given without a payment: it ends at `until` instead of renewing


class Cycle(NamedTuple):
    """The period the monthly quotas of this request count in. No key: the calendar month."""
    key: str | None = None
    trial: bool = False
    owner: str | None = None  # monthly counters under this name instead of the account's: one payment, one month of rights
    renews: int | None = None  # when the plan renews, or when it ends. Only dates we are sure of: both can be None
    ends: int | None = None


# Set for every request once its plan is known, and read by Usage.period. With calendar months, someone who subscribed on
# the last day of a month got two months of images for one payment.
cycle: ContextVar[Cycle] = ContextVar("cycle", default=Cycle())


def _cycle_key(start: datetime) -> str:
    return start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M")


def _months_on(start: datetime, n: int) -> datetime:
    """The same day `n` calendar months later, or that month's last day."""
    month = start.month - 1 + n
    year, month = start.year + month // 12, month % 12 + 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))


def _months_between(start: datetime, end: datetime) -> int:
    n = (end.year - start.year) * 12 + end.month - start.month
    return n - 1 if _months_on(start, n) > end else n


def store_period(plan: StorePlan, at: datetime) -> tuple[datetime, datetime, bool]:
    """(start, end, whether another one follows in what is already paid) of the month of rights running at `at`. A yearly plan
    gets its rights month by month, exactly twelve times: the days a store adds at the end don't start another month."""
    since = plan.since
    if plan.until is None:
        step = timedelta(days=CYCLE_DAYS)
        start = since + step * ((at - since) // step) if at - since > timedelta(days=32) and not plan.late else since
        return start, start + step, True
    paid = max(1, _months_between(since, plan.until + timedelta(days=3)))  # a store may end a year some hours early
    if plan.late:  # the end is the store's extra time: what was paid is a month or a year
        paid = 12 if paid >= 12 else 1
    n = min(max(0, _months_between(since, at)), paid - 1)
    return _months_on(since, n), _months_on(since, n + 1), n < paid - 1


def store_cycle(plan: StorePlan) -> Cycle:
    """A store subscription: from one renewal to the next, a yearly one month by month."""
    if plan.since is None:
        return Cycle(None, plan.trial, plan.sub)
    return Cycle(_cycle_key(store_period(plan, datetime.now(timezone.utc))[0]), plan.trial, plan.sub)


def carried(old: StorePlan, new: StorePlan) -> str | None:
    """Changing the plan (monthly to yearly, Premium to Plus) starts a new period in the middle of the running one, and the store
    takes the unused days of the old one off. What was used of the rights of those days counts in the new plan's first month,
    or the same right would be given twice. One statement (params: new owner, new period, old owner, old period, new owner,
    new period), and it works once however often it is sent. None: the old period had simply ended."""
    if not (old.sub and new.sub and old.since and new.since) or old.sub == new.sub:
        return None
    start, end, _ = store_period(old, new.since)
    end = min(end, old.until) if old.until else end  # a trial is over before its month is
    if not start <= new.since < end - timedelta(days=1 if old.trial else 2):
        return None
    part = 0 if old.trial else (new.since - start) / (end - start)  # nothing was paid for a trial
    lim = limits(old.tier)
    kept = " ".join(f"WHEN '{kind}' THEN {round(n * part)}" for kind, n in lim.items() if kind.endswith("_month"))
    return ("INSERT INTO usage (user, kind, period, n) SELECT ?, kind, ?, over FROM ("
            f"SELECT kind, n - CASE kind {kept} ELSE n END AS over FROM usage WHERE user=? AND period=? "
            "UNION ALL SELECT 'carried', 1) WHERE over > 0 "
            "AND NOT EXISTS (SELECT 1 FROM usage WHERE user=? AND kind='carried' AND period=?) "
            "ON CONFLICT (user, kind, period) DO UPDATE SET n = n + excluded.n")


def carry_params(old: StorePlan, new: StorePlan) -> tuple[str, ...]:
    to = (new.sub, _cycle_key(new.since))
    return (*to, old.sub, _cycle_key(store_period(old, new.since)[0]), *to)


def store_dates(plan: StorePlan) -> tuple[int | None, int | None]:
    """(renews, ends) of a store subscription: the day its rights start anew, which for a yearly one is every month, or the day a
    cancelled one is over. Nothing when the store hasn't confirmed it (it may have been cancelled since),
    while a payment is late, and for test purchases, which renew every few minutes."""
    now = datetime.now(timezone.utc)
    if not plan.known or plan.late or plan.since is None or plan.until is None or plan.until <= now:
        return None, None
    if plan.stops:
        return None, int(plan.until.timestamp())
    _, end, more = store_period(plan, now)
    return int((end if more else plan.until).timestamp()), None


def granted_cycle(until: int | None) -> Cycle:
    """A plan given or earned until a date: steps of 30 days counted back from its end."""
    if until is None:
        return Cycle()
    end = datetime.fromtimestamp(int(until), timezone.utc)
    ahead = max(timedelta(0), end - datetime.now(timezone.utc)) // timedelta(days=CYCLE_DAYS)
    return Cycle(_cycle_key(end - timedelta(days=CYCLE_DAYS) * (ahead + 1)))


def started_cycle(since: int) -> Cycle:
    """A month earned with invites: one period from its start, also when it was stopped in between."""
    return Cycle(_cycle_key(datetime.fromtimestamp(since, timezone.utc)))


def render_limit(tier: str) -> int:
    """Realistic images in the running period."""
    limit = limits(tier)["render_month"]
    return min(limit, TRIAL_RENDERS) if cycle.get().trial else limit


_SALT = os.getenv("SENSEA_IP_SALT", "sensea")


def sign_in_key(kind: str, who: str) -> str:
    """The counter of sign-in or reset tries for an address. Anyone can type any address, so only a hash of it is written."""
    return f"{kind}:{hashlib.sha256(f'{_SALT}:mail:{who}'.encode()).hexdigest()[:24]}"


_cache: dict[str, tuple[float, StorePlan]] = {}
_CACHE_S = 300
# A "free" answer is kept briefly: right after a purchase or a store trial starts, the next image must see the new plan.
_CACHE_FREE_S = 20
_CACHE_MAX = 5000
_SLACK = timedelta(days=1)  # while the store can't be asked, a plan whose end just passed has most likely been renewed


def _date(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _still(plan: StorePlan) -> bool:
    return plan.until is None or plan.until + _SLACK > datetime.now(timezone.utc)


def _read_plan(sub: dict) -> StorePlan:
    """The plan in RevenueCat's answer about one subscriber."""
    ents, now = sub.get("entitlements") or {}, datetime.now(timezone.utc)

    def ends(name: str) -> tuple[bool, str | None, bool]:
        """(active, when it ends, only thanks to the store's extra days)"""
        e = ents.get(name)
        if not e:
            return False, None, False
        exp, grace = e.get("expires_date"), e.get("grace_period_expires_date")
        if exp is None or _date(exp) > now:
            return True, exp, False
        return bool(grace) and _date(grace) > now, grace, True

    for tier in ("plus", "premium"):
        on, until, late = ends(tier)
        if not on:
            continue
        pid = ents[tier].get("product_identifier")
        bought = (sub.get("subscriptions") or {}).get(pid) or {}
        start, test = bought.get("purchase_date") or ents[tier].get("purchase_date"), bool(bought.get("is_sandbox"))
        counts = bool(bought) and not test and bought.get("store") != "promotional"
        # some stores move the end date itself while an unpaid renewal is tried again
        late = late or bool(bought.get("billing_issues_detected_at"))
        payment = bought.get("store_transaction_id") or f"{pid} {bought.get('original_purchase_date')} {start}"
        return StorePlan(tier,
                         _date(start) if start and not test else None,  # test purchases renew every few minutes: calendar months
                         bought.get("period_type") == "trial", _date(until) if until else None, counts, True,
                         "s:" + hashlib.sha256(f"{_SALT}:{bought.get('store')} {payment}".encode()).hexdigest()[:32] if counts else None, late,
                         bool(bought.get("unsubscribe_detected_at")) or bought.get("store") == "promotional")
    return StorePlan(known=True)


async def resolve_plan(user_id: str | None, dev_tier: str | None = None) -> StorePlan:
    if DEV_TIERS and dev_tier in LIMITS:
        return StorePlan(dev_tier)
    if not user_id or not RC_SECRET:
        return StorePlan()
    hit = _cache.get(user_id)
    keep = _CACHE_FREE_S if hit and hit[1].tier == "free" else _CACHE_S
    if hit and time.monotonic() - hit[0] < keep:
        return hit[1]
    try:
        async with httpx.AsyncClient(timeout=6) as client:
            r = await client.get(
                f"https://api.revenuecat.com/v1/subscribers/{quote(user_id, safe='')}",
                headers={"Authorization": f"Bearer {RC_SECRET}"},
            )
        if r.status_code not in (200, 201):  # 201: RevenueCat hears of this account for the first time
            raise ValueError(f"status {r.status_code}")
        plan = _read_plan(r.json().get("subscriber") or {})
    except (httpx.HTTPError, ValueError) as e:
        # No usable answer (unreachable, 429, 5xx): that never means "free". The last known plan goes on, and is asked again soon.
        log.warning("store plan not read: %s", str(e)[:40] if isinstance(e, ValueError) else type(e).__name__)
        if not hit or not _still(hit[1]):
            return StorePlan()
        _cache[user_id] = (time.monotonic() - keep + _CACHE_FREE_S, hit[1])
        return hit[1]
    if len(_cache) >= _CACHE_MAX:
        for k in sorted(_cache, key=lambda k: _cache[k][0])[:_CACHE_MAX // 4]:
            del _cache[k]
    _cache[user_id] = (time.monotonic(), plan)
    return plan


def saved_plan(u: dict) -> StorePlan:
    """The plan the store reported last, from the account itself: for when the store can't be asked and this server hasn't
    asked since it started. Not `known`, so nothing is concluded from it beyond the running plan."""
    tier, until, since = u.get("store_tier"), u.get("store_until"), u.get("store_since")
    if tier not in LIMITS or not RC_SECRET:
        return StorePlan()
    at = lambda ts: datetime.fromtimestamp(int(ts), timezone.utc) if ts is not None else None  # noqa: E731
    plan = StorePlan(tier, at(since), bool(int(u.get("store_trial") or 0)), at(until), sub=u.get("store_sub"))
    return plan if _still(plan) else StorePlan()


class Usage:
    """Usage quotas and anonymous event counters.

    Storage: Cloudflare D1 when CF_ACCOUNT_ID, CF_D1_DATABASE_ID and CF_API_TOKEN are set (production on a
    server without a persistent disk, e.g. Render's free plan), otherwise a local SQLite file (SENSEA_DB).
    Both speak the same SQL. Quota updates are single atomic statements, so no locking is needed.
    """

    SCHEMA = [
        "CREATE TABLE IF NOT EXISTS usage (user TEXT, kind TEXT, period TEXT, n INTEGER, PRIMARY KEY (user, kind, period))",
        # Anonymous product analytics: daily counts per event name and tier. No user ids, no content.
        "CREATE TABLE IF NOT EXISTS events (day TEXT, name TEXT, tier TEXT, n INTEGER, PRIMARY KEY (day, name, tier))",
        # security log: who did what when (30 days, IP only as a salted hash) - for spotting bots and abuse.
        # device: only at sign-up, sign-in and the guest trial, as a keyed hash (blocks.py)
        "CREATE TABLE IF NOT EXISTS activity (ts INTEGER, user TEXT, kind TEXT, ip TEXT, device TEXT)",
        "CREATE INDEX IF NOT EXISTS activity_ts ON activity (ts)",
        "CREATE INDEX IF NOT EXISTS activity_user ON activity (user, ts)",
        # bought product shot credits (never expire) and the store transactions already credited (no double credit)
        "CREATE TABLE IF NOT EXISTS product_credits (user TEXT PRIMARY KEY, n INTEGER, bought INTEGER)",
        "CREATE TABLE IF NOT EXISTS credit_purchases (tx TEXT PRIMARY KEY, user TEXT, product TEXT, n INTEGER, ts INTEGER)",
        *points.SCHEMA,
    ]

    # columns that came after launch: (is it there?, add it). bought = how much of the purchases is in `n` already
    LATER = {"device": ("activity", "TEXT"), "bought": ("product_credits", "INTEGER")}
    THERE = ("SELECT (SELECT COUNT(*) FROM pragma_table_info('activity') WHERE name='device') AS device, "
             "(SELECT COUNT(*) FROM pragma_table_info('product_credits') WHERE name='bought') AS bought")
    OLD_CREDITS = ("UPDATE product_credits SET bought=(SELECT COALESCE(SUM(p.n), 0) FROM credit_purchases p WHERE p.user=product_credits.user "
                   "AND p.product NOT LIKE 'sensea_points_%') "
                   "WHERE bought IS NULL")

    MOVED = points.MOVED_CREDITS.format(who="substr(product_credits.user, 3)")  # credits that were turned into points

    def __init__(self, path: str | None = None):
        self.d1 = None
        acc, dbid, tok = os.getenv("CF_ACCOUNT_ID"), os.getenv("CF_D1_DATABASE_ID"), os.getenv("CF_API_TOKEN")
        if acc and dbid and tok and path is None:
            self.d1 = (f"https://api.cloudflare.com/client/v4/accounts/{acc}/d1/database/{dbid}/query", tok)
            self._http = httpx.AsyncClient(timeout=10)
        else:
            self.path = path or os.getenv("SENSEA_DB", "sensea_usage.db")
            self._db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
            if hasattr(self._db, "setlimit"):  # Python 3.11+: D1's own limit, so a query it refuses fails here too
                self._db.setlimit(sqlite3.SQLITE_LIMIT_COMPOUND_SELECT, 5)
            self._lock = threading.Lock()
            for stmt in self.SCHEMA:
                self._db.execute(stmt)
            for (col, (table, kind)), there in zip(self.LATER.items(), self._db.execute(self.THERE).fetchone()):
                if not there:
                    self._db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {kind}")
        self._ready = self.d1 is None
        self._setting_up = asyncio.Lock()
        self._takes = 0
        self._old_credits = True  # rows from before `bought` may still be there
        self._d1 = D1(self._post)

    @property
    def backend(self) -> str:
        return "d1" if self.d1 else "sqlite"

    async def _q(self, sql: str, params: list | tuple = (), alone: bool = False) -> list[dict]:
        """D1's API takes text only, so numbers reach both databases as text: next to a column that is fine, but compared
        with a computed value (COUNT(*) >= ?) it needs CAST(? AS INTEGER). None is written into the statement as NULL. Queries asked at the same time (asyncio.gather)
        share one D1 request; `alone` keeps one with a big answer out of that."""
        if None in params:
            parts = sql.split("?")
            sql = parts[0] + "".join(("NULL" if p is None else "?") + rest for p, rest in zip(params, parts[1:]))
        params = [str(p) for p in params if p is not None]
        if self.d1:
            return await self._d1.query(sql, params, alone)
        with self._lock:
            cur = self._db.execute(sql, tuple(params))
            cols = [c[0] for c in cur.description] if cur.description else []
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    async def _post(self, body: dict) -> httpx.Response:
        url, tok = self.d1
        return await self._http.post(url, json=body, headers={"Authorization": f"Bearer {tok}"})

    async def setup(self, stmts: list[str]) -> None:
        """Runs table and index statements in one request. The server does this each time it wakes up, while someone
        is waiting, and every D1 request costs a round trip."""
        if self.d1:
            await self._d1.query(";\n".join(stmts), [], alone=True)
        else:
            for stmt in stmts:
                await self._q(stmt)

    async def _ensure(self) -> None:
        if not self._ready:
            async with self._setting_up:  # many people can be waiting for the server to wake up: once is enough
                if not self._ready:
                    await self.setup(self.SCHEMA)
                    there = (await self._q(self.THERE))[0]
                    for col, (table, kind) in self.LATER.items():
                        if not int(there[col]):
                            try:
                                await self._q(f"ALTER TABLE {table} ADD COLUMN {col} {kind}")
                            except Exception:  # "duplicate column": added a moment ago
                                pass
                    self._ready = True

    @staticmethod
    def period(kind: str) -> str:
        now = datetime.now(timezone.utc)
        if kind.endswith("_day"):
            return now.strftime("%Y-%m-%d")
        if kind.endswith("_week"):
            return now.strftime("%G-W%V")  # ISO week, starts Monday
        return cycle.get().key or now.strftime("%Y-%m")

    @staticmethod
    def _whose(user: str, kind: str) -> str:
        """Monthly rights belong to the subscription that pays for them, so moving it to another account brings no new ones."""
        return (kind.endswith("_month") and cycle.get().owner) or user

    async def used(self, user: str, kind: str) -> int:
        await self._ensure()
        user = self._whose(user, kind)
        rows = await self._q("SELECT n FROM usage WHERE user=? AND kind=? AND period=?", (user, kind, self.period(kind)))
        return int(rows[0]["n"]) if rows else 0

    async def take(self, user: str, kind: str, limit: int) -> bool:
        """Atomically consume one unit; False if the limit is reached, or if the account was blocked while its request ran."""
        if limit <= 0 or blocks.stopped(user):
            return False
        await self._ensure()
        rows = await self._q(
            "INSERT INTO usage (user, kind, period, n) VALUES (?, ?, ?, 1) "
            "ON CONFLICT(user, kind, period) DO UPDATE SET n = n + 1 WHERE usage.n < ? RETURNING n",
            (self._whose(user, kind), kind, self.period(kind), limit),
        )
        self._takes += 1
        if self._takes % 500 == 1:
            await self.cleanup()
        return bool(rows)

    async def give_back(self, user: str, kind: str) -> None:
        await self._ensure()
        await self._q("UPDATE usage SET n = MAX(0, n - 1) WHERE user=? AND kind=? AND period=?",
                      (self._whose(user, kind), kind, self.period(kind)))

    async def left(self, user: str, kind: str, limit: int) -> int:
        return max(0, limit - await self.used(user, kind)) if limit > 0 else 0

    async def credits(self, user: str) -> int:
        await self._ensure()
        rows = await self._q(f"SELECT n-{self.MOVED} AS n FROM product_credits WHERE user=?", (user,))
        return max(0, int(rows[0]["n"])) if rows else 0

    async def add_credits(self, user: str, tx: str, product: str, n: int) -> bool:
        """Credit one store transaction once; False if it was credited before."""
        await self._old_balances()
        new = await self._q("INSERT INTO credit_purchases (tx, user, product, n, ts) VALUES (?, ?, ?, ?, ?) "
                            "ON CONFLICT(tx) DO NOTHING RETURNING tx", (tx[:120], user, product[:80], n, int(time.time())))
        await self.settle_credits(user)
        return bool(new)

    async def _old_balances(self) -> None:
        """Balances from before `bought` hold everything bought until then. Has to be written down before anything new is bought."""
        await self._ensure()
        if self._old_credits:
            await self._q(self.OLD_CREDITS)
            self._old_credits = False

    async def settle_credits(self, user: str) -> None:
        """Adds what was bought and isn't in the balance yet. One statement that can be repeated at any time: when it fails
        right after a purchase was written down, the next one makes up for it."""
        await self._old_balances()
        await self._q("INSERT INTO product_credits (user, n, bought) SELECT user, SUM(n), SUM(n) FROM credit_purchases WHERE user=? "
                      "AND product NOT LIKE 'sensea_points_%' GROUP BY user "
                      "ON CONFLICT(user) DO UPDATE SET n = n + excluded.bought - bought, bought = excluded.bought "
                      "WHERE excluded.bought > bought", (user,))

    async def spend_credit(self, user: str) -> bool:
        if blocks.stopped(user):
            return False
        await self._ensure()
        return bool(await self._q("UPDATE product_credits SET n = n - 1 WHERE user=? AND n > " + self.MOVED + " RETURNING n", (user,)))

    async def refund_credit(self, user: str) -> None:
        await self._ensure()
        await self._q("UPDATE product_credits SET n = n + 1 WHERE user=?", (user,))

    async def cleanup(self) -> None:
        """Drop counters older than ~2 months (daily periods sort as YYYY-MM-DD, monthly as YYYY-MM or the
        start of the billing period)."""
        cutoff = datetime.now(timezone.utc).strftime("%Y-%m")
        prev = f"{int(cutoff[:4]) - (1 if cutoff[5:] == '01' else 0)}-{(int(cutoff[5:]) - 2) % 12 + 1:02d}"
        await self._q("DELETE FROM usage WHERE period < ? AND period NOT LIKE '%-W%'", (prev,))
        old_week = (datetime.now(timezone.utc) - timedelta(weeks=9)).strftime("%G-W%V")
        await self._q("DELETE FROM usage WHERE period LIKE '%-W%' AND period < ?", (old_week,))
        await self.expire()

    async def expire(self) -> None:
        """The security log after its days (retention.py), and yesterday's sign-in attempts. Every hour, from the server's clock."""
        await self._ensure()
        yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
        await self._q("DELETE FROM activity WHERE ts < ?", (int(time.time()) - retention.SECURITY_LOG_DAYS * 86400,))
        await self._q("DELETE FROM usage WHERE ((user >= 'login:' AND user < 'login;') OR (user >= 'reset:' AND user < 'reset;')) AND period < ?", (yesterday,))

    async def log(self, user: str, kind: str, ip: str | None, device: str | None = None) -> None:
        """One line in the security log (never blocks the request if it fails). `device`: a hash (blocks.device_hash)."""
        if blocks.stopped(user):  # blocked, or being deleted: nothing new about them
            return
        try:
            await self._ensure()
            await self._q("INSERT INTO activity (ts, user, kind, ip, device) VALUES (?, ?, ?, ?, ?)",
                          (int(time.time()), user[:80], kind[:24], (ip or "")[:32], device))
        except Exception:
            pass

    async def count_event(self, name: str, tier: str, n: int = 1, day: str | None = None) -> None:
        await self._ensure()
        day = day or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        await self._q(
            "INSERT INTO events (day, name, tier, n) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(day, name, tier) DO UPDATE SET n = n + excluded.n",
            (day, name, tier, n),
        )

    async def save_rows(self) -> None:
        """Adds the database rows used since the last time to the day's counters (`d1_read`, `d1_write`). What can't be
        written now stays counted in memory."""
        waiting = [(k, n) for k, n in self._d1.rows.items() if n]
        for (day, what), n in waiting:
            await self.count_event(f"d1_{what}", "", n, day)
            self._d1.rows[day, what] -= n
        for k in [k for k, n in self._d1.rows.items() if not n]:
            del self._d1.rows[k]

    async def event_stats(self, days: int = 30) -> list[dict]:
        await self._ensure()
        rows = await self._q(
            "SELECT day, name, tier, n FROM events WHERE day >= date('now', ?) ORDER BY day DESC, name",
            (f"-{days} day",),
        )
        return [{"day": r["day"], "name": r["name"], "tier": r["tier"], "count": r["n"]} for r in rows]
