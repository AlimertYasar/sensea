"""The realistic pictures of someone's outfits, kept with their account so a new phone or a reinstall shows them again.

Private: only the account that made a picture can read it, through this API (the bucket is never public). A picture whose
outfit isn't a favourite goes after a week; the outfit itself stays. The row of such a picture stays too (`gone`), so the
devices know to let go of their copy instead of sending it back.
"""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time
from collections import defaultdict

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import blocks, discover, discover_api, main

log = logging.getLogger("sensea")
router = APIRouter()

KEEP_S = 7 * 86400  # a picture nobody hearted lives this long after it was sent (or after the heart was taken back)
UPLOADS_PER_DAY = 200
BURST = 1500  # a new phone fetches every picture one by one

SCHEMA = [
    # one picture set per outfit. look = the outfit it shows (the app's fingerprint); pieces = JSON list of true/false.
    # seen = when it was sent, or last known to be a favourite
    "CREATE TABLE IF NOT EXISTS look_photos (id TEXT PRIMARY KEY, user_id TEXT, entry_id TEXT, idx INTEGER, look TEXT, "
    "pieces TEXT, seen INTEGER, gone INTEGER DEFAULT 0)",
    "CREATE UNIQUE INDEX IF NOT EXISTS look_photos_outfit ON look_photos (user_id, entry_id, idx)",
    "CREATE INDEX IF NOT EXISTS look_photos_seen ON look_photos (gone, seen)",
]
# only the few fields that matter: whole entries are long
ROWS = ("SELECT p.*, d.v IS NOT NULL AS there, json_extract(d.v, '$.feedback') AS feedback, json_extract(d.v, '$.favorite') AS favorite "
        "FROM look_photos p LEFT JOIN user_data d ON d.user_id = p.user_id AND d.k = 'e:' || p.entry_id ")


def keys_of(row: dict) -> list[str]:
    if int(row["gone"]):
        return []
    return [f"photos/{row['id']}/model.webp"] + [f"photos/{row['id']}/p{n}.webp" for n, p in enumerate(json.loads(row["pieces"])) if p]


def hearted(row: dict) -> bool:
    """The same rule as the app's normalizeEntry + isSaved; `favorite` alone is how old versions wrote it."""
    fb = json.loads(row["feedback"]) if row["feedback"] else {}
    return (isinstance(fb, dict) and fb.get(str(row["idx"])) == "like") or row["favorite"] == row["idx"]


class LookPhotos:
    def __init__(self, db, shares: discover.Discover):
        self._raw, self._setup, self._shares = db.q, db.setup, shares  # the storage and the list of files still to delete are Discover's
        self._ready = False
        self._setting_up = asyncio.Lock()
        self._swept: float | None = None
        self.locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    @property
    def store(self):
        return self._shares.store

    async def q(self, sql: str, params: list | tuple = ()) -> list[dict]:
        if not self._ready:
            async with self._setting_up:
                if not self._ready:
                    await self._setup(SCHEMA)
                    self._ready = True
        return await self._raw(sql, params)

    async def tidy(self, rows: list[dict]) -> list[dict]:
        """Applies the one-week rule. Returns the rows that are left."""
        now, out = int(time.time()), []
        for r in rows:
            if not r["there"]:  # the outfit was deleted
                await self._drop(r)
                continue
            if not int(r["gone"]):
                if hearted(r):
                    if now - int(r["seen"]) > 86400:
                        await self.q("UPDATE look_photos SET seen=? WHERE id=?", (now, r["id"]))
                elif now - int(r["seen"]) > KEEP_S:
                    keys = keys_of(r)
                    await self._shares._to_trash(keys)
                    await self.q("UPDATE look_photos SET gone=1 WHERE id=?", (r["id"],))
                    await self._shares.empty_trash(keys)
                    r = {**r, "gone": 1}
            out.append(r)
        return out

    async def _drop(self, r: dict) -> None:
        keys = keys_of(r)
        await self._shares._to_trash(keys)
        await self.q("DELETE FROM look_photos WHERE id=?", (r["id"],))
        await self._shares.empty_trash(keys)

    async def mine(self, user_id: str) -> list[dict]:
        return await self.tidy(await self.q(ROWS + "WHERE p.user_id=?", (user_id,)))

    async def sweep(self) -> None:
        """People who don't open the app: their week ends too. At most once an hour."""
        now = time.monotonic()
        if self._swept is not None and now - self._swept < 3600:
            return
        self._swept = now
        try:
            await self.tidy(await self.q(ROWS + "WHERE p.gone=0 AND p.seen<? ORDER BY p.seen LIMIT 200", (int(time.time()) - KEEP_S,)))
            await self._shares.empty_trash()
        except Exception as e:
            log.warning("photo sweep failed: %s", type(e).__name__)

    async def one(self, user_id: str, entry: str, idx: int) -> dict | None:
        rows = await self.q("SELECT * FROM look_photos WHERE user_id=? AND entry_id=? AND idx=?", (user_id, entry, idx))
        return rows[0] if rows else None

    async def add(self, user_id: str, body: "PhotoIn", model: bytes, pieces: list[bytes | None]) -> str:
        old = await self.one(user_id, body.entry, body.index)
        row = {"id": secrets.token_urlsafe(16), "gone": 0, "pieces": json.dumps([p is not None for p in pieces])}
        keys = keys_of(row)
        try:
            for key, data in zip(keys, [model, *[p for p in pieces if p is not None]]):
                await self.store.put(key, data)
            if old:
                await self._shares._to_trash(keys_of(old))
            await self.q("INSERT INTO look_photos (id, user_id, entry_id, idx, look, pieces, seen, gone) VALUES (?, ?, ?, ?, ?, ?, ?, 0) "
                         "ON CONFLICT(user_id, entry_id, idx) DO UPDATE SET id=excluded.id, look=excluded.look, pieces=excluded.pieces, "
                         "seen=excluded.seen, gone=0",
                         (row["id"], user_id, body.entry, body.index, body.look, row["pieces"], int(time.time())))
        except Exception:
            await self._shares._discard(keys)
            raise
        if old:
            await self._shares.empty_trash(keys_of(old))
        return row["id"]

    async def forget(self, user_id: str, entries: list[str]) -> None:
        """These outfits were deleted: their pictures go with them."""
        for e in entries:
            for r in await self.q("SELECT * FROM look_photos WHERE user_id=? AND entry_id=?", (user_id, e)):
                await self._drop(r)

    async def purge_user(self, user_id: str) -> None:
        for r in await self.q("SELECT * FROM look_photos WHERE user_id=?", (user_id,)):
            await self._drop(r)


