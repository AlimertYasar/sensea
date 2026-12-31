"""Discover: outfits people share with everyone. What may be shared, how pictures are prepared, and the database side.

Shared is ONLY what `ShareOutfitIn` lists. The sentence someone wrote about their day, the "why this outfit" text and any
location are not in it, and unknown fields are refused (extra="forbid"), so they cannot arrive by accident. Names people
typed for their own clothes are dropped too (the app shows the garment's type instead).

Ranking and filters: discover_feed.py. Pictures: storage.py. HTTP: discover_api.py.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import io
import json
import logging
import re
import secrets
import time
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import discover_feed
from .catalog import GARMENTS
from . import names, pictures
from .schemas import (EmotionKey, EmotionScore, Fit, Locale, Occasion, Pattern, Slot, Style, StyleMix, WardrobeItem, Prefs, Weather,
                      _norm_hex)

log = logging.getLogger("sensea")

POOL = 1000  # the newest shares the feed chooses from
POOL_S = 120  # other people's shares may show up this much later; a write on this server shows at once
HIDE_AT = 3  # reports from this many different people hide a share until the admin looks at it

SCHEMA = [
    # `shares` was taken by the ask-friends vote pages. status: live / pending (reported, waits for the admin) / removed.
    # author = the name shown with it, '' = anonymous. mark = same outfit of the same person (no double shares).
    "CREATE TABLE IF NOT EXISTS discover_shares (id TEXT PRIMARY KEY, user_id TEXT, created INTEGER, status TEXT, "
    "author TEXT, mark TEXT, payload TEXT, likes INTEGER DEFAULT 0, saves INTEGER DEFAULT 0, wears INTEGER DEFAULT 0)",
    "CREATE INDEX IF NOT EXISTS discover_shares_feed ON discover_shares (status, created)",
    "CREATE UNIQUE INDEX IF NOT EXISTS discover_shares_mark ON discover_shares (user_id, mark)",
    *(stmt for t in ("share_likes", "share_saves", "share_wears", "share_hidden") for stmt in (
        f"CREATE TABLE IF NOT EXISTS {t} (share_id TEXT, user_id TEXT, created INTEGER, PRIMARY KEY (share_id, user_id))",
        f"CREATE INDEX IF NOT EXISTS {t}_user ON {t} (user_id)")),
    "CREATE TABLE IF NOT EXISTS share_reports (share_id TEXT, user_id TEXT, reason TEXT, created INTEGER, "
    "resolved INTEGER DEFAULT 0, PRIMARY KEY (share_id, user_id))",
    # user_id doesn't want to see what `author_id` shares under their name (name = what it said when it was blocked)
    "CREATE TABLE IF NOT EXISTS share_blocks (user_id TEXT, author_id TEXT, name TEXT, created INTEGER, "
    "PRIMARY KEY (user_id, author_id))",
    # ... or what they share anonymously. Kept apart: one block never touches the other kind, or it would tell who is behind it
    "CREATE TABLE IF NOT EXISTS share_mutes (user_id TEXT, author_id TEXT, created INTEGER, PRIMARY KEY (user_id, author_id))",
    "CREATE TABLE IF NOT EXISTS share_bans (user_id TEXT PRIMARY KEY, created INTEGER)",
    # pictures that must go; a row leaves once the storage confirmed the deletion
    "CREATE TABLE IF NOT EXISTS share_trash (path TEXT PRIMARY KEY, created INTEGER)",
]
MARKS = {"like": ("share_likes", "likes"), "save": ("share_saves", "saves"), "wear": ("share_wears", "wears"),
         "hide": ("share_hidden", None)}

# what blocked accounts did stays in the tables but counts for nothing, so it is back when the block is taken back
COUNTS = "user_id NOT IN (SELECT id FROM users WHERE blocked=1)"

# a name or title is no place for an address, a handle or a phone number
CONTACT_RE = re.compile(r"https?:|www\.|@|\b\w+\.(com|net|org|io|co|me|tr|app)\b|(?:\d[\s().-]?){7,}", re.IGNORECASE)


class DiscoverError(Exception):
    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code, self.status = code, status


# ---------------------------------------------------------------- what is shared
class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SharedItem(_Strict):
    slot: Slot
    type: str
    name: str = Field(default="", max_length=60)
    color_hex: str
    color_name: str = Field(default="", max_length=30)
    pattern: Optional[Pattern] = None
    own: bool = False  # from the sharer's own wardrobe
    image: Optional[str] = Field(default=None, max_length=1_600_000)  # the piece on white / transparent, never a user's photo

    _hex = field_validator("color_hex")(classmethod(lambda cls, v: _norm_hex(v)))

    @model_validator(mode="after")
    def _known(self):
        if GARMENTS.get(self.type) is None:
            raise ValueError("unknown garment type")
        if self.own:
            self.name = ""  # typed by the user: not shared
        return self


class ShareOutfitIn(_Strict):
    kind: Literal["outfit", "tryon"] = "outfit"  # "tryon" is always refused (made from the user's own photos)
    named: bool = False  # with the account's name; anonymous unless asked for
    title: str = Field(min_length=1, max_length=60)
    items: list[SharedItem] = Field(min_length=1, max_length=8)
    emotions: list[EmotionScore] = Field(min_length=1, max_length=8)
    styles: list[Style] = Field(min_length=1, max_length=3)
    occasion: Occasion = "everyday"
    weather: Optional[Weather] = None
    fit: Fit = "unisex"
    locale: Locale = "tr"
    image: Optional[str] = Field(default=None, max_length=2_000_000)  # the model photo


class FeedIn(StyleMix):
    emotions: list[EmotionKey] = Field(default_factory=list, max_length=8)
    looks: list[Style] = Field(default_factory=list, max_length=6)  # the style filter (`styles` = the viewer's own)
    occasions: list[Occasion] = Field(default_factory=list, max_length=6)
    fit: Optional[Fit] = None
    weather: Optional[Weather] = None
    offset: int = Field(default=0, ge=0, le=5000)

    def filters(self) -> dict:
        return {"emotions": self.emotions, "styles": self.looks, "occasions": self.occasions, "fit": self.fit,
                "weather": self.weather.model_dump() if self.weather else None}


# ---------------------------------------------------------------- pictures
SIZES = {"model": (720, 1080), "thumb": (360, 540), "piece": (480, 480),
         "look": (960, 1280), "look_piece": (640, 640)}  # the last two: look_photos.py


def _webp(im, size: tuple[int, int], quality: int) -> bytes:
    im = im.copy()
    im.thumbnail(size)
    out = io.BytesIO()
    im.save(out, "WEBP", quality=quality, method=4)  # a new file: no EXIF, no colour profile, no comments
    return out.getvalue()


def prepare(uri: str, kinds: tuple[str, ...]) -> list[bytes]:
    """A data URI re-encoded in the given sizes. Raises DiscoverError when it isn't a usable picture."""
    from PIL import Image, ImageOps

    try:
        raw = base64.b64decode(uri.split(",", 1)[1] if uri.startswith("data:") else uri, validate=True)
        im = pictures.load(raw)
        if min(im.size) < 32:
            raise ValueError("size")
        im = ImageOps.exif_transpose(im)
        alpha = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
        im = im.convert("RGBA" if alpha else "RGB")
        clean = Image.new(im.mode, im.size)
        clean.paste(im)
        return [_webp(clean, SIZES[k], 80) for k in kinds]
    except (ValueError, IndexError, OSError, SyntaxError, binascii.Error, Image.DecompressionBombError) as e:
        raise DiscoverError("IMAGE_INVALID", 422) from e


