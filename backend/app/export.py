"""Everything kept about one account, as a ZIP: `account.json`, `data.json` and the pictures.

Built on disk, one picture at a time, because the server has little memory. Left out on purpose: the password hash, session
keys and reset codes (a stolen file must not open the account) and anything that names another person.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import tempfile
import time
import zipfile
from datetime import datetime, timezone

from . import discover, invites, look_photos, points
from .points_rules import PACKS

log = logging.getLogger("sensea")
PAGE = 40
EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _when(ts) -> str | None:
    return datetime.fromtimestamp(int(ts), timezone.utc).isoformat() if ts else None


def _json(z: zipfile.ZipFile, name: str, value) -> None:
    z.writestr(name, json.dumps(value, ensure_ascii=False, indent=2))


def _lift(z: zipfile.ZipFile, value, name: str):
    """The same value with its inline pictures (data URIs) written as files and replaced by their file names."""
    if isinstance(value, dict):
        return {k: _lift(z, v, f"{name}-{k}") for k, v in value.items()}
    if isinstance(value, list):
        return [_lift(z, v, f"{name}-{n}") for n, v in enumerate(value)]
    if isinstance(value, str) and value.startswith("data:image/"):
        head, _, body = value.partition(",")
        path = f"pictures/{name}.{EXT.get(head[5:].split(';')[0], 'img')}"
        try:
            z.writestr(path, base64.b64decode(body), zipfile.ZIP_STORED)
            return path
        except ValueError:
            return value
    return value


def _wardrobe(k: str, v):
    """A piece's photos are synced as bare base64: named for what they are, so they become files."""
    if not k.startswith("p:") or not isinstance(v, dict):
        return v
    kinds = {"/9j/": "jpeg", "iVBOR": "png", "UklGR": "webp"}  # how each format begins in base64
    kind = lambda x: next((t for head, t in kinds.items() if isinstance(x, str) and x.startswith(head)), None)  # noqa: E731
    return {n: f"data:image/{kind(x)};base64,{x}" if kind(x) else x for n, x in v.items()}


def _vote_page(s: dict) -> dict:
    page = json.loads(s["payload"] or "{}")
    if page.get("image"):
        page["image"] = "data:image/jpeg;base64," + page["image"]
    return {"id": s["id"], "created": _when(s["created"]), "up": s["up"], "down": s["down"], **{k: v for k, v in page.items() if v not in (None, "")}}


async def _account(z: zipfile.ZipFile, accounts, usage, u: dict) -> dict:
    uid, key, q = u["id"], f"u:{u['id']}", accounts.q
    consents, counters, activity, credits, purchases, reports, shares, invited, pts = await asyncio.gather(
        accounts.consents(uid),
        q("SELECT kind, period, n FROM usage WHERE user IN (?, ?) ORDER BY period, kind", (key, u.get("store_sub") or key)),
        q("SELECT ts, kind, ip, device FROM activity WHERE user=? ORDER BY ts", (key,)),
        usage.credits(key),
        q("SELECT product, n, ts FROM credit_purchases WHERE user=? ORDER BY ts", (key,)),
        q("SELECT created, target, reason, note, summary FROM reports WHERE user_id=? ORDER BY created", (uid,)),
        q("SELECT id, created, up, down, payload FROM shares WHERE user_id=? ORDER BY created", (uid,)),
        invites.for_export(q, u), points.for_export(q, uid))
    return {
        "id": uid, "email": u.get("email"), "name": u.get("name"), "created": _when(u.get("created")),
        "sign_in_with": [p for p in (u.get("providers") or "").split(",") if p], "last_used_day": u.get("seen_day"),
        "plan": {"store": u.get("store_tier"), "store_until": _when(u.get("store_until")),
                 "given": u.get("granted_tier"), "given_until": _when(u.get("granted_until"))},
        "invites": invited,
        "points": pts,
        "consents": [{"text": c["kind"], "version": c["version"], "given": bool(int(c["given"])), "at": _when(c["at"]),
                      "where": c["via"]} for c in consents],
        "older_consent_at": _when(u.get("consent_at")),
        "usage_counters": counters,
        "security_log": [{"at": _when(a["ts"]), "what": a["kind"], "network_hash": a["ip"], "device_hash": a["device"]} for a in activity],
        "product_photo_credits": credits,
        "product_photo_purchases": [{"product": p["product"], "photos": p["n"], "at": _when(p["ts"])} for p in purchases if p["product"] not in PACKS],
        "point_purchases": [{"product": p["product"], "points": p["n"], "at": _when(p["ts"])} for p in purchases if p["product"] in PACKS],
        "content_reports": [{**r, "created": _when(r["created"]), "summary": json.loads(r["summary"] or "{}")} for r in reports],
        "vote_pages": [_lift(z, _vote_page(s), f"vote-{s['id']}") for s in shares],
    }


