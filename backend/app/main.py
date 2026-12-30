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

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field

from . import consent, images, outfit_text, tryon
from . import admin, admin_auth, billing, guard, maintenance
from .accounts import INVITE_REWARDS, Accounts, AuthError, public_config, verify_apple, verify_google
from .d1 import DatabaseBusy, DatabaseError
from .entitlements import (LIMITS, PRODUCT_PACKS, RENDER_ATTEMPTS_DAY, Usage, cycle, granted_cycle, rc_pack_purchases,
                           render_limit, resolve_plan, store_cycle)
from .fallback import CRISIS, recommend_fallback, tr_lower
from .llm import MODEL, llm_enabled, read_old_lines, recommend_with_llm, tag_with_llm
from .fallback import swap_fallback
from .llm import check_piece, check_product, check_sleeves, check_tryon, describe_pieces, describe_tryon, swap_with_llm
from .catalog import GARMENTS, photo_level
from .color_validation.harmony import delta_e
from .postprocess import shown, split_leak, swap_candidates, validate_swap
from .wardrobe_first import owned_item
from .schemas import (EmotionKey, Fit, FitPref, Locale, MeResponse, OutfitItem, Recommendation, RecommendRequest, RenderRequest, RenderResponse, Style,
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
# the public pages, and Stripe's webhook (a payment must never be missed).
MAINTENANCE_OPEN = {"/v1/status", "/v1/billing/webhook"}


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
    consent.allow(False)  # until we know who is asking and that they allowed AI
    return await call_next(request)


app.add_middleware(guard.KeepResults)
app.add_middleware(guard.BodyLimit)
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
        _accounts = Accounts(usage())
    return _accounts


@app.exception_handler(AuthError)
async def _auth_error(_: Request, e: AuthError):
    return JSONResponse(status_code=e.status, content={"detail": e.code})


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
    if not await usage().take(user, kind, LIMITS[tier][kind]):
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


async def _signed_in(request: Request, x_sensea_key: str | None, background: bool = False) -> dict:
    """The account behind the request. `background`: sent by the app itself, not by a tap (see SYNC_BURST_LIMIT)."""
    _check_key(x_sensea_key)
    u = await accounts().session_user(_bearer(request))
    if not u:
        raise HTTPException(status_code=401, detail="AUTH_REQUIRED")
    consent.allow(bool(consent.ai_state(u)))
    await _note(u)
    if background:
        _burst(f"s:{u['id']}", SYNC_BURST_LIMIT)
    else:
        _burst(f"u:{u['id']}")
    return u


def _need_ai() -> None:
    """Before anything is taken or counted: this feature can't work without sending data to an AI provider."""
    if not consent.allowed():
        raise HTTPException(status_code=403, detail="AI_CONSENT_REQUIRED")


def _guest_ai(request: Request) -> None:
    consent.allow(request.headers.get(consent.GUEST_HEADER) in consent.AI_OK)


WARDROBE_BATCH_PATHS = {"/v1/wardrobe/tag", "/v1/wardrobe/product", "/v1/wardrobe/cutout"}


async def _context(request: Request, x_sensea_key: str | None, x_install_id: str | None, x_dev_tier: str | None,
                   optional: bool = False):
    """Who is calling and on which tier. Signed-in users are keyed by account (quotas and subscriptions follow
    the account across devices); the RevenueCat app user id is the account id."""
    _check_key(x_sensea_key)
    ip = client_ip(request)
    if ip:
        _burst(f"ip:{ip}", IP_BURST_LIMIT)
    token = _bearer(request)
    acct = await accounts().session_user(token) if token else None
    if acct:
        consent.allow(bool(consent.ai_state(acct)))
        user = f"u:{acct['id']}"
        batch = request.url.path in WARDROBE_BATCH_PATHS
        if not batch:
            _burst(user)
        store, (given, until) = await resolve_plan(acct["id"], x_dev_tier), Accounts.server_plan(acct)
        tier = best_tier(store.tier, given)
        await _note(acct, store, tier)
        cycle.set(granted_cycle(until) if tier == given else store_cycle(store))
        if batch:
            _burst(f"w:{user}", WARDROBE_BURST_LIMIT) if tier == "plus" else _burst(user)
        return user, tier, ip
    if token:  # a token that no longer works: expired, signed out, or the account was blocked
        raise HTTPException(status_code=401, detail="AUTH_REQUIRED")
    if REQUIRE_AUTH and not optional:
        raise HTTPException(status_code=401, detail="AUTH_REQUIRED")
    _guest_ai(request)
    user = (x_install_id or "").strip()[:64] or (f"ip:{ip}" if ip else "anon")
    if user != f"ip:{ip}":
        _burst(user)
    store = await resolve_plan(x_install_id, x_dev_tier)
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


@app.get("/v1/status")
async def service_status():
    """Is the app under maintenance, and what should it say? (Empty text = the app's own words.)"""
    m = await maintenance.read(accounts().q)
    return {"maintenance": m["on"], "message": {"tr": m["tr"], "en": m["en"]}}


@app.get("/v1/me", response_model=MeResponse)
async def me(request: Request, x_sensea_key: str | None = Header(default=None),
             x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    lim = LIMITS[tier]
    u = usage()
    daily, renders, tags, products, credits, tryons = await asyncio.gather(  # asked together: one database request
        u.left(user, "recommend_day", lim["recommend_day"]),
        u.left(user, "render_week", lim["render_week"]) if tier == "free" else u.left(user, "render_month", render_limit(tier)),
        u.left(user, "tag_month", lim["tag_month"]), _month_left(user, tier),
        u.credits(user), _tryons_left(user, tier))
    return MeResponse(tier=tier, daily_left=daily if tier == "free" else None, renders_left=renders, tags_left=tags,
                      products_left=products, product_credits=credits, tryons_left=tryons)


@app.post("/v1/recommend", response_model=Recommendation)
async def recommend(req: RecommendRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                    x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    user, tier, ip = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    if not await _take_daily(user, ip, tier, "recommend_day"):
        raise HTTPException(status_code=429, detail="DAILY_LIMIT")
    if tier != "plus":
        req.wardrobe = None  # wardrobe outfits are a Premium Plus feature
        req.anchor_ids = None
    ai = llm_enabled() and consent.allowed() and bool(req.text) and not req.emotions
    await asyncio.gather(usage().log(user, "recommend", ip),
                         _count("srv_recommend" if ai or not llm_enabled() else "recommend_without_ai", tier),
                         _count("srv_recommend_wardrobe", tier) if req.wardrobe else _none())

    # Privacy: never log the user's text.
    rec: Recommendation
    if ai:
        try:
            rec = await recommend_with_llm(req, tier)
        except Exception as exc:  # network, quota, malformed output...
            log.warning("LLM failed, using fallback: %s", type(exc).__name__)
            rec = recommend_fallback(req, tier)
    else:
        rec = recommend_fallback(req, tier)
        rec.without_ai = bool(req.emotions) or not consent.allowed()

    if any(c in tr_lower(req.text) for c in CRISIS):
        rec.wellbeing_concern = True
    if user.startswith("u:"):
        await _qualify(user[2:])  # an invited friend made their first outfit (one quick query)
    return rec


class TrialRequest(BaseModel):
    """One sentence, drawing mode only: no wardrobe, no anchors, no swaps, no photos."""
    text: str = Field(default="", max_length=200)
    emotions: list[EmotionKey] | None = Field(default=None, max_length=3)  # picked by a guest who didn't allow AI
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
    return {"eligible": await _trial_left(user, ip)}


@app.post("/v1/trial", response_model=Recommendation)
async def trial(req: TrialRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                x_install_id: str | None = Header(default=None)):
    """A guest's single outfit before sign-up. Eligibility is decided here, never by the app."""
    _check_key(x_sensea_key)
    _guest_ai(request)
    if not (req.text.strip() or req.emotions):
        raise HTTPException(status_code=422, detail="EMPTY")
    user, ip = _trial_ids(request, x_install_id)
    if ip:
        _burst(f"ip:{ip}", IP_BURST_LIMIT)
    _burst(user)
    u = usage()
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
    ai = llm_enabled() and consent.allowed() and bool(req.text.strip()) and not req.emotions
    await asyncio.gather(u.log(user, "trial", ip), _count("srv_trial" if ai or not llm_enabled() else "trial_without_ai", "free"))
    full = RecommendRequest(text=req.text, emotions=req.emotions, style=req.style, styles=req.styles, fit=req.fit, locale=req.locale,
                            style_weights=req.style_weights, fit_pref=req.fit_pref, coverage=req.coverage,
                            weather=req.weather)
    if ai:
        try:
            rec = await recommend_with_llm(full, "free")
        except Exception as exc:
            log.warning("LLM failed in trial, using fallback: %s", type(exc).__name__)
            rec = recommend_fallback(full, "free")
    else:
        rec = recommend_fallback(full, "free")
        rec.without_ai = bool(req.emotions) or not consent.allowed()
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
    if not await _take_daily(user, ip, tier, "swap_day"):
        raise HTTPException(status_code=429, detail="SWAP_LIMIT")
    ai = llm_enabled() and consent.allowed()
    await asyncio.gather(usage().log(user, "swap", ip), _count("srv_swap", tier) if ai or not llm_enabled() else _none())
    if tier != "plus":
        req.wardrobe = None
    item = None
    why = why_colors = why_pieces = tip = None
    if ai:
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
    owned = swap_candidates(req)
    if owned and not (item and item.wardrobe_id in {w.id for w in owned}):
        w = owned[req.seed % min(2, len(owned))]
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
    kind = "render_week" if tier == "free" else "render_month"
    limit = LIMITS[tier][kind] if tier == "free" else render_limit(tier)
    taken: list[tuple[str, str]] = []

    async def give_back() -> None:
        for who, what in taken:
            await usage().give_back(who, what)

    if tier == "free":
        if not user.startswith("u:"):  # free photos only for signed-in accounts
            raise HTTPException(status_code=402, detail="PREMIUM_REQUIRED")
        if await usage().left(user, kind, limit) <= 0:
            raise HTTPException(status_code=429, detail="RENDER_LIMIT")
        if ip and not await usage().take(f"ip:{ip}", "free_render_week", FREE_RENDERS_PER_IP_WEEK):
            raise HTTPException(status_code=429, detail="RENDER_LIMIT")
        if ip:
            taken.append((f"ip:{ip}", "free_render_week"))
        if not await usage().take("all", "free_render_day", FREE_RENDERS_DAILY_BUDGET):
            await give_back()
            raise HTTPException(status_code=503, detail="FREE_RENDERS_PAUSED")
        taken.append(("all", "free_render_day"))
    elif await usage().left(user, kind, limit) > 0 and not await usage().take(user, "render_day", RENDER_ATTEMPTS_DAY):
        raise HTTPException(status_code=429, detail="RENDER_DAILY_LIMIT")
    if not await usage().take(user, kind, limit):
        await give_back()
        raise HTTPException(status_code=429, detail="RENDER_LIMIT")
    taken.append((user, kind))
    whole = req.pieces and req.piece_indexes is None
    await asyncio.gather(usage().log(user, "render", ip), _count("srv_render_full" if whole else "srv_render_part", tier))
    refs = req.refs if tier == "plus" else None
    # pieces made in parallel with the model photo; own wardrobe pieces are shown from the user's photos
    own = {r.wardrobe_id for r in refs or []}
    refused = 0

    async def check(*args) -> bool:  # Claude checks each piece shot before it is shown; a refused one is drawn and paid again
        nonlocal refused
        ok = await check_piece(*args)
        refused += not ok
        return ok

    checked = llm_enabled()
    items = req.outfit.items
    mine = [n for n, i in enumerate(items) if i.wardrobe_id]
    said: dict[int, str] = {}
    if mine and llm_enabled() and images.render_enabled():  # English descriptions keep details like "pleated" of their own clothes
        try:
            said = dict(zip(mine, await describe_pieces([items[n] for n in mine]) or []))
        except Exception as exc:
            log.warning("describe pieces failed: %s", type(exc).__name__)
    descs = images.with_cuts(items, images.piece_words(items, said))
    worn = images.with_cuts(items, images.piece_words(items, said, worn=True))
    only = set(req.piece_indexes) if req.piece_indexes is not None else None
    pieces_job = (asyncio.create_task(images.render_pieces(req.outfit, req.fit, own, check if checked else None, descs, only))
                  if req.pieces else None)
    try:
        image, provider = await images.render(req.outfit, req.fit, req.dominant, refs, worn,
                                              check_sleeves if checked else None)
    except Exception as exc:
        if pieces_job:
            pieces_job.cancel()
        await give_back()  # nobody got a picture: neither the person nor the free budget pays for it
        log.warning("render failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="RENDER_FAILED") from exc
    pieces = await pieces_job if pieces_job else []
    if refused:
        await _count("srv_piece_redraw", tier, refused)
    return RenderResponse(image=image, provider=provider, pieces=pieces,
                          remaining=await usage().left(user, kind, limit))


async def _none() -> None:
    return None


async def _qualify(user_id: str) -> None:
    try:
        await accounts().qualify(user_id)
    except Exception as exc:  # never fail an outfit because of invite bookkeeping
        log.warning("invite qualify failed: %s", type(exc).__name__)


def _product_on() -> bool:
    # the fidelity check is not optional: without Claude a shot could still show the person in the photo
    return images.product_enabled() and llm_enabled()


PRODUCT_OUTCOMES = ("product_cheap", "product_fallback")


async def _take_product(user: str, tier: str) -> str:
    """Reserve one product shot: 'month' (this month's Plus shots), 'credit' (a bought pack), or why not:
    'daily' (today's attempts are used up) / 'limit' (no monthly shots and no credits left). Every attempt counts
    toward the daily cap, and that is never given back, so retrying a photo that keeps failing has a ceiling. The
    month's attempts are capped too; a bought pack still works after that."""
    lim = LIMITS[tier]
    if not await usage().take(user, "product_day", lim.get("product_day", 0)):
        await _count("product_capped", tier)
        return "daily"
    if await usage().take(user, "product_try_month", lim.get("product_try_month", 0)):
        if await usage().take(user, "product_month", lim.get("product_month", 0)):
            return "month"
        await usage().give_back(user, "product_try_month")
    if await usage().spend_credit(user):
        return "credit"
    await usage().give_back(user, "product_day")  # nothing was tried
    return "limit"


async def _month_left(user: str, tier: str) -> int:
    lim = LIMITS[tier]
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


async def _make_product(user: str, tier: str, source: str, image_b64: str, type_: str, color_hex: str,
                        color_name: str, details: str | None, slot: str,
                        again: bool = False) -> str | None:
    """One product shot, already reserved by _take_product. A failed shot is given back (to the month or the pack it
    came from; the daily attempt stays counted). Which model made it (cheap / fallback / failed) is counted for the
    admin panel."""
    shot, idx = await images.product_photo(image_b64, type_, color_hex, color_name, details, slot, check_product,
                                           again)
    await _count(PRODUCT_OUTCOMES[min(idx, 1)] if shot is not None else "product_failed", tier)
    if shot is None:
        if source == "credit":
            await usage().refund_credit(user)
        else:
            await usage().give_back(user, "product_month")
        log.warning("product photo failed for every model; falling back to background removal")
        return None
    # an accessory can be see-through by nature (a chain, glasses), so its cut isn't checked for lost fabric
    return await images.product_cutout(shot, images.is_light(color_hex) and slot != "accessory")


@app.post("/v1/wardrobe/tag", response_model=TagResponse)
async def tag(req: TagRequest, request: Request, x_sensea_key: str | None = Header(default=None),
              x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Tag the piece first (the product shot prompt needs the tag), then make the product shot; if that is off,
    used up or fails, remove the background instead."""
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    if tier != "plus":
        raise HTTPException(status_code=402, detail="PLUS_REQUIRED")
    _need_ai()
    if not await usage().take(user, "tag_month", LIMITS[tier]["tag_month"]):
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
        if source in ("month", "credit"):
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
    elif req.remove_bg:
        res.cutout = await images.remove_background(req.image_b64)
        await _count("srv_cutout", tier)
        res.cutout_failed = bool(images.cutout_enabled() and not res.cutout)
    return res


@app.post("/v1/wardrobe/product", response_model=ProductResponse)
async def product(req: ProductRequest, request: Request, x_sensea_key: str | None = Header(default=None),
                  x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Product shot alone: "try again" after a shot, or an older wardrobe piece. Same monthly limit as in tagging."""
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    if tier != "plus":
        raise HTTPException(status_code=402, detail="PLUS_REQUIRED")
    _need_ai()
    if not _product_on():
        left, credits = await _product_left(user, tier)
        return ProductResponse(product_failed=True, remaining=left, credits=credits)
    source = await _take_product(user, tier)
    if source == "daily":
        raise HTTPException(status_code=429, detail="PRODUCT_DAILY_LIMIT")
    if source == "limit":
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
    return ProductResponse(product_image=shot, product_failed=shot is None, remaining=left, credits=credits,
                           today=await usage().left(user, "product_day", LIMITS[tier]["product_day"]))


@app.post("/v1/wardrobe/credits", response_model=CreditsResponse)
async def product_credits(request: Request, x_sensea_key: str | None = Header(default=None),
                          x_install_id: str | None = Header(default=None), x_dev_tier: str | None = Header(default=None)):
    """Credit the product shot packs this user bought in the store (asked by the app right after a purchase and on
    the wardrobe screen). RevenueCat is the source of truth; each store transaction is credited once."""
    user, tier, _ = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    rc_id = user[2:] if user.startswith("u:") else (x_install_id or "").strip()[:64]
    added = 0
    for tx, pid in await rc_pack_purchases(rc_id):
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
    if tier != "plus":
        raise HTTPException(status_code=402, detail="PLUS_REQUIRED")
    _need_ai()
    limit = LIMITS[tier]["cutout_month"]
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
    lim = LIMITS[tier]
    if not lim.get("tryon_month"):
        return 0
    return min(await asyncio.gather(usage().left(user, "tryon_month", lim["tryon_month"]),
                                    usage().left(user, "render_month", render_limit(tier))))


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
    """The model wearing 1-6 wardrobe pieces, drawn anew from their photos. Uses one of the month's try-ons and one of its
    images; both are given back when nothing usable comes out (the daily attempt stays counted)."""
    user, tier, ip = await _context(request, x_sensea_key, x_install_id, x_dev_tier)
    if tier != "plus":
        raise HTTPException(status_code=402, detail="PLUS_REQUIRED")
    _need_ai()
    lim, u = LIMITS[tier], usage()
    taken: list[str] = []

    async def back(kinds):
        for k in kinds:
            await u.give_back(user, k)

    for kind, code in (("tryon_day", "TRYON_DAILY_LIMIT"), ("tryon_month", "TRYON_LIMIT"), ("render_month", "RENDER_LIMIT")):
        if not await u.take(user, kind, render_limit(tier) if kind == "render_month" else lim[kind]):
            await back(taken)  # nothing was tried
            raise HTTPException(status_code=429, detail=code)
        taken.append(kind)
    await u.log(user, "render", ip)
    first: asyncio.Future = asyncio.get_running_loop().create_future()

    def early(image, verdicts):
        if not first.done():
            first.set_result((image, verdicts))

    async def draw() -> TryOnResponse | None:
        """The whole job, counting included: it goes on after the first drawing was sent."""
        drawn = 0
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
        if image is None and not first.done():  # a drawing the user already has is never given back
            await back(k for k in taken if k != "tryon_day")
        return image and await answer(image, verdicts)

    async def answer(image, verdicts, fixing=None) -> TryOnResponse:
        return TryOnResponse(image=image, provider="fal" if images.FAL_KEY else images.provider(), pieces=verdicts,
                             remaining=await _tryons_left(user, tier), fixing=fixing)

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
    "prefs_changed", "error", "signup", "login", "account_deleted", "invite_share", "report_view",
    "ask_friends", "challenge_done", "capsule_view", "entries_deleted", "content_report", "ai_allowed", "ai_refused", "ai_withdrawn", "data_export",
    "trial_view", "trial_outfit", "trial_signup", "trial_skip",
    # getting to know a new user (only counts, never the answers)
    "taste_start", "taste_fit_done", "taste_age_done", "taste_quiz_done", "taste_quiz_skip", "taste_fitpref_done", "taste_avoid_done", "taste_done",
    "tryon_view", "tryon_saved", "tryon_tuck_change",  # done / redrawn / failed are counted by the server itself
    # Premium 7-day free trial offer after the weekly free images run out (no payment details, only counts)
    "trial_offer_view", "trial_offer_select", "trial_purchase_start", "trial_purchase_done", "trial_purchase_cancel",
    "trial_purchase_fail", "trial_converted", "trial_expired",
    # Discover: the rest (share_done, like, save_from_discover, will_wear, ...) is counted by the server itself
    "discover_view", "discover_filter", "share_open",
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
    return {"id": rid}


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
    age: bool = False
    version: str | None = Field(default=None, max_length=20)  # of the texts shown
    ai: bool = False
    ai_version: str | None = Field(default=None, max_length=20)
    ai_at: int | None = Field(default=None, ge=0)  # allowed earlier, as a guest (seconds)

    def texts(self) -> bool:
        return self.terms and self.notice and self.age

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


async def _session_reply(u: dict, created: bool = False) -> dict:
    if u.get("blocked"):  # every way in (Google/Apple, a reset code), not only the password
        raise AuthError("ACCOUNT_BLOCKED", 403)
    return {"token": await accounts().new_session(u["id"]), "user": Accounts.public(u), "created": created,
            "password_removed": bool(u.get("password_removed"))}


@app.get("/v1/auth/config")
def auth_config():
    return public_config()


async def _agreed(u: dict, body: Agreed) -> dict:
    """Writes down what a new account agreed to."""
    if not body.texts():
        return u
    await accounts().accept_texts(u["id"], body.version or "", "signup")
    if body.ai:
        await accounts().set_ai(u["id"], True, body.ai_version or "", "guest" if body.ai_at else "signup", body.ai_at)
    return {**u, **(await accounts().user(u["id"]) or {})}


@app.post("/v1/auth/register")
async def register(body: RegisterIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    ip = _auth_guard(request, x_sensea_key)
    if ip and not await usage().take(f"ip:{ip}", "signup_day", SIGNUPS_PER_IP_DAY):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    try:
        u = await accounts().register(body.email, body.password, body.name, body.enough())
    except AuthError:  # no account was opened (address taken, password too short): the network keeps its turn
        if ip:
            await usage().give_back(f"ip:{ip}", "signup_day")
        raise
    u = await _agreed(u, body)
    await accounts().attach_invite(u["id"], body.invite)
    await usage().log(f"u:{u['id']}", "signup", ip)
    return await _session_reply(u, created=True)


@app.post("/v1/auth/login")
async def login(body: LoginIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    _auth_guard(request, x_sensea_key)
    if not await usage().take(f"login:{body.email.strip().lower()[:254]}", "login_day", 30):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    u = await accounts().login(body.email, body.password)
    await usage().log(f"u:{u['id']}", "login", client_ip(request))
    return await _session_reply(u)


async def _provider(provider: str, info: dict, body: ProviderIn, request: Request) -> dict:
    ip = client_ip(request)
    counted = bool(ip) and not await accounts().has_identity(provider, info["sub"])
    if counted and not await usage().take(f"ip:{ip}", "signup_day", SIGNUPS_PER_IP_DAY):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    created = False
    try:
        u, created = await accounts().social(provider, info, body.name, body.enough())
    finally:
        if counted and not created:  # consent still missing, or an account that was already there: the network keeps its turn
            await usage().give_back(f"ip:{ip}", "signup_day")
    await usage().log(f"u:{u['id']}", "signup" if created else "login", ip)
    if created:
        u = await _agreed(u, body)
        await accounts().attach_invite(u["id"], body.invite)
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
    if not await usage().take(f"reset:{body.email.strip().lower()[:254]}", "reset_day", 5):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    await accounts().start_reset(body.email, body.locale)


@app.post("/v1/auth/reset")
async def reset(body: ResetIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    _auth_guard(request, x_sensea_key)
    u = await accounts().finish_reset(body.email, body.code, body.password)
    return await _session_reply(u)


@app.post("/v1/auth/logout", status_code=204)
async def logout(request: Request, x_sensea_key: str | None = Header(default=None)):
    _check_key(x_sensea_key)
    token = _bearer(request)
    if token:
        await accounts().end_session(token)


@app.get("/v1/account")
async def account(request: Request, x_sensea_key: str | None = Header(default=None)):
    return Accounts.public(await _signed_in(request, x_sensea_key, background=True))


@app.post("/v1/account")
async def account_update(body: AccountPatch, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if body.name is not None:
        await accounts().update_name(u["id"], body.name)
    return Accounts.public(await accounts().user(u["id"]) or u)


@app.post("/v1/account/password", status_code=204)
async def account_password(body: PasswordIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if u.get("pw"):
        await accounts().login(u.get("email") or "", body.current or "")  # raises LOGIN_FAILED if wrong
    await accounts().set_password(u["id"], body.password)
    await accounts().end_all_sessions(u["id"], keep=_bearer(request))  # whoever knew the old password is out


@app.post("/v1/account/delete", status_code=204)
async def account_delete(request: Request, x_sensea_key: str | None = Header(default=None)):
    """Deletes the account and everything stored with it (sessions, sign-in links, synced data)."""
    u = await _signed_in(request, x_sensea_key)
    await discover_api.store().purge_user(u["id"])  # what they shared with everyone, pictures included
    await look_photos.store().purge_user(u["id"])
    await accounts().delete_user(u["id"])


EXPORTS_PER_DAY = int(os.getenv("SENSEA_EXPORTS_PER_DAY", "3"))


@app.get("/v1/account/export")
async def account_export(request: Request, x_sensea_key: str | None = Header(default=None)):
    """Everything kept about the account, as one ZIP."""
    u = await _signed_in(request, x_sensea_key)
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
    deleted = [i.k[2:] for i in body.items if i.k.startswith("e:") and i.v is None]
    if deleted:
        try:
            await look_photos.store().forget(u["id"], deleted)
        except Exception as e:  # the next look at this account's pictures clears them
            log.warning("pictures of deleted outfits: %s", type(e).__name__)
    return {"stored": stored}


PUBLIC_API_URL = os.getenv("SENSEA_API_URL", "https://sensea-api.onrender.com").rstrip("/")

# Personal data requests (KVKK) have their own address; everything else goes to SENSEA_CONTACT_EMAIL.
DATA_EMAIL = "kvkk@sensea.style"  # same as in the app's PrivacyContent.tsx


def _with_addresses(html: str) -> str:
    return html.replace("DATA_EMAIL", DATA_EMAIL).replace("CONTACT_EMAIL", os.getenv("SENSEA_CONTACT_EMAIL", "contact@example.com"))


KVKK_HTML = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea KVKK Aydınlatma Metni</title>
<style>body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 20px;line-height:1.6;color:#141414;background:#F5F2ED}h1{font-size:28px}h2{font-size:18px;margin-top:28px}li{margin:4px 0}</style></head><body>
<h1>KVKK Aydınlatma Metni</h1>
<p>Bu metin, 6698 sayılı Kişisel Verilerin Korunması Kanunu ("KVKK") madde 10 uyarınca, Sensea uygulamasını kullanırken kişisel verilerinin nasıl işlendiğini anlatır.</p>
<h2>1. Veri sorumlusu</h2><p>Sensea, Alimert Yaşar tarafından geliştirilen bir uygulamadır. Veri sorumlusu Alimert Yaşar'dır. Kişisel veri başvuruları: DATA_EMAIL. Genel destek: CONTACT_EMAIL.</p>
<h2>2. İşlenen veriler</h2><ul>
<li><b>Kimlik ve iletişim:</b> adın, e-posta adresin, Google/Apple ile girdiysen o hesabın kimlik numarası.</li>
<li><b>Hesap güvenliği:</b> şifrenin geri çevrilemez özeti, oturum anahtarının özeti, şifre sıfırlama kodları.</li>
<li><b>Uygulama içeriği:</b> nasıl hissettiğine dair yazdığın metinler, bu metinlerden çıkarılan duygu dağılımı, önerilen kombinler, beğeni/giydim işaretlerin, stil tercihlerin (stil testinin sonucu, giyim bölümü, verdiysen yaş aralığın, kalıp ile dekolte ve etek boyu tercihin, önerilmesini istemediğin renkler ve parçalar), gardırop parçaların ve fotoğrafları, kombinlerin için oluşturulan gerçekçi görseller. Cinsiyetin, bedenin ya da vücut ölçülerin sorulmaz ve saklanmaz.</li>
<li><b>Hava durumu:</b> izin verirsen sıcaklık ve hava tipi (konumun sunucumuza gönderilmez).</li>
<li><b>Abonelik:</b> abonelik seviyen ve satın alma bilgisi (kart bilgilerin bize ulaşmaz).</li>
<li><b>Teknik kayıtlar:</b> IP adresinin tuzlanmış özeti ile günlük kullanım sayaçları, anonim olay sayıları, çökme raporları.</li>
<li><b>Güvenlik kayıtları:</b> hangi işlemi (kombin, parça değiştirme, görsel, giriş, kayıt) ne zaman yaptığın ve IP adresinin geri çevrilemez (tuzlanmış) özeti. Ham IP adresin saklanmaz.</li>
<li><b>Bildirimler:</b> yapay zeka içeriğini bildirdiğinde seçtiğin sebep, notun ve kombinin kısa özeti (başlık, parça adları, açıklama); görselin kendisi saklanmaz, 90 gün sonra silinir.</li>
<li><b>Paylaşılan kombinler:</b> arkadaşlarına oy için paylaştığın kombinin adı, parçaları ve ilk adın; 30 gün sonra silinir.</li>
<li><b>Keşfet paylaşımları:</b> yalnızca sen “Keşfet'te paylaş” dersen, seçtiğin kombinin şu bilgileri uygulamayı kullanan herkese açık olur: model fotoğrafı ve parça görselleri, parça adları ve renkleri, kombinin adı, duygu etiketi ve oranları, stil, etkinlik, hava özeti (ör. “8°C, yağmurlu”), giyim bölümü ve tarih. Adın yalnızca “Adımla paylaş”ı seçersen görünür. Yazdığın duygu metni, “neden bu kombin” açıklaması, konumun ve orijinal gardırop fotoğrafların paylaşılmaz. Ayrıca Keşfet'te beğendiğin, kaydettiğin, “bunu giyeceğim” dediğin, daha az görmek istediğin, bildirdiğin ve engellediğin paylaşımlar ve kişiler hesabınla birlikte tutulur; diğer kullanıcılar yalnızca toplam sayıları görür.</li>
</ul>
<p>Yazdığın metinler ruh haline dair bilgi içerebilir. Sensea bir sağlık uygulaması değildir; bu bilgiler teşhis için değil, yalnızca kıyafet önerisi için kullanılır. Lütfen metinlerine sağlık bilgisi yazmamaya özen göster.</p>
<h2>3. İşleme amaçları</h2><ul>
<li>Hesabını oluşturmak, girişini ve hesap güvenliğini sağlamak,</li>
<li>Hislerine ve tercihlerine uygun kombin önerisi ve görsel üretmek,</li>
<li>Günlüğünü, gardırobunu ve tercihlerini cihazların arasında senkronlamak ve yedeklemek,</li>
<li>Aboneliğini ve davet ödüllerini yönetmek,</li>
<li>Senin isteğinle, seçtiğin kombinleri Keşfet'te yayınlamak ve kurallara aykırı paylaşımları incelemek,</li>
<li>Kötüye kullanımı önlemek, kullanım sınırlarını uygulamak, hataları gidermek ve uygulamayı geliştirmek.</li>
<li>Bot ve otomatik saldırıları tespit etmek, hizmetin ve diğer kullanıcıların güvenliğini korumak; gerekirse kötüye kullanılan hesapları engellemek.</li>
</ul>
<h2>4. Toplama yöntemi ve hukuki sebepler</h2><p>Veriler, uygulamaya ve web sitesine girdiğin bilgilerle elektronik ortamda toplanır. Hukuki sebepler: bir sözleşmenin kurulması ve ifası için gerekli olması (KVKK m.5/2-c), hukuki yükümlülüklerin yerine getirilmesi (m.5/2-ç), temel hak ve özgürlüklerine zarar vermemek kaydıyla meşru menfaat (m.5/2-f) ve yurt dışına aktarım ile duygu analizi için açık rızan (m.5/1, m.9).</p>
<h2>5. Aktarım (yurt içi ve yurt dışı)</h2><p>Hizmeti sunabilmek için verilerin, yalnızca gereken kadarıyla, aşağıdaki hizmet sağlayıcılarla paylaşılır. Bu sağlayıcıların sunucuları Türkiye dışındadır (ağırlıklı olarak ABD ve AB):</p><ul>
<li><b>Render</b> (uygulama sunucusu) ve <b>Cloudflare</b> (veritabanı D1 ve görsel deposu R2): hesap ve senkron verileri, kombinlerinin gerçekçi görselleri, Keşfet'te paylaştığın görseller,</li>
<li><b>Anthropic</b> (Claude API): kombin önerisi için yazdığın metin ve tercihler, gardırop fotoğrafının tanınması, Keşfet'te paylaşmak istediğin görsellerin yayından önce uygunluk kontrolü,</li>
<li><b>Google</b> (Gemini API): gerçekçi model ve parça fotoğraflarının üretimi,</li>
<li><b>fal.ai</b>: görsel üretimi, gardırop fotoğrafının ürün fotoğrafına dönüştürülmesi ve arka planının temizlenmesi (fotoğraf orada saklanmaz; geçici yükleme bir saat içinde silinir),</li>
<li><b>Resend</b>: şifre sıfırlama e-postaları,</li>
<li><b>RevenueCat</b>, <b>Apple</b>, <b>Google</b>: abonelik ve giriş işlemleri,</li>
<li><b>Sentry</b>: çökme raporları (metinlerin ve fotoğrafların eklenmez).</li>
</ul><p>Yurt dışına aktarım KVKK m.9 kapsamında açık rızana dayanır. Açık rızanı uygulamada kayıt olurken verirsin; rıza vermeden hesap oluşturulamaz, çünkü hizmet bu sağlayıcılar olmadan sunulamaz. Rızanı istediğin zaman hesabını silerek geri alabilirsin.</p>
<h2>6. Saklama süresi</h2><p>Hesap verilerin hesabın açık olduğu sürece saklanır; hesabını sildiğinde anında ve kalıcı olarak silinir. Kullanım sayaçları en geç iki ay, güvenlik kayıtları ve paylaşılan kombinler 30 gün sonra kendiliğinden silinir. Yapay zeka içeriği bildirimleri 90 gün sonra silinir. Keşfet'te paylaştığın kombin, sen kaldırana ya da hesabını silene kadar yayında kalır; kaldırdığında kayıt ve görselleri sunucularımızdan silinir. Kurallara aykırı bulunup kaldırılan paylaşımın görselleri silinir, kısa kaydı aynı içeriğin yeniden paylaşılmaması için hesabın açık olduğu sürece tutulur. Başka kullanıcıların kendi hesabına daha önce kaydettiği kopyalar onlarda kalabilir; bu kopyalarda adın yer almaz.</p>
<h2>7. Hakların (KVKK m.11)</h2><p>Verilerinin işlenip işlenmediğini öğrenme, işlenmişse bilgi isteme, amacına uygun kullanılıp kullanılmadığını öğrenme, aktarıldığı üçüncü kişileri bilme, eksik veya yanlış işlenmişse düzeltilmesini, silinmesini ya da yok edilmesini isteme, bu işlemlerin aktarıldığı kişilere bildirilmesini isteme, otomatik analiz sonucu aleyhine bir sonuca itiraz etme ve kanuna aykırı işleme nedeniyle zarara uğradıysan zararın giderilmesini talep etme hakların vardır.</p>
<p>Başvurularını hesabına kayıtlı e-posta adresinden DATA_EMAIL adresine gönderebilirsin. Başvurun en geç 30 gün içinde ücretsiz olarak sonuçlandırılır. Hesabını ve tüm verilerini uygulamada Profil &gt; Hesap &gt; Hesabı sil ile hemen silebilirsin.</p>
<p>Ayrıntılar için <a href="/privacy">Gizlilik Politikası</a>.</p>
</body></html>"""


PRIVACY_HTML = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea Gizlilik Politikası / Privacy Policy</title>
<style>body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 20px;line-height:1.6;color:#221a2b}h1{font-size:28px}h2{font-size:18px;margin-top:28px}</style></head><body>
<h1>Sensea Gizlilik Politikası</h1>
<p>Sensea'yı kullanmak için bir hesap oluşturursun. KVKK kapsamındaki bilgilendirme için <a href="/kvkk">KVKK Aydınlatma Metni</a>'ne bak.</p>
<h2>Arkadaşına sor</h2><p>Bir kombini arkadaşlarına oylatmak için paylaştığında kombinin adı, parçaları, duygu etiketi ve ilk adın, bağlantıya sahip herkesin görebileceği bir sayfada 30 gün tutulur. Oy verenlerden hesap istenmez; aynı kişinin tekrar oy vermesini önlemek için IP adresinin tuzlanmış özeti günlük sayaçla tutulur.</p>
<h2>Hesap</h2><p>Hesabında e-posta adresin, adın, (e-postayla kaydolduysan) şifrenin scrypt ile üretilmiş geri çevrilemez özeti ve Google ya da Apple ile girdiysen o hesabın kimlik numarası tutulur. Şifrenin kendisi saklanmaz. Google veya Apple ile girişte bu şirketler bize yalnızca adını ve e-posta adresini iletir. Oturumun, cihazında saklanan rastgele bir anahtarla sürer; sunucuda bu anahtarın yalnızca özeti tutulur. Şifre sıfırlama kodları Resend aracılığıyla e-postana gönderilir.</p>
<h2>Senkron ve yedek</h2><p>Duygu günlüğün (yazdığın metinler ve önerilen kombinler dahil), gardırop parçaların ve bu parçaların küçültülmüş fotoğrafları ile tercihlerin, tüm cihazlarında görünsün ve kaybolmasın diye hesabınla birlikte Cloudflare D1 veritabanında saklanır. Hatırlatma ayarları yalnızca cihazında kalır.</p>
<p><b>Gerçekçi görseller:</b> kombinlerin için oluşturulan model ve parça görselleri (“Model üzerinde dene” ile kaydettiklerin dahil) Cloudflare R2'de, herkese kapalı bir alanda hesabınla birlikte saklanır; yalnızca kendi hesabınla açılabilir. Favorilerine eklemediğin kombinin görselleri yaklaşık bir hafta sonra hesabından ve cihazlarından silinir, kombinin kendisi kalır. Favorilerindekiler, sen favoriden çıkarana, kombini ya da hesabını silene kadar saklanır.</p>
<h2>Keşfet</h2><p>Keşfet, kullanıcıların kombinlerini paylaştığı <b>herkese açık</b> bir akıştır. Hiçbir kombin kendiliğinden paylaşılmaz; yalnızca “Keşfet'te paylaş”a basıp onayladığın kombin yayınlanır. Yayınlanan bilgiler şunlardır: model fotoğrafı ve parça görselleri, parça adları ve renkleri, kombinin adı, duygu etiketi ve oranları, stil, etkinlik, hava özeti (ör. “8°C, yağmurlu”), giyim bölümü ve tarih. Paylaşım varsayılan olarak anonimdir; adın yalnızca “Adımla paylaş”ı seçersen görünür.</p>
<p><b>Asla paylaşılmayanlar:</b> yazdığın duygu metni, “neden bu kombin” açıklaması, konumun, orijinal gardırop fotoğrafların ve kendi fotoğraflarından üretilen model görselleri (“Model üzerinde dene” dahil). Gardırop parçası içeren bir kombinde yalnızca parçanın temizlenmiş görseli yayınlanır.</p>
<p>Görseller yayınlanmadan önce uygunsuz ya da bozuk içerik için Anthropic'in Claude API'siyle kontrol edilir, fotoğraf bilgileri (EXIF) silinir ve Cloudflare R2'de saklanır. Beğenin, kaydetmen ve “bunu giyeceğim” demen paylaşan kişiye yalnızca toplam sayı olarak görünür. “Daha az göster”, bildirme ve engelleme tercihlerin kimseye gösterilmez.</p>
<p>Paylaşımını Profil &gt; Paylaşımlarım'dan istediğin an kaldırabilirsin; hesabını silersen bütün paylaşımların ve görselleri de silinir. Başkalarının kendi hesabına daha önce kaydettiği kopyalar onlarda kalabilir; bu kopyalarda adın yer almaz. Kurallara aykırı olduğu için kaldırdığımız paylaşımın görselleri silinir, kısa kaydı yeniden paylaşılmaması için hesabın açık olduğu sürece tutulur.</p>
<h2>Stil tercihlerin</h2><p>Kombin önerilerini sana göre kişiselleştirmek için stil tercihlerin (stil testinin sonucu ve seçtiğin stiller), giyim bölümü seçimin, kalıp ile dekolte ve etek boyu tercihin ve önerilmesini istemediğin renk ve parçalar hesabında saklanır ve öneri isterken sunucumuza gönderilir. Yaş aralığın (ör. 25-34) isteğe bağlıdır: verirsen hesabında saklanır ve kombinlerini yaşına uygun kurmak için öneri isteğiyle birlikte sunucumuza ve Anthropic'in Claude API'sine gönderilir; doğum tarihin sorulmaz. Cinsiyetin, bedenin ya da vücut ölçülerin sorulmaz ve saklanmaz. Bu tercihleri Profil &gt; Stil bölümünden istediğin zaman değiştirebilirsin.</p>
<h2>İşlenen veriler</h2><p>Kombin önerisi için yazdığın metin, stil/kesim/etkinlik tercihlerin, tekrar önermemek için son 10 kombininin parça türleri ve renkleri ve (izin verdiysen) sıcaklık ile hava tipi sunucumuza gönderilir. Premium Plus'ta gardırop parçalarının adı, türü ve rengi de gönderilir. Metin, öneriyi üretmek için Anthropic'in Claude API'si ile işlenir ve işlenirken kayıtlara (log) yazılmaz; yalnızca günlüğünün bir parçası olarak hesabında saklanır. Kötüye kullanımı önlemek ve günlük kullanım sınırlarını uygulamak için hesap kimliğin ile IP adresinin geri çevrilemez (tuzlanmış) bir özeti, yalnızca günlük/aylık sayaçlarla birlikte Cloudflare D1 veritabanında tutulur ve en geç iki ay sonra silinir. IP adresinin kendisi saklanmaz.</p>
<h2>Bildirimler</h2><p>Bir kombini ya da görselini “Bildir” ile bildirdiğinde seçtiğin sebep, yazdığın not ve kombinin kısa özeti (başlık, duygu, parça adları, açıklama metni) hesabınla birlikte incelenmek üzere saklanır. Görselin kendisi saklanmaz. Bildirimler 90 gün sonra silinir.</p>
<h2>Hatırlatmalar</h2><p>Sabah hatırlatması ve haftalık özet bildirimleri yalnızca telefonunda planlanır; sunucumuz üzerinden geçmez.</p>
<h2>Premium özellikler</h2><p>Gerçekçi görsel oluşturduğunda kombin açıklaması (ve Premium Plus'ta seçtiğin gardırop fotoğrafları) görseli üretmek için fal.ai'ye gönderilir; görsel cihazına gelir ve yukarıda anlatıldığı gibi hesabında saklanır; sen Keşfet'te paylaşmadıkça başkası göremez. Gardıroba fotoğraf eklediğinde fotoğraf, türünü ve rengini belirlemek için Anthropic'in Claude API'siyle işlenir. Premium Plus'ta fotoğraf, beyaz fonda bir ürün fotoğrafına dönüştürülmek (ya da arka planı temizlenmek) için fal.ai'ye gönderilir; fotoğraftaki kişi (yüz, eller) sonuçtan çıkarılır ve Claude sonucu orijinal fotoğrafla karşılaştırarak kontrol eder. "Model üzerinde dene"de seçtiğin gardırop fotoğrafları, yapay zekayla üretilen bir mankenin üzerinde çizilmek üzere aynı servislere (fal.ai ve Claude) gönderilir; çıkan görsel, denemeyi kaydedersen hesabında saklanır. Fotoğraf bu servislerde saklanmaz (fal.ai'ye geçici yükleme bir saat içinde silinir); senkron için yalnızca küçültülmüş bir kopyası ile ürün fotoğrafı hesabında tutulur.</p>
<h2>Abonelikler ve ek paketler</h2><p>Ödemeler (abonelikler ve Premium Plus'taki tek seferlik ek ürün fotoğrafı paketleri) Apple App Store veya Google Play üzerinden yapılır; kart bilgilerin bize ulaşmaz. Abonelik durumunu ve paket satın alımlarını doğrulamak için RevenueCat kullanılır ve ona yalnızca hesabının rastgele kimlik numarası ile satın alma bilgisi iletilir.</p>
<h2>Kullanım istatistikleri ve hata raporları</h2><p>Uygulamanın nasıl kullanıldığını anlamak için yalnızca olay adları (ör. “kombin oluşturuldu”) ve abonelik seviyesi günlük toplam sayılar olarak kaydedilir; kimlik, metin veya içerik kaydedilmez. Uygulama çökerse, teknik hata raporu (cihaz modeli, işletim sistemi, hata ayrıntısı) Sentry'e gönderilir; yazdığın metinler ve fotoğraflar bu rapora eklenmez.</p>
<h2>Konum</h2><p>Hava durumu özelliği açıksa yaklaşık konumun yalnızca cihazından Open-Meteo'ya hava durumu sorgusu için kullanılır; sunucumuza gönderilmez.</p>
<h2>Silme</h2><p>Uygulamadaki Profil &gt; Hesabı sil ile hesabını ve hesabında saklanan tüm verileri anında ve kalıcı olarak silebilirsin. Ayrıca DATA_EMAIL adresine yazarak da silme talep edebilirsin. Kullanım sayaçları en geç iki ay sonra kendiliğinden silinir.</p>
<h2>Çocuklar</h2><p>Sensea 13 yaş altı çocuklara yönelik değildir.</p>
<h2>İletişim</h2><p>Kişisel veri başvuruları: DATA_EMAIL<br>Genel destek: CONTACT_EMAIL</p>
<hr><h1>Privacy Policy (English)</h1>
<p>You create an account to use Sensea.</p>
<h2>Account</h2><p>Your account holds your email address, your name, (if you signed up with email) an irreversible scrypt hash of your password, and, if you signed in with Google or Apple, that account's ID. Your password itself is never stored. With Google or Apple sign-in, those companies share only your name and email address with us. Your session uses a random key stored on your device; the server keeps only a hash of it. Password reset codes are emailed to you through Resend.</p>
<h2>Sync and backup</h2><p>Your mood journal (including the text you wrote and the suggested outfits), your wardrobe pieces with small copies of their photos, and your preferences are stored with your account in a Cloudflare D1 database so they appear on all your devices and aren't lost. Reminder settings stay on your device only.</p>
<p><b>Realistic images:</b> the model and piece images made for your outfits (including saved “Try on a model” looks) are kept with your account in a private area of Cloudflare R2; only your own account can open them. Images of an outfit you haven't added to your favourites are deleted from your account and your devices after about a week; the outfit itself stays. Those of your favourites are kept until you take the outfit out of your favourites, or delete the outfit or your account.</p>
<h2>Discover</h2><p>Discover is a <b>public</b> feed where people share their outfits. Nothing is shared by itself; only an outfit you confirm with “Share in Discover” is published. What is published: the model photo and piece pictures, piece names and colours, the outfit's name, the feeling label and its shares, style, occasion, a weather summary (e.g. “8°C, rain”), clothing section and date. Sharing is anonymous by default; your name appears only if you choose “Share with my name”.</p>
<p><b>Never shared:</b> the text you write about how you feel, the “why this outfit” explanation, your location, your original wardrobe photos, and model images made from your own photos (including “Try on a model”). For an outfit with wardrobe pieces, only the cleaned picture of the piece is published.</p>
<p>Before publishing, pictures are checked for inappropriate or broken content with Anthropic's Claude API, photo metadata (EXIF) is removed, and they are stored in Cloudflare R2. Your likes, saves and “I'll wear this” are shown to the person who shared only as totals. “Show me less”, reports and blocks are never shown to anyone.</p>
<p>You can remove a share any time in Profile &gt; My shares; deleting your account deletes all your shares and their pictures. Copies other people saved to their own account earlier may stay with them; those copies don't carry your name. When we take down a share that breaks the rules its pictures are deleted, and a short record is kept while your account exists so it can't be shared again.</p>
<h2>Your style preferences</h2><p>To personalise outfit suggestions, your style preferences (the result of the style quiz and the styles you pick), the clothing section you choose, your preferred cut, neckline and skirt length, and the colours and pieces you never want suggested are stored in your account and sent to our server when you ask for an outfit. Your age range (e.g. 25-34) is optional: if you give it, it is stored in your account and sent with the request to our server and Anthropic's Claude API so outfits suit your age; we never ask for your date of birth. We never ask for or store your gender, clothing size or body measurements. You can change these preferences any time under Profile &gt; Style.</p>
<h2>Data we process</h2><p>To create a recommendation, the text you write, your style/fit/occasion choices, the piece types and colours of your last 10 outfits (so they are not repeated) and (if you allow it) temperature and weather conditions are sent to our server and processed with Anthropic's Claude API. Your text is not logged while it is processed; it is stored only as part of your journal in your account. To prevent abuse and enforce daily limits, your account identifier and a salted, irreversible hash of your IP address are stored together with daily/monthly counters only, in a Cloudflare D1 database, and deleted after at most two months. Your IP address itself is not stored.</p>
<h2>Reports</h2><p>When you report an outfit or its photo, the reason you chose, your note and a short summary of the outfit (title, mood, piece names, description) are stored with your account for review. The image itself is not stored. Reports are deleted after 90 days.</p>
<h2>Reminders</h2><p>Morning reminders and weekly summary notifications are scheduled on your phone only and never pass through our server.</p>
<h2>Premium features</h2><p>When you create a realistic image, the outfit description (and, on Premium Plus, the wardrobe photos you choose) is sent to fal.ai to generate it; the image comes to your device and is kept with your account as described above; nobody else can see it unless you share it in Discover. When you add a wardrobe photo, it is processed with Anthropic's Claude API to detect its type and colour. On Premium Plus the photo is sent to fal.ai to turn it into a product shot on a white background (or to remove the background); any person in the photo (face, hands) is removed from the result, and Claude checks the result against your photo. With "Try on a model", the wardrobe photos you choose are sent to the same services (fal.ai and Claude) to draw them on an AI-generated model; the resulting image is kept with your account if you save the look. The photo is not stored by those services (the temporary upload to fal.ai is deleted within an hour); only a small copy and the product shot are kept in your account for sync.</p>
<h2>Subscriptions and extra packs</h2><p>Payments (subscriptions and the one-time extra product photo packs on Premium Plus) are handled by the Apple App Store or Google Play; we never see your card details. RevenueCat is used to verify subscription status and pack purchases and receives only your account's random ID and purchase information.</p>
<h2>Usage statistics and crash reports</h2><p>To understand how the app is used, only event names (e.g. “outfit created”) and subscription tier are stored as daily totals; no identifiers, text or content are recorded. If the app crashes, a technical report (device model, OS, error details) is sent to Sentry; your text and photos are never included.</p>
<h2>Location</h2><p>If weather is on, your approximate location is used on your device only to request the weather from Open-Meteo; it is never sent to our server.</p>
<h2>Deletion</h2><p>Profile &gt; Delete account in the app deletes your account and everything stored in it, immediately and permanently. You can also request deletion by writing to DATA_EMAIL. Usage counters are deleted automatically after at most two months.</p>
<h2>Children</h2><p>Sensea is not directed at children under 13.</p>
<h2>Contact</h2><p>Personal data requests: DATA_EMAIL<br>General support: CONTACT_EMAIL</p>
</body></html>"""


# ================================================================ consents
class ConsentIn(BaseModel):
    """`version` = the new texts were accepted (all three boxes). `ai` = allowed (true) or refused / taken back (false)."""
    version: str | None = Field(default=None, max_length=20)
    ai: bool | None = None
    ai_version: str | None = Field(default=None, max_length=20)


@app.post("/v1/account/consent")
async def give_consent(request: Request, body: ConsentIn | None = None, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if body is None or (body.version is None and body.ai is None):  # the one-tap card of older app versions
        await accounts().give_consent(u["id"])
    else:
        if (body.version and body.version not in consent.TEXTS_OK) or (body.ai and body.ai_version not in consent.AI_OK):
            raise HTTPException(status_code=409, detail="TEXTS_CHANGED")
        if body.version:
            await accounts().accept_texts(u["id"], body.version, "app")
        if body.ai is not None:
            await accounts().set_ai(u["id"], body.ai, body.ai_version or consent.AI_VERSION, "app")
    return {"account": Accounts.public(await accounts().user(u["id"]) or u)}


@app.get("/kvkk", response_class=HTMLResponse)
def kvkk():
    return _with_addresses(KVKK_HTML)


# ================================================================ ask friends (shared outfits)
class ShareItem(BaseModel):
    name: str = Field(max_length=60)
    color_hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")


class ShareIn(BaseModel):
    title: str = Field(max_length=60)
    emotion: str = Field(max_length=30)  # label, already translated
    color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")  # the emotion's colour
    items: list[ShareItem] = Field(min_length=1, max_length=8)
    name: str = Field(default="", max_length=40)  # first name shown to friends
    locale: str = Field(default="tr", pattern="^(tr|en)$")
    image: str | None = Field(default=None, max_length=600_000)  # the model photo (JPEG data URI), optional


class VoteIn(BaseModel):
    v: str = Field(pattern="^(up|down)$")


@app.post("/v1/share")
async def create_share(body: ShareIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    if not await usage().take(f"u:{u['id']}", "share_day", 20):
        raise HTTPException(status_code=429, detail="RATE_LIMITED")
    ref = await accounts().invite_code(u["id"])
    data = body.model_dump()
    data["image"] = await asyncio.to_thread(_small_jpeg, body.image) if body.image else None
    sid = await accounts().create_share(u["id"], {**data, "name": body.name.split(" ")[0], "ref": ref})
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
    return HTMLResponse(admin.share_page(sh, billing.WEB_URL, PUBLIC_API_URL), status_code=200 if sh else 404)


@app.get("/s/{sid}/img.jpg")
async def share_image(sid: str):
    sh = await accounts().share(sid[:20])
    if not sh or not sh.get("image"):
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return Response(content=base64.b64decode(sh["image"]), media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"})


def _small_jpeg(uri: str) -> str | None:
    """Re-encode the shared photo small (it is stored for 30 days and shown on a phone screen)."""
    try:
        from PIL import Image
        raw = base64.b64decode(uri.split(",", 1)[1] if uri.startswith("data:") else uri)
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((720, 960))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80)
        return base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None  # not an image: share without it


# ================================================================ invites
@app.get("/v1/invite")
async def invite(request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await _signed_in(request, x_sensea_key)
    code = await accounts().invite_code(u["id"])
    stats = await accounts().invite_stats(u["id"])
    return {"code": code, "link": f"{billing.WEB_URL}/?ref={code}", **stats,
            "goals": [{"need": n, "tier": t, "days": d} for n, t, d in INVITE_REWARDS]}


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


DELETE_HTML = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea hesap silme / Account deletion</title>
<style>body{font-family:system-ui,sans-serif;max-width:640px;margin:40px auto;padding:0 20px;line-height:1.6;color:#221a2b}h1{font-size:26px}</style></head><body>
<h1>Sensea hesabını silme</h1>
<p><b>Uygulamadan:</b> Profil &gt; Hesap &gt; <b>Hesabı sil</b>. Hesabın ve hesabında saklanan her şey (duygu günlüğü, gardırop parçaları ve fotoğrafları, kombin görselleri, Keşfet paylaşımların ve görselleri, tercihler, oturumlar) anında ve kalıcı olarak silinir.</p>
<p><b>Uygulamaya giremiyorsan:</b> hesabına kayıtlı e-posta adresinden CONTACT_EMAIL adresine “Hesabımı sil” konulu bir e-posta gönder; hesabın 7 gün içinde silinir ve sana bilgi verilir.</p>
<p>Kötüye kullanımı önlemek için tutulan günlük kullanım sayaçları en geç iki ay sonra kendiliğinden silinir. Aktif bir aboneliğin varsa onu App Store ya da Google Play üzerinden ayrıca iptal etmelisin.</p>
<hr><h1>Deleting your Sensea account</h1>
<p><b>In the app:</b> Profile &gt; Account &gt; <b>Delete account</b>. Your account and everything stored in it (mood journal, wardrobe pieces and photos, outfit images, your Discover shares and their pictures, preferences, sessions) are deleted immediately and permanently.</p>
<p><b>If you can't open the app:</b> email CONTACT_EMAIL from the address on your account with the subject “Delete my account”; it is deleted within 7 days and you are notified.</p>
<p>Daily usage counters kept to prevent abuse are deleted automatically after at most two months. If you have an active subscription, cancel it separately in the App Store or Google Play.</p>
</body></html>"""


@app.get("/account-deletion", response_class=HTMLResponse)
def account_deletion():
    return _with_addresses(DELETE_HTML)


@app.get("/privacy", response_class=HTMLResponse)
def privacy():
    return _with_addresses(PRIVACY_HTML)


TERMS_HTML = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea Kullanım Koşulları / Terms of Use</title>
<style>body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 20px;line-height:1.6;color:#221a2b}h1{font-size:28px}h2{font-size:18px;margin-top:28px}</style></head><body>
<h1>Sensea Kullanım Koşulları</h1>
<p>Bu koşullar Sensea mobil uygulamasını ve web sürümünü (“Sensea”, “hizmet”) kullanımını düzenler. Hesap oluşturarak veya hizmeti kullanarak bu koşulları kabul etmiş olursun.</p>
<h2>1. Hizmetin tanımı</h2><p>Sensea, nasıl hissettiğini yazdığında bu hisse uygun bir renk paleti ve kombin önerileri sunan bir stil uygulamasıdır. İsteğe bağlı olarak kombinlerin yapay zekayla üretilmiş gerçekçi görsellerini oluşturabilir, bir duygu günlüğü ve dijital gardırop tutabilirsin.</p>
<p><b>Sensea bir sağlık uygulaması değildir.</b> Tıbbi, psikolojik ya da terapötik destek, teşhis veya tedavi sunmaz ve bunların yerine geçmez. Kendini kötü hissediyorsan ya da desteğe ihtiyacın varsa bir sağlık profesyoneline başvur; acil bir durumda 112'yi ara.</p>
<h2>2. Hesap</h2><p>Hizmeti kullanmak için bir hesap oluşturman gerekir. Hesap açmak için en az 13 yaşında olmalısın; 18 yaşından küçüksen velinin iznini almış olmalısın. Verdiğin bilgilerin doğru olmasından ve şifrenin güvenliğinden sen sorumlusun. Hesabını istediğin zaman uygulamada Profil &gt; Hesap &gt; Hesabı sil ile silebilirsin. Verilerinin nasıl işlendiği <a href="/privacy">Gizlilik Politikası</a> ve <a href="/kvkk">KVKK Aydınlatma Metni</a>'nde anlatılır.</p>
<h2>3. Abonelik ve otomatik yenileme</h2><ul>
<li>Sensea'nın ücretli planları (Premium ve Premium Plus) aylık aboneliklerdir. Güncel fiyat, satın almadan önce uygulamada ve mağaza ekranında gösterilir.</li>
<li>Ödeme, satın alma onayıyla birlikte Google Play veya Apple App Store hesabından alınır. Kart bilgilerin bize ulaşmaz.</li>
<li>Abonelik, mevcut dönem bitmeden en az 24 saat önce iptal edilmezse her ay aynı fiyattan <b>otomatik olarak yenilenir</b>.</li>
<li>Aboneliğini istediğin zaman <b>mağaza hesabının abonelik ayarlarından</b> yönetebilir veya iptal edebilirsin (Google Play: Profil &gt; Ödemeler ve abonelikler; iPhone: Ayarlar &gt; adın &gt; Abonelikler). İptal, içinde bulunulan dönemin sonunda geçerli olur; o döneme kadar ücretli özellikleri kullanmaya devam edersin.</li>
<li>Uygulamayı silmek veya Sensea hesabını kapatmak aboneliği iptal etmez; aboneliği mağazadan ayrıca iptal etmelisin.</li>
<li>İade talepleri ilgili mağazanın (Google Play, Apple) iade kurallarına göre mağaza üzerinden değerlendirilir.</li>
<li>Fiyat değişiklikleri mağazanın kurallarına uygun şekilde önceden bildirilir.</li>
</ul>
<h2>4. Ücretsiz plan ve kullanım sınırları</h2><p>Ücretsiz planda günde sınırlı sayıda kombin önerisi ve haftada sınırlı sayıda gerçekçi görsel hakkın vardır. Ücretli planlarda da makul kullanım için günlük ve aylık sınırlar bulunur; güncel sınırlar uygulamada gösterilir. Hizmeti korumak için ağ başına hesap açma ve görsel sınırları uygulanabilir; yoğunluk durumunda ücretsiz görsel üretimi geçici olarak durdurulabilir. Arkadaş davetleriyle kazanılan ödüller, davet edilen kişi gerçekten uygulamayı kullandığında verilir.</p>
<h2>5. Yapay zeka içeriği</h2><p>Kombin önerileri, açıklamalar ve görseller yapay zeka (Anthropic Claude ve görsel üretim modelleri) tarafından otomatik olarak üretilir. Bu içerikler <b>hatalı, eksik veya beklediğinden farklı olabilir</b>; örneğin bir görselde parça yanlış çizilebilir. Öneriler yalnızca <b>tavsiye niteliğindedir</b>; ne giyeceğine sen karar verirsin. Uygunsuz ya da hatalı bir içerik görürsen kombin ekranındaki “Bildir” seçeneğiyle bize iletebilirsin. Üretilen görselleri kişisel amaçla kullanabilir ve paylaşabilirsin; görsellerde yer alan modeller gerçek kişiler değildir.</p>
<h2>6. Kabul edilemez kullanım</h2><p>Sensea'yı kullanırken şunları yapmamayı kabul edersin:</p><ul>
<li>Yasalara aykırı, nefret söylemi, taciz, şiddet veya cinsel içerik üretmeye çalışmak,</li>
<li>Başkalarına ait fotoğrafları izinsiz yüklemek ya da başkalarının haklarını ihlal etmek,</li>
<li>Botlar, betikler veya çok sayıda hesapla hizmeti otomatik kullanmak, sınırları aşmaya çalışmak,</li>
<li>Hizmetin güvenliğini test etmek, aşmaya veya bozmaya çalışmak, tersine mühendislik yapmak,</li>
<li>Hizmeti ya da ürettiği içeriği, izin almadan ticari amaçla yeniden satmak.</li>
</ul>
<h2>7. Keşfet kuralları</h2><p>Keşfet'te paylaştığın kombinler Sensea kullanan herkese açıktır. Uygunsuz içeriğe ve başkalarını rahatsız eden davranışlara hoşgörümüz yoktur. Paylaşırken şunları kabul edersin:</p><ul>
<li>Çıplaklık, cinsel içerik, şiddet, nefret söylemi, taciz, yasa dışı içerik ve spam paylaşılamaz.</li>
<li>Gerçek kişilerin fotoğrafları ve kendi fotoğrafından üretilen model görselleri paylaşılamaz.</li>
<li>Adında ya da paylaşımında reklam, bağlantı veya iletişim bilgisi yer alamaz; başkasının adını kullanamazsın.</li>
<li>Görseller yayınlanmadan önce otomatik olarak kontrol edilir; uygun olmayan paylaşım reddedilebilir.</li>
<li>Her paylaşımı “Bildir” ile bize iletebilir, adıyla paylaşan bir kullanıcıyı engelleyebilirsin. Birden çok kişinin bildirdiği paylaşım, biz inceleyene kadar gizlenir. Bildirimleri 24 saat içinde incelemeye çalışırız.</li>
<li>Kurallara aykırı paylaşımları önceden haber vermeden kaldırabilir, paylaşan kişinin Keşfet'te paylaşımını ya da hesabını kapatabiliriz.</li>
<li>Kendi paylaşımını istediğin an Profil &gt; Paylaşımlarım'dan kaldırabilirsin. Paylaştığın kombinin Keşfet'te gösterilmesine ve diğer kullanıcıların onu kendi kombinlerine kaydetmesine izin vermiş olursun; bu izin paylaşımı kaldırdığında sona erer, daha önce kaydedilmiş kopyalar kaydeden kişide kalabilir.</li>
</ul>
<h2>8. Hesap engelleme ve sonlandırma</h2><p>Bu koşulların ihlali, kötüye kullanım, otomatik (bot) kullanım veya hizmetin ve diğer kullanıcıların güvenliğini tehdit eden durumlarda hesabını geçici ya da kalıcı olarak engelleyebilir veya kapatabiliriz. Engellenen bir hesabın mağaza aboneliği varsa iptal ve iade işlemleri ilgili mağaza üzerinden yapılır.</p>
<h2>9. Sorumluluğun sınırı</h2><p>Hizmet “olduğu gibi” sunulur. Hizmetin kesintisiz veya hatasız çalışacağını, önerilerin ya da görsellerin her zaman doğru veya beğenine uygun olacağını garanti etmeyiz. Yürürlükteki mevzuatın izin verdiği ölçüde, Sensea'nın kullanımından doğan dolaylı zararlardan sorumlu değiliz; doğrudan zararlardaki sorumluluğumuz, son 12 ayda bize ödediğin abonelik bedeliyle sınırlıdır. Tüketici olarak kanundan doğan hakların saklıdır.</p>
<h2>10. Değişiklikler</h2><p>Bu koşulları zaman zaman güncelleyebiliriz. Önemli değişiklikleri uygulamada duyururuz. Güncellemeden sonra hizmeti kullanmaya devam etmen yeni koşulları kabul ettiğin anlamına gelir.</p>
<h2>11. Uygulanacak hukuk</h2><p>Bu koşullar Türkiye Cumhuriyeti hukukuna tabidir.</p>
<h2>12. İletişim</h2><p>Soruların ve talepler için: CONTACT_EMAIL</p>
<hr><h1>Sensea Terms of Use (English)</h1>
<p>These terms govern your use of the Sensea app and website. By creating an account or using the service you accept them.</p>
<h2>1. The service</h2><p>Sensea is a style app: you write how you feel and it suggests a colour palette and outfits that match the mood. You can optionally create AI-generated realistic images of outfits and keep a mood journal and a digital wardrobe.</p>
<p><b>Sensea is not a health app.</b> It does not provide medical, psychological or therapeutic support, diagnosis or treatment, and it is no substitute for them. If you are struggling, please talk to a health professional; in an emergency call your local emergency number.</p>
<h2>2. Account</h2><p>You need an account to use the service. You must be at least 13 years old, and if you are under 18 you need a parent's permission. You are responsible for the accuracy of your details and for keeping your password safe. You can delete your account at any time in Profile &gt; Account &gt; Delete account. See the <a href="/privacy">Privacy Policy</a> for how your data is handled.</p>
<h2>3. Subscriptions and auto-renewal</h2><ul>
<li>Sensea's paid plans (Premium and Premium Plus) are monthly subscriptions. The current price is shown in the app and on the store sheet before you buy.</li>
<li>Payment is charged to your Google Play or Apple App Store account when you confirm the purchase. We never see your card details.</li>
<li>Subscriptions <b>renew automatically</b> each month at the same price unless cancelled at least 24 hours before the end of the current period.</li>
<li>You can manage or cancel your subscription at any time <b>in your store account's subscription settings</b>. Cancellation takes effect at the end of the current period; you keep paid features until then.</li>
<li>Deleting the app or your Sensea account does not cancel the subscription; cancel it in the store as well.</li>
<li>Refunds are handled by the store (Google Play, Apple) under its own refund rules.</li>
</ul>
<h2>4. Free plan and usage limits</h2><p>The free plan includes a limited number of outfit suggestions per day and realistic images per week. Paid plans also have daily and monthly fair-use limits, shown in the app. To protect the service, sign-up and image limits per network may apply, and free image generation may be paused temporarily under heavy load.</p>
<h2>5. AI-generated content</h2><p>Suggestions, descriptions and images are generated automatically by AI. They <b>may be wrong, incomplete or not what you expected</b>. Suggestions are <b>for guidance only</b>; you decide what to wear. If you see inappropriate or broken content, use “Report” on the outfit screen. You may use and share generated images for personal purposes; the models in them are not real people.</p>
<h2>6. Unacceptable use</h2><p>You agree not to: try to generate unlawful, hateful, harassing, violent or sexual content; upload other people's photos without permission or infringe others' rights; use bots, scripts or many accounts to use the service automatically or get around limits; probe, bypass or disrupt the service's security or reverse-engineer it; resell the service or its output commercially without permission.</p>
<h2>7. Discover rules</h2><p>Outfits you share in Discover are public to everyone using Sensea. There is no tolerance for objectionable content or abusive behaviour. By sharing you agree that:</p><ul>
<li>Nudity, sexual content, violence, hate speech, harassment, illegal content and spam are not allowed.</li>
<li>Photos of real people, and model images made from your own photos, can't be shared.</li>
<li>Your name and share may not contain advertising, links or contact details, and you may not use someone else's name.</li>
<li>Pictures are checked automatically before they are published, and an unsuitable share may be refused.</li>
<li>You can report any share with “Report” and block a person who shares under a name. A share reported by several people is hidden until we have looked at it. We aim to review reports within 24 hours.</li>
<li>We may remove shares that break these rules without notice, and turn off sharing for the person or close their account.</li>
<li>You can remove your own share any time in Profile &gt; My shares. By sharing you allow the outfit to be shown in Discover and saved by other users to their own outfits; this ends when you remove the share, though copies saved earlier may stay with the people who saved them.</li>
</ul>
<h2>8. Blocking and termination</h2><p>We may suspend or close accounts that break these terms, abuse the service, use it automatically, or threaten the safety of the service or other users.</p>
<h2>9. Limitation of liability</h2><p>The service is provided “as is”. We do not guarantee that it will be uninterrupted or error-free, or that suggestions and images will always be accurate or to your taste. To the extent permitted by law, we are not liable for indirect damages, and our liability for direct damages is limited to the subscription fees you paid us in the last 12 months. Your statutory consumer rights are not affected.</p>
<h2>10. Changes</h2><p>We may update these terms and will announce significant changes in the app.</p>
<h2>11. Governing law</h2><p>These terms are governed by the laws of the Republic of Türkiye.</p>
<h2>12. Contact</h2><p>CONTACT_EMAIL</p>
</body></html>"""


@app.get("/terms", response_class=HTMLResponse)
def terms():
    return _with_addresses(TERMS_HTML)


# ================================================================ Discover (its own module; it uses the helpers above)
from . import admin_api, discover_api, export, look_photos  # noqa: E402
from .discover import DiscoverError  # noqa: E402

app.include_router(admin_api.router)
app.include_router(discover_api.router)
app.include_router(look_photos.router)


@app.exception_handler(DiscoverError)
async def _discover_error(_: Request, e: DiscoverError):
    return JSONResponse(status_code=e.status, content={"detail": e.code})
