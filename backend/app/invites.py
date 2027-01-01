"""Invites: when one counts, what both sides earn, and when a month that was earned starts.

A friend's invite counts once they made outfits on two different days (Turkish time) and we know they are one person: they sign
in with Google/Apple, confirmed their email, or their phone sent its device ID. The same person counts once, never the inviter
themselves, and one invite a day counts per inviter and network; the others follow on the days after (the server's clock).

Every reward is one row with a fixed id, and balances are worked out from those rows, so nothing can be given twice: not by
requests at the same moment, not by one that is sent again. Earned months wait in the same table until they can start.

`q` is the database (accounts().q). Ids of deleted accounts are replaced with "gone:<random>", which points to nobody.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

from . import blocks, points, retention
from . import points_rules as rules
from .maintenance import Switch


def _env(name: str, default: int) -> int:
    return int(os.getenv(name, "") or default)


IMAGES = _env("SENSEA_INVITE_IMAGES", 2)          # extra realistic images, for each side
IMAGE_INVITES = _env("SENSEA_INVITE_IMAGE_LIMIT", 10)  # ... for this many of an inviter's invites
MONTH_DAYS = _env("SENSEA_INVITE_DAYS", 30)
GOALS = {"premium": _env("SENSEA_INVITE_PREMIUM_AT", 3), "plus": _env("SENSEA_INVITE_PLUS_AT", 10)}
# With points on: one month for ten invites. Its rewards have an id of their own, so an earlier one stays what it is.
NEW_GOALS = {"premium10": ("premium", 10)}
# what `users.ref_rewards` says for those who got the same month under the rules before (3 and 20 invites)
OLD_MARK = {"premium": "3", "plus": "20"}
CODE_DAYS = 7  # how long a forgotten code can still be added
OUTFIT_DAYS = 2
RANK = {"free": 0, "premium": 1, "plus": 2}

rewards = Switch("invite_rewards")  # .on() is False while the admin has paused new rewards

SCHEMA = [
    # one row per reward. kind: "images" (n of them) or a month of "premium" / "plus" (n days). seq: which of the inviter's
    # invites it is for. given NULL = held back (rewards paused, someone blocked). started NULL on a month = it waits.
    "CREATE TABLE IF NOT EXISTS invite_rewards (id TEXT PRIMARY KEY, user TEXT, kind TEXT, n INTEGER, seq INTEGER, "
    "created INTEGER, given INTEGER, started INTEGER, until INTEGER)",
    "CREATE INDEX IF NOT EXISTS invite_rewards_user ON invite_rewards (user)",
    "CREATE TABLE IF NOT EXISTS extra_images (user TEXT PRIMARY KEY, spent INTEGER)",
    # hashes that show it is the same person again (retention.INVITE_TRACE_DAYS)
    "CREATE TABLE IF NOT EXISTS invite_traces (hash TEXT, kind TEXT, who TEXT, expires INTEGER, PRIMARY KEY (hash, who))",
    "CREATE INDEX IF NOT EXISTS invite_traces_who ON invite_traces (who)",
    "CREATE TABLE IF NOT EXISTS retired_codes (code TEXT PRIMARY KEY)",  # codes of deleted accounts; nothing else about them
]
# added to `referrals` (qualified = counted)
COLUMNS = [
    "days INTEGER",       # different days with an outfit
    "last_day TEXT",
    "net TEXT",           # hash of the network the friend joined from (retention.INVITE_TRACE_DAYS)
    "bonus INTEGER",      # what was promised when they joined: 1 = images, 2 = a point, 0 = nothing (rewards were paused)
    "refused INTEGER",    # 1 = will never count
    "seq INTEGER",        # the how-manieth counted invite of this inviter
    "counted_at INTEGER",
    "counted_day TEXT",
]

# The months of an account, for the SELECTs that read it (`u` = users): those running and those that wait
MONTHS = ("(SELECT json_group_array(json_array(w.kind, w.started, w.until)) FROM invite_rewards w WHERE w.user=u.id "
          "AND w.kind<>'images' AND w.given IS NOT NULL AND (w.until IS NULL OR w.until>unixepoch())) AS months")


class Month(NamedTuple):
    tier: str
    started: int | None
    until: int | None


def months(u: dict) -> list[Month]:
    return [Month(k, None if s is None else int(s), None if e is None else int(e)) for k, s, e in json.loads(u.get("months") or "[]")]


def today() -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=3)).strftime("%Y-%m-%d")


def _gone() -> str:
    return "gone:" + secrets.token_urlsafe(9)


def _now() -> int:
    return int(time.time())


# ---------------------------------------------------------------- joining
def net_hash(ip: str | None) -> str | None:
    return ip and (blocks._hash("net", ip) if blocks.KEY else ip)


async def _owner(q, code: str | None) -> dict | None:
    """Whose code it is. Unknown, of a deleted or of a blocked account: all the same, None."""
    code = (code or "").strip().upper()[:12]
    rows = await q("SELECT id, invited_by FROM users WHERE ref_code=? AND COALESCE(blocked, 0)=0", (code,)) if code else []
    return rows[0] if rows else None


def _on_offer(on: bool, counted: int) -> bool:
    """A gift is still promised: not once the first ten invites have been used, not while rewards are paused."""
    return on and IMAGES > 0 and counted < IMAGE_INVITES


async def _giving(q) -> tuple[bool, bool]:
    """(are rewards promised now, are they points). The month's budget for gifts pauses points, and only them."""
    on, c = await asyncio.gather(rewards.on(q), points.config(q))
    return on and (not c.on or await points.level(q, c) < 2), c.on