async def _discover(d: discover.Discover, z: zipfile.ZipFile, uid: str) -> dict:
    out: dict = {"shares": []}
    for r in await d.q("SELECT * FROM discover_shares WHERE user_id=? ORDER BY created", (uid,)):
        s = discover._row(r)
        files = []
        for k in discover.keys_of(s["id"], s) if s["status"] != "removed" else []:
            files += await _picture(d.store, z, k, f"discover-{s['id']}-{k.rsplit('/', 1)[1]}")
        out["shares"].append({**{k: v for k, v in s.items() if k not in ("user_id", "mark")}, "files": files})
    for kind, (table, _) in discover.MARKS.items():
        out[kind] = await d.q(f"SELECT share_id, created FROM {table} WHERE user_id=?", (uid,))
    out["reported"] = await d.q("SELECT share_id, reason, created FROM share_reports WHERE user_id=?", (uid,))
    out["blocked_people"] = len(await d.q("SELECT author_id FROM share_blocks WHERE user_id=? "
                                             "UNION ALL SELECT author_id FROM share_mutes WHERE user_id=?", (uid, uid)))  # who they are is theirs
    return out


async def _picture(storage, z: zipfile.ZipFile, key: str, name: str) -> list[str]:
    try:
        data = await storage.get(key) if storage else None
    except Exception as exc:  # one picture missing is no reason to refuse the rest
        log.warning("export: picture not read: %s", type(exc).__name__)
        data = None
    if data is None:
        return []
    await asyncio.to_thread(z.writestr, f"pictures/{name}", data, zipfile.ZIP_STORED)
    return [f"pictures/{name}"]


async def build(accounts, usage, d: discover.Discover, photos: look_photos.LookPhotos, u: dict) -> str:
    """Writes the ZIP and returns its path; the caller deletes it."""
    fd, path = tempfile.mkstemp(prefix="export-", suffix=".zip")
    os.close(fd)
    uid = u["id"]
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            _json(z, "account.json", {"made_at": _when(time.time()), **await _account(z, accounts, usage, u)})
            data: dict = {}
            last = ""
            while True:  # wardrobe photos are big: a few items at a time
                keys = await accounts.q("SELECT k FROM user_data WHERE user_id=? AND k>? AND v IS NOT NULL ORDER BY k LIMIT ?",
                                        (uid, last, PAGE))
                if not keys:
                    break
                rows = await accounts.q("SELECT k, v FROM user_data WHERE user_id=? AND k>? AND k<=? AND v IS NOT NULL ORDER BY k",
                                          (uid, last, keys[-1]["k"]), alone=True)
                for r in await accounts.photos.resolve(rows):  # a photo that can't be read now stops the download: better than a gap
                    name = "".join(c if c.isalnum() or c in "-_" else "-" for c in r["k"])
                    data[r["k"]] = await asyncio.to_thread(_lift, z, _wardrobe(r["k"], json.loads(r["v"])), name)
                last = keys[-1]["k"]
            _json(z, "data.json", data)
            looks = []
            for r in await photos.q("SELECT * FROM look_photos WHERE user_id=? AND gone=0", (uid,)):
                files = []
                for k in look_photos.keys_of(r):
                    files += await _picture(photos.store, z, k, f"outfit-{r['entry_id']}-{r['idx']}-{k.rsplit('/', 1)[1]}")
                looks.append({"outfit": r["entry_id"], "index": int(r["idx"]), "files": files})
            _json(z, "outfit-pictures.json", looks)
            _json(z, "discover.json", await _discover(d, z, uid))
        return path
    except BaseException:
        os.unlink(path)
        raise
