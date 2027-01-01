"""The books of points. A balance is never stored: it is the sum of the rows of `points`, and every row has an id that can be
written once, so the same purchase, reward or request can't count twice. Each step is one statement that checks and writes
together, so two requests at the same moment can't spend the same point.

kind: "gift" and "bought" are points, "studio" are studio photos (a point brings three, whatever isn't used stays).
given NULL = a reward that waits: ten gift points are held already, or we don't know yet that this is one person.

`q` is the database (accounts().q), `uid` an account id. The rules are in points_rules.py.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import secrets
import time
from typing import NamedTuple

from . import blocks, retention
from . import points_rules as rules

log = logging.getLogger("sensea")

HEADER = "x-points"  # an app that knows points sends it with every request

SCHEMA = [
    # ref: what the row belongs to (the how-manieth invite, the old studio credits it replaced). done = its image was delivered
    "CREATE TABLE IF NOT EXISTS points (id TEXT PRIMARY KEY, user TEXT, kind TEXT, n INTEGER, why TEXT, ref INTEGER, created INTEGER, "
    "given INTEGER, done INTEGER)",
    "CREATE INDEX IF NOT EXISTS points_user ON points (user)",
    "CREATE INDEX IF NOT EXISTS points_gifts ON points (created) WHERE kind<>'bought' AND n>0",
    "CREATE TABLE IF NOT EXISTS points_weeks (user TEXT, week TEXT, tempo TEXT, need INTEGER, worth INTEGER, weeks INTEGER, bonus INTEGER, "
    "days INTEGER, last_day TEXT, done INTEGER, PRIMARY KEY (user, week))",
    # welcome: how many of the first steps bring a point to this person. calm = they asked for the easier weekly task
    "CREATE TABLE IF NOT EXISTS points_people (user TEXT PRIMARY KEY, welcome INTEGER, calm INTEGER)",
    # whose first gifts an address or a Google/Apple ID has had, as keyed hashes. expires: only once that account is gone
    "CREATE TABLE IF NOT EXISTS gift_traces (hash TEXT PRIMARY KEY, who TEXT, expires INTEGER)",
    "CREATE INDEX IF NOT EXISTS gift_traces_who ON gift_traces (who)",
    # finished images, for the free redraw of a broken one
    "CREATE TABLE IF NOT EXISTS image_jobs (id TEXT PRIMARY KEY, user TEXT, look TEXT, created INTEGER, reported INTEGER, redone INTEGER)",
    "CREATE INDEX IF NOT EXISTS image_jobs_user ON image_jobs (user)",
]
JOB_DAYS = 30
REDRAWS_MONTH = 3


def _now() -> int:
    return int(time.time())


def today() -> str:
    return rules.day_of(time.time())


# ---------------------------------------------------------------- what the admin has set
class Config(NamedTuple):
    on: bool = False     # the new plans and everything about points
    sell: bool = True
    earn: bool = True
    budget: float = rules.BUDGET
    cost: float = rules.COST
    open: tuple[str, ...] = rules.OPEN
    normal: int = rules.Tasks().normal  # the weekly tasks (points_rules.Tasks); a week that was shown stays as it is
    hard: int = rules.Tasks().hard
    weeks: int = rules.Tasks().weeks

    @property
    def tasks(self) -> rules.Tasks:
        return rules.Tasks(self.normal, self.hard, self.weeks)


KEY, CACHE_S = "points", 10
_config: Config = Config()
_read_at: float | None = None


async def config(q, fresh: bool = False) -> Config:
    """Read at most every ten seconds. When the database can't be read, as it was."""
    global _config, _read_at
    now = time.monotonic()
    if fresh or _read_at is None or now - _read_at >= CACHE_S:
        _read_at = now
        try:
            rows = await q("SELECT value FROM settings WHERE key=?", (KEY,))
            kept = json.loads(rows[0]["value"]) if rows else {}
            _config = Config(**{k: tuple(v) if k == "open" else v for k, v in kept.items() if k in Config._fields})
        except Exception as exc:
            log.warning("points settings not read: %s", type(exc).__name__)
            if fresh:
                raise
    return _config