def _each(as_points: bool) -> int:
    """Images for each side. An app that doesn't know points hears what its point is worth."""
    return rules.INVITE if as_points else IMAGES


async def offer(q, inviter: str) -> bool:
    """May this inviter, and a friend joining now, be promised a gift?"""
    (on, _), rows = await asyncio.gather(_giving(q), q("SELECT COUNT(*) AS n FROM referrals WHERE inviter=? AND qualified=1", (inviter,)))
    return _on_offer(on, int(rows[0]["n"]))


async def check(q, code: str) -> dict:
    owner, (_, as_points) = await asyncio.gather(_owner(q, code), _giving(q))
    promised = bool(owner) and await offer(q, owner["id"])
    return {"valid": bool(owner), "images": _each(as_points) if promised else 0, "invites": IMAGE_INVITES,
            "points": rules.INVITE if promised and as_points else 0}


async def attach(q, u: dict, code: str | None, ip: str | None, device: str | None, late: bool = False) -> str | None:
    """Notes who invited `u`. Returns why not: "gone" (no such code any more) or "own"."""
    owner = await _owner(q, code)
    if not owner:
        return "gone"
    uid, inviter = u["id"], owner["id"]
    if inviter == uid:
        return "own"
    if owner.get("invited_by") == uid:  # two people can't invite each other
        return "gone"
    # a code added later: the outfits already made count, so the inviter isn't told there are none
    made = await q("SELECT date(ts + 10800, 'unixepoch') AS d FROM activity WHERE user=? AND kind='recommend' GROUP BY d ORDER BY d",
                   (f"u:{uid}",)) if late else []
    ids, (on, as_points) = await asyncio.gather(q("SELECT provider, subject FROM identities WHERE user_id=?", (uid,)), _giving(q))
    now = _now()
    rows = await q("INSERT INTO referrals (invitee, inviter, created, qualified, days, last_day, net, bonus) VALUES (?, ?, ?, 0, ?, ?, ?, ?) "
                   "ON CONFLICT(invitee) DO NOTHING RETURNING invitee",
                   (uid, inviter, now, len(made), made[-1]["d"] if made else None, net_hash(ip), (2 if as_points else 1) if on else 0))
    if not rows:
        return "used"
    found = blocks.marks(email=u.get("email"), device=device)
    for i in ids:
        found |= blocks.marks(identity=(i["provider"], i["subject"]))
    await asyncio.gather(q("UPDATE users SET invited_by=? WHERE id=? AND invited_by IS NULL", (inviter, uid)), _trace(q, uid, found, now))
    if len(made) >= OUTFIT_DAYS:
        await settle(q, uid)
    return None