def contact_sheet(pieces: list[bytes]) -> bytes:
    """The piece pictures side by side on white, so one look (and one Claude call) covers them all."""
    from PIL import Image

    cell = 256
    cols = min(4, len(pieces))
    sheet = Image.new("RGB", (cols * cell, -(-len(pieces) // cols) * cell), "white")
    for n, data in enumerate(pieces):
        im = Image.open(io.BytesIO(data)).convert("RGBA")
        im.thumbnail((cell - 16, cell - 16))
        sheet.paste(im, (n % cols * cell + 8, n // cols * cell + 8), im)
    out = io.BytesIO()
    sheet.save(out, "JPEG", quality=82)
    return out.getvalue()


def data_uri(data: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


# ---------------------------------------------------------------- database
def _mark(user_id: str, body: ShareOutfitIn) -> str:
    same = [user_id, body.title, [(i.type, i.color_hex) for i in body.items], sorted((e.key, e.score) for e in body.emotions)]
    return hashlib.sha256(json.dumps(same).encode()).hexdigest()[:32]


def payload_of(body: ShareOutfitIn) -> dict:
    felt = sorted((e for e in body.emotions if e.score > 0), key=lambda e: -e.score) or body.emotions[:1]
    return {
        "title": body.title.strip(), "locale": body.locale, "fit": body.fit, "occasion": body.occasion,
        "styles": list(dict.fromkeys(body.styles)),
        "emotions": [{"key": e.key, "score": round(e.score, 3)} for e in felt[:4]],
        "temp": round(body.weather.temp_c) if body.weather else None,
        "condition": body.weather.condition if body.weather else None,
        "season": discover_feed.season(time.gmtime().tm_mon),
        "items": [{"slot": i.slot, "type": i.type, "name": i.name.strip(), "color_hex": i.color_hex,
                   "color_name": i.color_name.strip(), "own": i.own, "image": bool(i.image), **({"pattern": i.pattern} if i.pattern else {})} for i in body.items],
        "model": bool(body.image), "named": body.named,
    }


ID_LEN = 16  # token_urlsafe(12)


def keys_of(sid: str, p: dict) -> list[str]:
    """Where a share's pictures are kept. The id is random and says nothing about who shared it."""
    folder = p.get("folder") or sid  # another one once the links to the first had to stop working (Discover.new_links)
    return ([f"discover/{folder}/model.webp", f"discover/{folder}/thumb.webp"] if p["model"] else []) + [
        f"discover/{folder}/p{n}.webp" for n, i in enumerate(p["items"]) if i["image"]]


def _row(r: dict) -> dict:
    p, author = json.loads(r["payload"]), r["author"] or ""
    return {**p, "id": r["id"], "user_id": r["user_id"], "created": int(r["created"]), "status": r["status"],
            # named = shared with the name, also while the name can't be shown (unsuitable, or hidden by the admin)
            "author": author if names.ok(author) else "", "named": bool(author) or bool(p.get("named")), "emotion": p["emotions"][0]["key"],
            "likes": int(r["likes"]), "saves": int(r["saves"]), "wears": int(r["wears"])}


def share_of(path: str) -> str:
    """The share a picture belongs to."""
    return path.split("/")[1][:ID_LEN]


class Discover:
    def __init__(self, db, store):
        self._raw, self._setup = db.q, db.setup  # db: the accounts, whose database this shares
        self.store = store  # storage.R2 / Folder / None
        self._ready = False
        self._setting_up = asyncio.Lock()
        self._pool: list[dict] | None = None
        self._pool_at = 0.0
        self._swept: float | None = None

    async def q(self, sql: str, params: list | tuple = ()) -> list[dict]:
        if not self._ready:
            async with self._setting_up:
                if not self._ready:
                    await self._setup(SCHEMA)
                    self._ready = True
        return await self._raw(sql, params)

    # -- reading
    async def pool(self) -> list[dict]:
        """Everything anyone may see, newest first (banned and blocked accounts are left out)."""
        now = time.monotonic()
        if self._pool is None or now - self._pool_at > POOL_S:
            rows = await self.q(
                "SELECT s.* FROM discover_shares s WHERE s.status='live' "
                "AND s.user_id NOT IN (SELECT user_id FROM share_bans) "
                "AND s.user_id NOT IN (SELECT id FROM users WHERE blocked=1) ORDER BY s.created DESC LIMIT ?", (POOL,))
            pool = [_row(r) for r in rows]
            self._pool, self._pool_at = pool, now
            if self._swept is None or now - self._swept > 3600:
                self._swept = now
                await self.empty_trash()  # pictures the storage couldn't delete earlier
            return pool  # a write may have emptied self._pool meanwhile
        return self._pool

    async def viewer(self, user_id: str) -> dict:
        """What this person did: ids of liked / saved / worn / hidden / reported shares and the people they blocked."""
        kinds = [("like", "share_likes", "share_id"), ("save", "share_saves", "share_id"), ("wear", "share_wears", "share_id"),
                 ("hide", "share_hidden", "share_id"), ("report", "share_reports", "share_id"),
                 ("block", "share_blocks", "author_id"), ("mute", "share_mutes", "author_id")]
        out: dict[str, set[str]] = {k: set() for k, _, _ in kinds}
        for part in (kinds[:3], kinds[3:]):  # D1 refuses more than five SELECTs in one query
            sql = " UNION ALL ".join(f"SELECT '{k}' AS k, {col} AS id FROM {t} WHERE user_id=?" for k, t, col in part)
            for r in await self.q(sql, (user_id,) * len(part)):
                out[r["k"]].add(r["id"])
        return out

    @staticmethod
    def visible(s: dict, v: dict) -> bool:
        """A block covers either what a person shared under their name or what they shared anonymously, never both:
        otherwise blocking would tell who is behind the anonymous ones."""
        return s["id"] not in v["hide"] and s["id"] not in v["report"] and s["user_id"] not in v["block" if s["named"] else "mute"]

    async def feed(self, user_id: str, body: FeedIn, limit: int) -> tuple[list[dict], bool, list[dict], dict]:
        pool, v = await self.pool(), await self.viewer(user_id)
        less = [x for s in pool if s["id"] in v["hide"] for x in s["styles"]]
        seen = [s for s in pool if self.visible(s, v)]
        f = body.filters()
        ranked = discover_feed.rank(seen, f, time.time(), body.style_weights, less)
        page = ranked[body.offset:body.offset + limit]
        return page, len(ranked) > body.offset + limit, [] if ranked else discover_feed.relax(seen, f), v

    async def owner_blocked(self, s: dict) -> bool:
        return bool(await self.q("SELECT 1 AS n FROM users WHERE id=? AND blocked=1", (s["user_id"],)))

    async def share(self, sid: str) -> dict | None:
        rows = await self.q("SELECT * FROM discover_shares WHERE id=?", (sid,))
        return _row(rows[0]) if rows else None

    async def open_share(self, sid: str, user_id: str) -> dict:
        """A share this person may look at: live and by someone who is not banned, or their own."""
        s = await self.share(sid)
        if s and s["user_id"] == user_id and s["status"] != "removed":
            return s
        if not s or s["status"] != "live" or not any(x["id"] == sid for x in await self.pool()):
            raise DiscoverError("NOT_FOUND", 404)
        return s

    async def mine(self, user_id: str) -> list[dict]:
        return [_row(r) for r in await self.q("SELECT * FROM discover_shares WHERE user_id=? ORDER BY created DESC LIMIT 300", (user_id,))]

    # -- sharing
    async def banned(self, user_id: str) -> bool:
        return bool(await self.q("SELECT user_id FROM share_bans WHERE user_id=?", (user_id,)))

    async def same(self, user_id: str, body: ShareOutfitIn) -> dict | None:
        rows = await self.q("SELECT * FROM discover_shares WHERE user_id=? AND mark=?", (user_id, _mark(user_id, body)))
        return _row(rows[0]) if rows else None

    async def add(self, user_id: str, author: str, body: ShareOutfitIn, pictures: dict[str, bytes]) -> dict:
        """`pictures`: "model", "thumb", "p0".. -> webp. Nothing stays behind when a step fails."""
        sid, p = secrets.token_urlsafe(12), payload_of(body)
        keys = {k.rsplit("/", 1)[1][:-5]: k for k in keys_of(sid, p)}
        try:
            for name, key in keys.items():
                await self.store.put(key, pictures[name])
            await self.q("INSERT INTO discover_shares (id, user_id, created, status, author, mark, payload, likes, saves, wears) "
                         "VALUES (?, ?, ?, 'live', ?, ?, ?, 0, 0, 0)",
                         (sid, user_id, int(time.time()), author, _mark(user_id, body), json.dumps(p, ensure_ascii=False)))
        except Exception:
            await self._discard(list(keys.values()))
            raise
        self._pool = None
        return await self.share(sid)

    async def refresh_name(self, u: dict) -> None:
        """The account's name changed, or the admin hid it: what was shared with the name follows, anonymous ones stay so."""
        now = names.shown(u)
        await self.q("UPDATE discover_shares SET author=?, payload=json_set(payload, '$.named', 1) WHERE user_id=? "
                     "AND (author<>'' OR json_extract(payload, '$.named')=1)", (now, u["id"]))
        if not now:
            await self.q("UPDATE share_blocks SET name='' WHERE author_id=?", (u["id"],))
        self._pool = None

    async def _discard(self, keys: list[str]) -> None:
        """Delete pictures; what the storage can't delete now is written down and tried again later."""
        await self._to_trash(keys)
        await self.empty_trash(keys)

    async def _to_trash(self, keys: list[str]) -> None:
        for k in keys:
            await self.q("INSERT INTO share_trash (path, created) VALUES (?, ?) ON CONFLICT(path) DO NOTHING", (k, int(time.time())))

    async def empty_trash(self, keys: list[str] | None = None) -> int:
        """Returns how many pictures are still waiting."""
        if keys is None:
            keys = [r["path"] for r in await self.q("SELECT path FROM share_trash LIMIT 100")]
        left = 0
        for k in keys:
            try:
                if self.store is None:
                    raise RuntimeError("no storage")
                await self.store.delete(k)
                await self.q("DELETE FROM share_trash WHERE path=?", (k,))
            except Exception as e:
                left += 1
                log.warning("shared picture not deleted yet: %s", type(e).__name__)
        return left

    async def remove(self, s: dict, by_admin: bool = False) -> None:
        """Taken back by its owner: gone entirely. Taken down by the admin: pictures go, the row stays so the owner sees
        it was removed and the same outfit can't be shared again."""
        keys = keys_of(s["id"], s) if s["status"] != "removed" else []
        await self._to_trash(keys)  # first: a crash after this leaves nothing behind that nobody knows about
        if by_admin:
            await self.q("UPDATE discover_shares SET status='removed' WHERE id=?", (s["id"],))
            await self.q("UPDATE share_reports SET resolved=1 WHERE share_id=?", (s["id"],))
        else:
            for t in ("share_likes", "share_saves", "share_wears", "share_hidden", "share_reports"):
                await self.q(f"DELETE FROM {t} WHERE share_id=?", (s["id"],))
            await self.q("DELETE FROM discover_shares WHERE id=?", (s["id"],))
        self._pool = None
        await self.empty_trash(keys)

    async def purge_user(self, user_id: str) -> None:
        """The account is being deleted: its shares, their pictures, and every trace of it on other people's shares."""
        for r in await self.q("SELECT * FROM discover_shares WHERE user_id=?", (user_id,)):  # all of them: `mine` stops at 300
            await self.remove(_row(r))
        await self._recount(user_id, without=user_id)
        for table, _ in MARKS.values():
            await self.q(f"DELETE FROM {table} WHERE user_id=?", (user_id,))
        await self.q("DELETE FROM share_reports WHERE user_id=?", (user_id,))
        for t in ("share_blocks", "share_mutes"):
            await self.q(f"DELETE FROM {t} WHERE user_id=? OR author_id=?", (user_id, user_id))
        await self.q("DELETE FROM share_bans WHERE user_id=?", (user_id,))
        self._pool = None

    async def _recount(self, user_id: str, without: str = "") -> None:
        """The numbers on everything this account liked, saved or marked, counted anew. `without`: leaves that account out."""
        await asyncio.gather(*(self.q(
            f"UPDATE discover_shares SET {col}=(SELECT COUNT(*) FROM {t} m WHERE m.share_id=discover_shares.id AND m.user_id<>? AND m.{COUNTS}) "
            f"WHERE id IN (SELECT share_id FROM {t} WHERE user_id=?)", (without, user_id)) for t, col in MARKS.values() if col))
        self._pool = None

    async def blocked_changed(self, user_id: str) -> list[str]:
        """An account was blocked or let back in: its shares leave or return, the numbers follow. Returns the shares that its
        reports, counting again, hide."""
        await self._recount(user_id)
        hidden = await self.q(
            f"UPDATE discover_shares SET status='pending' WHERE status='live' AND id IN (SELECT share_id FROM share_reports WHERE user_id=? AND resolved=0) "
            f"AND (SELECT COUNT(*) FROM share_reports r WHERE r.share_id=discover_shares.id AND r.resolved=0 AND r.{COUNTS}) >= CAST(? AS INTEGER) "
            "RETURNING id", (user_id, HIDE_AT))
        self._pool = None
        return [r["id"] for r in hidden]

    async def new_links(self, user_id: str) -> None:
        """A link to a picture works for two days without a sign-in. When an account is blocked its pictures move, so the links
        people already have stop at once. One that can't be moved now stays where it is."""
        if self.store is None:
            return
        for r in await self.q("SELECT * FROM discover_shares WHERE user_id=? AND status<>'removed'", (user_id,)):
            s, folder = _row(r), f"{r['id']}-{secrets.token_urlsafe(12)}"
            old, new = keys_of(s["id"], s), keys_of(s["id"], {**s, "folder": folder})
            try:
                for a, b in zip(old, new):
                    data = await self.store.get(a)
                    if data is not None:
                        await self.store.put(b, data)
                await self.q("UPDATE discover_shares SET payload=json_set(payload, '$.folder', ?) WHERE id=?", (folder, s["id"]))
            except Exception as e:
                log.warning("shared pictures not moved: %s", type(e).__name__)
                await self._discard(new)
                continue
            await self._discard(old)
        self._pool = None

    # -- what viewers do
    async def mark(self, kind: str, s: dict, user_id: str, on: bool) -> tuple[bool, dict]:
        """Like / save / wear / hide, on or off. Asking twice changes nothing. (did it change, the share's counts now)"""
        table, col = MARKS[kind]
        if on:
            changed = await self.q(f"INSERT INTO {table} (share_id, user_id, created) VALUES (?, ?, ?) "
                                   "ON CONFLICT(share_id, user_id) DO NOTHING RETURNING share_id", (s["id"], user_id, int(time.time())))
        else:
            changed = await self.q(f"DELETE FROM {table} WHERE share_id=? AND user_id=? RETURNING share_id", (s["id"], user_id))
        if col and changed:
            await self.q(f"UPDATE discover_shares SET {col}=(SELECT COUNT(*) FROM {table} WHERE share_id=? AND {COUNTS}) WHERE id=?", (s["id"], s["id"]))
            self._pool = None
            s = await self.share(s["id"]) or s
        return bool(changed), s

    async def report(self, s: dict, user_id: str, reason: str) -> tuple[bool, bool]:
        """One report per person and share. The third person hides it until the admin decides. (is it new, did it hide
        the share just now)"""
        new = await self.q("INSERT INTO share_reports (share_id, user_id, reason, created, resolved) VALUES (?, ?, ?, ?, 0) "
                           "ON CONFLICT(share_id, user_id) DO NOTHING RETURNING share_id", (s["id"], user_id, reason, int(time.time())))
        hidden = await self.q("UPDATE discover_shares SET status='pending' WHERE id=? AND status='live' AND "
                              f"(SELECT COUNT(*) FROM share_reports WHERE share_id=? AND resolved=0 AND {COUNTS}) >= CAST(? AS INTEGER) RETURNING id",
                              (s["id"], s["id"], HIDE_AT))
        self._pool = None
        return bool(new), bool(hidden)

    async def block(self, s: dict, user_id: str) -> None:
        if s["user_id"] == user_id:
            raise DiscoverError("NOT_ALLOWED")
        if not s["named"]:
            await self.q("INSERT INTO share_mutes (user_id, author_id, created) VALUES (?, ?, ?) "
                         "ON CONFLICT(user_id, author_id) DO NOTHING", (user_id, s["user_id"], int(time.time())))
            return
        await self.q("INSERT INTO share_blocks (user_id, author_id, name, created) VALUES (?, ?, ?, ?) "
                     "ON CONFLICT(user_id, author_id) DO NOTHING", (user_id, s["user_id"], s["author"], int(time.time())))

    async def blocks(self, user_id: str) -> list[dict]:
        """The people someone blocked: a number to unblock them by and the name, never their account id. An anonymous one has
        no name and a number below zero."""
        rows = await self.q("SELECT rowid AS n, name, created FROM share_blocks WHERE user_id=? "
                            "UNION ALL SELECT -rowid AS n, '' AS name, created FROM share_mutes WHERE user_id=? ORDER BY 3 DESC", (user_id, user_id))
        return [{"n": int(r["n"]), "name": r["name"] if names.ok(r["name"] or "") else "", "created": int(r["created"])} for r in rows]

    async def unblock(self, user_id: str, n: int) -> None:
        await self.q(f"DELETE FROM {'share_blocks' if n >= 0 else 'share_mutes'} WHERE user_id=? AND rowid=?", (user_id, abs(n)))

    # -- admin
    def _seen_by_admin(self, r: dict) -> dict:
        s, why = _row(r), [w for w in (r["why"] or "").split(",") if w]
        pic = keys_of(s["id"], s)
        return {"id": s["id"], "user_id": s["user_id"], "email": r["email"], "author": s["author"], "named": s["named"],
                "name_hidden": bool(r["name_hidden"]), "status": s["status"],
                "created": s["created"], "since": int(r["since"]), "title": s["title"], "emotion": s["emotion"], "likes": s["likes"],
                "saves": s["saves"], "wears": s["wears"], "items": [i["name"] or i["type"] for i in s["items"]],
                "reasons": {w: why.count(w) for w in dict.fromkeys(why)},
                "image": self.store.url(pic[1 if s["model"] else 0]) if pic and self.store else None}

    async def reported(self) -> list[dict]:
        """Shares waiting for the admin, the longest waiting first. `since` = the oldest report that is still open.

        Reports of blocked accounts don't count. A share that was hidden with their help stays hidden and is looked at again
        (`short`): its 24 hours start anew with the block."""
        rows = await self.q(
            f"SELECT s.*, u.email AS email, u.name_hidden AS name_hidden, (SELECT GROUP_CONCAT(reason) FROM share_reports r WHERE r.share_id=s.id AND r.resolved=0 AND r.{COUNTS}) AS why, "
            f"COALESCE((SELECT MIN(created) FROM share_reports r WHERE r.share_id=s.id AND r.resolved=0 AND r.{COUNTS}), s.created) AS since, "
            "(SELECT MAX(COALESCE(b.blocked_at, r.created)) FROM share_reports r JOIN users b ON b.id=r.user_id WHERE r.share_id=s.id AND r.resolved=0 AND b.blocked=1) AS lost "
            "FROM discover_shares s LEFT JOIN users u ON u.id=s.user_id WHERE s.status='pending' OR (s.status='live' AND s.id IN "
            f"(SELECT share_id FROM share_reports WHERE resolved=0 AND {COUNTS})) ORDER BY since, s.id LIMIT 200")
        out = []
        for r in rows:
            short = r["status"] == "pending" and r["lost"] is not None and sum(bool(w) for w in (r["why"] or "").split(",")) < HIDE_AT
            out.append({**self._seen_by_admin({**r, "since": r["lost"] if short else r["since"]}), "short": short})
        return sorted(out, key=lambda s: (s["since"], s["id"]))

    async def admin_list(self) -> dict:
        reported, recent, bans, total, trash = await asyncio.gather(
            self.reported(),
            self.q("SELECT s.*, u.email AS email, u.name_hidden AS name_hidden, '' AS why, s.created AS since FROM discover_shares s LEFT JOIN users u ON u.id=s.user_id "
                   "WHERE s.status='live' ORDER BY s.created DESC LIMIT 24"),
            self.q("SELECT b.user_id AS id, b.created AS created, u.email AS email FROM share_bans b "
                   "LEFT JOIN users u ON u.id=b.user_id ORDER BY b.created DESC LIMIT 200"),
            self.q("SELECT status, COUNT(*) AS n FROM discover_shares GROUP BY status"),
            self.q("SELECT COUNT(*) AS n FROM share_trash"))
        return {"reported": reported, "recent": [self._seen_by_admin(r) for r in recent],
                "bans": [{"id": b["id"], "email": b["email"] or b["id"], "created": b["created"]} for b in bans],
                "counts": {r["status"]: int(r["n"]) for r in total}, "trash": int(trash[0]["n"]),
                "storage": self.store.name if self.store else None}

    async def approve(self, s: dict) -> None:
        """Looked at and fine: visible again, and it takes three new people to hide it again."""
        await self.q("UPDATE share_reports SET resolved=1 WHERE share_id=?", (s["id"],))
        await self.q("UPDATE discover_shares SET status='live' WHERE id=? AND status='pending'", (s["id"],))
        self._pool = None

    async def ban(self, user_id: str, on: bool) -> None:
        if on:
            await self.q("INSERT INTO share_bans (user_id, created) VALUES (?, ?) ON CONFLICT(user_id) DO NOTHING", (user_id, int(time.time())))
        else:
            await self.q("DELETE FROM share_bans WHERE user_id=?", (user_id,))
        self._pool = None