async def configure(q, **change) -> Config:
    global _config, _read_at
    new = (await config(q, fresh=True))._replace(**change)
    await q("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (KEY, json.dumps(new._asdict())))
    _config, _read_at = new, time.monotonic()
    return new


def packs(c: Config) -> list[dict]:
    """What may be bought now."""
    return [{"id": pid, "points": n} for pid, n in rules.PACKS.items() if pid in c.open] if c.on and c.sell else []


# ---------------------------------------------------------------- the brake
_spent: tuple[float, str, float] | None = None
SPENT_S = 300


async def gifts_cost(q, c: Config) -> float:
    """TL of the gifts promised this (Turkish) month. What was moved over from the old rights isn't a new gift."""
    global _spent
    month = today()[:8] + "01"
    if _spent is None or _spent[1] != month or time.monotonic() - _spent[0] > SPENT_S:
        rows = await q(f"SELECT COALESCE(SUM(CASE WHEN kind='studio' THEN n/{rules.STUDIO}.0 ELSE n END), 0) AS n FROM points "
                       "WHERE kind<>'bought' AND n>0 AND created>=? AND why IN ('welcome', 'invite', 'task', 'streak', 'admin')", (rules.starts(month),))
        _spent = (time.monotonic(), month, float(rows[0]["n"]))
    return _spent[2] * c.cost


async def level(q, c: Config) -> int:
    """How hard the brake is on. Closed for earning is the same as the strongest: nothing new is promised."""
    return rules.brake(await gifts_cost(q, c), c.budget) if c.earn else 2


# ---------------------------------------------------------------- balances
def _balance(kind: str) -> str:
    """Of the account in the next parameter."""
    return f"(SELECT COALESCE(SUM(b.n), 0) FROM points b WHERE b.user=? AND b.kind='{kind}' AND b.given IS NOT NULL)"


class Balance(NamedTuple):
    gift: int = 0
    bought: int = 0
    studio: int = 0
    waiting: int = 0

    @property
    def total(self) -> int:
        return self.gift + self.bought


async def balance(q, uid: str) -> Balance:
    rows = await q("SELECT kind, SUM(CASE WHEN given IS NOT NULL THEN n ELSE 0 END) AS n, SUM(CASE WHEN given IS NULL THEN n ELSE 0 END) AS w "
                   "FROM points WHERE user=? GROUP BY kind", (uid,))
    has = {r["kind"]: (max(0, int(r["n"])), int(r["w"])) for r in rows}
    return Balance(*(has.get(k, (0, 0))[0] for k in ("gift", "bought", "studio")), has.get("gift", (0, 0))[1])


# ---------------------------------------------------------------- spending
class Spent(NamedTuple):
    id: str
    kind: str


async def spend(q, uid: str, why: str, key: str | None = None, gifts: bool = True, kind: str | None = None) -> Spent | None:
    """Takes one point. `key`: the request it is for (X-Request-Key). Asked again after the server lost the answer, the same
    request goes on with the point it took; once it was answered or given back, the key is worth nothing."""
    if blocks.stopped(f"u:{uid}"):
        return None
    sid = f"{uid}:spend:{secrets.token_urlsafe(12)}"
    if key:
        own = f"{uid}:spend:{hashlib.sha256(key.encode()).hexdigest()[:24]}"
        before = await q("SELECT kind, done, created, EXISTS (SELECT 1 FROM points r WHERE r.id=s.id || ':back') AS back FROM points s WHERE id=?", (own,))
        if not before:
            sid = own
        elif not before[0]["done"] and not before[0]["back"] and int(before[0]["created"]) > _now() - 600:
            return Spent(own, before[0]["kind"])
    brings = f" UNION ALL SELECT ':studio', 'studio', {rules.STUDIO}" if why == "studio" else ""
    for k in (kind,) if kind else rules.order(gifts):
        now = _now()
        if await q("INSERT INTO points (id, user, kind, n, why, created, given) SELECT ? || v.part, ?, v.kind, v.n, ?, ?, ? "
                   f"FROM (SELECT '' AS part, '{k}' AS kind, -1 AS n{brings}) v WHERE {_balance(k)}>0 ON CONFLICT(id) DO NOTHING RETURNING id",
                   (sid, uid, why, now, now, uid)):
            return Spent(sid, k)
    return None


async def delivered(q, s: Spent) -> None:
    await q("UPDATE points SET done=1 WHERE id=?", (s.id,))


async def give_back(q, s: Spent) -> None:
    """Nothing came out: the point returns to where it came from, once."""
    now = _now()
    await q("INSERT INTO points (id, user, kind, n, why, created, given) SELECT id || ':back', user, kind, -n, 'back', ?, ? FROM points WHERE id=? "
            "ON CONFLICT(id) DO NOTHING", (now, now, s.id))


async def take_studio(q, uid: str, agreed: bool, key: str | None = None) -> Spent | None:
    """One studio photo: from those the person has, or from a point that brings three."""
    one = await spend(q, uid, "photo", kind="studio")
    if one is None and agreed and await spend(q, uid, "studio", key):
        one = await spend(q, uid, "photo", kind="studio")
    return one


# ---------------------------------------------------------------- rights from before points
MOVED_IMAGES = "(SELECT COALESCE(SUM(m.n), 0) FROM points m WHERE m.user={who} AND m.why='moved_images')"
MOVED_CREDITS = "(SELECT COALESCE(SUM(m.ref), 0) FROM points m WHERE m.user={who} AND m.why='moved_credits')"


async def move_old(q, uid: str) -> None:
    """Extra images one to one, studio credits three to one (rounded up). What is left of the old rights is worked out minus what
    was moved, so moving twice, or twice at once, changes nothing."""
    from . import invites
    now = _now()
    await asyncio.gather(
        q(f"INSERT INTO points (id, user, kind, n, why, created, given) SELECT ?, ?, 'gift', x.n, 'moved_images', ?, ? FROM (SELECT {invites.LEFT} AS n) x "
          "WHERE x.n>0", (f"{uid}:moved:{secrets.token_urlsafe(9)}", uid, now, now, uid, uid, uid)),
        q(f"INSERT INTO points (id, user, kind, n, why, ref, created, given) SELECT ?, ?, 'bought', (x.n+{rules.STUDIO - 1})/{rules.STUDIO}, 'moved_credits', x.n, ?, ? "
          f"FROM (SELECT n-{MOVED_CREDITS.format(who='?')} AS n FROM product_credits WHERE user=?) x WHERE x.n>0",
          (f"{uid}:moved:{secrets.token_urlsafe(9)}", uid, now, now, uid, f"u:{uid}")))


# ---------------------------------------------------------------- purchases
async def credit(q, uid: str, bought: list[tuple[str, str]]) -> int:
    """Adds store purchases, (transaction, product), each once. The list of transactions outlives the account, so a purchase
    can't be credited again to another one. Returns how many points came in."""
    for tx, pid in bought:
        if pid in rules.PACKS:
            await q("INSERT INTO credit_purchases (tx, user, product, n, ts) VALUES (?, ?, ?, ?, ?) ON CONFLICT(tx) DO NOTHING",
                    (tx[:120], f"u:{uid}", pid, rules.PACKS[pid], _now()))
    return await _book(q, uid)


async def _book(q, uid: str) -> int:
    """Writes down the purchases that have no row yet; can be repeated at any time."""
    now = _now()
    rows = await q("INSERT INTO points (id, user, kind, n, why, created, given) SELECT 'buy:' || p.tx, ?, 'bought', p.n, 'buy', ?, ? FROM credit_purchases p "
                   "WHERE p.user=? AND p.product LIKE 'sensea_points_%' AND p.n>0 AND EXISTS (SELECT 1 FROM users u WHERE u.id=?) "
                   "AND NOT EXISTS (SELECT 1 FROM points o WHERE o.id='buy:' || p.tx) ON CONFLICT(id) DO NOTHING RETURNING n",
                   (uid, now, now, f"u:{uid}", uid))
    return sum(int(r["n"]) for r in rows)


async def refund(q, tx: str, pid: str) -> None:
    """The store gave the money back: what hasn't been spent goes, and never more than there is. A refund that arrives before its
    purchase was credited leaves a mark, so that it isn't credited later."""
    tx, now = tx[:120], _now()
    await q("INSERT INTO credit_purchases (tx, user, product, n, ts) VALUES (?, '', ?, 0, ?) ON CONFLICT(tx) DO NOTHING", (tx, pid, now))
    who = (await q("SELECT user FROM credit_purchases WHERE tx=?", (tx,)))[0]["user"]
    if not who.startswith("u:"):
        return
    await _book(q, who[2:])
    await q("INSERT INTO points (id, user, kind, n, why, created, given) SELECT 'refund:' || p.tx, b.user, 'bought', "
            f"-MIN(p.n, MAX(0, {_balance('bought')})), 'refund', ?, ? FROM credit_purchases p JOIN points b ON b.id='buy:' || p.tx WHERE p.tx=? "
            "ON CONFLICT(id) DO NOTHING", (who[2:], now, now, tx))


async def refund_reversed(q, uid: str, tx: str, pid: str) -> None:
    tx, now = tx[:120], _now()
    await q("INSERT INTO points (id, user, kind, n, why, created, given) SELECT id || ':back', user, kind, -n, 'back', ?, ? FROM points WHERE id=? "
            "ON CONFLICT(id) DO NOTHING", (now, now, f"refund:{tx}"))
    if pid in rules.PACKS and await q("UPDATE credit_purchases SET user=?, n=? WHERE tx=? AND user='' RETURNING tx", (f"u:{uid}", rules.PACKS[pid], tx)):
        await _book(q, uid)


# ---------------------------------------------------------------- gifts
async def proven(q, uid: str) -> bool:
    from . import invites
    return bool(await q(f"SELECT 1 AS n FROM users f WHERE f.id=? AND {invites.PROVEN}", (uid,)))


async def _claim(q, uid: str) -> bool:
    """Is this the first account of this person to get first gifts? Their address and sign-in IDs are noted as keyed hashes; they
    stop a second gift and nothing else."""
    users, ids = await asyncio.gather(q("SELECT email FROM users WHERE id=?", (uid,)), q("SELECT provider, subject FROM identities WHERE user_id=?", (uid,)))
    found = blocks.marks(email=users[0]["email"] if users else None)
    for i in ids:
        found |= blocks.marks(identity=(i["provider"], i["subject"]))
    if not found:
        return True
    marks = ",".join("?" * len(found))
    seen = f"SELECT hash, who FROM gift_traces WHERE hash IN ({marks}) AND (expires IS NULL OR expires>?)"
    there = await q(seen, (*found, _now()))
    if any(r["who"] != uid for r in there):
        return False
    if len(there) == len(found):
        return True
    await asyncio.gather(*(q("INSERT INTO gift_traces (hash, who) VALUES (?, ?) ON CONFLICT(hash) DO UPDATE SET who=excluded.who, expires=NULL "
                             "WHERE gift_traces.expires<=CAST(? AS INTEGER)", (h, uid, _now())) for h in found))
    return all(r["who"] == uid for r in await q(seen, (*found, _now())))


FIRST = "('welcome', 'invite')"  # once per person; the others once per account


async def release(q, uid: str) -> int:
    """Hands out what waits, the oldest first, as far as there is room."""
    waits = await q("SELECT why FROM points WHERE user=? AND given IS NULL GROUP BY why", (uid,))
    if not waits or not await proven(q, uid):
        return 0
    if any(w["why"] in ("welcome", "invite") for w in waits) and not await _claim(q, uid):
        await q(f"UPDATE points SET n=0, given=? WHERE user=? AND given IS NULL AND why IN {FIRST}", (_now(), uid))
    got = 0
    while await q(f"UPDATE points SET given=? WHERE id=(SELECT w.id FROM points w WHERE w.user=? AND w.given IS NULL AND (w.kind='studio' OR {_balance('gift')}<{rules.GIFT_CAP}) "
                  "AND NOT EXISTS (SELECT 1 FROM users b WHERE b.id=w.user AND b.blocked=1) "
                  # an invite's point waits while that friend is blocked
                  "AND NOT EXISTS (SELECT 1 FROM referrals r JOIN users b ON b.id=r.invitee WHERE w.why='invite' AND r.inviter=w.user AND r.seq=w.ref AND b.blocked=1) "
                  "ORDER BY w.created, w.rowid LIMIT 1) AND given IS NULL RETURNING id", (_now(), uid, uid)):
        got += 1
    return got


async def _reward(q, uid: str, name: str, why: str, n: int = 1, kind: str = "gift") -> None:
    await q("INSERT INTO points (id, user, kind, n, why, created) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
            (f"{uid}:{name}", uid, kind, n, why, _now()))


async def admit(q, u: dict, c: Config) -> None:
    """The first look at an account since points came: two studio photos as a present, and for a new one what its first steps
    are going to bring. Written once, so a later brake can't change it."""
    uid = u["id"]
    if not c.on or await q("SELECT 1 AS n FROM points_people WHERE user=? AND (welcome IS NOT NULL OR ?='0')", (uid, int(c.earn))):
        return
    new = c.earn and _now() - int(u.get("created") or 0) < rules.WELCOME_DAYS * 86400
    offer = rules.welcome(await level(q, c)) if new else 0 if c.earn else None
    await asyncio.gather(
        q("INSERT INTO points_people (user, welcome) VALUES (?, ?) ON CONFLICT(user) DO UPDATE SET welcome=COALESCE(welcome, excluded.welcome)", (uid, offer)),
        _reward(q, uid, "studio", "welcome", rules.STUDIO_GIFT, "studio"))


async def steps(q, u: dict, c: Config) -> list[dict] | None:
    """The first week's three steps, as far as this server has seen them. A step done now is rewarded now. None: that week is
    over, or nothing is offered."""
    uid, since = u["id"], int(u.get("created") or 0)
    if not c.on or _now() - since >= rules.WELCOME_DAYS * 86400:
        return None
    await admit(q, u, c)
    rows = await q("SELECT (SELECT welcome FROM points_people WHERE user=?) AS offer, "
                   "EXISTS (SELECT 1 FROM user_data WHERE user_id=? AND k='profile' AND json_extract(v, '$.fit') IN ('womenswear', 'menswear') "
                   # the style: by the test, or by hand (an app from before the flag only shows it by what was chosen)
                   "AND (json_extract(v, '$.styleWeights') IS NOT NULL OR json_extract(v, '$.stylePicked')=1 "
                   "OR COALESCE(json_extract(v, '$.styles'), '[\"casual\"]')<>'[\"casual\"]')) AS profile, "
                   "EXISTS (SELECT 1 FROM activity WHERE user=? AND kind='recommend') AS outfit, "
                   "EXISTS (SELECT 1 FROM user_data WHERE user_id=? AND k>='w:' AND k<'w;' AND v IS NOT NULL) AS piece", (uid, uid, f"u:{uid}", uid))
    offer = int(rows[0]["offer"] or 0)
    if not offer:
        return None
    had = {r["id"].rsplit(":", 1)[1]: int(r["n"]) for r in await q("SELECT id, n FROM points WHERE user=? AND why='welcome' AND kind='gift'", (uid,))}
    for s in rules.STEPS:
        if int(rows[0][s]) and s not in had:
            got = await q("INSERT INTO points (id, user, kind, n, why, created) SELECT ?, ?, 'gift', CASE WHEN (SELECT COUNT(*) FROM points w WHERE w.user=? "
                          "AND w.why='welcome' AND w.kind='gift' AND w.n>0)<CAST(? AS INTEGER) THEN 1 ELSE 0 END, 'welcome', ? WHERE 1 "
                          "ON CONFLICT(id) DO NOTHING RETURNING n", (f"{uid}:welcome:{s}", uid, uid, offer, _now()))
            had[s] = int(got[0]["n"]) if got else 1
    paid = sum(1 for n in had.values() if n)
    return [{"key": s, "done": s in had, "points": had[s] if s in had else 1 if paid < offer else 0} for s in rules.STEPS]


async def invite_points(q, invitee: str | None = None, invites_paid: int = 10) -> None:
    """A point for each side of a counted invite that was promised points (referrals.bonus=2); all of them when `invitee` is None."""
    one, who = (" AND r.invitee=?", (invitee,)) if invitee else ("", ())
    touched: set[str] = set()
    for side, name, ref in (("invitee", "r.invitee || ':invite:joined'", "NULL"), ("inviter", "r.inviter || ':invite:' || r.seq", "r.seq")):
        rows = await q(f"INSERT INTO points (id, user, kind, n, why, ref, created) SELECT {name}, r.{side}, 'gift', {rules.INVITE}, 'invite', {ref}, ? FROM referrals r "
                       f"WHERE r.qualified=1 AND r.bonus=2 AND r.seq<=CAST(? AS INTEGER) AND r.{side} NOT LIKE 'gone:%' "
                       f"AND NOT EXISTS (SELECT 1 FROM points o WHERE o.id={name}){one} ON CONFLICT(id) DO NOTHING RETURNING user", (_now(), invites_paid, *who))
        touched |= {r["user"] for r in rows}
    for uid in touched:
        await release(q, uid)


# ---------------------------------------------------------------- the weekly task
def _week(r: dict) -> rules.Week:
    return rules.Week(r["week"], r["tempo"], bool(r["done"]), int(r["worth"]), int(r["weeks"]))


async def week(q, u: dict, c: Config) -> dict | None:
    """This week's row, written at the first look and fixed until Monday."""
    uid, now = u["id"], today()
    monday = rules.monday(now)
    rows, people = await asyncio.gather(q("SELECT * FROM points_weeks WHERE user=? ORDER BY week", (uid,)),
                                        q("SELECT calm FROM points_people WHERE user=?", (uid,)))
    if rows and rows[-1]["week"] == monday:
        return rows[-1]
    joined = rules.day_of(int(u.get("created") or 0))
    if rules.between(joined, now) < rules.WELCOME_DAYS:
        return None
    made = [r["d"] for r in await q("SELECT date(ts + 10800, 'unixepoch') AS d FROM activity WHERE user=? AND kind='recommend' GROUP BY d ORDER BY d", (f"u:{uid}",))]
    here = [d for d in made if d >= monday]
    # the log goes back 30 days: nobody in it has been away for longer than that
    t = rules.task([_week(r) for r in rows], now, max((d for d in made if d < now), default=None), joined, len(here), now in here,
                   bool(people and people[0]["calm"]), await level(q, c), c.tasks)
    if t is None:
        return None
    await q("INSERT INTO points_weeks (user, week, tempo, need, worth, weeks, bonus, days, last_day, done) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0) "
            "ON CONFLICT(user, week) DO NOTHING", (uid, monday, t.tempo, t.need, t.worth, t.weeks, t.bonus, len(here), here[-1] if here else ""))
    await _finish(q, uid, monday)
    return (await q("SELECT * FROM points_weeks WHERE user=? AND week=?", (uid, monday)))[0]


async def _finish(q, uid: str, monday: str) -> None:
    """The days are there: the week is done and brings what it said."""
    rows = await q("UPDATE points_weeks SET done=1 WHERE user=? AND week=? AND done=0 AND days>=need RETURNING bonus", (uid, monday))
    if not rows:
        return
    if int(rows[0]["bonus"] or 0):
        await _reward(q, uid, f"streak:{monday}", "streak")
    await settle_weeks(q, uid)


async def settle_weeks(q, uid: str) -> None:
    """The n-th whole point of all completed weeks has the id n: counted again at any time, nothing is given twice."""
    have = (await q("SELECT (SELECT COALESCE(SUM(worth), 0) FROM points_weeks WHERE user=? AND done=1) AS worth, "
                    "(SELECT COUNT(*) FROM points WHERE user=? AND why='task') AS given", (uid, uid)))[0]
    for n in range(int(have["given"]) + 1, rules.points_in(int(have["worth"])) + 1):
        await _reward(q, uid, f"task:{n}", "task")


async def outfit_made(q, uid: str, u: dict | None = None) -> None:
    """After every outfit: a new day for the weekly task, or the first step."""
    c = await config(q)
    if not c.on:
        return
    u = u or (await q("SELECT id, created FROM users WHERE id=?", (uid,)) or [None])[0]
    if not u:
        return
    if await steps(q, u, c) is None and await week(q, u, c):
        now = today()
        if await q("UPDATE points_weeks SET days=days+1, last_day=? WHERE user=? AND week=? AND done=0 AND last_day<? RETURNING days",
                   (now, uid, rules.monday(now), now)):
            await _finish(q, uid, rules.monday(now))
    await release(q, uid)


async def set_calm(q, uid: str, calm: bool) -> None:
    await q("INSERT INTO points_people (user, calm) VALUES (?, ?) ON CONFLICT(user) DO UPDATE SET calm=excluded.calm", (uid, int(calm)))


# ---------------------------------------------------------------- the free redraw of a broken image
async def note_image(q, uid: str, look: str) -> str:
    iid = secrets.token_urlsafe(12)
    await q("INSERT INTO image_jobs (id, user, look, created) VALUES (?, ?, ?, ?)", (iid, uid, look, _now()))
    return iid


async def report_image(q, uid: str, iid: str) -> bool:
    """A broken image was reported. True: it can be drawn again for free."""
    return bool(await q("UPDATE image_jobs SET reported=1 WHERE id=? AND user=? AND redone IS NULL RETURNING id", (iid, uid)))


async def take_redraw(q, uid: str, iid: str, look: str) -> bool:
    """Once for an image that was reported, and only for the same look."""
    return bool(await q("UPDATE image_jobs SET redone=1 WHERE id=? AND user=? AND look=? AND reported=1 AND redone IS NULL RETURNING id", (iid, uid, look)))


async def undo_redraw(q, iid: str) -> None:
    await q("UPDATE image_jobs SET redone=NULL WHERE id=?", (iid,))


# ---------------------------------------------------------------- what the person sees
async def view(q, u: dict) -> dict:
    """The Points screen. The app shows these numbers and works out none of its own."""
    uid, c = u["id"], await config(q)
    first = task = None
    if c.on:
        await admit(q, u, c)
        first = await steps(q, u, c)
        row = None if first else await week(q, u, c)
        now = today()
        if row:
            days, need = int(row["days"]), int(row["need"])
            task = {"need": need, "days": min(days, need), "done": bool(row["done"]), "weeks": int(row["weeks"]), "bonus": int(row["bonus"] or 0),
                    "days_left": 7 - rules.between(rules.monday(now), now), "hard": row["tempo"] == "hard"}
    await release(q, uid)
    b, sure, people, log_ = await asyncio.gather(
        balance(q, uid), proven(q, uid), q("SELECT calm, welcome FROM points_people WHERE user=?", (uid,)),
        q("SELECT why, kind, n, given FROM points p WHERE user=? AND kind<>'studio' AND given IS NOT NULL AND n<>0 AND why<>'back' "
          "AND NOT EXISTS (SELECT 1 FROM points r WHERE r.id=p.id || ':back') ORDER BY given DESC, rowid DESC LIMIT 30", (uid,)))
    return {"on": c.on, "gift": b.gift, "bought": b.bought, "total": b.total, "waiting": b.waiting, "cap": rules.GIFT_CAP, "studio": b.studio,
            "studio_per_point": rules.STUDIO, "proven": sure, "first_steps": first and {"steps": first, "points": int(people[0]["welcome"]), "ends_at": int(u["created"]) + rules.WELCOME_DAYS * 86400},
            "task": task, "calm": bool(people and people[0]["calm"]), "calm_days": c.normal, "packs": packs(c),
            "history": [{"why": r["why"], "kind": r["kind"], "n": int(r["n"]), "at": int(r["given"])} for r in log_]}


async def for_export(q, uid: str) -> dict:
    b, rows, weeks, traces = await asyncio.gather(
        balance(q, uid), q("SELECT why, kind, n, created, given FROM points WHERE user=? ORDER BY created, rowid", (uid,)),
        q("SELECT week, need, days, done FROM points_weeks WHERE user=? ORDER BY week", (uid,)), q("SELECT hash FROM gift_traces WHERE who=?", (uid,)))
    return {"gift": b.gift, "bought": b.bought, "studio_photos": b.studio, "waiting": b.waiting, "movements": rows, "weekly_tasks": weeks,
            "gift_hashes": [t["hash"] for t in traces]}


# ---------------------------------------------------------------- for the panel
async def give(q, uid: str, n: int) -> Balance:
    """A present by hand, for anybody: what is above ten gift points waits like any other gift."""
    now = _now()
    await asyncio.gather(*(q("INSERT INTO points (id, user, kind, n, why, created, given) SELECT ?, ?, 'gift', 1, 'admin', ?, "
                             f"CASE WHEN {_balance('gift')}<{rules.GIFT_CAP} THEN CAST(? AS INTEGER) END", (f"{uid}:admin:{secrets.token_urlsafe(9)}", uid, now, uid, now))
                           for _ in range(n)))
    return await balance(q, uid)


MONTHS = 6


async def panel(q) -> dict:
    """By Turkish month: gifts promised, points spent (what came back isn't), sold and refunded; what people still hold; and the
    weekly tasks. Sales are read from the store's transactions, which outlive an account; the rest goes with it."""
    global _spent
    _spent = None  # the brake is shown next to this table: both from the same moment
    first = today()[:8] + "01"
    for _ in range(MONTHS - 1):
        first = rules.shift(first, -1)[:8] + "01"
    since, month = rules.starts(first), "strftime('%Y-%m', {}+10800, 'unixepoch')"
    moved, sold, held, weeks = await asyncio.gather(
        q(f"SELECT {month.format('p.created')} AS month, SUM(CASE WHEN p.n>0 AND p.kind='gift' AND p.why<>'back' AND p.why<>'moved_images' THEN p.n ELSE 0 END) AS gifts, "
          "SUM(CASE WHEN p.n<0 AND p.why IN ('image', 'studio') THEN -p.n ELSE 0 END) AS spent, "
          "SUM(CASE WHEN p.n<0 AND p.why IN ('image', 'studio') AND p.kind='gift' THEN -p.n ELSE 0 END) AS spent_gifts, "
          "SUM(CASE WHEN p.why='refund' THEN -p.n ELSE 0 END) AS refunded FROM points p "
          "WHERE p.created>=? AND p.kind<>'studio' AND NOT EXISTS (SELECT 1 FROM points r WHERE r.id=p.id || ':back') GROUP BY month", (since,)),
        q(f"SELECT {month.format('ts')} AS month, SUM(n) AS n FROM credit_purchases WHERE ts>=? AND product LIKE 'sensea_points_%' GROUP BY month", (since,)),
        q("SELECT COALESCE(SUM(CASE WHEN kind='bought' AND given IS NOT NULL THEN n ELSE 0 END), 0) AS bought, "
          "COALESCE(SUM(CASE WHEN kind='gift' AND given IS NOT NULL THEN n ELSE 0 END), 0) AS gift, "
          "COALESCE(SUM(CASE WHEN kind='gift' AND given IS NULL THEN n ELSE 0 END), 0) AS waiting FROM points"),
        q("SELECT week, COUNT(*) AS n, SUM(done) AS done FROM points_weeks GROUP BY week ORDER BY week DESC LIMIT 6"))
    table: dict[str, dict] = {}
    while first <= today():
        table[first[:7]] = {"month": first[:7], "gifts": 0, "spent": 0, "spent_gifts": 0, "sold": 0, "refunded": 0}
        first = rules.shift(first, 31)[:8] + "01"
    for r in moved:
        table[r["month"]].update({k: int(r[k] or 0) for k in ("gifts", "spent", "spent_gifts", "refunded")})
    for r in sold:
        table[r["month"]]["sold"] = int(r["n"] or 0)
    return {"months": [*table.values()][::-1], "held": {k: max(0, int(v)) for k, v in held[0].items()},
            "shown": [{"week": r["week"], "n": int(r["n"]), "done": int(r["done"] or 0)} for r in weeks]}


# ---------------------------------------------------------------- goodbye, and the server's clock
async def leave(q, uid: str) -> None:
    """The account is being deleted. Only the hashes stay for a while, pointing to nobody: deleting and opening an account again
    doesn't bring the first gifts again."""
    await q("UPDATE gift_traces SET who=?, expires=? WHERE who=?", ("gone:" + secrets.token_urlsafe(9), _now() + retention.GIFT_TRACE_DAYS * 86400, uid))
    await sweep(q, uid)


async def sweep(q, uid: str) -> None:
    await asyncio.gather(*(q(f"DELETE FROM {t} WHERE user=?", (uid,)) for t in ("points", "points_weeks", "points_people", "image_jobs")))


async def tick(q) -> None:
    """Every hour: what has run out goes, and rewards held back by a block that has ended are handed out."""
    await asyncio.gather(q("DELETE FROM gift_traces WHERE expires<=?", (_now(),)), q("DELETE FROM image_jobs WHERE created<?", (_now() - JOB_DAYS * 86400,)))
    for r in await q("SELECT DISTINCT user FROM points WHERE given IS NULL AND why='invite' LIMIT 200"):
        await release(q, r["user"])