_photos: LookPhotos | None = None


def store() -> LookPhotos:
    global _photos
    if _photos is None or _photos._shares is not discover_api.store():
        _photos = LookPhotos(main.accounts(), discover_api.store())
    return _photos


async def _user(request: Request, key: str | None) -> dict:
    main._check_key(key)
    u = await main.accounts().session_user(main._bearer(request))
    if not u:
        raise HTTPException(status_code=401, detail="AUTH_REQUIRED")
    blocks.asks(request, u["id"])
    main._burst(f"f:{u['id']}", BURST)
    return u


class PhotoIn(BaseModel):
    entry: str = Field(min_length=1, max_length=80)
    index: int = Field(ge=0, le=3)
    look: str = Field(min_length=1, max_length=40)
    image: str = Field(max_length=2_500_000)
    pieces: list[str | None] = Field(default_factory=list, max_length=8)


class PhotoRef(BaseModel):
    entry: str = Field(min_length=1, max_length=80)
    index: int = Field(ge=0, le=3)


@router.get("/v1/photos")
async def photos(request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _user(request, x_sensea_key)
    p = store()
    if p.store is None:
        return {"on": False, "photos": []}
    async with p.locks[u["id"]]:
        rows = await p.mine(u["id"])
    await p.sweep()
    return {"on": True, "photos": [{"id": r["id"], "entry": r["entry_id"], "index": int(r["idx"]), "look": r["look"],
                                    "pieces": json.loads(r["pieces"]), "gone": bool(int(r["gone"]))} for r in rows]}


@router.post("/v1/photos", status_code=201)
async def add(body: PhotoIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _user(request, x_sensea_key)
    p = store()
    if p.store is None:
        raise HTTPException(status_code=503, detail="PHOTOS_OFF")
    if not await p.q("SELECT k FROM user_data WHERE user_id=? AND k=? AND v IS NOT NULL", (u["id"], f"e:{body.entry}")):
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    who = f"u:{u['id']}"
    if not await main.usage().take(who, "look_photo_day", UPLOADS_PER_DAY):
        raise HTTPException(status_code=429, detail="PHOTO_LIMIT")
    model, = await asyncio.to_thread(discover.prepare, body.image, ("look",))
    pieces = [(await asyncio.to_thread(discover.prepare, x, ("look_piece",)))[0] if x else None for x in body.pieces]
    try:
        async with p.locks[u["id"]]:
            return {"id": await p.add(u["id"], body, model, pieces)}
    except Exception as e:
        log.warning("outfit picture not stored: %s", type(e).__name__)
        await main.usage().give_back(who, "look_photo_day")
        raise HTTPException(status_code=502, detail="PHOTO_FAILED") from e


@router.post("/v1/photos/remove", status_code=204)
async def remove(body: PhotoRef, request: Request, x_sensea_key: str | None = Header(default=None)):
    """The outfit changed (a piece was swapped): its picture no longer shows it."""
    u = await _user(request, x_sensea_key)
    p = store()
    async with p.locks[u["id"]]:
        r = await p.one(u["id"], body.entry, body.index)
        if r:
            await p._drop(r)


@router.get("/v1/photos/{pid}/{name}.webp")
async def picture(pid: str, name: str, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _user(request, x_sensea_key)
    p = store()
    rows = await p.q("SELECT * FROM look_photos WHERE id=? AND user_id=?", (pid, u["id"]))
    key = f"photos/{pid}/{name}.webp"
    data = await p.store.get(key) if rows and p.store and key in keys_of(rows[0]) else None
    if data is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return Response(data, media_type="image/webp", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