async def _trace(q, uid: str, found: dict[str, str], since: int) -> None:
    until = since + retention.INVITE_TRACE_DAYS * 86400
    await asyncio.gather(*(q("INSERT INTO invite_traces (hash, kind, who, expires) VALUES (?, ?, ?, ?) ON CONFLICT(hash, who) DO NOTHING",
                             (h, kind, uid, until)) for h, kind in found.items()))


async def seen(q, uid: str, device: str | None) -> None:
    """An invited friend signed in on a phone, or proved an address or a Google/Apple ID, after they had joined."""
    if not await q("SELECT 1 AS n FROM referrals WHERE invitee=? AND qualified=0", (uid,)):
        return
    ids = await q("SELECT provider, subject FROM identities WHERE user_id=?", (uid,))
    found = blocks.marks(device=device)
    for i in ids:
        found |= blocks.marks(identity=(i["provider"], i["subject"]))
    await _trace(q, uid, found, _now())
    await settle(q, uid)


# ---------------------------------------------------------------- counting
PROVEN = ("(f.email_verified=1 OR EXISTS (SELECT 1 FROM identities y WHERE y.user_id=f.id) "
          "OR EXISTS (SELECT 1 FROM invite_traces d WHERE d.who=f.id AND d.kind='device'))")
# someone else who counted already carries one of this friend's hashes
AGAIN = ("EXISTS (SELECT 1 FROM invite_traces m JOIN invite_traces t ON t.hash=m.hash AND t.who<>m.who "
         "JOIN referrals c ON c.invitee=t.who AND c.qualified=1 WHERE m.who={who})")


async def outfit_made(q, uid: str) -> None:
    rows = await q("UPDATE referrals SET days=COALESCE(days, 0)+1, last_day=? WHERE invitee=? AND qualified=0 AND COALESCE(last_day, '')<? "
                   "RETURNING days", (today(), uid, today()))
    if rows and int(rows[0]["days"]) >= OUTFIT_DAYS:
        await settle(q, uid)


async def settle(q, uid: str) -> None:
    """Counts this friend's invite if everything is there, and gives what it brings."""
    rows = await q(f"SELECT r.inviter, i.email AS inviter_email, {AGAIN.format(who='r.invitee')} AS again, "
                   "EXISTS (SELECT 1 FROM invite_traces d JOIN activity a ON a.device=d.hash WHERE d.who=r.invitee AND d.kind='device' "
                   "AND a.user='u:' || r.inviter) AS same_phone "
                   "FROM referrals r JOIN users f ON f.id=r.invitee LEFT JOIN users i ON i.id=r.inviter "
                   f"WHERE r.invitee=? AND r.qualified=0 AND r.refused IS NULL AND r.days>=? AND COALESCE(f.blocked, 0)=0 AND {PROVEN}",
                   (uid, OUTFIT_DAYS))
    if not rows:
        return
    r = rows[0]
    own = list(blocks.marks(email=r["inviter_email"]))  # the inviter again, under another spelling of the same inbox
    if int(r["again"]) or int(r["same_phone"]) or (own and await q("SELECT 1 AS n FROM invite_traces WHERE who=? AND hash=?", (uid, own[0]))):
        await q("UPDATE referrals SET refused=1 WHERE invitee=? AND qualified=0", (uid,))
        return
    # the network's one a day and "the same person once" are asked again in the statement that counts: friends can arrive together
    day = today()
    done = await q("UPDATE referrals SET qualified=1, counted_at=?, counted_day=?, "
                   "seq=1+(SELECT COUNT(*) FROM referrals c WHERE c.inviter=referrals.inviter AND c.qualified=1) "
                   "WHERE invitee=? AND qualified=0 AND refused IS NULL "
                   "AND NOT EXISTS (SELECT 1 FROM referrals c WHERE c.inviter=referrals.inviter AND c.counted_day=? AND c.net=referrals.net) "
                   f"AND NOT {AGAIN.format(who='referrals.invitee')} RETURNING inviter", (_now(), day, uid, day))
    if done:
        await give(q, uid)
        await give_months(q, done[0]["inviter"])


