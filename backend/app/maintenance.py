"""Maintenance mode: a switch and a short text, set from the admin panel and kept in the database."""
from __future__ import annotations

import json
import logging
import time

log = logging.getLogger("sensea")

CACHE_S = 10  # every API request asks, so the database is read at most this often
OFF = {"on": False, "tr": "", "en": "", "since": None}
_state: dict = OFF
_read_at: float | None = None


async def read(q, fresh: bool = False) -> dict:
    """The current state. If the database can't be read, the last known one (at first: off)."""
    global _state, _read_at
    now = time.monotonic()
    if not fresh and _read_at is not None and now - _read_at < CACHE_S:
        return _state
    _read_at = now  # set first, so requests arriving meanwhile don't all read
    try:
        rows = await q("SELECT value FROM settings WHERE key='maintenance'")
        _state = {**OFF, **json.loads(rows[0]["value"])} if rows else OFF
    except Exception as exc:
        log.warning("maintenance state not read: %s", type(exc).__name__)
        if fresh:
            raise
    return _state


async def write(q, on: bool, tr: str, en: str) -> dict:
    global _state, _read_at
    before = await read(q, fresh=True)
    since = (before["since"] if before["on"] else int(time.time())) if on else None
    new = {"on": on, "tr": tr.strip(), "en": en.strip(), "since": since}
    await q("INSERT INTO settings (key, value) VALUES ('maintenance', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(new, ensure_ascii=False),))
    _state, _read_at = new, time.monotonic()
    return new
