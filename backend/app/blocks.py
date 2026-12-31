"""Blocked accounts: what keeps them from coming back, and what stops at once.

Blocking deletes nothing that others see: every reader looks at `users.blocked`, so taking the block back restores it all.

The trace of a block holds only keyed hashes (HMAC) of the email address, the Google/Apple ID and the device, never the values,
a name or a reason. It outlives the account and ends by itself (retention.BLOCK_TRACE_DAYS). A shared network is never part of
it: whole families and mobile networks sit behind one address.

Two settings on the server: SENSEA_TRACE_KEY, the secret key of the hashes (without it no trace is kept), and
SENSEA_DEVICE_TRACE=1, which turns the device part on. While that is off the app sends no device ID and none is kept.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import os
import re
import secrets
import time

from . import retention

KEY = os.getenv("SENSEA_TRACE_KEY", "").strip()
DEVICE = os.getenv("SENSEA_DEVICE_TRACE", "") == "1"
HEADER = "x-device-id"

SCHEMA = [
    # who = the account, or a random "x:..." once that account was deleted (it then points to nobody). lifted = the owner took
    # the block off this one device
    "CREATE TABLE IF NOT EXISTS block_traces (hash TEXT, kind TEXT, who TEXT, created INTEGER, expires INTEGER, "
    "lifted INTEGER DEFAULT 0, PRIMARY KEY (hash, who))",
    "CREATE INDEX IF NOT EXISTS block_traces_who ON block_traces (who)",
]


# ---------------------------------------------------------------- hashes
def device_on() -> bool:
    return DEVICE and bool(KEY)


def _hash(kind: str, value: str) -> str:
    return hmac.new(KEY.encode(), f"{kind}:{value}".encode(), hashlib.sha256).hexdigest()[:40]


PLUS = {"outlook.com", "hotmail.com", "live.com", "msn.com", "outlook.com.tr", "hotmail.com.tr", "icloud.com", "me.com", "mac.com", "ya.ru"}


def mailbox(email: str) -> str:
    """The inbox behind an address: Gmail ignores dots and everything after a plus sign, others only the latter."""
    name, _, domain = email.strip().lower().rpartition("@")
    if domain in ("gmail.com", "googlemail.com"):
        name, domain = name.split("+", 1)[0].replace(".", ""), "gmail.com"
    elif domain in PLUS or domain.startswith("yandex."):
        name = name.split("+", 1)[0]
    return f"{name}@{domain}"


def device_hash(raw: str | None) -> str | None:
    """What is kept of the ID the app sent; None when it sent none or the setting is off."""
    raw = (raw or "").strip()
    return _hash("device", raw) if device_on() and re.fullmatch(r"[A-Za-z0-9-]{8,80}", raw) else None


def marks(email: str | None = None, identity: tuple[str, str] | None = None, device: str | None = None) -> dict[str, str]:
    """{hash: kind}. `device` is a hash already."""
    out = {}
    if KEY and email:
        out[_hash("email", mailbox(email))] = "email"
    if KEY and identity:
        out[_hash(*identity)] = identity[0]
    if device and device_on():
        out[device] = "device"
    return out


# ---------------------------------------------------------------- at once: what is running or waiting in this server's memory
_now: set[str] = set()          # accounts blocked (or deleted by the owner) since the server started
_stopped: dict[str, float] = {}  # when; stays after the block is taken back, so an answer from before never goes out


def stop(uid: str) -> None:
    _now.add(uid)
    _stopped[uid] = time.monotonic()


def resume(uid: str) -> None:
    _now.discard(uid)


def stopped(user: str) -> bool:
    """`user` as the usage counters name it."""
    return user.startswith("u:") and user[2:] in _now


def refused(uids: list[str], since: float) -> bool:
    """Was one of these accounts blocked after `since`, when the request began?"""
    return any(u in _now or _stopped.get(u, -1.0) >= since for u in uids)


def asks(request, uid: str) -> None:
    """Notes whose request this is, for guard.KeepResults."""
    who = request.scope.get("asked_by")
    if who is not None:
        who.append(uid)


# ---------------------------------------------------------------- the trace. `q` is the database (accounts().q)
def _ends(blocked_at: int) -> int:
    return blocked_at + retention.BLOCK_TRACE_DAYS * 86400


async def _keep(q, who: str, found: dict[str, str], blocked_at: int) -> None:
    if _ends(blocked_at) > time.time():
        await asyncio.gather(*(q("INSERT INTO block_traces (hash, kind, who, created, expires, lifted) VALUES (?, ?, ?, ?, ?, 0) "
                                 "ON CONFLICT(hash, who) DO NOTHING", (h, kind, who, blocked_at, _ends(blocked_at)))
                               for h, kind in found.items()))


async def keep(q, u: dict, blocked_at: int) -> None:
    """Everything known about a blocked account that would show it is the same person again."""
    if not KEY:
        return
    ids, devices = await asyncio.gather(
        q("SELECT provider, subject FROM identities WHERE user_id=?", (u["id"],)),
        q("SELECT DISTINCT device FROM activity WHERE user=? AND device IS NOT NULL", (f"u:{u['id']}",)))
    found = marks(u.get("email"))
    for i in ids:
        found |= marks(identity=(i["provider"], i["subject"]))
    for d in devices:
        found |= marks(device=d["device"])
    await _keep(q, u["id"], found, blocked_at)


async def seen_again(q, u: dict, identity: tuple[str, str] | None, device: str | None) -> None:
    """The blocked person proved who they are at the sign-in: the device they hold belongs to the block. One the owner let
    go stays free."""
    found = marks(identity=identity, device=device)
    if device in found and await q("SELECT 1 AS n FROM block_traces WHERE hash=? AND lifted=1 LIMIT 1", (device,)):
        del found[device]
    await _keep(q, u["id"], found, int(u.get("blocked_at") or time.time()))


async def match(q, found: dict[str, str]) -> bool:
    if not found:
        return False
    return bool(await q(f"SELECT 1 AS n FROM block_traces WHERE hash IN ({','.join('?' * len(found))}) AND lifted=0 AND expires>? LIMIT 1",
                        (*found, int(time.time()))))


async def forget(q, who: str) -> None:
    await q("DELETE FROM block_traces WHERE who=?", (who,))


async def let_go(q, who: str) -> None:
    """The account is being deleted; its trace stays, with nothing in it that names the account."""
    await q("UPDATE block_traces SET who=? WHERE who=?", ("x:" + secrets.token_urlsafe(9), who))


async def free_device(q, uid: str, device: str) -> bool:
    """The device may open accounts again, whoever was blocked on it; the accounts stay blocked."""
    if not await q("SELECT 1 AS n FROM block_traces WHERE hash=? AND who=? AND kind='device'", (device, uid)):
        return False
    await q("UPDATE block_traces SET lifted=1 WHERE hash=?", (device,))
    return True


async def find(q, email: str) -> list[dict]:
    """The traces an address belongs to, for an appeal after the account was deleted."""
    found = list(marks(email))
    if not found:
        return []
    rows = await q("SELECT t.who, t.created, t.expires, u.email AS email, (SELECT COUNT(*) FROM block_traces d WHERE d.who=t.who AND d.kind='device') AS devices "
                   "FROM block_traces t LEFT JOIN users u ON u.id=t.who WHERE t.hash=? AND t.expires>? ORDER BY t.created DESC",
                   (found[0], int(time.time())))
    return [{"who": r["who"], "created": int(r["created"]), "expires": int(r["expires"]), "devices": int(r["devices"]),
             "deleted": r["who"].startswith("x:")} for r in rows]


async def expire(q) -> None:
    """Every hour: what has run out goes."""
    await q("DELETE FROM block_traces WHERE expires<=?", (int(time.time()),))


async def drop_devices(q) -> None:
    """When the server starts with the device setting off: nothing about devices stays. (While it is off none is written.)"""
    if not device_on():
        await asyncio.gather(q("DELETE FROM block_traces WHERE kind='device'"),
                             q("UPDATE activity SET device=NULL WHERE device IS NOT NULL"))
