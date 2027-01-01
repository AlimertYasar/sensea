from __future__ import annotations

import asyncio
import io
import base64
import json
import hashlib
import logging
import os
import re
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field

from . import apple, blocks, closet, consent, images, legal, outfit_text, pictures, tryon
from . import admin, admin_auth, billing, entitlements, guard, invites, maintenance, names, points, points_rules, weather
from .accounts import APPLE_WEB_SERVICE_ID, Accounts, AuthError, Blocked, ServerPlan, check_password, in_hashing, public_config, verify_apple, verify_google
from .d1 import DatabaseBusy, DatabaseError
from .entitlements import (LIMITS, PRODUCT_PACKS, RENDER_ATTEMPTS_DAY, Cycle, StorePlan, Usage, cycle, granted_cycle, limits, new_plans, rc_pack_purchases,
                           render_limit, resolve_plan, saved_plan, sign_in_key, started_cycle, store_cycle, store_dates)
from .fallback import CRISIS, recommend_fallback, tr_lower
from .llm import MODEL, llm_enabled, read_old_lines, recommend_with_llm, tag_with_llm
from .fabric_photos import fabric_photo
from .fallback import swap_fallback
from .llm import check_build, check_product, check_sleeves, check_tryon, check_worn, describe_tryon, swap_with_llm
from .catalog import GARMENTS, photo_level
from .color_validation.harmony import delta_e
from .postprocess import shown, split_leak, swap_candidates, validate_swap
from .wardrobe_first import owned_item
from .schemas import (Fit, FitPref, Locale, MeResponse, OutfitItem, Recommendation, RecommendRequest, RenderRequest, RenderResponse, Style,
                      SwapRequest, SwapResponse, TagRequest, TagResponse, Weather,
                      CreditsResponse, CutoutRequest, CutoutResponse, ProductRequest, ProductResponse,
                      TryOnFixedRequest, TryOnRequest, TryOnResponse, TryOnVerdict)

log = logging.getLogger("sensea")
logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)  # a line for every database request buried what matters

APP_KEY = os.getenv("SENSEA_APP_KEY", "")
BURST_LIMIT = int(os.getenv("SENSEA_RATE_LIMIT", "30"))  # any request type, per client per window
BURST_WINDOW_S = int(os.getenv("SENSEA_RATE_WINDOW", "600"))
IP_BURST_LIMIT = int(os.getenv("SENSEA_IP_RATE_LIMIT", str(BURST_LIMIT * 4)))  # several phones can share one IP
# Daily caps per IP for the free tier. The install id is chosen by the app, so a script could send a new one
# on every request; this stops it from turning the free quota into unlimited Claude calls.
IP_FREE_DAILY = {
    "recommend_day": int(os.getenv("SENSEA_IP_DAILY", "40")),
    "swap_day": int(os.getenv("SENSEA_IP_SWAPS", "120")),
}
# Where the real client address comes from. Render sits behind Cloudflare, which sets True-Client-IP
# (clients cannot forge it). X-Forwarded-For is only appended to by Render, so its first entries can be
# forged and its last one is Cloudflare's address; it is used only if SENSEA_PROXY_HOPS is set.
CLIENT_IP_HEADER = os.getenv("SENSEA_CLIENT_IP_HEADER", "true-client-ip").lower()
TRUSTED_HOPS = int(os.getenv("SENSEA_PROXY_HOPS", "0"))
TRUST_SOCKET_IP = os.getenv("SENSEA_TRUST_SOCKET_IP", "") == "1"

@asynccontextmanager
async def _lifespan(_: FastAPI):
    clock = asyncio.create_task(admin_api.clock())
    yield
    clock.cancel()
    try:  # a deploy: what was counted since the last write
        await asyncio.wait_for(usage().save_rows(), 5)
    except Exception as exc:
        log.warning("row counts not saved: %s", type(exc).__name__)


app = FastAPI(title="Sensea API", version="2.1.0", lifespan=_lifespan)

# During maintenance the app's API answers 503 MAINTENANCE. Still open: the status itself, the admin panel (to end it),
# the public pages, and the webhooks of Stripe and RevenueCat (a payment or a refund must never be missed).
MAINTENANCE_OPEN = {"/v1/status", "/v1/billing/webhook", "/v1/store/webhook"}


# Declared before CORS, so CORS wraps it and the website can read the 503.
@app.middleware("http")
async def _gate(request: Request, call_next):
    path = request.url.path
    if path.startswith("/admin/api/") and path != "/admin/api/login":
        try:
            inside = await admin_auth.allowed(ADMIN_KEY, request, client_ip(request), accounts().q)
        except DatabaseError:
            return JSONResponse(status_code=503, content={"detail": "SERVER_BUSY"})
        if not inside:
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
    if path.startswith("/v1/") and path not in MAINTENANCE_OPEN and (await maintenance.read(accounts().q))["on"]:
        return JSONResponse(status_code=503, content={"detail": "MAINTENANCE"})
    if path.startswith("/v1/discover") and not await maintenance.discover.on(accounts().q):
        return JSONResponse(status_code=503, content={"detail": "DISCOVER_CLOSED"})
    consent.allow(False)  # until we know who is asking and that they allowed AI
    return await call_next(request)


app.add_middleware(guard.KeepResults)
app.add_middleware(guard.BodyLimit, known=lambda token: _sender(token))
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("SENSEA_CORS", "*").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

_hits: dict[str, deque[float]] = defaultdict(deque)
_usage: Usage | None = None
_accounts: Accounts | None = None

# Sign-in is required for the AI endpoints (SENSEA_REQUIRE_AUTH=0 turns that off, e.g. for local tests).
REQUIRE_AUTH = os.getenv("SENSEA_REQUIRE_AUTH", "1") == "1"
# Adding several wardrobe photos at once takes up to three calls a photo (tag, product shot, background removal), so
# Plus users' wardrobe calls are counted apart from the rest. Each of them also has its own monthly/daily quota.
WARDROBE_BURST_LIMIT = int(os.getenv("SENSEA_WARDROBE_RATE_LIMIT", str(max(100, BURST_LIMIT))))
# The app syncs by itself after every small change (a read and a write) and reads the account at start. These cost no AI
# money, so they are counted apart: they must never use up the limit of the button that makes an outfit.
SYNC_BURST_LIMIT = int(os.getenv("SENSEA_SYNC_RATE_LIMIT", str(max(300, BURST_LIMIT))))
AUTH_BURST = int(os.getenv("SENSEA_AUTH_RATE_LIMIT", "20"))  # sign-in attempts per IP per window
SIGNUPS_PER_IP_DAY = int(os.getenv("SENSEA_SIGNUPS_PER_IP", "3"))
# free realistic photos: per network per week (stops one person farming many accounts) and a hard daily budget
# for all free users together, so a bot wave can never run up the image bill
FREE_RENDERS_PER_IP_WEEK = int(os.getenv("SENSEA_FREE_RENDERS_PER_IP_WEEK", "6"))
FREE_RENDERS_DAILY_BUDGET = int(os.getenv("SENSEA_FREE_RENDERS_DAILY_BUDGET", "50"))
# Guest trial: one drawing-mode outfit before sign-up, per install AND per network a day, plus a daily budget
# for all guests together so a bot wave can't run up the Claude bill.
TRIALS_PER_INSTALL_DAY = 1
TRIALS_PER_IP_DAY = int(os.getenv("SENSEA_TRIALS_PER_IP", "1"))
TRIALS_DAILY_BUDGET = int(os.getenv("SENSEA_TRIALS_DAILY_BUDGET", "300"))


def usage() -> Usage:
    global _usage
    if _usage is None:
        _usage = Usage()
    return _usage


def accounts() -> Accounts:
    global _accounts
    if _accounts is None:
        _accounts = Accounts(usage(), lambda: discover_api.store().store)
    return _accounts


@app.exception_handler(AuthError)
async def _auth_error(_: Request, e: AuthError):
    return JSONResponse(status_code=e.status, content={"detail": e.code, **e.more})


@app.exception_handler(DatabaseBusy)
async def _database_busy(request: Request, e: DatabaseBusy):
    log.error("database busy: %s %s", request.url.path, e)
    return JSONResponse(status_code=503, content={"detail": "SERVER_BUSY"}, headers={"Retry-After": "10"})


_last_sweep = 0.0


def _sweep(now: float) -> None:
    """Forget clients with no request in the window, so the table can't grow without bound."""
    global _last_sweep
    if now - _last_sweep < 60:
        return
    _last_sweep = now
    for k in [k for k, q in _hits.items() if not q or now - q[-1] > BURST_WINDOW_S]:
        del _hits[k]


def _burst(client_id: str, limit: int | None = None) -> None:
    now = time.monotonic()
    _sweep(now)
    q = _hits[client_id]
    while q and now - q[0] > BURST_WINDOW_S:
        q.popleft()
    if len(q) >= (limit or BURST_LIMIT):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    q.append(now)


IP_SALT = os.getenv("SENSEA_IP_SALT", "sensea")


def _hash_ip(ip: str) -> str:
    """Counters are keyed by a salted hash, so raw IP addresses are never stored."""
    return hashlib.sha256(f"{IP_SALT}:{ip}".encode()).hexdigest()[:20]


def client_ip(request: Request) -> str | None:
    ip = _raw_client_ip(request)
    return _hash_ip(ip) if ip else None


def _raw_client_ip(request: Request) -> str | None:
    """The caller's real address, or None if it can't be known reliably.

    Behind Render the socket address is Render's own proxy, shared by every user, so without the
    trusted header we return None and skip per-IP limits rather than lump everyone together.
    SENSEA_TRUST_SOCKET_IP=1 uses the socket address (only when clients connect directly).
    """
    direct = request.headers.get(CLIENT_IP_HEADER, "").strip() if CLIENT_IP_HEADER else ""
    if direct:
        return direct[:64]
    fwd = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if TRUSTED_HOPS > 0 and fwd:
        return fwd[-min(TRUSTED_HOPS, len(fwd))]
    if TRUST_SOCKET_IP and request.client:
        return request.client.host
    return None


def _ip_capped(ip: str | None, tier: str, kind: str) -> bool:
    return bool(ip) and tier == "free" and kind in IP_FREE_DAILY


async def _take_daily(user: str, ip: str | None, tier: str, kind: str) -> bool:
    """Consume one unit of a daily quota: per install, plus a per-IP ceiling on the free tier."""
    if not await usage().take(user, kind, limits(tier)[kind]):
        return False
    if _ip_capped(ip, tier, kind) and not await usage().take(f"ip:{ip}", kind, IP_FREE_DAILY[kind]):
        await usage().give_back(user, kind)
        return False
    return True


async def _give_back_daily(user: str, ip: str | None, tier: str, kind: str) -> None:
    await usage().give_back(user, kind)
    if _ip_capped(ip, tier, kind):
        await usage().give_back(f"ip:{ip}", kind)


TIER_RANK = {"free": 0, "premium": 1, "plus": 2}


def best_tier(*tiers: str | None) -> str:
    """The higher of a store subscription and a tier granted to the account by hand."""
    return max((t for t in tiers if t in TIER_RANK), key=TIER_RANK.__getitem__, default="free")


def _bearer(request: Request) -> str | None:
    h = request.headers.get("authorization", "")
    return h[7:].strip() if h.lower().startswith("bearer ") else None


