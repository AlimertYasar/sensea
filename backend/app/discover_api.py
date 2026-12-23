"""Discover over HTTP: the feed, sharing, what viewers can do with a share, and the admin's part.

Nothing here ever returns who made an anonymous share, and no answer carries an account id (the admin's lists excepted).
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import discover, images, llm, main, storage, wardrobe_first
from .color_science import color_distance
from .discover import CONTACT_RE, Discover, DiscoverError, FeedIn, RemixIn, ShareOutfitIn
from .postprocess import finalize
from .schemas import Recommendation, RecommendRequest

log = logging.getLogger("sensea")
router = APIRouter()

SHARES_PER_DAY = int(os.getenv("SENSEA_SHARES_PER_DAY", "10"))
# every try, refused ones too (each costs a Claude check): never given back
SHARE_TRIES_PER_DAY = int(os.getenv("SENSEA_SHARE_TRIES_PER_DAY", str(SHARES_PER_DAY * 3)))
PAGE = 24
# looking around takes many small calls, so they are counted apart from the app's general limit
BURST = int(os.getenv("SENSEA_DISCOVER_RATE_LIMIT", str(max(300, main.BURST_LIMIT))))

_discover: Discover | None = None


def store() -> Discover:
    global _discover
    if _discover is None:
        u = main.usage()
        _discover = Discover(main.accounts().q, storage.from_env(None if u.d1 else u.path, main.PUBLIC_API_URL))
    return _discover


async def _viewer(request: Request, key: str | None) -> dict:
    main._check_key(key)
    u = await main.accounts().session_user(main._bearer(request))
    if not u:
        raise HTTPException(status_code=401, detail="AUTH_REQUIRED")
    main._burst(f"d:{u['id']}", BURST)
    return u


async def _count(u: dict, name: str) -> None:
    try:
        await main.usage().count_event(name, main.Accounts.server_tier(u) or "free")
    except Exception:
        pass


def _public(s: dict, user_id: str, v: dict) -> dict:
    """A share as others see it: no account id; only whether it is the caller's own."""
    st = store().store

    def url(name: str) -> str | None:
        return st.url(f"discover/{s['id']}/{name}.webp") if st else None

    return {
        "id": s["id"], "created": s["created"], "title": s["title"], "author": s["author"] or None, "mine": s["user_id"] == user_id,
        "emotions": s["emotions"], "styles": s["styles"], "occasion": s["occasion"], "fit": s["fit"], "locale": s["locale"],
        "weather": {"temp_c": s["temp"], "condition": s["condition"]} if s["temp"] is not None else None, "season": s["season"],
        "image": url("model") if s["model"] else None, "thumb": url("thumb") if s["model"] else None,
        "items": [{"slot": i["slot"], "type": i["type"], "name": i["name"], "color_hex": i["color_hex"], "color_name": i["color_name"],
                   "own": i["own"], "image": url(f"p{n}") if i["image"] else None} for n, i in enumerate(s["items"])],
        "likes": s["likes"], "saves": s["saves"], "wears": s["wears"],
        "liked": s["id"] in v["like"], "saved": s["id"] in v["save"], "wearing": s["id"] in v["wear"],
    }