# ---------------------------------------------------------------- rewards
async def give(q, invitee: str | None = None) -> None:
    """The images a counted invite brings (all invites when `invitee` is None: whatever an earlier try didn't finish)."""
    if IMAGES > 0:
        one, who = (" AND r.invitee=?", (invitee,)) if invitee else ("", ())
        for side, made in (("invitee", "r.invitee || ':images:joined', r.invitee, 'images', ?, NULL"),
                           ("inviter", "r.inviter || ':images:' || r.seq, r.inviter, 'images', ?, r.seq")):
            await q(f"INSERT INTO invite_rewards (id, user, kind, n, seq, created) SELECT {made}, ? FROM referrals r "
                    f"WHERE r.qualified=1 AND r.bonus=1 AND r.seq<=? AND r.{side} NOT LIKE 'gone:%'{one} ON CONFLICT(id) DO NOTHING",
                    (IMAGES, _now(), IMAGE_INVITES, *who))
    await release(q)
    await points.invite_points(q, invitee, IMAGE_INVITES)


async def release(q) -> None:
    """Hands out images that were held back, unless rewards are paused or one of the two is blocked."""
    if not await rewards.on(q):
        return
    await q("UPDATE invite_rewards SET given=? WHERE given IS NULL AND kind='images' "
            "AND NOT EXISTS (SELECT 1 FROM users b WHERE b.id=invite_rewards.user AND b.blocked=1) "
            "AND NOT EXISTS (SELECT 1 FROM referrals r JOIN users b ON b.id=r.invitee WHERE r.inviter=invite_rewards.user "
            "AND r.seq=invite_rewards.seq AND b.blocked=1)", (_now(),))


COUNTED = ("(SELECT COUNT(*) FROM referrals r LEFT JOIN users b ON b.id=r.invitee WHERE r.inviter=u.id AND r.qualified=1 "
           "AND COALESCE(b.blocked, 0)=0)")


async def give_months(q, inviter: str | None = None) -> None:
    """The month for 3 and for 10 invites (with points on: for 10 only), once each. Everybody who is owed one when `inviter` is None."""
    if not await rewards.on(q):
        return
    if (await points.config(q)).on:
        goals = [(name, tier, need, "") for name, (tier, need) in NEW_GOALS.items()]
    else:
        goals = [(tier, tier, need, OLD_MARK[tier]) for tier, need in GOALS.items()]
    ten = {"premium10": "plus", "plus": "premium10"}  # ten invites bring one month, whichever it was called when they were reached
    for name, tier, need, mark in goals:
        who = "u.id=?" if inviter else "u.id IN (SELECT inviter FROM referrals WHERE qualified=1 GROUP BY inviter HAVING COUNT(*)>=CAST(? AS INTEGER))"
        await q(f"INSERT INTO invite_rewards (id, user, kind, n, created, given) SELECT u.id || ':{name}', u.id, '{tier}', ?, ?, ? FROM users u "
                f"WHERE {who} AND COALESCE(u.blocked, 0)=0 AND instr(',' || COALESCE(u.ref_rewards, '') || ',', ',{mark or OLD_MARK['plus']},')=0 "
                f"AND NOT EXISTS (SELECT 1 FROM invite_rewards o WHERE o.id=u.id || ':{ten.get(name, name)}') "
                f"AND {COUNTED}>=CAST(? AS INTEGER) ON CONFLICT(id) DO NOTHING",
                (MONTH_DAYS, _now(), _now(), inviter or need, need))