def _check_key(x_sensea_key: str | None) -> None:
    if APP_KEY and x_sensea_key != APP_KEY:
        raise HTTPException(status_code=401, detail="UNAUTHORIZED")


async def _note(u: dict, store=None, tier: str | None = None) -> None:
    """For the admin's statistics only: first request of the day, and what the store said (written when it changed)."""
    try:
        first, _ = await asyncio.gather(accounts().note_seen(u), accounts().note_store_plan(u, store) if store else _none())
        if first:
            await usage().count_event("active_user", tier or Accounts.server_tier(u) or "free")
    except Exception as exc:
        log.warning("statistics not written: %s", type(exc).__name__)


async def _sender(token: bytes) -> str | None:
    """Whose big request is this? Asked before its body is read (guard.BodyLimit)."""
    if not REQUIRE_AUTH:
        return "anyone"
    u = await accounts().session_user(token.decode("latin-1")) if token else None
    return u["id"] if u else None


async def _store_plan(u: dict, dev_tier: str | None = None) -> StorePlan:
    """What the store says about this account. When it can't be asked, what it said last (kept in the account)."""
    store = await resolve_plan(u["id"], dev_tier)
    return saved_plan(u) if not store.known and store.tier == "free" else store


async def _signed_in(request: Request, x_sensea_key: str | None, background: bool = False) -> dict:
    """The account behind the request. `background`: sent by the app itself, not by a tap (see SYNC_BURST_LIMIT)."""
    _check_key(x_sensea_key)
    u = await accounts().session_user(_bearer(request))
    if not u:
        raise HTTPException(status_code=401, detail="AUTH_REQUIRED")
    blocks.asks(request, u["id"])
    consent.allow(bool(consent.ai_state(u)), u["id"])
    await _note(u)
    if background:
        _burst(f"s:{u['id']}", SYNC_BURST_LIMIT)
    else:
        _burst(f"u:{u['id']}")
    return u


async def _start_month(u: dict, store: StorePlan | None = None) -> dict:
    """An earned month that waited for a plan to end starts at the first sight of the account after that. While the store can't
    be asked nothing starts: the subscription may well be running."""
    waiting = [m for m in invites.months(u) if m.started is None]
    if not waiting:
        return u
    store = store or await _store_plan(u)
    if entitlements.RC_SECRET and not store.known:
        return u
    now = TIER_RANK[best_tier(store.tier, Accounts.server_tier(u))]
    if await invites.start_month(accounts().q, u["id"], waiting, now):
        return await accounts().user(u["id"]) or u
    return u


async def _public(u: dict) -> dict:
    """The account as its owner's app sees it."""
    ask = u.get("email") and not u.get("email_verified") and public_config()["reset"]
    return {**Accounts.public(u), "verify_email": bool(ask) and await invites.needs_email(accounts().q, u)}


def _need_ai() -> None:
    """Before anything is taken or counted: this feature can't work without sending data to an AI provider."""
    if not consent.allowed():
        raise HTTPException(status_code=403, detail="AI_CONSENT_REQUIRED")


def _guest_ai(request: Request) -> None:
    consent.allow(request.headers.get(consent.GUEST_HEADER) in consent.AI_OK)


WARDROBE_BATCH_PATHS = {"/v1/wardrobe/tag", "/v1/wardrobe/product", "/v1/wardrobe/cutout"}


def cycle_of(store: StorePlan, given: ServerPlan, web: bool = False) -> Cycle:
    """The period this person's monthly rights count in, from the plan that applies, and when that plan renews or ends.
    `web`: the plan is paid on the website, where nothing here says whether it will renew."""
    if best_tier(store.tier, given.tier) != given.tier or (given.since and given.tier == store.tier):
        renews, ends = store_dates(store)
        return store_cycle(store)._replace(renews=renews, ends=ends)  # what they pay for comes before an earned month
    own = started_cycle(given.since) if given.since else granted_cycle(given.until)
    # the same plan is also paid in the store: it doesn't end with the gift
    return own._replace(ends=None if web or store.tier == given.tier else given.until)


async def _context(request: Request, x_sensea_key: str | None, x_install_id: str | None, x_dev_tier: str | None,
                   optional: bool = False, background: bool = False):
    """Who is calling and on which tier. Signed-in users are keyed by account (quotas and subscriptions follow
    the account across devices); the RevenueCat app user id is the account id. `background`: see _signed_in."""
    _check_key(x_sensea_key)
    ip = client_ip(request)
    token = _bearer(request)
    if ip and not (background and token):
        _burst(f"ip:{ip}", IP_BURST_LIMIT)
    acct, rules = await asyncio.gather(accounts().session_user(token) if token else _none(), points.config(accounts().q))
    new_plans.set(rules.on)
    if acct:
        blocks.asks(request, acct["id"])
        consent.allow(bool(consent.ai_state(acct)), acct["id"])
        user = f"u:{acct['id']}"
        batch = request.url.path in WARDROBE_BATCH_PATHS
        if background:
            _burst(f"s:{acct['id']}", SYNC_BURST_LIMIT)
        elif not batch:
            _burst(user)
        store = await _store_plan(acct, x_dev_tier)
        given = Accounts.server_plan(await _start_month(acct, store))
        tier = best_tier(store.tier, given.tier)
        await _note(acct, store, tier)
        cycle.set(cycle_of(store, given, web=given.tier is not None and given.tier == acct.get("stripe_tier")))
        if batch:
            _burst(f"w:{user}", WARDROBE_BURST_LIMIT) if tier == "plus" or rules.on else _burst(user)
        return user, tier, ip
    if token:  # a token that no longer works: expired, signed out, or the account was blocked
        raise HTTPException(status_code=401, detail="AUTH_REQUIRED")
    if REQUIRE_AUTH and not optional:
        raise HTTPException(status_code=401, detail="AUTH_REQUIRED")
    _guest_ai(request)
    # a made-up ID can't pass for an account or a network: their counters have a colon in the name
    install = re.sub(r"[^\w.-]", "", (x_install_id or "").strip()[:64])
    user = install or (f"ip:{ip}" if ip else "anon")
    if user != f"ip:{ip}":
        _burst(user)
    store = await resolve_plan(None, x_dev_tier)  # a plan needs an account, so the store isn't asked about an ID anyone can make up
    cycle.set(store_cycle(store))
    return user, store.tier, ip


@app.get("/health")
def health():
    return {
        "status": "ok",
        "engine": "ai" if llm_enabled() else "fallback",
        "model": MODEL if llm_enabled() else None,
        "renders": images.provider(),
        "storage": usage().backend,
    }


# An app from before points can show one text of ours: that of its maintenance screen. When it asks for something only the new
# app can do, it is told so there for a moment, and then goes on working. {network: until}; in memory, one server only.
UPDATE_TEXT = {"tr": "Görseller artık puanla oluşturuluyor. Devam etmek için uygulamayı güncelle.",
               "en": "Images are now made with points. Update the app to go on."}
UPDATE_S = 25
_old_apps: dict[str, float] = {}


def _knows_points(request: Request) -> bool:
    return request.headers.get(points.HEADER, "") != ""


def _ask_to_update(request: Request) -> HTTPException:
    now = time.monotonic()
    for k in [k for k, until in _old_apps.items() if until < now]:
        del _old_apps[k]
    _old_apps[client_ip(request) or "anon"] = now + UPDATE_S
    return HTTPException(status_code=503, detail="MAINTENANCE")


@app.get("/v1/status")
async def service_status(request: Request):
    """Is the app under maintenance, and what should it say? (Empty text = the app's own words.) Is Discover open? Are points on?"""
    m, open_, conf = await asyncio.gather(maintenance.read(accounts().q), maintenance.discover.on(accounts().q), points.config(accounts().q))
    more = {"discover": open_, "points": conf.on}
    if not m["on"] and not _knows_points(request) and _old_apps.get(client_ip(request) or "anon", 0) > time.monotonic():
        return {"maintenance": True, "message": UPDATE_TEXT, **more}
    return {"maintenance": m["on"], "message": {"tr": m["tr"], "en": m["en"]}, **more}


