"""Two protections every request passes: a size limit, and no lost result when the connection drops."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time

from . import blocks

MAX_BODY = int(os.getenv("SENSEA_MAX_BODY_MB", "16")) * 1024 * 1024  # the server has 512 MB of memory in total

KEY_RE = re.compile(rb"^[A-Za-z0-9_-]{16,64}$")
KEEP_S = 600                    # how long a finished answer waits for its phone
KEEP_BYTES = 40 * 1024 * 1024   # all waiting answers together


async def _refuse(send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


class TooLarge(Exception):
    pass


class BodyLimit:
    """Refuses a body over MAX_BODY, whether the length is announced or not: reading it would use up the memory."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > MAX_BODY:
            return await _refuse(send, 413, "TOO_LARGE")
        if length.isdigit() or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        # no length: read it here, counting
        try:
            body = await _read(receive)
        except TooLarge:
            return await _refuse(send, 413, "TOO_LARGE")
        if body is not None:
            await self.app(scope, _replay_body(body, receive), send)


async def _read(receive) -> bytes | None:
    """The whole body; None when the caller left before it was complete."""
    parts, size = [], 0
    while True:
        m = await receive()
        if m["type"] == "http.disconnect":
            return None
        parts.append(m.get("body", b""))
        size += len(parts[-1])
        if size > MAX_BODY:
            raise TooLarge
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
        if answer.messages[0]["status"] >= 500:  # nothing was made (and nothing is counted): asking again may work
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
            if now - a.at > KEEP_S or total > KEEP_BYTES:
                total -= a.size
                del self._answers[k]