async def start_month(q, uid: str, waiting: list[Month], rank: int) -> bool:
    """Starts a month that waits, if it gives more than what the account has now (`rank`). Plus first."""
    kinds = {m.tier for m in waiting}
    now = _now()
    if "plus" in kinds and rank < RANK["plus"]:
        # an earned Premium month that is running stops meanwhile: what is left of it follows
        return bool(await q("UPDATE invite_rewards SET started=COALESCE(started, ?), "
                            "until=CASE WHEN kind='plus' THEN CAST(? AS INTEGER) + n * 86400 ELSE until + CAST(? AS INTEGER) * 86400 END "
                            "WHERE user=? AND (kind='plus' OR (kind='premium' AND until>?)) AND EXISTS "
                            "(SELECT 1 FROM invite_rewards p WHERE p.user=? AND p.kind='plus' AND p.given IS NOT NULL AND p.started IS NULL) "
                            "RETURNING id", (now, now, MONTH_DAYS, uid, now, uid)))
    if "premium" in kinds and rank < RANK["premium"]:
        return bool(await q("UPDATE invite_rewards SET started=?, until=CAST(? AS INTEGER) + n * 86400 "
                            "WHERE id=(SELECT id FROM invite_rewards WHERE user=? AND kind='premium' AND given IS NOT NULL AND started IS NULL "
                            "ORDER BY created, id LIMIT 1) AND started IS NULL RETURNING id", (now, now, uid)))
    return False


# ---------------------------------------------------------------- extra images
GIVEN = "(SELECT COALESCE(SUM(n), 0) FROM invite_rewards WHERE user=? AND kind='images' AND given IS NOT NULL)"


LEFT = f"({GIVEN} - COALESCE((SELECT spent FROM extra_images WHERE user=?), 0) - {points.MOVED_IMAGES.format(who='?')})"


async def images_left(q, uid: str) -> int:
    rows = await q(f"SELECT {LEFT} AS n", (uid, uid, uid))
    return max(0, int(rows[0]["n"]))


async def spend_image(q, uid: str) -> bool:
    if blocks.stopped(f"u:{uid}"):
        return False
    moved = points.MOVED_IMAGES.format(who="?")
    return bool(await q(f"INSERT INTO extra_images (user, spent) SELECT ?, 1 WHERE {GIVEN}>{moved} "
                        f"ON CONFLICT(user) DO UPDATE SET spent=spent+1 WHERE spent<{GIVEN}-{moved} RETURNING spent", (uid, uid, uid, uid, uid)))


async def refund_image(q, uid: str) -> None:
    await q("UPDATE extra_images SET spent=MAX(0, spent-1) WHERE user=?", (uid,))


# ---------------------------------------------------------------- what the two see
async def needs_email(q, u: dict) -> bool:
    """Is a confirmed address what this invited friend's gift is waiting for?"""
    if u.get("email_verified") or not u.get("email"):
        return False
    rows = await q("SELECT r.inviter FROM referrals r JOIN users f ON f.id=r.invitee "
                   f"WHERE r.invitee=? AND r.qualified=0 AND r.refused IS NULL AND r.bonus>0 AND NOT {PROVEN}", (u["id"],))
    return bool(rows) and await offer(q, rows[0]["inviter"])


