"""Requests to Cloudflare D1, kept under the limit of its REST API.

Cloudflare allows 1,200 API requests in five minutes for the whole account. One more, and every request is refused for the
next five minutes: the app is down for everybody. So queries that wait at the same moment travel together in one request
(D1 runs them as one transaction), and the requests are paced: a calm server sends each query at once, a busy one sends
fewer and fuller requests.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Awaitable, Callable

import httpx

log = logging.getLogger("sensea")

# BURST + WINDOW_S * RATE is the most that can be sent in five minutes: 1,140, below Cloudflare's 1,200.
BURST = int(os.getenv("SENSEA_D1_BURST", "300"))
RATE = float(os.getenv("SENSEA_D1_RATE", "2.8"))
MAX_QUERIES = 100        # in one request
MAX_CHARS = 1_000_000    # in one request (a wardrobe photo alone can be 400,000)
MAX_WAIT_S = 20          # a query that couldn't be sent for this long is given up
DAY_LIMIT = {"read": 5_000_000, "write": 100_000}  # rows a day on the free plan; past it every query fails until midnight UTC
_USED_UP = re.compile(r"daily row (read|write) limit", re.IGNORECASE)
SIZE_LIMIT = 500_000_000  # bytes one database may hold on the free plan; past it nothing can be added
BLOCKED_S = 10           # after a 429: how long until the next try


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class DatabaseError(RuntimeError):
    """The database refused the query."""


class DatabaseBusy(DatabaseError):
    """The database can't be reached or takes no more requests now; the same query may work later."""


class _Query:
    __slots__ = ("sql", "params", "alone", "at", "done")

    def __init__(self, sql: str, params: list[str], alone: bool):
        self.sql, self.params, self.alone = sql, params, alone
        self.at, self.done = time.monotonic(), asyncio.get_running_loop().create_future()

    @property
    def size(self) -> int:
        return len(self.sql) + sum(map(len, self.params))

    @property
    def reads(self) -> bool:
        return self.sql.lstrip()[:6].upper() == "SELECT"

    def fail(self, e: Exception) -> None:
        if not self.done.done():
            self.done.set_exception(e)


class D1:
    """`post(body)` sends one request to D1's query endpoint."""

    def __init__(self, post: Callable[[dict], Awaitable[httpx.Response]]):
        self._post = post
        self._queue: deque[_Query] = deque()
        self._sender: asyncio.Task | None = None
        self._flying: set[asyncio.Task] = set()
        self._tokens, self._filled_at = float(BURST), time.monotonic()
        self._blocked_until = 0.0
        self.rows: dict[tuple[str, str], int] = defaultdict(int)  # (day, read/write) -> rows, not yet written to `events`
        self.size: int | None = None  # bytes in the database, as Cloudflare says with every answer
        self.used_up: dict[str, str] = {}  # read/write -> the day Cloudflare said its limit is reached

    async def query(self, sql: str, params: list[str], alone: bool = False) -> list[dict]:
        """The rows of one statement. `alone`: in a request of its own, for a big answer or several statements."""
        q = _Query(sql, params, alone)
        self._queue.append(q)
        if self._sender is None or self._sender.done():
            self._sender = asyncio.create_task(self._send_all())
        return await q.done

    def _fill(self) -> None:
        now = time.monotonic()
        self._tokens = min(BURST, self._tokens + (now - self._filled_at) * RATE)
        self._filled_at = now

    def _pause(self) -> float:
        """Nothing while there is plenty left; the emptier, the longer queries are collected before the next request."""
        self._fill()
        if self._tokens < 1:
            return (1 - self._tokens) / RATE
        return max(0.0, 1 - self._tokens / (BURST / 2)) / RATE

    async def _send_all(self) -> None:
        while self._queue:
            await asyncio.sleep(self._pause())  # also lets everything that is ready to ask do so
            self._fill()
            if self._tokens < 1:
                continue
            batch = self._next()
            if not batch:
                continue
            self._tokens -= 1
            t = asyncio.create_task(self._send(batch))
            self._flying.add(t)
            t.add_done_callback(self._flying.discard)

    def _next(self) -> list[_Query]:
        batch: list[_Query] = []
        size, now = 0, time.monotonic()
        while self._queue and len(batch) < MAX_QUERIES:
            q = self._queue[0]
            if q.done.done():  # whoever asked is gone
                self._queue.popleft()
                continue
            if now - q.at > MAX_WAIT_S or now < self._blocked_until:
                self._queue.popleft()
                q.fail(DatabaseBusy("D1 takes no more requests now"))
                continue
            if batch and (q.alone or size + q.size > MAX_CHARS):
                break
            self._queue.popleft()
            batch.append(q)
            size += q.size
            if q.alone:
                break
        return batch

    async def _send(self, batch: list[_Query]) -> None:
        try:
            await self._try(batch)
        except Exception as e:  # nobody may be left waiting for ever
            for q in batch:
                q.fail(e)

    async def _try(self, batch: list[_Query], again: bool = True) -> None:
        body = {"sql": batch[0].sql, "params": batch[0].params} if len(batch) == 1 else \
            {"batch": [{"sql": q.sql, "params": q.params} for q in batch]}
        try:
            r = await self._post(body)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as e:  # never arrived
            return await self._later(batch, batch if again else [], type(e).__name__)
        except httpx.HTTPError as e:  # it may have run, so only reading is safe to repeat
            return await self._later(batch, [q for q in batch if q.reads] if again else [], type(e).__name__)
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code == 200 and data.get("success", False):
            if len(batch) > 1 and len(data["result"]) != len(batch):
                raise DatabaseError("D1 answered a different number of queries")
            for res in data["result"]:  # what Cloudflare itself counted for each statement
                meta = res.get("meta") or {}
                self.size = int(meta.get("size_after") or 0) or self.size
                for what, key in (("read", "rows_read"), ("write", "rows_written")):
                    if meta.get(key):
                        self.rows[_today(), what] += int(meta[key])
            for q, res in zip(batch, data["result"]):  # several statements in one query: the first one's rows
                if not q.done.done():
                    q.done.set_result(res.get("results") or [])
            return
        errors = str(data.get("errors"))[:200]
        for what in _USED_UP.findall(errors):
            self.used_up[what.lower()] = _today()
        if r.status_code == 429:
            self._blocked_until = time.monotonic() + BLOCKED_S
            log.error("D1 request limit reached: every query is refused for a while")
            return await self._later(batch, [], "429")
        if "overloaded" in errors.lower():  # turned away before it ran
            return await self._later(batch, batch if again else [], errors)
        if r.status_code >= 500:
            return await self._later(batch, [q for q in batch if q.reads] if again else [], f"{r.status_code} {errors}")
        if len(batch) > 1:  # one bad query undid the whole request: each on its own, so only that one fails
            for q in batch:
                q.alone = True
            self._queue.extendleft(reversed(batch))
            if self._sender is None or self._sender.done():
                self._sender = asyncio.create_task(self._send_all())
            return
        raise DatabaseError(f"D1 error {r.status_code}: {errors}")

    async def _later(self, batch: list[_Query], retry: list[_Query], why: str) -> None:
        for q in batch:
            if q not in retry:
                q.fail(DatabaseBusy(f"D1 unavailable: {why}"))
        if retry:
            log.warning("D1 request repeated: %s", why)
            await asyncio.sleep(0.5)
            self._fill()
            self._tokens -= 1
            await self._try(retry, again=False)