# ---------------------------------------------------------------- looking
@router.post("/v1/discover/feed")
async def feed(body: FeedIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    page, more, relax, v = await store().feed(u["id"], body, PAGE)
    return {"shares": [_public(s, u["id"], v) for s in page], "more": more, "relax": relax}


@router.get("/v1/discover/mine")
async def mine(request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    d = store()
    rows, v = await d.mine(u["id"]), await d.viewer(u["id"])
    lim = SHARES_PER_DAY
    return {"shares": [{**_public(s, u["id"], v), "status": s["status"],
                        **({"image": None, "thumb": None, "items": [{**i, "image": None} for i in _public(s, u["id"], v)["items"]]}
                           if s["status"] == "removed" else {})} for s in rows],
            "blocked": await d.blocks(u["id"]), "left": await main.usage().left(f"u:{u['id']}", "discover_share_day", lim),
            "banned": await d.banned(u["id"])}


@router.get("/v1/discover/media/{path:path}")
async def media(path: str):
    """A shared picture through the API: for saving a copy (the bucket's own links can't be read by the website's code)
    and for the local folder. Only while the share is public."""
    if not storage.KEY_RE.match(path) or not path.startswith("discover/") or path.count("/") != 2 or store().store is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    s = await store().share(path.split("/")[1])
    local = store().store.name == "folder"  # there the owner's and the admin's links come here as well
    if not s or s["status"] not in (("live", "pending") if local else ("live",)) or path not in discover.keys_of(s["id"], s):
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    data = await store().store.get(path)
    if data is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return Response(data, media_type="image/webp", headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})


@router.get("/v1/discover/{sid}")
async def one(sid: str, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    s = await store().open_share(sid, u["id"])
    return _public(s, u["id"], await store().viewer(u["id"]))


# ---------------------------------------------------------------- sharing
@router.post("/v1/discover/share", status_code=201)
async def share(body: ShareOutfitIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    d, uid = store(), u["id"]
    if body.kind == "tryon" or (body.image and any(i.own for i in body.items)):
        # try-ons, and model photos of outfits with the person's own clothes, are made from their photos
        await _count(u, "share_blocked_tryon")
        raise HTTPException(status_code=422, detail="SHARE_OWN_PHOTO")
    if await d.banned(uid):
        raise HTTPException(status_code=403, detail="SHARE_BANNED")
    before = await d.same(uid, body)
    if before:
        if before["status"] == "removed":
            raise HTTPException(status_code=403, detail="SHARE_REMOVED")
        return {"id": before["id"], "status": before["status"]}
    author = " ".join((u.get("name") or "").split())[:40] if body.named else ""
    if body.named and not author:
        raise HTTPException(status_code=422, detail="NAME_MISSING")
    words = [w for w in (body.title, author, *[i.name for i in body.items], *[i.color_name for i in body.items]) if w]
    if any(CONTACT_RE.search(w) for w in words):
        raise HTTPException(status_code=422, detail="SHARE_REJECTED_TEXT")
    pictured = bool(body.image or any(i.image for i in body.items))
    if pictured and (d.store is None or (images.render_enabled() and not llm.llm_enabled())):
        raise HTTPException(status_code=503, detail="SHARING_OFF")  # nowhere to keep them, or nobody to look at them first

    usage, who = main.usage(), f"u:{uid}"
    if not await usage.take(who, "discover_share_day", SHARES_PER_DAY):
        raise HTTPException(status_code=429, detail="SHARE_LIMIT")
    try:
        if not await usage.take(who, "discover_try_day", SHARE_TRIES_PER_DAY):
            raise HTTPException(status_code=429, detail="SHARE_LIMIT")
        pictures: dict[str, bytes] = {}
        if body.image:
            pictures["model"], pictures["thumb"] = await asyncio.to_thread(discover.prepare, body.image, ("model", "thumb"))
        for n, i in enumerate(body.items):
            if i.image:
                pictures[f"p{n}"], = await asyncio.to_thread(discover.prepare, i.image, ("piece",))
        if llm.llm_enabled():
            pieces = [data for name, data in pictures.items() if name.startswith("p")]
            sheet = await asyncio.to_thread(discover.contact_sheet, pieces) if pieces else None
            try:
                verdict = await llm.check_share(discover.data_uri(pictures["model"], "image/webp") if body.image else None,
                                                discover.data_uri(sheet, "image/jpeg") if sheet else None, words)
            except Exception as e:  # no look, no sharing
                log.warning("share check failed: %s", type(e).__name__)
                raise HTTPException(status_code=502, detail="SHARE_FAILED") from e
            if verdict != "ok":
                raise HTTPException(status_code=422, detail="SHARE_REJECTED_IMAGE" if verdict == "image" else "SHARE_REJECTED_TEXT")
        try:
            s = await d.add(uid, author, body, pictures)
        except Exception as e:
            s = await d.same(uid, body)  # tapped twice: the other request got there first
            if not s:
                log.warning("share not stored: %s", type(e).__name__)
                raise HTTPException(status_code=502, detail="SHARE_FAILED") from e
            await usage.give_back(who, "discover_share_day")
            return {"id": s["id"], "status": s["status"]}
    except (HTTPException, DiscoverError):
        await usage.give_back(who, "discover_share_day")
        raise
    await usage.log(who, "discover_share", main.client_ip(request))
    await _count(u, "share_done")
    return {"id": s["id"], "status": s["status"]}


@router.post("/v1/discover/{sid}/remove", status_code=204)
async def remove(sid: str, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    s = await store().share(sid)
    if not s or s["user_id"] != u["id"]:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    if s["status"] == "removed":
        raise HTTPException(status_code=403, detail="SHARE_REMOVED")  # the row stays: it stops the outfit from coming back
    await store().remove(s)


# ---------------------------------------------------------------- what viewers do
class OnIn(BaseModel):
    on: bool = True


class DiscoverReportIn(BaseModel):
    reason: str = Field(pattern="^(inappropriate|broken|spam)$")


class UnblockIn(BaseModel):
    n: int = Field(ge=0)


EVENT = {"like": "like", "save": "save_from_discover", "wear": "will_wear", "hide": "hide_less"}


async def _mark(kind: str, sid: str, body: OnIn, request: Request, key: str | None) -> dict:
    u = await _viewer(request, key)
    s = await store().share(sid)
    if body.on or not s:  # taking something back works on a share that is no longer public too
        s = await store().open_share(sid, u["id"])
    if s["user_id"] == u["id"]:
        raise HTTPException(status_code=400, detail="OWN_SHARE")  # nobody raises their own numbers
    changed, s = await store().mark(kind, s, u["id"], body.on)
    if changed and body.on:
        await _count(u, EVENT[kind])
    return {"likes": s["likes"], "saves": s["saves"], "wears": s["wears"]}


@router.post("/v1/discover/{sid}/like")
async def like(sid: str, body: OnIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    return await _mark("like", sid, body, request, x_sensea_key)


@router.post("/v1/discover/{sid}/save")
async def save(sid: str, body: OnIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    return await _mark("save", sid, body, request, x_sensea_key)


@router.post("/v1/discover/{sid}/wear")
async def wear(sid: str, body: OnIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    return await _mark("wear", sid, body, request, x_sensea_key)


@router.post("/v1/discover/{sid}/hide", status_code=204)
async def hide(sid: str, body: OnIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    """"Show me less like this": only this person's feed changes; the sharer never learns of it."""
    await _mark("hide", sid, body, request, x_sensea_key)


@router.post("/v1/discover/{sid}/report", status_code=201)
async def report(sid: str, body: DiscoverReportIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    s = await store().open_share(sid, u["id"])
    if s["user_id"] == u["id"]:
        raise HTTPException(status_code=400, detail="OWN_SHARE")
    if not await main.usage().take(f"u:{u['id']}", "report_day", main.REPORTS_PER_DAY):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    if await store().report(s, u["id"], body.reason):
        await _count(u, "report_share")
    return {"ok": True}


@router.post("/v1/discover/{sid}/block", status_code=204)
async def block(sid: str, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    await store().block(await store().open_share(sid, u["id"]), u["id"])


@router.post("/v1/discover/unblock", status_code=204)
async def unblock(body: UnblockIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    await store().unblock(u["id"], body.n)


# ---------------------------------------------------------------- "make it with my wardrobe"
WHY = {
    "tr": ("Renkler Keşfet'te beğendiğin kombinin tonlarını izliyor.",
           "Parçalar aynı görünümden yola çıkıyor: gardırobunda uyanlar kullanıldı, eksik kalan yerlere öneri eklendi.",
           "Aynı parçan yoksa rengi yakın olan da aynı havayı verir."),
    "en": ("The colours follow the outfit you liked in Discover.",
           "The pieces start from the same look: what fits in your wardrobe is used, and suggestions fill the gaps.",
           "If you don't own the same piece, one in a close colour gives the same feel."),
}


def rebuild(s: dict, body: RemixIn, tier: str) -> Recommendation:
    """The shared look from the viewer's own clothes: for each piece the owned one of the same kind and nearest colour,
    then the usual rules (weather, occasion, taste, colours) through `finalize`. No Claude call."""
    req = RecommendRequest(text=s["title"], style=s["styles"][0], styles=s["styles"], style_weights=None, fit_pref=body.fit_pref,
                           fit=body.fit, occasion=s["occasion"], locale=body.locale, weather=body.weather, prefs=body.prefs,
                           wardrobe=body.wardrobe)
    used: set[str] = set()
    items, close = [], []
    for i in s["items"]:
        near = [w for w in body.wardrobe if w.slot == i["slot"] and w.type == i["type"] and w.id not in used
                and wardrobe_first.piece_fits(w, req)]
        best = min(near, key=lambda w: color_distance(w.color_hex, i["color_hex"]), default=None)
        if best:
            used.add(best.id)
            if color_distance(best.color_hex, i["color_hex"]) < wardrobe_first.PALETTE_NEAR:
                close.append(best.id)
        items.append({"slot": i["slot"], "type": i["type"], "name": i["name"] or i["color_name"] or i["type"],
                      "color_hex": i["color_hex"], "color_name": i["color_name"], "wardrobe_id": best.id if best else None})
    req.anchor_ids = close  # nearly the shared piece: worn whatever the feeling's palette says (the look decides here)
    colors, pieces, tip = WHY[body.locale]
    raw = {"emotions": {e["key"]: e["score"] for e in s["emotions"]}, "intensity": 0.5, "mood_summary": "",
           "outfits": [{"title": s["title"], "vibe": "", "items": items, "why_colors": colors, "why_pieces": pieces, "tip": tip}]}
    return finalize(raw, req, source="fallback", rec_id=uuid.uuid4().hex[:12], tier=tier, wardrobe=body.wardrobe)


@router.post("/v1/discover/{sid}/remix", response_model=Recommendation)
async def remix(sid: str, body: RemixIn, request: Request, x_sensea_key: str | None = Header(default=None),
                x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    u = await _viewer(request, x_sensea_key)
    s = await store().open_share(sid, u["id"])
    user, tier, ip = await main._context(request, x_sensea_key, x_install_id, x_dev_tier)
    if tier != "plus":
        raise HTTPException(status_code=402, detail="PLUS_REQUIRED")
    if not await main._take_daily(user, ip, tier, "recommend_day"):
        raise HTTPException(status_code=429, detail="DAILY_LIMIT")
    try:
        rec = rebuild(s, body, tier)
    except ValueError as e:
        await main._give_back_daily(user, ip, tier, "recommend_day")
        raise HTTPException(status_code=422, detail="REMIX_FAILED") from e
    await main.usage().log(user, "recommend", ip)
    await _count(u, "wardrobe_remix")
    return rec


# ---------------------------------------------------------------- admin
class AdminShareIn(BaseModel):
    id: str = Field(max_length=40)
    action: str = Field(pattern="^(remove|approve)$")


class BanIn(BaseModel):
    id: str = Field(max_length=40)
    banned: bool


@router.get("/admin/api/discover", include_in_schema=False)
async def admin_discover(x_admin_key: str | None = Header(default=None)):
    main._admin_ok(x_admin_key)
    await store().empty_trash()
    return await store().admin_list()


@router.post("/admin/api/discover/share", include_in_schema=False)
async def admin_share(body: AdminShareIn, x_admin_key: str | None = Header(default=None)):
    main._admin_ok(x_admin_key)
    s = await store().share(body.id)
    if not s:
        raise HTTPException(status_code=404)
    if body.action == "remove":
        await store().remove(s, by_admin=True)
    else:
        await store().approve(s)
    return {"ok": True}


@router.post("/admin/api/discover/ban", include_in_schema=False)
async def admin_ban(body: BanIn, x_admin_key: str | None = Header(default=None)):
    main._admin_ok(x_admin_key)
    await store().ban(body.id, body.banned)
    return {"ok": True}