@app.post("/v1/weather")
async def weather_here(body: weather.PlaceIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    """Today's weather and the coming days. In the body, so that no log line holds a place; also before there is an account."""
    if _bearer(request):
        await _signed_in(request, x_sensea_key, background=True)
    else:
        _check_key(x_sensea_key)
        _burst(f"weather:{client_ip(request) or 'anon'}", IP_BURST_LIMIT)
    try:
        return await weather.at(body)
    except weather.NoWeather:
        raise HTTPException(status_code=503, detail="NO_WEATHER") from None


@app.get("/v1/me", response_model=MeResponse)
async def me(request: Request, x_sensea_key: str | None = Header(default=None),
             x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier, background=True)  # Profile asks by itself
    lim, free, new, uid = limits(tier), tier == "free", new_plans.get(), user[2:] if user.startswith("u:") else None
    weekly = free and not new
    u, q = usage(), accounts().q
    if new and uid and _knows_points(request):
        await asyncio.gather(points.move_old(q, uid), points.admit(q, await accounts().user(uid) or {"id": uid}, await points.config(q)))
        await points.release(q, uid)
    daily, renders, tags, products, credits, tryons, extra, offer, has, month, pieces = await asyncio.gather(  # asked together: one database request
        u.left(user, "recommend_day", lim["recommend_day"]),
        u.left(user, "render_week", lim["render_week"]) if weekly else u.left(user, "render_month", render_limit(tier)),
        u.left(user, "tag_month", lim["tag_month"]), _month_left(user, tier),
        u.credits(user), _tryons_left(user, tier), _extra(user),
        invites.offer(q, uid) if uid else _none(), points.balance(q, uid) if uid else _none(),
        u.left(user, "recommend_month", lim["recommend_month"]) if "recommend_month" in lim else _none(), _pieces(uid) if uid and new else _none())
    has = has or points.Balance()
    plan = cycle.get()
    return MeResponse(tier=tier, daily_left=daily if tier == "free" else None, renders_left=renders + extra, extra_images=extra, tags_left=tags,
                      products_left=products, product_credits=credits, tryons_left=tryons,
                      daily_limit=lim["recommend_day"] if tier == "free" else None,
                      renders_limit=lim["render_week"] if weekly else render_limit(tier),
                      products_limit=lim.get("product_month"), renews_at=plan.renews, ends_at=plan.ends, invite_offer=offer,
                      points_on=new, points=has.total, studio_left=has.studio, outfits_left=month, outfits_limit=lim.get("recommend_month"),
                      pieces=pieces, pieces_limit=lim.get("pieces"))


async def _pieces(uid: str) -> int:
    rows = await accounts().q("SELECT COUNT(*) AS n FROM user_data WHERE user_id=? AND k>='w:' AND k<'w;' AND v IS NOT NULL", (uid,))
    return int(rows[0]["n"])


@app.get("/v1/wardrobe/room")
async def wardrobe_room(request: Request, x_sensea_key: str | None = Header(default=None),
                        x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """May another piece be added? Asked before one is; syncing never refuses a piece, and those above the limit stay usable."""
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier, background=True)
    have, limit = await _pieces(user[2:]) if user.startswith("u:") else 0, limits(tier).get("pieces")
    return {"pieces": have, "limit": limit, "left": None if limit is None else max(0, limit - have)}


@app.post("/v1/recommend", response_model=Recommendation)
async def recommend(req: RecommendRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                    x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    user, tier, ip = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    if tier != "plus" and not new_plans.get():  # wardrobe outfits are a Premium Plus feature
        if req.plain:
            raise HTTPException(status_code=402, detail="PLUS_REQUIRED")
        req.wardrobe, req.anchor_ids, req.own_only = None, None, False
    if not req.plain:  # without a feeling the built-in engine can do it alone, so nothing has to leave the server
        _need_ai()
    if req.own_only and (why := closet.warning(req)):  # said before anything is taken
        raise HTTPException(status_code=409, detail=why)
    month = limits(tier).get("recommend_month")
    if month and not await usage().take(user, "recommend_month", month):
        raise HTTPException(status_code=429, detail="MONTHLY_LIMIT" if _knows_points(request) else "DAILY_LIMIT")
    if not await _take_daily(user, ip, tier, "recommend_day"):
        if month:
            await usage().give_back(user, "recommend_month")
        raise HTTPException(status_code=429, detail="DAILY_LIMIT")
    await asyncio.gather(usage().log(user, "recommend", ip), _count("srv_recommend", tier),
                         _count("srv_recommend_wardrobe", tier) if req.wardrobe else _none(),
                         _count("srv_recommend_plain", tier) if req.plain else _none())

    # Privacy: never log the user's text.
    rec: Recommendation
    if llm_enabled() and consent.allowed():
        try:
            rec = await recommend_with_llm(req, tier)
        except Exception as exc:  # network, quota, malformed output...
            log.warning("LLM failed, using fallback: %s", type(exc).__name__)
            rec = recommend_fallback(req, tier)
    else:
        rec = recommend_fallback(req, tier)

    if any(c in tr_lower(req.text) for c in CRISIS):
        rec.wellbeing_concern = True
    if user.startswith("u:"):
        await _outfit_made(user[2:])  # an invited friend's day with an outfit (one quick query)
    return rec


class TrialRequest(BaseModel):
    """One sentence, drawing mode only: no wardrobe, no anchors, no swaps, no photos."""
    text: str = Field(min_length=1, max_length=200)
    style: Style = "casual"
    styles: list[Style] | None = Field(default=None, max_length=3)
    style_weights: dict | None = None  # these three are checked by RecommendRequest
    fit_pref: FitPref | None = None
    coverage: str | None = Field(default=None, max_length=20)
    fit: Fit = "unisex"
    locale: Locale = "tr"
    weather: Weather | None = None


def _trial_ids(request: Request, x_install_id: str | None) -> tuple[str, str | None]:
    install = (x_install_id or "").strip()[:64]
    if len(install) < 8:  # the app always sends one; a missing id is a script
        raise HTTPException(status_code=400, detail="INSTALL_ID_REQUIRED")
    return f"trial:{install}", client_ip(request)


def _device(request: Request) -> str | None:
    """The hash of the ID the app sends at sign-up, sign-in and the guest trial (older versions and the website send none)."""
    return blocks.device_hash(request.headers.get(blocks.HEADER))


async def _trial_left(user: str, ip: str | None) -> bool:
    u = usage()
    if await u.used(user, "trial_day") >= TRIALS_PER_INSTALL_DAY:
        return False
    if ip and await u.used(f"ip:{ip}", "trial_day") >= TRIALS_PER_IP_DAY:
        return False
    return await u.used("all", "trial_budget_day") < TRIALS_DAILY_BUDGET


@app.get("/v1/trial")
async def trial_status(request: Request, x_sensea_key: str | None = Header(default=None),
                       x_install_id: str | None = Header(default=None)):
    """Can this device try one outfit without an account today? (Does not use it up.)"""
    _check_key(x_sensea_key)
    user, ip = _trial_ids(request, x_install_id)
    left, refused = await asyncio.gather(_trial_left(user, ip), blocks.match(accounts().q, blocks.marks(device=_device(request))))
    return {"eligible": left and not refused, **({"refused": True} if refused else {})}


@app.post("/v1/trial", response_model=Recommendation)
async def trial(req: TrialRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                x_install_id: str | None = Header(default=None)):
    """A guest's single outfit before sign-up. Eligibility is decided here, never by the app."""
    _check_key(x_sensea_key)
    _guest_ai(request)
    _need_ai()
    if not req.text.strip():
        raise HTTPException(status_code=422, detail="EMPTY")
    user, ip = _trial_ids(request, x_install_id)
    if ip:
        _burst(f"ip:{ip}", IP_BURST_LIMIT)
    _burst(user)
    u, device = usage(), _device(request)
    if await blocks.match(accounts().q, blocks.marks(device=device)):
        raise HTTPException(status_code=403, detail="TRIAL_REFUSED")
    # install first (cheap to retry), then network, then the shared budget; undo on a later refusal
    if not await u.take(user, "trial_day", TRIALS_PER_INSTALL_DAY):
        raise HTTPException(status_code=429, detail="TRIAL_USED")
    if ip and not await u.take(f"ip:{ip}", "trial_day", TRIALS_PER_IP_DAY):
        await u.give_back(user, "trial_day")
        raise HTTPException(status_code=429, detail="TRIAL_USED")
    if not await u.take("all", "trial_budget_day", TRIALS_DAILY_BUDGET):
        await u.give_back(user, "trial_day")
        if ip:
            await u.give_back(f"ip:{ip}", "trial_day")
        raise HTTPException(status_code=503, detail="TRIALS_PAUSED")
    await asyncio.gather(u.log(user, "trial", ip, device), _count("srv_trial", "free"))
    full = RecommendRequest(text=req.text, style=req.style, styles=req.styles, fit=req.fit, locale=req.locale,
                            style_weights=req.style_weights, fit_pref=req.fit_pref, coverage=req.coverage,
                            weather=req.weather)
    if llm_enabled():
        try:
            rec = await recommend_with_llm(full, "free")
        except Exception as exc:
            log.warning("LLM failed in trial, using fallback: %s", type(exc).__name__)
            rec = recommend_fallback(full, "free")
    else:
        rec = recommend_fallback(full, "free")
    rec.outfits = rec.outfits[:1]  # one outfit to try; the second ("lift") comes with an account
    if any(c in tr_lower(req.text) for c in CRISIS):
        rec.wellbeing_concern = True
    return rec


@app.post("/v1/swap", response_model=SwapResponse)
async def swap(req: SwapRequest, request: Request, x_sensea_key: str | None = Header(default=None),
               x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Replace one piece of an outfit, keeping the rest."""
    user, tier, ip = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    if req.index >= len(req.outfit.items):
        raise HTTPException(status_code=422, detail="BAD_INDEX")
    if tier != "plus" and not new_plans.get():
        req.wardrobe, req.own_only = None, False
    if not req.plain:
        _need_ai()
    owned = swap_candidates(req)
    if req.own_only and not owned:  # said before anything is taken
        raise HTTPException(status_code=422, detail="NO_OWN_ALTERNATIVE")
    if not await _take_daily(user, ip, tier, "swap_day"):
        raise HTTPException(status_code=429, detail="SWAP_LIMIT")
    await asyncio.gather(usage().log(user, "swap", ip), _count("srv_swap", tier))
    item = None
    why = why_colors = why_pieces = tip = None
    if llm_enabled() and consent.allowed():
        try:
            raw = await swap_with_llm(req)
            item = validate_swap(raw, req)
            if item:
                c, t = split_leak(raw.get("why_colors"), raw.get("tip"))
                p, t = split_leak(raw.get("why_pieces"), t)
                why_colors, why_pieces, tip = (c[:320] or None), (p[:320] or None), (t[:240] or None)
                said = str(raw.get("color_name") or "").strip()
                if said and said != item.color_name and not item.wardrobe_id:  # the colour was settled: the text names the real one
                    why_colors, why_pieces, tip = (x and re.sub(re.escape(said), lambda _: item.color_name, x, flags=re.IGNORECASE)
                                                   for x in (why_colors, why_pieces, tip))
                why = " ".join(x for x in (why_colors, why_pieces) if x)[:640] or None
                if not why:  # an answer in the older one-paragraph shape
                    w, t = split_leak(raw.get("why"), raw.get("tip"))
                    why, tip = (w[:400] or None), (t[:240] or None)
        except Exception as exc:
            log.warning("swap LLM failed: %s", type(exc).__name__)
    # wardrobe first: when an owned piece fits this place, the swap uses one (the model was asked to; make sure)
    if owned and not (item and item.wardrobe_id in {w.id for w in owned}):
        w = owned[req.seed % (len(owned) if req.own_only else min(2, len(owned)))]
        item = shown([owned_item(w)], req)[0]
        why = why_colors = why_pieces = tip = None  # the model's text was about another piece: keep the old one
    for attempt in range(4):  # fallback, retrying with new seeds until it yields a valid, different piece
        if item:
            break
        req.seed += attempt
        item = validate_swap(swap_fallback(req), req)
    if not item:
        await _give_back_daily(user, ip, tier, "swap_day")
        raise HTTPException(status_code=422, detail="NO_ALTERNATIVE")
    texts = {"why": why, "why_colors": why_colors, "why_pieces": why_pieces, "tip": tip}
    return SwapResponse(item=item, **outfit_text.after_swap(req.outfit, item, req.index, texts, req))


@app.post("/v1/render", response_model=RenderResponse)
async def render(req: RenderRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                 x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    user, tier, ip = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    _need_ai()
    weekly = tier == "free" and not new_plans.get()
    kind, limit = ("render_week", limits(tier)["render_week"]) if weekly else ("render_month", render_limit(tier))
    paid = await _pay_image(request, user, tier, ip, [(kind, limit, "RENDER_LIMIT")], ("render_day", RENDER_ATTEMPTS_DAY, "RENDER_DAILY_LIMIT"),
                            req.points, req.redraw, _look(f"{i.slot} {i.type} {i.color_hex} {i.wardrobe_id}" for i in req.outfit.items))
    whole = req.piece_indexes is None
    await asyncio.gather(usage().log(user, "render", ip), _count("srv_render_full" if whole else "srv_render_part", tier))
    refs = req.refs if tier == "plus" or new_plans.get() else None
    # The model is drawn from the pictures the pieces view shows: the user's own, and the app's fabric photo of a suggested piece.
    # Those fabric photos are also the answer's `pieces`, so both views show the same garment.
    own = {r.wardrobe_id: r.image_b64 for r in refs or []}
    shots, fabrics = [], []
    for item in req.outfit.items:
        mine = None
        if item.wardrobe_id in own:
            try:
                mine = await images.off_loop(images.as_reference, own[item.wardrobe_id])
            except Exception as exc:
                log.warning("wardrobe picture unreadable: %s", type(exc).__name__)
        fabric = None if mine else await images.off_loop(fabric_photo, item.type, item.color_hex, item.pattern)
        shots.append(mine or fabric)
        fabrics.append(fabric)
    ai = llm_enabled()
    tryon.made.set(made := [])
    try:
        image, provider, drawn = await images.render(req.outfit, req.fit, req.dominant, req.locale, shots, describe_tryon if ai else None,
                                                     check_tryon if ai else None, check_sleeves if ai else None, check_worn if ai else None,
                                                     check_build if ai else None)
    except Exception as exc:
        await paid.back()  # nobody got a picture: neither the person nor the free budget pays for it
        await _count_drawings(made, False, tier)
        log.warning("render failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="RENDER_FAILED") from exc
    if drawn > 1:
        await _count("srv_render_redraw", tier)
    await _count_drawings(made, True, tier)
    await paid.delivered()
    pieces = fabrics if req.pieces else []
    return RenderResponse(image=image, provider=provider, pieces=pieces, remaining=await usage().left(user, kind, limit),
                          extra=await _extra(user), points_left=await _points_left(user), image_id=paid.image_id)


async def _count_drawings(made: list[str], done: bool, tier: str) -> None:
    """Drawings, redraws and those of the second model apart, next to the images that came out: what one really costs."""
    for name, n in {**{f"img_{k}": made.count(k) for k in ("draw", "redraw", "fallback")}, "img_done" if done else "img_failed": 1}.items():
        if n and (made or not done):  # without a drawing nothing was paid: the example pictures of a server without keys
            await _count(name, tier, n)


class Paid:
    """What a request took for its image, and how all of it goes back when nothing came out."""

    def __init__(self, user: str):
        self.user = user
        self.counters: list[tuple[str, str]] = []  # never the day's attempts: those stay counted
        self.extra = False
        self.point: points.Spent | None = None
        self.redraw: str | None = None
        self.image_id: str | None = None

    async def back(self) -> None:
        q, uid = accounts().q, self.user[2:]
        for who, kind in self.counters:
            await usage().give_back(who, kind)
        if self.extra:
            await invites.refund_image(q, uid)
        if self.point:
            await points.give_back(q, self.point)
        if self.redraw:
            await points.undo_redraw(q, self.redraw)
        self.counters, self.extra, self.point, self.redraw = [], False, None, None

    async def delivered(self) -> None:
        if self.point:
            await points.delivered(accounts().q, self.point)


def _look(parts) -> str:
    return hashlib.sha256("\n".join(sorted(parts)).encode()).hexdigest()[:24]


def _out_of_images(request: Request, tier: str, code: str, has_points: bool) -> HTTPException:
    """The plan's own images are gone. Nothing was taken: the app asks the person whether a point may be spent."""
    if _knows_points(request) and (new_plans.get() or has_points):
        return HTTPException(status_code=402, detail="POINTS_NEEDED")
    if new_plans.get() and tier == "free":
        return _ask_to_update(request)
    return HTTPException(status_code=429, detail=code)


async def _pay_image(request: Request, user: str, tier: str, ip: str | None, months: list[tuple[str, int, str]], attempt: tuple[str, int, str],
                     agreed: bool, redraw: str | None, look: str) -> Paid:
    """Takes one image: from the plan's own rights (`months`, all of them), then one earned with an invite, then a point if the
    person `agreed` to it. Raises when there is none. `attempt` is the day's limit, for failed images too."""
    u, q, signed, paid, new = usage(), accounts().q, user.startswith("u:"), Paid(user), new_plans.get()
    if tier == "free" and not signed:  # free photos only for signed-in accounts
        raise HTTPException(status_code=402, detail="PREMIUM_REQUIRED")
    uid, (day, a_day, day_code) = user[2:], attempt

    async def try_today() -> None:
        if not await u.take(user, day, a_day):
            raise HTTPException(status_code=429, detail=day_code)

    async def refuse(status: int, code: str):
        await paid.back()
        raise HTTPException(status_code=status, detail=code)

    if redraw:  # never falls through to a right that costs something
        if not (new and signed):
            await refuse(409, "NO_REDRAW")
        await try_today()
        if not await u.take(user, "redraw_month", points.REDRAWS_MONTH):
            await refuse(409, "NO_REDRAW")
        paid.counters.append((user, "redraw_month"))
        if not await points.take_redraw(q, uid, redraw, look):
            await refuse(409, "NO_REDRAW")
        paid.redraw = redraw
        return paid  # a redrawn image can't be redrawn for free again

    left = await asyncio.gather(*(u.left(user, kind, limit) for kind, limit, _ in months))
    extra = await _extra(user) if min(left) <= 0 else 0
    source = points_rules.source(min(left), extra, agreed and signed)
    empty = next((code for n, (*_, code) in zip(left, months) if n <= 0), "RENDER_LIMIT")
    if source is None:
        raise _out_of_images(request, tier, empty, signed and (await points.balance(q, uid)).total > 0)
    weekly = tier == "free" and source == "month"  # the free image a week, from before points
    if not weekly:
        await try_today()
    elif ip:
        if not await u.take(f"ip:{ip}", "free_render_week", FREE_RENDERS_PER_IP_WEEK):
            raise HTTPException(status_code=429, detail="RENDER_LIMIT")
        paid.counters.append((f"ip:{ip}", "free_render_week"))
    if source == "points":
        await _pay_point(request, paid, tier)
    elif source == "extra":
        if not await invites.spend_image(q, uid):
            await refuse(429, "RENDER_LIMIT")
        paid.extra = True
    else:
        if weekly:
            if not await u.take("all", "free_render_day", FREE_RENDERS_DAILY_BUDGET):
                await refuse(503, "FREE_RENDERS_PAUSED")
            paid.counters.append(("all", "free_render_day"))
        for kind, limit, code in months:
            if not await u.take(user, kind, limit):
                await refuse(429, code)
            paid.counters.append((user, kind))
    if new and signed:
        paid.image_id = await points.note_image(q, uid, look)
    return paid


async def _pay_point(request: Request, paid: Paid, tier: str) -> None:
    """A gift point first, then a bought one. The day's budget for free images is the last guard for gifts only."""
    u, q, uid = usage(), accounts().q, paid.user[2:]
    if new_plans.get():
        await points.move_old(q, uid)
    guarded = tier == "free" and (await points.balance(q, uid)).gift > 0
    room = not guarded or await u.take("all", "free_render_day", FREE_RENDERS_DAILY_BUDGET)
    paid.point = await points.spend(q, uid, "image", request.headers.get("x-request-key"), gifts=room)
    if guarded and room:
        if paid.point and paid.point.kind == "gift":
            paid.counters.append(("all", "free_render_day"))
        else:
            await u.give_back("all", "free_render_day")
    if not paid.point:
        raise HTTPException(status_code=402, detail="NO_POINTS") if room else HTTPException(status_code=503, detail="FREE_RENDERS_PAUSED")


async def _points_left(user: str) -> int | None:
    if not user.startswith("u:"):
        return None
    n = (await points.balance(accounts().q, user[2:])).total
    return n if n or new_plans.get() else None


async def _none() -> None:
    return None


async def _extra(user: str) -> int:
    return await invites.images_left(accounts().q, user[2:]) if user.startswith("u:") else 0


async def _outfit_made(user_id: str) -> None:
    try:
        await invites.outfit_made(accounts().q, user_id)
    except Exception as exc:  # never fail an outfit because of invite bookkeeping
        log.warning("invite not counted: %s", type(exc).__name__)
    try:
        await points.outfit_made(accounts().q, user_id)
    except Exception as exc:
        log.warning("points task not counted: %s", type(exc).__name__)


def _product_on() -> bool:
    # the fidelity check is not optional: without Claude a shot could still show the person in the photo
    return images.product_enabled() and llm_enabled()


PRODUCT_OUTCOMES = ("product_cheap", "product_fallback")


async def _take_product(user: str, tier: str, agreed: bool = False, key: str | None = None) -> str | points.Spent:
    """Reserve one product shot: 'month' (this month's shots), 'credit' (a bought pack), one that came with points (and, when
    the person `agreed`, a point for three more), or why not:
    'daily' (today's attempts are used up) / 'limit' (no monthly shots and no credits left). Every attempt counts
    toward the daily cap, and that is never given back, so retrying a photo that keeps failing has a ceiling. The
    month's attempts are capped too; a bought pack still works after that."""
    lim = limits(tier)
    if not await usage().take(user, "product_day", lim.get("product_day", 0)):
        await _count("product_capped", tier)
        return "daily"
    if await usage().take(user, "product_try_month", lim.get("product_try_month", 0)):
        if await usage().take(user, "product_month", lim.get("product_month", 0)):
            return "month"
        await usage().give_back(user, "product_try_month")
    if await usage().spend_credit(user):
        return "credit"
    if user.startswith("u:") and (one := await points.take_studio(accounts().q, user[2:], agreed, key)):
        return one
    await usage().give_back(user, "product_day")  # nothing was tried
    return "limit"


async def _month_left(user: str, tier: str) -> int:
    lim = limits(tier)
    if not lim.get("product_month"):
        return 0
    return min(await asyncio.gather(usage().left(user, "product_month", lim["product_month"]),
                                    usage().left(user, "product_try_month", lim["product_try_month"])))


async def _product_left(user: str, tier: str) -> tuple[int, int]:
    return await _month_left(user, tier), await usage().credits(user)


async def _count(name: str, tier: str, n: int = 1) -> None:
    """An anonymous counter for the admin panel; never the reason a request fails."""
    try:
        await usage().count_event(name, tier, n)
    except Exception:
        pass


async def _make_product(user: str, tier: str, source: str | points.Spent, image_b64: str, type_: str, color_hex: str,
                        color_name: str, details: str | None, slot: str,
                        again: bool = False) -> str | None:
    """One product shot, already reserved by _take_product. A failed shot is given back (to the month or the pack it
    came from; the daily attempt stays counted). Which model made it (cheap / fallback / failed) is counted for the
    admin panel."""
    shot, idx = await images.product_photo(image_b64, type_, color_hex, color_name, details, slot, check_product,
                                           again)
    await _count(PRODUCT_OUTCOMES[min(idx, 1)] if shot is not None else "product_failed", tier)
    if shot is None:
        if isinstance(source, points.Spent):
            await points.give_back(accounts().q, source)
        elif source == "credit":
            await usage().refund_credit(user)
        else:
            await usage().give_back(user, "product_month")
        log.warning("product photo failed for every model; falling back to background removal")
        return None
    # an accessory can be see-through by nature (a chain, glasses), so its cut isn't checked for lost fabric
    return await images.product_cutout(shot, images.is_light(color_hex) and slot != "accessory")


def _wardrobe(tier: str) -> dict[str, int]:
    """The plan's limits, for those who may use the wardrobe: everybody since points came, Plus before."""
    if tier != "plus" and not new_plans.get():
        raise HTTPException(status_code=402, detail="PLUS_REQUIRED")
    return limits(tier)


@app.post("/v1/wardrobe/tag", response_model=TagResponse)
async def tag(req: TagRequest, request: Request, x_sensea_key: str | None = Header(default=None),
              x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Tag the piece first (the product shot prompt needs the tag), then make the product shot; if that is off,
    used up or fails, remove the background instead."""
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    lim = _wardrobe(tier)
    _need_ai()
    if "pieces" in lim and user.startswith("u:") and await _pieces(user[2:]) >= lim["pieces"]:
        raise HTTPException(status_code=403, detail="WARDROBE_FULL")
    if not await usage().take(user, "tag_month", lim["tag_month"]):
        raise HTTPException(status_code=429, detail="TAG_LIMIT")
    await asyncio.gather(usage().log(user, "tag", client_ip(request)), _count("srv_tag", tier))
    res: TagResponse | None = None
    if llm_enabled():
        try:
            res = await tag_with_llm(req.image_b64, req.locale, photo_level(req))
            if res is None:
                await usage().give_back(user, "tag_month")
                raise HTTPException(status_code=422, detail="NOT_A_GARMENT")
        except HTTPException:
            raise
        except Exception as exc:
            # never guess here: calling every piece a T-shirt looked like a wrong answer, and the product shot then
            # turned trousers into one. The app says so and offers another try.
            log.warning("tagging failed: %s", type(exc).__name__)
            await usage().give_back(user, "tag_month")
            await _count("tag_failed", tier)
            raise HTTPException(status_code=503, detail="TAG_BUSY") from exc
    else:  # no key (local development): the main colour only
        try:
            res = await images.off_loop(images.tag_locally, req.image_b64, req.locale)
        except Exception as exc:
            await usage().give_back(user, "tag_month")
            raise HTTPException(status_code=422, detail="BAD_IMAGE") from exc
    if req.product and _product_on():
        source = await _take_product(user, tier)
        if source not in ("limit", "daily"):
            await usage().log(user, "product", client_ip(request))
            res.product_image = await _make_product(user, tier, source, req.image_b64, res.type, res.color_hex,
                                                    res.color_name, res.details, res.slot)
            res.product_failed = res.product_image is None
        else:
            res.product_limit = source == "limit"
            res.product_daily_limit = source == "daily"
        res.product_remaining, res.product_credits = await _product_left(user, tier)
    if res.product_image:
        res.cutout = res.product_image  # older app versions show `cutout`
    elif req.remove_bg and lim["cutout_month"]:  # a free piece keeps its own photo
        res.cutout = await images.remove_background(req.image_b64)
        await _count("srv_cutout", tier)
        res.cutout_failed = bool(images.cutout_enabled() and not res.cutout)
    return res


@app.post("/v1/wardrobe/product", response_model=ProductResponse)
async def product(req: ProductRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                  x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Product shot alone: "try again" after a shot, or an older wardrobe piece. Same monthly limit as in tagging."""
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    lim = _wardrobe(tier)
    _need_ai()
    if not _product_on():
        left, credits = await _product_left(user, tier)
        return ProductResponse(product_failed=True, remaining=left, credits=credits)
    knows = _knows_points(request)
    if knows and new_plans.get() and user.startswith("u:"):
        await points.move_old(accounts().q, user[2:])
        await points.release(accounts().q, user[2:])
    source = await _take_product(user, tier, req.points and knows, request.headers.get("x-request-key"))
    if source == "daily":
        raise HTTPException(status_code=429, detail="PRODUCT_DAILY_LIMIT")
    if source == "limit":
        if knows and (new_plans.get() or await _points_left(user)):
            raise HTTPException(status_code=402, detail="NO_POINTS" if req.points else "POINTS_NEEDED")
        raise HTTPException(status_code=429, detail="PRODUCT_LIMIT")
    await usage().log(user, "product", client_ip(request))
    gtype = req.type if req.type in GARMENTS else "tshirt"
    colour, details = req.color_hex, req.details
    if details is None and llm_enabled():  # an older piece: read its details and real colour from the photo first
        try:
            fresh = await tag_with_llm(req.image_b64, "en")
            if fresh and fresh.slot == GARMENTS[gtype]:
                details = fresh.details
                if not req.colour_chosen and delta_e(fresh.color_hex, colour) < 0.2:  # same colour, read better; a colour the user chose stays
                    colour = fresh.color_hex
        except Exception as exc:
            log.warning("re-reading the piece failed: %s", type(exc).__name__)
    elif llm_enabled():
        details = await read_old_lines(req.image_b64, details)
    if req.again:  # how often the first shot wasn't good enough
        await _count("product_again", tier)
    shot = await _make_product(user, tier, source, req.image_b64, gtype, colour, req.color_name, details,
                               GARMENTS[gtype], req.again)
    left, credits = await _product_left(user, tier)
    has = await points.balance(accounts().q, user[2:]) if user.startswith("u:") else points.Balance()
    return ProductResponse(product_image=shot, product_failed=shot is None, remaining=left, credits=credits,
                           today=await usage().left(user, "product_day", lim["product_day"]), studio_left=has.studio,
                           points_left=has.total if has.total or new_plans.get() else None)


@app.post("/v1/wardrobe/credits", response_model=CreditsResponse)
async def product_credits(request: Request, x_sensea_key: str | None = Header(default=None),
                          x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Credit the product shot packs this user bought in the store (asked by the app right after a purchase and on
    the wardrobe screen). RevenueCat is the source of truth; each store transaction is credited once."""
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    added = 0
    await usage().settle_credits(user)  # what an earlier try wrote down and couldn't add
    for tx, pid in await rc_pack_purchases(user.removeprefix("u:")):
        if await usage().add_credits(user, tx, pid, PRODUCT_PACKS[pid]):
            added += PRODUCT_PACKS[pid]
            await usage().log(user, "credits", client_ip(request))
            try:
                await usage().count_event("product_pack", tier)
            except Exception:
                pass
    if added:
        log.info("product credits added: %s", added)
    left, credits = await _product_left(user, tier)
    return CreditsResponse(added=added, credits=credits, remaining=left)


@app.post("/v1/wardrobe/cutout", response_model=CutoutResponse)
async def cutout(req: CutoutRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                 x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Background removal alone: a retry after a failed cutout, or an older wardrobe piece. Own monthly limit."""
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    limit = _wardrobe(tier)["cutout_month"]
    if not limit:
        raise HTTPException(status_code=402, detail="PREMIUM_REQUIRED")
    _need_ai()
    if req.shot:  # a saved product shot: most are transparent already, and asking costs nothing
        try:
            clear = await images.off_loop(images.see_through, images._split_uri(req.image_b64)[1])
        except Exception as exc:
            raise HTTPException(status_code=422, detail="BAD_IMAGE") from exc
        if clear:
            return CutoutResponse(already_clear=True, remaining=await usage().left(user, "cutout_month", limit))
    if not images.cutout_enabled():
        return CutoutResponse(cutout=None, cutout_failed=True, remaining=await usage().left(user, "cutout_month", limit))
    if not await usage().take(user, "cutout_month", limit):
        raise HTTPException(status_code=429, detail="CUTOUT_LIMIT")
    await asyncio.gather(usage().log(user, "cutout", client_ip(request)), _count("srv_cutout", tier))
    light = bool(req.shot and req.color_hex and images.is_light(req.color_hex) and req.slot != "accessory")
    cut = await images.remove_background(req.image_b64, light)
    return CutoutResponse(cutout=cut, cutout_failed=cut is None, remaining=await usage().left(user, "cutout_month", limit))


async def _tryons_left(user: str, tier: str) -> int:
    lim = limits(tier)
    if new_plans.get():  # the same right as a realistic image
        return sum(await asyncio.gather(usage().left(user, "render_month", render_limit(tier)), _extra(user)))
    if not lim.get("tryon_month"):
        return 0
    month, images_, extra = await asyncio.gather(usage().left(user, "tryon_month", lim["tryon_month"]),
                                                 usage().left(user, "render_month", render_limit(tier)), _extra(user))
    return min(month, images_) + extra


@app.get("/v1/tryon/model/{fit}")
def tryon_model(fit: Fit):
    """The model nothing is worn on yet (one plain photo per fit, the same for everybody)."""
    data = tryon.stock_photo(fit)
    if not data:
        raise HTTPException(status_code=404)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.post("/v1/wardrobe/tryon", response_model=TryOnResponse)
async def tryon_pieces(req: TryOnRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                       x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """The model wearing 1-6 wardrobe pieces, drawn anew from their photos. Uses one image right, as a realistic
    photo does; it is given back when nothing usable comes out (the daily attempt stays counted)."""
    user, tier, ip = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    lim, u = _wardrobe(tier), usage()
    _need_ai()
    months = [("tryon_month", lim["tryon_month"], "TRYON_LIMIT")] if "tryon_month" in lim else []
    paid = await _pay_image(request, user, tier, ip, [*months, ("render_month", render_limit(tier), "RENDER_LIMIT")],
                            ("tryon_day", lim["tryon_day"], "TRYON_DAILY_LIMIT"), req.points, req.redraw,
                            _look(f"{p.id} {p.type} {p.worn_open} {p.tuck}" for p in req.pieces))
    await u.log(user, "render", ip)
    first: asyncio.Future = asyncio.get_running_loop().create_future()

    def early(image, verdicts):
        if not first.done():
            first.set_result((image, verdicts))

    async def draw() -> TryOnResponse | None:
        """The whole job, counting included: it goes on after the first drawing was sent."""
        drawn = 0
        tryon.made.set(made := [])
        try:
            if images.render_enabled():
                ai = llm_enabled()
                image, verdicts, drawn = await tryon.try_on(req.pieces, req.fit, req.locale, describe_tryon if ai else None,
                                                            check_tryon if ai else None, early if req.early else None)
            else:
                image, verdicts = images.demo_piece("try-on", req.pieces[0].color_hex), [TryOnVerdict(id=p.id) for p in req.pieces]
        except Exception as exc:
            log.warning("try-on failed: %s", type(exc).__name__)
            image, verdicts = None, []
        try:
            await u.count_event("tryon_failed" if image is None else "tryon_redrawn" if drawn > 1 else "tryon_done", tier)
        except Exception:
            pass
        await _count_drawings(made, image is not None, tier)
        if image is None and not first.done():  # a drawing the user already has is never given back
            await paid.back()
        elif image is not None:
            await paid.delivered()
        return image and await answer(image, verdicts)

    async def answer(image, verdicts, fixing=None) -> TryOnResponse:
        return TryOnResponse(image=image, provider="fal" if images.FAL_KEY else images.provider(), pieces=verdicts,
                             remaining=await _tryons_left(user, tier), fixing=fixing,
                             points_left=await _points_left(user), image_id=paid.image_id)

    job = asyncio.create_task(draw())
    _drawing.add(job)  # asyncio itself keeps only a weak reference
    job.add_done_callback(_drawing.discard)
    await asyncio.wait({job, first}, return_when=asyncio.FIRST_COMPLETED)
    if first.done() and not job.done():
        key = secrets.token_urlsafe(24)
        _keep_fix(key, user, job)
        return await answer(*first.result(), fixing=key)
    done = await job
    if done is None:
        raise HTTPException(status_code=502, detail="TRYON_FAILED")
    return done


# Corrections being drawn after their first drawing was sent. In memory, like KeepResults: one server only
_drawing: set[asyncio.Task] = set()
_fixes: dict[str, tuple[str, float, asyncio.Task]] = {}
FIX_KEEP_S, FIX_KEEP_N = 600, 60


def _keep_fix(key: str, user: str, job: asyncio.Task) -> None:
    now = time.monotonic()
    done = [k for k, (_, at, task) in _fixes.items() if task.done()]  # oldest first
    for k in done:
        if now - _fixes[k][1] > FIX_KEEP_S or len(_fixes) >= FIX_KEEP_N:
            del _fixes[k]
    _fixes[key] = (user, now, job)


@app.post("/v1/wardrobe/tryon/fixed", response_model=TryOnResponse)
async def tryon_fixed(req: TryOnFixedRequest, request: Request, x_sensea_key: str | None = Header(default=None)):
    """Waits for the corrected drawing and returns it (or the first one, when that is still the better of the two).
    Uses no right: the first request paid for both."""
    who = await _signed_in(request, x_sensea_key, background=True)
    user, _, job = _fixes.get(req.fixing, (None, 0, None))
    if user != f"u:{who['id']}":
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    done = await asyncio.shield(job)
    if done is None:
        raise HTTPException(status_code=502, detail="TRYON_FAILED")
    return done


EVENTS = {
    "app_open", "onboarding_done", "recommend", "result_view", "outfit_like", "outfit_dislike", "outfit_worn",
    "outfit_saved", "share_card", "render", "swap", "reminder_on", "weekly_view", "anchor_outfit", "paywall_view", "purchase_start", "purchase_done", "wardrobe_add",
    "prefs_changed", "error", "signup", "login", "account_deleted", "invite_share", "invite_link", "report_view",
    "ask_friends", "challenge_done", "capsule_view", "entries_deleted", "content_report", "ai_allowed", "ai_refused", "ai_withdrawn", "data_export",
    "trial_view", "trial_outfit", "trial_signup", "trial_skip",
    # getting to know a new user (only counts, never the answers)
    "taste_start", "taste_fit_done", "taste_quiz_done", "taste_quiz_skip", "taste_fitpref_done", "taste_avoid_done", "taste_done",
    "tryon_view", "tryon_saved", "tryon_tuck_change",  # done / redrawn / failed are counted by the server itself
    # Premium 3-day free trial offer after the weekly free images run out (no payment details, only counts)
    "trial_offer_view", "trial_offer_select", "trial_purchase_start", "trial_purchase_done", "trial_purchase_cancel",
    "trial_purchase_fail", "trial_converted", "trial_expired",
    # Discover: the rest (share_done, like, save_from_discover, will_wear, ...) is counted by the server itself
    "discover_view", "discover_filter", "share_open",
    # points: the page, the sheet shown when an image needs a point, a pack bought
    "points_view", "points_ask", "points_pack",
}
ADMIN_KEY = os.getenv("SENSEA_ADMIN_KEY", "")


class EventIn(BaseModel):
    name: str = Field(max_length=40)


@app.post("/v1/events", status_code=204)
async def event(ev: EventIn, request: Request, x_sensea_key: str | None = Header(default=None),
                x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Anonymous counter. Only the event name and the subscription tier are recorded."""
    _, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier, optional=True)
    if ev.name in EVENTS:
        await usage().count_event(ev.name, tier)


# ================================================================ store review account
REVIEW_SAMPLES = {
    "tr": [("Bugün enerjik ve heyecanlıyım, akşam arkadaşlarla buluşacağım", "night_out"),
           ("Biraz yorgunum ama sakin ve huzurlu bir gün olacak", "everyday"),
           ("Önemli bir toplantım var, biraz gerginim ama özgüvenli görünmek istiyorum", "work"),
           ("Hafta sonu, keyfim yerinde, sahilde yürüyüş yapacağım", "travel"),
           ("Akşam yemeğine çıkıyoruz, romantik hissediyorum", "date"),
           ("Odaklanmış ve kararlıyım, sade bir şey giymek istiyorum", "everyday")],
    "en": [("Full of energy and excited, meeting friends tonight", "night_out"),
           ("A little tired but it will be a calm, peaceful day", "everyday"),
           ("Big meeting today, a bit nervous but I want to look confident", "work"),
           ("Weekend, I'm in a great mood, going for a walk by the sea", "travel"),
           ("Going out for dinner, feeling romantic", "date"),
           ("Focused and determined, I want something simple", "everyday")],
}


def review_entries(locale: str) -> list[dict]:
    """The sample journal of the store reviewers' account (made by the local engine, free of charge)."""
    now_ms = int(time.time()) * 1000
    entries = []
    for i, (text, occasion) in enumerate(REVIEW_SAMPLES[locale]):
        rec = recommend_fallback(RecommendRequest(text=text, style="casual", fit="unisex", occasion=occasion,
                                                  locale=locale), "plus")
        entries.append({"id": f"review{i}", "createdAt": now_ms - i * 86400000 - 2 * 3600000, "text": text,
                        "occasion": occasion, "style": "casual", "rec": rec.model_dump(mode="json"),
                        # the heart (saved + liked) is feedback 'like'; favorite = first saved outfit
                        "favorite": 0 if i % 2 == 0 else None, "feedback": {"0": "like"} if i % 2 == 0 else {},
                        "worn": 0 if i % 3 != 2 else None,
                        "mode": "drawing", "asked": True})
    return entries


# ================================================================ reporting AI content
REPORTS_PER_DAY = int(os.getenv("SENSEA_REPORTS_PER_DAY", "20"))


class ReportIn(BaseModel):
    target: str = Field(pattern="^(image|text)$")  # the realistic photo, or the outfit's text
    reason: str = Field(pattern="^(inappropriate|broken|other)$")
    note: str = Field(default="", max_length=500)
    entry_id: str = Field(default="", max_length=64)
    outfit_index: int = Field(default=0, ge=0, le=5)
    # a short summary of what was shown, so the report can be understood later (never the photo itself)
    title: str = Field(default="", max_length=80)
    emotion: str = Field(default="", max_length=30)
    items: list[str] = Field(default_factory=list, max_length=8)
    text: str = Field(default="", max_length=1200)  # the outfit's "why" / tip as shown
    image_id: str | None = Field(default=None, max_length=40)  # of the reported image: a broken one is drawn again for free
    locale: str = Field(default="tr", pattern="^(tr|en)$")


@app.post("/v1/report", status_code=201)
async def report_content(body: ReportIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if not await usage().take(f"u:{u['id']}", "report_day", REPORTS_PER_DAY):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    summary = {"entry": body.entry_id, "outfit": body.outfit_index, "title": body.title, "emotion": body.emotion,
               "items": [i[:60] for i in body.items], "text": body.text, "locale": body.locale}
    rid = await accounts().add_report(u["id"], body.target, body.reason, body.note.strip(), summary)
    await usage().log(f"u:{u['id']}", "report", client_ip(request))
    admin_api.alerts().dirty = True
    redraw = False
    if body.image_id and body.target == "image" and body.reason == "broken" and (await points.config(accounts().q)).on:
        redraw = await points.report_image(accounts().q, u["id"], body.image_id)
    return {"id": rid, "redraw": redraw}


@app.get("/v1/stats")
async def stats(request: Request, days: int = 30, x_admin_key: str | None = Header(default=None)):
    if not admin_auth.key_ok(ADMIN_KEY, x_admin_key, client_ip(request)):
        raise HTTPException(status_code=404)
    return await usage().event_stats(min(max(days, 1), 365))


# ================================================================ accounts
class Agreed(BaseModel):
    """The boxes on the sign-up form. `consent` is the single box of older app versions: it opens an account, but
    counts neither as reading the new texts nor as allowing AI."""
    consent: bool = False
    terms: bool = False
    notice: bool = False
    version: str | None = Field(default=None, max_length=20)  # of the texts shown
    ai: bool = False
    ai_version: str | None = Field(default=None, max_length=20)
    ai_at: int | None = Field(default=None, ge=0)  # allowed earlier, as a guest (seconds)
    ai_refused: bool = False  # said "not now" as a guest: not asked again right after signing up

    def texts(self) -> bool:
        return self.terms and self.notice

    def enough(self) -> bool:
        if self.texts():
            if self.version not in consent.TEXTS_OK or (self.ai and self.ai_version not in consent.AI_OK):
                raise AuthError("TEXTS_CHANGED", 409)  # an old copy of the app showed old words
            return True
        return self.consent


class RegisterIn(Agreed):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)
    name: str = Field(default="", max_length=40)
    invite: str | None = Field(default=None, max_length=12)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class ProviderIn(Agreed):
    id_token: str = Field(max_length=8000)
    nonce: str | None = Field(default=None, max_length=200)
    name: str | None = Field(default=None, max_length=40)
    invite: str | None = Field(default=None, max_length=12)


class ForgotIn(BaseModel):
    email: str = Field(max_length=254)
    locale: str = Field(default="tr", max_length=5)


class ResetIn(BaseModel):
    email: str = Field(max_length=254)
    code: str = Field(max_length=12)
    password: str = Field(max_length=200)


class AccountPatch(BaseModel):
    name: str | None = Field(default=None, max_length=40)


class PasswordIn(BaseModel):
    current: str | None = Field(default=None, max_length=200)
    password: str = Field(max_length=200)
    provider: Literal["google", "apple"] | None = None  # proved with that sign-in instead of the current password
    id_token: str = Field(default="", max_length=8000)
    nonce: str | None = Field(default=None, max_length=200)


class SyncItem(BaseModel):
    k: str = Field(min_length=1, max_length=80, pattern=r"^(profile|[ewpt]:[A-Za-z0-9_\-]{1,64})$")
    v: object | None = None
    mtime: int = Field(ge=0)


class SyncIn(BaseModel):
    items: list[SyncItem] = Field(max_length=60)


def _auth_guard(request: Request, x_sensea_key: str | None) -> str | None:
    _check_key(x_sensea_key)
    ip = client_ip(request)
    _burst(f"auth:{ip or 'anon'}", AUTH_BURST)
    return ip


async def _closed(e: Blocked, request: Request) -> AuthError:
    """What someone hears who signs in to a blocked account: also whether a store subscription still renews, because only
    they can cancel it."""
    u, now = e.user, time.time()
    store, _ = await asyncio.gather(resolve_plan(u["id"]), blocks.seen_again(accounts().q, u, e.identity, _device(request)))
    pays = store.tier != "free" if store.known else bool(u.get("store_tier")) and (u.get("store_until") is None or int(u["store_until"]) > now)
    return AuthError(e.code, e.status, subscription=pays)


async def _session_reply(u: dict, created: bool = False) -> dict:
    if u.get("blocked"):  # every way in (Google/Apple, a reset code), not only the password
        raise Blocked(u)
    return {"token": await accounts().new_session(u["id"]), "user": await _public(u), "created": created,
            "password_removed": bool(u.get("password_removed"))}


@app.get("/v1/auth/config")
def auth_config():
    return public_config()


async def _agreed(u: dict, body: Agreed) -> dict:
    """Writes down what a new account agreed to."""
    if not body.texts():
        return u
    on = (await points.config(accounts().q)).on
    await accounts().accept_texts(u["id"], (body.version or "") + (legal.POINTS_MARK if on else ""), "signup")
    if body.ai:
        await accounts().set_ai(u["id"], True, body.ai_version or "", "guest" if body.ai_at else "signup", body.ai_at)
    elif body.ai_refused:
        await accounts().set_ai(u["id"], False, consent.AI_VERSION, "guest")
    return {**u, **(await accounts().user(u["id"]) or {})}


async def _joined(u: dict, code: str | None, request: Request) -> None:
    """The code typed at sign-up. One that isn't valid never stops the account from being opened."""
    if (code or "").strip():
        try:
            await invites.attach(accounts().q, u, code, client_ip(request), _device(request))
        except Exception as exc:
            log.warning("invite not noted: %s", type(exc).__name__)


async def _seen(uid: str, request: Request) -> None:
    try:
        await invites.seen(accounts().q, uid, _device(request))
    except Exception as exc:
        log.warning("invited friend not noted: %s", type(exc).__name__)


@app.post("/v1/auth/register")
async def register(body: RegisterIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    ip = _auth_guard(request, x_sensea_key)
    if ip and not await usage().take(f"ip:{ip}", "signup_day", SIGNUPS_PER_IP_DAY):
        await _count("signup_refused", "")
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    try:
        u = await accounts().register(body.email, body.password, body.name, body.enough(), _device(request))
    except AuthError:  # no account was opened (address taken, password too short): the network keeps its turn
        if ip:
            await usage().give_back(f"ip:{ip}", "signup_day")
        raise
    u = await _agreed(u, body)
    await _joined(u, body.invite, request)
    await usage().log(f"u:{u['id']}", "signup", ip, _device(request))
    return await _session_reply(u, created=True)


GUESSES = 30          # wrong or right, a day, for one address from one network
GUESSES_TOGETHER = 150  # from all networks


async def _guess(who: str, ip: str | None, uid: str | None = None) -> None:
    """Counts one try of a password. Somebody else's tries must not lock the owner out: past the common limit, the networks
    this account signed in from lately still get in. `who`: the address, or the ID of an account without one."""
    u, key = usage(), sign_in_key("login", who)
    if not await u.take(f"{key}:{ip or 'anon'}", "login_day", GUESSES):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    if await u.take(key, "login_day", GUESSES_TOGETHER):
        return
    uid = uid or (await accounts().user_by_email(who) or {}).get("id", "")
    if not ip or not await accounts().q("SELECT 1 AS n FROM activity WHERE user=? AND ip=? AND kind IN ('login', 'signup') LIMIT 1", (f"u:{uid}", ip)):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")


@app.post("/v1/auth/login")
async def login(body: LoginIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    ip = _auth_guard(request, x_sensea_key)
    await _guess(body.email.strip().lower()[:254], ip)
    try:
        u = await accounts().login(body.email, body.password)
    except Blocked as e:
        raise await _closed(e, request) from None
    await usage().log(f"u:{u['id']}", "login", client_ip(request), _device(request))
    await _seen(u["id"], request)
    return await _session_reply(u)


async def _provider(provider: str, info: dict, body: ProviderIn, request: Request) -> dict:
    ip = client_ip(request)
    counted = bool(ip) and not await accounts().has_identity(provider, info["sub"])
    if counted and not await usage().take(f"ip:{ip}", "signup_day", SIGNUPS_PER_IP_DAY):
        await _count("signup_refused", "")
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    created = False
    try:
        u, created = await accounts().social(provider, info, body.name, body.enough(), _device(request))
    except Blocked as e:
        raise await _closed(e, request) from None
    finally:
        if counted and not created:  # consent still missing, or an account that was already there: the network keeps its turn
            await usage().give_back(f"ip:{ip}", "signup_day")
    await usage().log(f"u:{u['id']}", "signup" if created else "login", ip, _device(request))
    if created:
        u = await _agreed(u, body)
        await _joined(u, body.invite, request)
    else:
        await _seen(u["id"], request)
    return await _session_reply(u, created)


@app.post("/v1/auth/google")
async def login_google(body: ProviderIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    _auth_guard(request, x_sensea_key)
    return await _provider("google", await asyncio.to_thread(verify_google, body.id_token), body, request)


@app.post("/v1/auth/apple")
async def login_apple(body: ProviderIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    _auth_guard(request, x_sensea_key)
    return await _provider("apple", await asyncio.to_thread(verify_apple, body.id_token, body.nonce), body, request)


@app.post("/v1/auth/forgot", status_code=204)
async def forgot(body: ForgotIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    _auth_guard(request, x_sensea_key)
    if not await usage().take(sign_in_key("reset", body.email.strip().lower()[:254]), "reset_day", 5):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    await accounts().start_reset(body.email, body.locale)


@app.post("/v1/auth/reset")
async def reset(body: ResetIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    _auth_guard(request, x_sensea_key)
    u = await accounts().finish_reset(body.email, body.code, body.password)
    if u.get("blocked"):
        raise await _closed(Blocked(u), request)
    await usage().log(f"u:{u['id']}", "login", client_ip(request), _device(request))
    await _seen(u["id"], request)
    return await _session_reply(u)


@app.post("/v1/auth/logout", status_code=204)
async def logout(request: Request, x_sensea_key: str | None = Header(default=None)):
    _check_key(x_sensea_key)
    token = _bearer(request)
    if token:
        await accounts().end_session(token)


@app.get("/v1/account")
async def account(request: Request, x_sensea_key: str | None = Header(default=None)):
    return await _public(await _start_month(await _signed_in(request, x_sensea_key, background=True)))


@app.post("/v1/account")
async def account_update(body: AccountPatch, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if body.name is not None:
        await _rename(u, body.name)
    return await _public(await accounts().user(u["id"]) or u)


async def _rename(u: dict, name: str) -> None:
    """The account's new name, also on what was shared under the old one. An emptied field changes nothing."""
    name = " ".join(name.split())[:40]
    if name and name != (u.get("name") or ""):
        await accounts().update_name(u["id"], name)
        await discover_api.store().refresh_name({**u, "name": name})


class VerifyIn(BaseModel):
    code: str | None = Field(default=None, max_length=12)  # none: send one
    locale: str = Field(default="tr", max_length=5)


@app.post("/v1/account/email")
async def account_email(body: VerifyIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    """Confirms the account's address with a 6-digit code sent to it."""
    u = await _signed_in(request, x_sensea_key)
    if body.code is None:
        if not await usage().take(f"u:{u['id']}", "verify_day", 5):
            raise HTTPException(status_code=429, detail="RATE_LIMITED")
        await accounts().start_verify(u, body.locale)
    else:
        await accounts().finish_verify(u, body.code)
        await points.release(accounts().q, u["id"])  # first gifts wait for a confirmed person
        await _seen(u["id"], request)
    return {"account": await _public(await accounts().user(u["id"]) or u)}


@app.post("/v1/account/password", status_code=204)
async def account_password(body: PasswordIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if not u.get("pw") and not body.provider:  # opened with Google or Apple: that sign-in again, or a code sent to the address
        raise AuthError("PROVE_FIRST", 403)
    await _proved(u, ProveIn(password=body.current, provider=body.provider, id_token=body.id_token, nonce=body.nonce), client_ip(request))
    await accounts().set_password(u["id"], body.password)
    await accounts().end_all_sessions(u["id"], keep=_bearer(request))  # whoever knew the old password is out


class DeleteIn(BaseModel):
    """A fresh sign-in with Apple, so that its link to Sensea ends as well. Without it (older apps, another device, the person
    didn't want to) the account goes all the same."""
    apple_token: str = Field(default="", max_length=8000)
    apple_nonce: str | None = Field(default=None, max_length=200)
    apple_code: str = Field(default="", max_length=2000)


async def _apple_link(u: dict, body: DeleteIn, request: Request) -> tuple[str, str] | None:
    """(refresh token, client id) to end the link with, when the sign-in is really this account's."""
    if not (body.apple_code and body.apple_token and apple.ready()):
        return None
    try:
        info = await asyncio.to_thread(verify_apple, body.apple_token, body.apple_nonce)
    except AuthError:
        return None
    if await accounts().identity_owner("apple", info["sub"]) != u["id"]:
        return None
    # the website's window was opened with a return address, and Apple wants to hear it again
    back = f"{request.headers.get('origin', '')}/" if info["client"] == APPLE_WEB_SERVICE_ID else ""
    token = await apple.exchange(body.apple_code, info["client"], info["sub"], back)
    return (token, info["client"]) if token else None


@app.post("/v1/account/delete", status_code=204)
async def account_delete(request: Request, body: DeleteIn | None = None, x_sensea_key: str | None = Header(default=None)):
    """Deletes the account and everything stored with it (sessions, sign-in links, synced data). When a sign-in with Apple came
    along, says whether its link was ended too."""
    u = await _signed_in(request, x_sensea_key)
    link = await _apple_link(u, body, request) if body else None
    (request.scope.get("asked_by") or []).clear()  # everything else running for them ends (blocks.stop), this answer goes out
    await delete_everything(u["id"])
    if body and body.apple_code:  # last: an account that couldn't be deleted keeps its sign-in
        return JSONResponse({"apple_ended": bool(link) and await apple.revoke(*link)})


async def delete_everything(uid: str) -> None:
    blocks.stop(uid)  # what is still running for them writes nothing more
    try:
        await discover_api.store().purge_user(uid)  # what they shared with everyone, pictures included
        await look_photos.store().purge_user(uid)
        await accounts().delete_user(uid)
    except BaseException:  # the account is still there: it must work, and can be deleted again
        blocks.resume(uid)
        raise
    try:  # what a request that was already past every check wrote while the rows above were going
        await asyncio.gather(discover_api.store().purge_user(uid), look_photos.store().purge_user(uid), accounts().sweep_user(uid))
    except Exception as exc:
        log.warning("second look after a deletion failed: %s", type(exc).__name__)


EXPORTS_PER_DAY = int(os.getenv("SENSEA_EXPORTS_PER_DAY", "3"))


# A phone left open, or a stolen session, must not be enough to take everything: the person proves again who they are and gets
# a pass for one download. {hash of the pass: (account, until)}; in memory, like the other short-lived things here.
_passes: dict[str, tuple[str, float]] = {}
PASS_S = 300
FRESH_S = 900  # how old a Google or Apple sign-in may be


class ProveIn(BaseModel):
    password: str | None = Field(default=None, max_length=200)
    provider: Literal["google", "apple"] | None = None
    id_token: str = Field(default="", max_length=8000)
    nonce: str | None = Field(default=None, max_length=200)


async def _proved(u: dict, body: ProveIn, ip: str | None) -> None:
    if body.provider:
        info = await (asyncio.to_thread(verify_google, body.id_token) if body.provider == "google"
                      else asyncio.to_thread(verify_apple, body.id_token, body.nonce))
        if time.time() - info.get("iat", 0) > FRESH_S or await accounts().identity_owner(body.provider, info["sub"]) != u["id"]:
            raise AuthError("NOT_YOUR_ACCOUNT", 403)  # another Google / Apple account, or an old sign-in
        return
    await _guess((u.get("email") or u["id"]).lower(), ip, u["id"])  # guesses count as sign-ins do
    if not await in_hashing(check_password, body.password or "", u.get("pw")):
        raise AuthError("LOGIN_FAILED", 401)


@app.post("/v1/account/export/pass")
async def export_pass(body: ProveIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    await _proved(u, body, client_ip(request))
    now = time.monotonic()
    for k in [k for k, (_, until) in _passes.items() if until < now]:
        del _passes[k]
    token = secrets.token_urlsafe(24)
    _passes[hashlib.sha256(token.encode()).hexdigest()] = (u["id"], now + PASS_S)
    return {"pass": token}


@app.get("/v1/account/export")
async def account_export(request: Request, x_sensea_key: str | None = Header(default=None),
                         x_export_pass: str = Header(default="")):
    """Everything kept about the account, as one ZIP. Needs a pass from /v1/account/export/pass."""
    u = await _signed_in(request, x_sensea_key)
    owner, until = _passes.pop(hashlib.sha256(x_export_pass.encode()).hexdigest(), ("", 0.0))
    if owner != u["id"] or until < time.monotonic():
        raise HTTPException(status_code=403, detail="PROVE_FIRST")
    who = f"u:{u['id']}"
    if not await usage().take(who, "export_day", EXPORTS_PER_DAY):
        raise HTTPException(status_code=429, detail="EXPORT_LIMIT")
    try:
        path = await export.build(accounts(), usage(), discover_api.store(), look_photos.store(), u)
    except Exception as exc:
        await usage().give_back(who, "export_day")
        log.warning("export failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="EXPORT_FAILED") from exc
    return FileResponse(path, media_type="application/zip", filename="sensea-verilerim.zip",
                        headers={"Cache-Control": "no-store"}, background=BackgroundTask(os.unlink, path))


@app.get("/v1/sync")
async def sync_pull(request: Request, since: int = 0, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key, background=True)
    items, rev, more = await accounts().pull(u["id"], max(0, since))
    return {"items": items, "rev": rev, "more": more}


@app.post("/v1/sync")
async def sync_push(body: SyncIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key, background=True)
    stored = await accounts().push(u["id"], [i.model_dump() for i in body.items])
    if any(i.k == "profile" and i.v for i in body.items):  # the name typed in the settings arrives with the profile
        await _rename(u, await accounts().profile_name(u["id"]))
    if any(i.v is not None and (i.k == "profile" or i.k.startswith("w:")) for i in body.items):
        try:  # one of the first steps may be done now
            if await points.steps(accounts().q, u, await points.config(accounts().q)):
                await points.release(accounts().q, u["id"])
        except Exception as e:
            log.warning("first steps not looked at: %s", type(e).__name__)
    deleted = [i.k[2:] for i in body.items if i.k.startswith("e:") and i.v is None]
    if deleted:
        try:
            await look_photos.store().forget(u["id"], deleted)
        except Exception as e:  # the next look at this account's pictures clears them
            log.warning("pictures of deleted outfits: %s", type(e).__name__)
    return {"stored": stored}


PUBLIC_API_URL = os.getenv("SENSEA_API_URL", "https://sensea-api.onrender.com").rstrip("/")


# ================================================================ consents
class ConsentIn(BaseModel):
    """`ai` = allowed (true) or refused / taken back (false)."""
    ai: bool | None = None
    ai_version: str | None = Field(default=None, max_length=20)


@app.post("/v1/account/consent")
async def give_consent(request: Request, body: ConsentIn | None = None, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if body is None or body.ai is None:  # the one-tap card of older app versions
        await accounts().give_consent(u["id"])
    else:
        if body.ai and body.ai_version not in consent.AI_OK:
            raise HTTPException(status_code=409, detail="TEXTS_CHANGED")
        await accounts().set_ai(u["id"], body.ai, body.ai_version or consent.AI_VERSION, "app")
    return {"account": await _public(await accounts().user(u["id"]) or u)}


async def _legal(html: str) -> str:
    """With points switched on the pages tell about them (legal.WITH_POINTS)."""
    return legal.page(html, (await points.config(accounts().q)).on)


@app.get("/kvkk", response_class=HTMLResponse)
async def kvkk():
    return await _legal(legal.KVKK)


# ================================================================ ask friends (shared outfits)
class ShareItem(BaseModel):
    name: str = Field(max_length=60)
    color_hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")


class ShareIn(BaseModel):
    title: str = Field(max_length=60)
    emotion: str = Field(max_length=30)  # label, already translated
    color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")  # the emotion's colour
    items: list[ShareItem] = Field(min_length=1, max_length=8)
    name: str = Field(default="", max_length=40)  # the app's current name for this account; its first word is shown to friends
    named: bool | None = None  # asked for with the name or without; None = an older app, which can't offer a choice
    locale: str = Field(default="tr", pattern="^(tr|en)$")
    image: str | None = Field(default=None, max_length=600_000)  # the model photo (JPEG data URI), optional


class VoteIn(BaseModel):
    v: str = Field(pattern="^(up|down)$")


@app.post("/v1/share")
async def create_share(body: ShareIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    named = bool(body.name.strip()) and body.named is not False
    if named:
        await _rename(u, body.name)
        u = {**u, "name": body.name}
        no = names.refusal(u)
        if no and body.named:
            raise HTTPException(*no)
        named = not no
    if not await usage().take(f"u:{u['id']}", "share_day", 20):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    ref = await accounts().invite_code(u["id"])
    data = body.model_dump()
    data["image"] = await images.off_loop(_small_jpeg, body.image) if body.image else None
    sid = await accounts().create_share(u["id"], {**data, "named": named, "name": "", "ref": ref})
    return {"id": sid, "url": f"{PUBLIC_API_URL}/s/{sid}"}


@app.get("/v1/share/{sid}")
async def share_votes(sid: str):
    sh = await accounts().share(sid[:20])
    if not sh:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return {"up": sh["up"], "down": sh["down"]}


@app.post("/s/{sid}/vote")
async def share_vote(sid: str, body: VoteIn, request: Request):
    sh = await accounts().share(sid[:20])
    if not sh:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    ip = client_ip(request) or "anon"
    _burst(f"vote:{ip}", 30)
    voter = hashlib.sha256(f"{sid}:{ip}".encode()).hexdigest()[:24]
    if await usage().take(f"vote:{voter}", "vote_day", 1):  # one vote per person per day
        await accounts().vote(sh["id"], body.v == "up")
        sh = await accounts().share(sh["id"]) or sh
    return {"up": sh["up"], "down": sh["down"]}


@app.get("/s/{sid}", response_class=HTMLResponse)
async def share_page(sid: str):
    sh = await accounts().share(sid[:20])
    expired = not sh and not await accounts().share_paused(sid[:20])
    return HTMLResponse(admin.share_page(sh, billing.WEB_URL, PUBLIC_API_URL, expired), status_code=200 if sh else 404)


@app.get("/fonts/{name}.woff2")
async def font(name: Literal["geist-latin", "geist-latin-ext"]):
    """The vote page's letters (admin._FONT)."""
    path = Path(__file__).parent / "assets" / "fonts" / f"{name}-wght-normal.woff2"
    return FileResponse(path, media_type="font/woff2", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/s/{sid}/img.jpg")
async def share_image(sid: str):
    sh = await accounts().share(sid[:20])
    if not sh or not sh.get("image"):
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return Response(content=base64.b64decode(sh["image"]), media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=300"})  # short: the page may close any moment


def _small_jpeg(uri: str) -> str | None:
    """Re-encode the shared photo small (it is stored for 30 days and shown on a phone screen)."""
    try:
        raw = base64.b64decode(uri.split(",", 1)[1] if uri.startswith("data:") else uri)
        im = pictures.load(raw).convert("RGB")
        im.thumbnail((720, 960))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80)
        return base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None  # not an image: share without it


# ================================================================ invites
@app.get("/v1/invite")
async def invite(request: Request, x_sensea_key: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    device = _device(request)
    if device:  # the inviter's own phone never counts as a friend's
        await usage().log(f"u:{u['id']}", "invite", client_ip(request), device)
    code, store = await asyncio.gather(accounts().invite_code(u["id"]), _store_plan(u, x_dev_tier))
    u = await _start_month(u, store)
    paying = store.tier != "free" or (u.get("stripe_tier") in TIER_RANK and int(u.get("stripe_until") or 1 << 40) > time.time())
    return {"code": code, "link": f"{billing.WEB_URL}/?ref={code}", **await invites.view(accounts().q, u, paying)}


class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)


CODE_TRIES = 30  # per network and window: enough for typing mistakes, too few to look for codes


@app.post("/v1/invite/check")
async def invite_check(body: CodeIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    """Before there is an account: does this code work, and may images be promised with it?"""
    _check_key(x_sensea_key)
    _burst(f"code:{client_ip(request) or 'anon'}", CODE_TRIES)
    return await invites.check(accounts().q, body.code)


@app.post("/v1/invite/code")
async def invite_code_later(body: CodeIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    """A code forgotten at sign-up, once and in the first days."""
    u = await _signed_in(request, x_sensea_key)
    _burst(f"code:{client_ip(request) or u['id']}", CODE_TRIES)
    if time.time() - int(u.get("created") or 0) >= invites.CODE_DAYS * 86400:
        raise HTTPException(status_code=409, detail="INVITE_LATE")
    why = await invites.attach(accounts().q, u, body.code, client_ip(request), _device(request), late=True)
    if why:
        raise HTTPException(status_code=409, detail=f"INVITE_{why.upper()}")
    return {"account": await _public(await accounts().user(u["id"]) or u)}


# ================================================================ web subscriptions (Stripe)
class CheckoutIn(BaseModel):
    plan: str = Field(pattern="^(premium|plus)$")


@app.post("/v1/billing/checkout")
async def billing_checkout(body: CheckoutIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if not billing.enabled():
        raise HTTPException(status_code=503, detail="BILLING_OFF")
    try:
        return {"url": await billing.checkout_url(u["id"], u.get("email"), u.get("stripe_customer"), body.plan)}
    except billing.BillingError as exc:
        log.warning("stripe checkout failed: %s", str(exc)[:120])
        raise HTTPException(status_code=502, detail="BILLING_FAILED") from exc


@app.post("/v1/billing/portal")
async def billing_portal(request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if not billing.enabled() or not u.get("stripe_customer"):
        raise HTTPException(status_code=404, detail="NO_WEB_SUBSCRIPTION")
    try:
        return {"url": await billing.portal_url(u["stripe_customer"])}
    except billing.BillingError as exc:
        raise HTTPException(status_code=502, detail="BILLING_FAILED") from exc


@app.post("/v1/billing/webhook", status_code=204)
async def billing_webhook(request: Request):
    payload = await request.body()
    if not billing.verify(payload, request.headers.get("stripe-signature")):
        raise HTTPException(status_code=400, detail="BAD_SIGNATURE")
    event = json.loads(payload)
    obj = (event.get("data") or {}).get("object") or {}
    kind = event.get("type", "")
    if kind == "checkout.session.completed":
        user = obj.get("client_reference_id") or (obj.get("metadata") or {}).get("user")
        if user and obj.get("customer"):
            await accounts().set_stripe(user, customer=obj["customer"])
    elif kind.startswith("customer.subscription."):
        user, tier, until, active = billing.subscription_state(obj)
        if user:
            if obj.get("customer"):
                await accounts().set_stripe(user, customer=obj["customer"])
            if active and tier and kind != "customer.subscription.deleted":
                await accounts().set_stripe(user, tier=tier, until=until)
            else:
                await accounts().set_stripe(user, clear=True)


@app.get("/consent", response_class=HTMLResponse)
async def consent_text():
    return await _legal(legal.CONSENT)


@app.get("/account-deletion", response_class=HTMLResponse)
async def account_deletion():
    return await _legal(legal.DELETION)


@app.get("/privacy", response_class=HTMLResponse)
async def privacy():
    return await _legal(legal.PRIVACY)


@app.get("/support", response_class=HTMLResponse)
def support():
    """The stores ask for a page people can get help at (App Store Connect: Support URL)."""
    return legal.support()


@app.get("/terms", response_class=HTMLResponse)
async def terms():
    return await _legal(legal.TERMS)


# ================================================================ Discover (its own module; it uses the helpers above)
from . import admin_api, discover_api, export, look_photos, points_api  # noqa: E402
from .discover import DiscoverError  # noqa: E402

app.include_router(admin_api.router)
app.include_router(discover_api.router)
app.include_router(look_photos.router)
app.include_router(points_api.router)


@app.exception_handler(DiscoverError)
async def _discover_error(_: Request, e: DiscoverError):
    return JSONResponse(status_code=e.status, content={"detail": e.code})
