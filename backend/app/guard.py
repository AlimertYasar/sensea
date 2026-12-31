"""Two protections every request passes: a size limit, and no lost result when the connection drops."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time
from collections import defaultdict
from typing import Awaitable, Callable

from . import blocks

MAX_BODY = int(os.getenv("SENSEA_MAX_BODY_MB", "16")) * 1024 * 1024  # the server has 512 MB of memory in total

# Before the body is read nobody knows whose it is, so what many callers send at once counts together, not only each request.
STRANGER = 64 * 1024                 # enough for everything that works without an account; more needs a session that exists
TINY = 4 * 1024                      # a sign-in: always let through
STRANGERS_TOGETHER = 24 * 1024 * 1024
ACCOUNT_TOGETHER = 40 * 1024 * 1024  # several photos of one phone at once
ALL_TOGETHER = 96 * 1024 * 1024      # held until its request is answered
STALL_S, UPLOAD_S = 30, 180          # nothing arrives for so long, and the whole upload

KEY_RE = re.compile(rb"^[A-Za-z0-9_-]{16,64}$")
KEEP_S = 600                    # how long a finished answer waits for its phone
KEEP_BYTES = 40 * 1024 * 1024   # all waiting answers together
KEEP_COUNT = 2000


async def _refuse(send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


class BodyLimit:
    """Reads the body before anything else does, and refuses what would use up the memory: one that is over MAX_BODY (whether the
    length is announced or not), a big one from someone without an account, and more than the server can hold at once.

    `known(token)`: the account behind a session token, None when there is none. Without it (tests) everybody is known."""

    def __init__(self, app, known: Callable[[bytes], Awaitable[str | None]] | None = None):
        self.app, self.known = app, known
        self.held: dict[str, int] = defaultdict(int)  # bytes in memory now, by account ("" = strangers)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        mine: list = ["", 0]  # whose bytes these count as, how many
        try:
            try:
                body = await self._read(dict(scope["headers"]), receive, mine)
            except Refused as e:
                return await _refuse(send, e.status, e.detail)
            if body is not None:  # None: the caller left before it was complete
                await self.app(scope, _replay_body(body, receive), send)
        finally:
            self._hold(mine, -mine[1])

    def _hold(self, mine: list, n: int) -> None:
        who = mine[0]
        mine[1] += n
        self.held[who] += n
        if not self.held[who]:
            del self.held[who]

    async def _who(self, headers: dict) -> str:
        if self.known is None:
            return "all"
        auth = headers.get(b"authorization", b"")
        try:
            who = await self.known(auth[7:].strip()) if auth[:7].lower() == b"bearer " else await self.known(b"")
        except Exception as e:  # the database doesn't answer
            raise Refused(503, "SERVER_BUSY") from e
        if not who:
            raise Refused(401, "AUTH_REQUIRED") if auth else Refused(413, "TOO_LARGE")
        return who

    async def _read(self, headers: dict, receive, mine: list) -> bytes | None:
        length = headers.get(b"content-length", b"")
        if length.isdigit() and int(length) > MAX_BODY:
            raise Refused(413, "TOO_LARGE")
        if length.isdigit() and int(length) > STRANGER:
            mine[0] = await self._who(headers)
        parts, size, until = [], 0, time.monotonic() + UPLOAD_S
        while True:
            try:
                m = await asyncio.wait_for(receive(), min(STALL_S, max(0.01, until - time.monotonic())))
            except TimeoutError as e:
                raise Refused(408, "TOO_SLOW") from e
            if m["type"] == "http.disconnect":
                return None
            part = m.get("body", b"")
            size += len(part)
            if size > MAX_BODY:
                raise Refused(413, "TOO_LARGE")
            if size > STRANGER and not mine[0]:
                who, n = await self._who(headers), mine[1]
                self._hold(mine, -n)
                mine[0] = who
                self._hold(mine, n)
            parts.append(part)
            self._hold(mine, len(part))
            full = self.held[mine[0]] > ACCOUNT_TOGETHER or sum(self.held.values()) > ALL_TOGETHER if mine[0] \
                else self.held[""] > STRANGERS_TOGETHER
            if full and size > TINY:
                raise Refused(503, "SERVER_BUSY")
            if not m.get("more_body"):
                return b"".join(parts)


async def _read(receive) -> bytes | None:
    """The whole body (its size was checked by BodyLimit); None when the caller left before it was complete."""
    parts = []
    while True:
        m = await receive()
        if m["type"] == "http.disconnect":
            return None
        parts.append(m.get("body", b""))
        if not m.get("more_body"):
            return b"".join(parts)


def _replay_body(body: bytes, then):
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return await then()
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}
    return receive


async def _never():
    await asyncio.Event().wait()


class _Answer:
    def __init__(self, task: asyncio.Task):
        self.task, self.at = task, time.monotonic()
        self.messages: list[dict] = []
        self.asked_by: list[str] = []

    @property
    def size(self) -> int:
        return sum(len(m.get("body", b"")) for m in self.messages)


class KeepResults:
    """A picture takes up to two minutes. When the phone is locked meanwhile, the connection drops, and the finished (paid
    and counted) picture had nowhere to go. A request with an X-Request-Key goes on without its caller, and the same
    account asking again with the same key gets that answer instead of a second picture.

    An account that is blocked while its request runs, or while its answer waits here, gets nothing: 401, as for any
    session that ended. That goes for requests without a key too."""

    def __init__(self, app):
        self.app = app
        self._answers: dict[str, _Answer] = {}

    async def __call__(self, scope, receive, send):
        headers = dict(scope["headers"]) if scope["type"] == "http" else {}
        key, who = headers.get(b"x-request-key", b""), headers.get(b"authorization", b"")
        if scope["type"] == "http" and who:
            scope["asked_by"] = []  # filled in once the account is known (blocks.asks)
        if not who or scope["method"] != "POST" or not KEY_RE.match(key):
            return await self.app(scope, receive, self._until_blocked(scope, send) if who and scope["type"] == "http" else send)
        name = hashlib.sha256(b"\n".join([who, scope["path"].encode(), key])).hexdigest()
        self._tidy()
        answer = self._answers.get(name)
        if answer is None:
            body = await _read(receive)
            if body is None:
                return
            answer = self._answers.get(name)  # the same key may have arrived meanwhile
        if answer is None:
            messages: list[dict] = []

            async def collect(m):
                messages.append(m)

            answer = _Answer(asyncio.create_task(self.app(scope, _replay_body(body, _never), collect)))
            answer.messages, answer.asked_by = messages, scope["asked_by"]
            self._answers[name] = answer
        try:
            await asyncio.shield(answer.task)
        except Exception:
            self._answers.pop(name, None)  # a crash is no answer: the next try starts anew
            raise
        if blocks.refused(answer.asked_by, answer.at):
            self._answers.pop(name, None)
            return await _refuse(send, 401, "AUTH_REQUIRED")
        if answer.messages[0]["status"] >= 400:  # nothing was made (and nothing is counted): asking again may work
            self._answers.pop(name, None)
        for m in list(answer.messages):
            await send(m)

    @staticmethod
    def _until_blocked(scope, send):
        began, closed = time.monotonic(), False

        async def out(m):
            nonlocal closed
            if m["type"] == "http.response.start" and blocks.refused(scope["asked_by"], began):
                closed = True
                await _refuse(send, 401, "AUTH_REQUIRED")
            elif not closed:
                await send(m)
        return out

    def _tidy(self) -> None:
        now = time.monotonic()
        done = [(k, a) for k, a in self._answers.items() if a.task.done()]
        total = sum(a.size for _, a in done)
        for k, a in done:  # oldest first
            if now - a.at > KEEP_S or total > KEEP_BYTES or len(self._answers) > KEEP_COUNT:
                total -= a.size
                del self._answers[k]