async def view(q, u: dict, subscribed: bool) -> dict:
    """The invite screen. Nothing in it tells who a friend is, or why someone else was not counted."""
    uid = u["id"]
    rows, (on, as_points), left, had = await asyncio.gather(
        q(f"SELECT r.created, r.qualified, r.refused, r.days, r.seq, f.blocked, {PROVEN} AS proven, "
          "(SELECT w.n FROM invite_rewards w WHERE w.user=r.inviter AND w.kind='images' AND w.seq=r.seq AND w.given IS NOT NULL) AS images, "
          "(SELECT p.n FROM points p WHERE p.id=r.inviter || ':invite:' || r.seq) AS points "
          "FROM referrals r LEFT JOIN users f ON f.id=r.invitee WHERE r.inviter=? ORDER BY r.rowid", (uid,)),
        _giving(q), images_left(q, uid), q("SELECT id, kind FROM invite_rewards WHERE user=? AND kind<>'images'", (uid,)))

    def line(n: int, r: dict) -> dict:
        counted = bool(r["qualified"]) and not r["blocked"]
        why = None
        if r["refused"] or r["blocked"]:
            why = "no"
        elif not counted:
            days = int(r["days"] or 0)
            why = "none" if not days else "one" if days < OUTFIT_DAYS else "email" if not r["proven"] else "network"
        return {"n": n, "at": int(r["created"] or 0) or None, "counted": counted, "why": why, "images": int(r["images"] or 0), "points": int(r["points"] or 0)}

    friends = [line(n, r) for n, r in enumerate(rows, 1)]
    counted = sum(f["counted"] for f in friends)
    marks = (u.get("ref_rewards") or "").split(",")
    got = {r["id"].rsplit(":", 1)[1] for r in had} | {t for t, m in OLD_MARK.items() if m in marks}
    if as_points:
        goals = [(tier, need) for tier, need in NEW_GOALS.values()]
        goal = None if got & {"premium10", "plus"} else goals[0]
    else:
        goals = list(GOALS.items())
        goal = next(((t, n) for t, n in sorted(goals, key=lambda g: g[1]) if t not in got and not (t == "plus" and "premium10" in got)), None)
    age = _now() - int(u.get("created") or 0)
    joined = bool(u.get("invited_by")) or bool(await q("SELECT 1 AS n FROM referrals WHERE invitee=?", (uid,)))
    return {
        "invited": len(friends), "qualified": counted, "images": _each(as_points), "points": rules.INVITE if as_points else 0, "image_invites": IMAGE_INVITES,
        "goals": [{"need": n, "tier": t, "days": MONTH_DAYS} for t, n in goals],
        "next": goal and {"tier": goal[0], "need": goal[1]}, "paused": not on, "extra": left,
        "offer": _on_offer(on, sum(bool(r["qualified"]) for r in rows)),
        "waiting": [{"tier": m.tier, "for": "subscription" if subscribed else "plan"} for m in months(u) if m.started is None],
        "friends": friends[::-1][:100],
        "code_days": 0 if joined or age >= CODE_DAYS * 86400 else -(-(CODE_DAYS * 86400 - age) // 86400),
    }


async def for_export(q, u: dict) -> dict:
    uid = u["id"]
    sent, joined, rewards, traces, left = await asyncio.gather(
        q("SELECT NULLIF(created, 0) AS created, qualified, days, counted_at FROM referrals WHERE inviter=? ORDER BY rowid", (uid,)),
        q("SELECT created, qualified, days, last_day, net, counted_at FROM referrals WHERE invitee=?", (uid,)),
        q("SELECT kind, n, given, started, until FROM invite_rewards WHERE user=? ORDER BY created", (uid,)),
        q("SELECT kind, hash, expires FROM invite_traces WHERE who=?", (uid,)), images_left(q, uid))
    return {"code": u.get("ref_code"), "extra_images_left": left, "sent": sent, "you_were_invited": bool(joined),
            "joined": joined[0] if joined else None, "rewards": rewards, "hashes": traces}


# ---------------------------------------------------------------- goodbye
async def leave(q, u: dict) -> None:
    """The account is being deleted: its code dies with it, and nothing of its invites points to it any more."""
    uid, me, him = u["id"], _gone(), _gone()
    await asyncio.gather(
        q("INSERT INTO retired_codes (code) SELECT ref_code FROM users WHERE id=? AND ref_code IS NOT NULL ON CONFLICT(code) DO NOTHING", (uid,)),
        # as a friend: a counted invite stays counted for the inviter, and its hashes until their time is up
        q("DELETE FROM invite_traces WHERE who=? AND NOT EXISTS (SELECT 1 FROM referrals WHERE invitee=? AND qualified=1)", (uid, uid)),
        q("UPDATE invite_traces SET who=? WHERE who=?", (me, uid)),
        q("DELETE FROM referrals WHERE invitee=? AND qualified=0", (uid,)),
        q("UPDATE referrals SET invitee=?, created=0 WHERE invitee=?", (me, uid)),  # the column can't be NULL
        # as the inviter: friends who have joined still get their own images
        q("UPDATE referrals SET inviter=? WHERE inviter=?", (him, uid)),
        q("UPDATE users SET invited_by=NULL WHERE invited_by=?", (uid,)),
        q("DELETE FROM invite_rewards WHERE user=?", (uid,)), q("DELETE FROM extra_images WHERE user=?", (uid,)))


# ---------------------------------------------------------------- the server's clock, every hour
async def expire(q) -> None:
    now = _now()
    old = now - retention.INVITE_TRACE_DAYS * 86400
    await asyncio.gather(
        q("DELETE FROM invite_traces WHERE expires<=?", (now,)),
        q("UPDATE referrals SET net=NULL WHERE net IS NOT NULL AND COALESCE(NULLIF(created, 0), counted_at, 0)<=CAST(? AS INTEGER)", (old,)),
        q("UPDATE referrals SET counted_at=NULL, counted_day=NULL, last_day=NULL WHERE invitee LIKE 'gone:%' AND counted_at<=?", (old,)),
        # a deleted inviter's invites are only needed while one of the friends can still earn their own images
        q("DELETE FROM referrals WHERE inviter LIKE 'gone:%' AND qualified=1 AND COALESCE(counted_at, 0)<=CAST(? AS INTEGER) "
          "AND NOT EXISTS (SELECT 1 FROM referrals p WHERE p.inviter=referrals.inviter AND p.qualified=0 AND p.refused IS NULL)", (old,)))


async def tick(q) -> None:
    """What has run out goes, then the invites that waited for a new day (or for a proof given elsewhere) are counted."""
    await expire(q)
    due = await q(f"SELECT r.invitee FROM referrals r JOIN users f ON f.id=r.invitee WHERE r.qualified=0 AND r.refused IS NULL AND r.days>=? "
                  f"AND COALESCE(f.blocked, 0)=0 AND {PROVEN} ORDER BY r.rowid LIMIT 200", (OUTFIT_DAYS,))
    for r in due:
        await settle(q, r["invitee"])
    await give(q)
    await give_months(q)


async def drop_devices(q) -> None:
    """The device setting is off: nothing about devices stays."""
    if not blocks.device_on():
        await q("DELETE FROM invite_traces WHERE kind='device'")


async def panel(q, image_cost: float, month_images: dict[str, int]) -> dict:
    """The admin's card. The money is what the rewards given this month cost if all their images are used."""
    since = int(datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp())
    all_, given, waiting, on = await asyncio.gather(
        q("SELECT COUNT(*) AS n, SUM(qualified) AS counted, SUM(refused) AS refused FROM referrals"),
        q("SELECT kind, SUM(CASE WHEN kind='images' THEN n ELSE 1 END) AS n FROM invite_rewards WHERE given>=? GROUP BY kind", (since,)),
        q("SELECT COUNT(*) AS n FROM invite_rewards WHERE kind<>'images' AND given IS NOT NULL AND started IS NULL"), rewards.on(q, fresh=True))
    a, g = all_[0], {r["kind"]: int(r["n"]) for r in given}
    total, counted, refused = int(a["n"]), int(a["counted"] or 0), int(a["refused"] or 0)
    images = g.get("images", 0) + sum(g.get(t, 0) * n for t, n in month_images.items())
    return {"total": total, "qualified": counted, "refused": refused, "pending": total - counted - refused, "images": g.get("images", 0),
            "premium": g.get("premium", 0), "plus": g.get("plus", 0), "waiting": int(waiting[0]["n"]), "cost": round(images * image_cost), "on": on}
