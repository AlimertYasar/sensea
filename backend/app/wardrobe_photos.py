"""The synced photos of wardrobe pieces (`p:` items), kept in the private picture storage instead of the database.

The sync format is untouched: devices send and get the same JSON as ever. In `user_data.v` only a marker stays, which says
where the JSON is:  @<id>:<sha256 of the JSON>:<its length>.  It isn't valid JSON, so nothing a device sends can look like one.

Nothing is lost on the way: a file is read back and compared before the row points at it. Nothing is left behind either: every
file is written down in `wardrobe_trash` before it is stored, and again before a row lets go of it. `settle` looks whether a
row still points at the file, and deletes the file only if none does.
"""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import logging
import re
import secrets
import time
from collections import defaultdict
from typing import NamedTuple

from .storage import StorageError

log = logging.getLogger("sensea")

# Far above the plans (Plus: 400 pieces), against an account that fills the storage. Changes of photos already there always
# go through, whatever the plan became.
MAX_PHOTOS = 1_000
MAX_PHOTO_CHARS = 300_000_000
WAIT_S = 3600  # an unused file this old doesn't belong to a request that is still running
CHUNK = 50     # D1 takes at most 100 parameters in a query

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS wardrobe_trash (id TEXT PRIMARY KEY, user_id TEXT, k TEXT, created INTEGER)",
]
MARKED = "substr(v,1,1)='@'"
SIZE = f"(CASE WHEN {MARKED} THEN CAST(substr(v,90) AS INTEGER) ELSE LENGTH(v) END)"  # of the JSON, wherever it is
PHOTO = "k>='p:' AND k<'p;'"
_MARK = re.compile(r"^@([A-Za-z0-9_-]{22}):([0-9a-f]{64}):(\d+)$")


class Mark(NamedTuple):
    id: str
    sha: str
    size: int

    def __str__(self) -> str:
        return f"@{self.id}:{self.sha}:{self.size}"


def mark_of(v: str | None) -> Mark | None:
    m = _MARK.match(v or "")
    return Mark(m[1], m[2], int(m[3])) if m else None


