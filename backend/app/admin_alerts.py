"""Emails to the owner: new reports, a share that was hidden, a limit that is nearly or fully used.

Only numbers, reasons and a link to the panel: nothing a user wrote, no picture, no address, no key. Off (and silent) without
SENSEA_ADMIN_ALERT_EMAIL. What was sent is remembered in memory and in `settings`, so it survives both a restart and a day on
which the database takes no writes.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from html import escape

import httpx

from . import accounts as acc
from . import d1
from .discover import COUNTS

log = logging.getLogger("sensea")

TO = os.getenv("SENSEA_ADMIN_ALERT_EMAIL", "").strip()
DIGEST_S = 3600       # at most one summary of new reports in this time
RETRY_S = 600         # after an email that couldn't be sent
LIMITS_EVERY_S = 600  # how often the limits are looked at
WARN, FULL = 80, 100

REASONS = {"inappropriate": "uygunsuz", "broken": "bozuk görsel", "spam": "spam", "other": "diğer"}


def now() -> int:
    return int(time.time())


def waited(since: int, at: int) -> str:
    m = max(0, at - since) // 60
    return f"{m} dakika" if m < 60 else f"{m // 60} saat" if m < 2880 else f"{m // 1440} gün"


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


def reasons_line(reasons: dict[str, int]) -> str:
    return ", ".join(f"{n} {REASONS.get(r, 'diğer')}" for r, n in sorted(reasons.items(), key=lambda x: -x[1]))


async def send(subject: str, lines: list[str], link: str, key: str) -> bool:
    """`key`: the same key is delivered once in 24 hours (Resend's Idempotency-Key), whatever this server remembers."""
    if not TO or not acc.RESEND_KEY:
        return False
    html = ("<div style='font-family:system-ui,sans-serif;max-width:480px;margin:auto;padding:24px'>"
            + "".join(f"<p style='margin:0 0 10px'>{escape(x)}</p>" for x in lines)
            + f"<p style='margin:20px 0 0'><a href='{escape(link)}'>Paneli aç</a></p></div>")
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post("https://api.resend.com/emails",
                             headers={"Authorization": f"Bearer {acc.RESEND_KEY}", "Idempotency-Key": f"sensea-{key}"},
                             json={"from": acc.MAIL_FROM, "to": [TO], "subject": subject, "html": html,
                                   "text": "\n".join([*lines, "", link])})
    except httpx.HTTPError as e:
        log.warning("alert email not sent: %s", type(e).__name__)
        return False
    if r.status_code == 409 and "invalid_idempotent_request" in r.text:  # sent before with other numbers in it
        return True
    if r.status_code >= 300:
        log.warning("alert email refused: %s", r.status_code)
        return False
    return True


class Alerts:
    """`q`: the database. `limits`: async () -> [{key, label, used, limit, pct, d1}].
    `storage`: () -> how full the database and the picture storage are (admin_ops.storage_limits)."""

    def __init__(self, q, limits, link: str, storage=lambda: []):
        self.q, self.limits, self.link, self.storage = q, limits, link, storage
        self.dirty = True  # reports may be waiting from before a restart
        self._state: dict | None = None
        self._limits_sent: dict[str, list] = {}  # limit -> [day, level]; also when the database can't be written
        self._retry_at = 0
        self._looked_at = 0
        self._lock = asyncio.Lock()

    # -- what was sent
    async def _load(self) -> dict:
        if self._state is None:
            rows = await self.q("SELECT value FROM settings WHERE key='admin_alerts'")
            self._state = {"digest_at": 0, "told": [], "limits": {}, **(json.loads(rows[0]["value"]) if rows else {})}
        return self._state

    async def _keep(self) -> None:
        try:
            await self.q("INSERT INTO settings (key, value) VALUES ('admin_alerts', ?) ON CONFLICT(key) DO UPDATE SET "
                         "value=excluded.value", (json.dumps(self._state),))
        except Exception as e:  # memory still knows
            log.warning("alert state not saved: %s", type(e).__name__)

    # -- reports
    async def hidden(self, share_id: str) -> None:
        """A share was just hidden by its reports: said at once, apart from the hourly summary."""
        if not TO:
            return
        async with self._lock:
            state = await self._load()
            rows = await self.q(f"SELECT reason, created FROM share_reports WHERE share_id=? AND resolved=0 AND {COUNTS}", (share_id,))
            if not rows:
                return
            at, since = now(), min(int(r["created"]) for r in rows)
            why: dict[str, int] = {}
            for r in rows:
                why[r["reason"]] = why.get(r["reason"], 0) + 1
            if await send("Bir paylaşım gizlendi", [
                    f"Bir Keşfet paylaşımı {len(rows)} kişi bildirdiği için gizlendi ve kararını bekliyor.",
                    f"Sebep: {reasons_line(why)}.", f"İlk bildirimden bu yana: {waited(since, at)}."],
                    self.link, f"hidden-{share_id}-{since}"):
                state["told"] = [*[x for x in state["told"] if x != share_id], share_id][-200:]
                await self._keep()
            else:
                self.dirty = True  # the summary mentions it then

    async def digest(self) -> bool:
        """The hourly summary of what was reported since the last one. A share that was mentioned is not mentioned again
        while it waits."""
        state, at = await self._load(), now()
        if not TO or not self.dirty or at - state["digest_at"] < DIGEST_S or at < self._retry_at:
            return False
        upto, after = at - 1, state["digest_at"] - 1  # the running second is left for the next one
        shares, texts = await asyncio.gather(
            self.q("SELECT r.share_id AS id, MIN(r.created) AS since, GROUP_CONCAT(r.reason) AS why, s.status AS status "
                   "FROM share_reports r JOIN discover_shares s ON s.id=r.share_id WHERE r.resolved=0 AND s.status<>'removed' "
                   f"AND r.{COUNTS} GROUP BY r.share_id, s.status"),
            self.q(f"SELECT reason, created FROM reports WHERE resolved=0 AND {COUNTS}"))
        told = set(state["told"])
        fresh = lambda t: after < int(t) <= upto  # noqa: E731
        # hidden but never announced (that email failed): said here, also when it was in an earlier summary
        new_shares = [s for s in shares if (s["id"] not in told if s["status"] == "pending" else fresh(s["since"]))]
        new_texts = [t for t in texts if fresh(t["created"])]
        self.dirty = any(int(x) > upto for x in [*[s["since"] for s in shares], *[t["created"] for t in texts]])
        if not new_shares and not new_texts:
            return False
        why: dict[str, int] = {}
        for r in [x for s in new_shares for x in s["why"].split(",")] + [t["reason"] for t in new_texts]:
            why[r] = why.get(r, 0) + 1
        oldest = min([int(s["since"]) for s in shares] + [int(t["created"]) for t in texts])
        ok = await send(f"{len(new_shares) + len(new_texts)} yeni bildirim", [
            f"Yeni bildirim: {len(new_shares)} Keşfet paylaşımı, {len(new_texts)} içerik bildirimi.",
            f"Sebep: {reasons_line(why)}.",
            f"Toplam bekleyen: {len(shares) + len(texts)}. En eskisi {waited(oldest, at)} bekliyor."], self.link, f"digest-{at // DIGEST_S}")
        if not ok:
            self.dirty, self._retry_at = True, at + RETRY_S
            return False
        state["digest_at"] = at
        state["told"] = [*state["told"], *[s["id"] for s in new_shares if s["status"] == "pending"]][-200:]
        await self._keep()
        return True

    # -- limits
    async def check_limits(self) -> list[str]:
        """One email a day for each limit that is full; the database's also at 80%, because when it is full the app stands
        still and it is too late to act."""
        if not TO:
            return []
        rows, stored = await self.limits(), self.storage()
        try:
            state = await self._load()
        except Exception:  # no database to ask: go by memory (Resend's key still stops a repeat after a restart)
            state = None
        sent = self._limits_sent = {**(state["limits"] if state else {}), **self._limits_sent}
        day, due = d1._today(), []
        for r in rows:
            level = FULL if r["pct"] >= FULL else WARN if r["d1"] and r["pct"] >= WARN else 0
            if level and sent.get(r["key"], ["", 0]) < [day, level]:
                due.append((r, level))
        # storage fills up over weeks, so it is said once a week
        week, filling = time.strftime("%G-W%V", time.gmtime(now())), []
        for r in stored:
            level = {"full": FULL, "warn": WARN}.get(r["level"], 0)
            if level and sent.get(r["key"], ["", 0]) < [week, level]:
                filling.append((r, level))
        if filling and await send("Depolama doldu" if any(level == FULL for _, level in filling) else "Depolama dolmak üzere",
                                  [f"{r['label']}: %{int(r['pct'])} ({_n(int(r['used']))} / {_n(r['limit'])} MB)." for r, _ in filling]
                                  + ["Veritabanı dolunca yeni kayıt yazılamaz. Görsel deposu dolunca çalışmaya devam eder, fazlası ücretlidir."],
                                  self.link, f"storage-{week}-" + "-".join(sorted(f"{r['key']}{level}" for r, level in filling))):
            for r, level in filling:
                sent[r["key"]] = [week, level]
            if state:
                state["limits"] = sent
                await self._keep()
        else:
            filling = []
        said = [r["key"] for r, _ in filling]
        if not due:
            return said
        name = "-".join(sorted(f"{r['key']}{level}" for r, level in due))
        full = any(level == FULL for _, level in due)
        if not await send("Günlük sınır doldu" if full else "Günlük sınır dolmak üzere",
                          [f"{r['label']}: %{int(r['pct'])} ({_n(r['used'])} / {_n(r['limit'])})." for r, _ in due]
                          + ["Sayaçlar her gece 00.00 UTC'de (İstanbul saatiyle 03.00) sıfırlanır."], self.link, f"limit-{day}-{name}"):
            return said
        for r, level in due:
            sent[r["key"]] = [day, level]
        if state:
            state["limits"] = sent
            await self._keep()
        return said + [r["key"] for r, _ in due]

    # -- the clock
    async def tick(self) -> None:
        if self._lock.locked():
            return
        async with self._lock:
            try:
                await self.digest()
            except Exception as e:
                log.warning("report summary failed: %s", type(e).__name__)
            if now() - self._looked_at >= LIMITS_EVERY_S:
                self._looked_at = now()
                try:
                    await self.check_limits()
                except Exception as e:
                    log.warning("limit check failed: %s", type(e).__name__)