def key_of(mark_id: str) -> str:
    return f"wardrobe/{mark_id}.json.gz"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class WardrobePhotos:
    """`db`: q(sql, params). `storage`: () -> storage.R2 / Folder / None; with None photos stay in the database."""

    def __init__(self, db, storage):
        self.q, self._storage = db.q, storage
        self.locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)  # one change of an account's photos at a time
        self._at_once = asyncio.Semaphore(6)

    @property
    def store(self):
        return self._storage()

    # -- one file
    async def _write(self, text: str, mark: Mark) -> None:
        """Stored, read back and compared."""
        body = await asyncio.to_thread(gzip.compress, text.encode(), 1)
        async with self._at_once:
            await self.store.put(key_of(mark.id), body)
            if await self.store.get(key_of(mark.id)) != body:
                raise StorageError("the stored photo is not what was sent")

    async def read(self, mark: Mark) -> str | None:
        """The JSON, or None when there is no such file. Raises StorageError when the storage can't be asked."""
        if self.store is None:
            raise StorageError("no storage")
        async with self._at_once:
            body = await self.store.get(key_of(mark.id))
        if body is None:
            return None
        try:
            text = (await asyncio.to_thread(gzip.decompress, body)).decode()
        except (OSError, EOFError, ValueError) as e:
            raise StorageError("unreadable photo") from e
        if _sha(text) != mark.sha:
            raise StorageError("damaged photo")
        return text

    async def resolve(self, rows: list[dict]) -> list[dict]:
        """Rows of user_data with the JSON back in `v`. One whose file is gone is left out: it was replaced or deleted a
        moment ago, and that change has a revision of its own."""
        async def one(r: dict) -> dict | None:
            mark = mark_of(r["v"])
            if mark is None:
                return r
            text = await self.read(mark)
            if text is None:
                log.error("wardrobe photo has no file: %s", mark.id)
                return None
            return {**r, "v": text}
        return [r for r in await asyncio.gather(*(one(r) for r in rows)) if r]

    # -- writing
    async def _note(self, rows: list[tuple[str, str, str]]) -> None:
        """(file, account, key): files that may have to go."""
        now = int(time.time())
        await asyncio.gather(*(self.q("INSERT INTO wardrobe_trash (id, user_id, k, created) VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                                      (*r, now)) for r in rows))

    async def put_away(self, user_id: str, items: dict[str, tuple[str | None, int]]) -> tuple[dict[str, str | None], list[str]]:
        """{key: (JSON or None = deleted, mtime)} -> {key: what belongs in the row}, and the files to `settle` afterwards.
        A key that the account has a newer version of is missing from the answer."""
        marks = ",".join("?" * len(items))
        there = {r["k"]: r for r in await self.q(
            f"SELECT k, mtime, CASE WHEN {MARKED} THEN v END AS v FROM user_data WHERE user_id=? AND k IN ({marks})", (user_id, *items))}
        out: dict[str, str | None] = {}
        new: list[tuple[str, Mark]] = []
        touched: list[tuple[str, str, str]] = []
        for k, (text, mtime) in items.items():
            row = there.get(k)
            if row and int(row["mtime"]) > mtime:
                continue
            old = mark_of(row["v"]) if row else None
            if text is not None and old and old.sha == _sha(text):
                out[k] = str(old)  # the same photo again
                continue
            if old:
                touched.append((old.id, user_id, k))
            if text is not None and self.store is not None:
                mark = Mark(secrets.token_urlsafe(16), _sha(text), len(text))
                new.append((text, mark))
                touched.append((mark.id, user_id, k))
                text = str(mark)
            out[k] = text
        await self._note(touched)
        await asyncio.gather(*(self._write(text, mark) for text, mark in new))
        return out, [t[0] for t in touched]

    async def settle(self, ids: list[str]) -> None:
        """A file a row points at stays, any other one goes. What can't be deleted now is tried again by `sweep`."""
        for n in range(0, len(ids), CHUNK):
            part = ids[n:n + CHUNK]
            rows = await self.q("SELECT t.id AS id, substr(d.v,1,23)='@' || t.id AS used FROM wardrobe_trash t LEFT JOIN user_data d "
                                f"ON d.user_id=t.user_id AND d.k=t.k WHERE t.id IN ({','.join('?' * len(part))})", part)
            done = [r["id"] for r in rows if int(r["used"] or 0)]

            async def drop(i: str) -> None:
                try:
                    if self.store is None:
                        raise StorageError("no storage")
                    async with self._at_once:
                        await self.store.delete(key_of(i))
                    done.append(i)
                except StorageError as e:
                    log.warning("wardrobe photo not deleted yet: %s", e)
            await asyncio.gather(*(drop(r["id"]) for r in rows if not int(r["used"] or 0)))
            if done:
                await self.q(f"DELETE FROM wardrobe_trash WHERE id IN ({','.join('?' * len(done))})", done)

    async def sweep(self) -> None:
        rows = await self.q("SELECT id FROM wardrobe_trash WHERE created<? LIMIT 200", (int(time.time()) - WAIT_S,))
        await self.settle([r["id"] for r in rows])

    # -- a deleted account
    async def let_go(self, user_id: str) -> None:
        """Before the account's rows are deleted: remember its files."""
        await self.q("INSERT INTO wardrobe_trash (id, user_id, k, created) SELECT substr(v,2,22), user_id, k, CAST(? AS INTEGER) "
                     f"FROM user_data WHERE user_id=? AND {PHOTO} AND {MARKED} ON CONFLICT(id) DO NOTHING", (int(time.time()), user_id))

    async def purge(self, user_id: str) -> None:
        """After they are deleted. Files that can't go now wait without a name on them."""
        rows = await self.q("SELECT id FROM wardrobe_trash WHERE user_id=?", (user_id,))
        if rows:
            try:
                await self.settle([r["id"] for r in rows])
            finally:
                await self.q("UPDATE wardrobe_trash SET user_id='', k='' WHERE user_id=?", (user_id,))

    # -- photos still in the database, from before
    async def waiting(self) -> int:
        rows = await self.q(f"SELECT COUNT(*) AS n FROM user_data WHERE {PHOTO} AND v IS NOT NULL AND NOT {MARKED}")
        return int(rows[0]["n"])

    async def move_some(self, most: int = 10) -> int:
        """Moves a few and returns how many. The row changes only after the file was read back, and only if nobody changed it
        meanwhile; revision and time stay, so no device downloads it again. Stopping anywhere loses nothing: what is still in
        the database is simply found next time."""
        if self.store is None:
            return 0
        moved = 0
        for r in await self.q(f"SELECT user_id, k, rev FROM user_data WHERE {PHOTO} AND v IS NOT NULL AND NOT {MARKED} LIMIT ?", (most,)):
            who, k, rev = r["user_id"], r["k"], r["rev"]
            async with self.locks[who]:
                rows = await self.q(f"SELECT v FROM user_data WHERE user_id=? AND k=? AND rev=? AND v IS NOT NULL AND NOT {MARKED}", (who, k, rev))
                if not rows:
                    continue
                text = rows[0]["v"]
                mark = Mark(secrets.token_urlsafe(16), _sha(text), len(text))
                await self._note([(mark.id, who, k)])
                await self._write(text, mark)
                moved += len(await self.q(f"UPDATE user_data SET v=? WHERE user_id=? AND k=? AND rev=? AND v IS NOT NULL AND NOT {MARKED} "
                                          "RETURNING rev", (str(mark), who, k, rev)))
                await self.settle([mark.id])
        return moved
