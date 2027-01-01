"""The owner's panel over HTTP. Who may call these is decided before they run (main._gate, admin_auth.allowed); every change
is written to admin_audit."""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import admin, admin_auth, admin_ops, blocks, discover_api, entitlements, invites, main, maintenance, points, points_api, points_rules
from .accounts import Accounts
from .admin_alerts import Alerts
from .admin_page import PAGE

log = logging.getLogger("sensea")
router = APIRouter(include_in_schema=False)

_alerts: Alerts | None = None
_telling: set[asyncio.Task] = set()
TICK_S = 60
ROWS_EVERY = 10  # ticks between two writes of the database's own row counts
MEASURE_S = 6 * 3600  # between two looks at how full the picture storage is
EXPIRE_EVERY = 60  # ticks between two deletions of what has run out (retention.py)


def q(sql: str, params: list | tuple = (), alone: bool = False):
    return main.accounts().q(sql, params, alone)


async def _limits() -> list[dict]:
    return await admin_ops.limits(main.usage(), main.FREE_RENDERS_DAILY_BUDGET, main.TRIALS_DAILY_BUDGET)


def alerts() -> Alerts:
    global _alerts
    if _alerts is None:
        _alerts = Alerts(q, _limits, f"{main.PUBLIC_API_URL}/admin", lambda: admin_ops.storage_limits(main.usage()))
    return _alerts


def tell_hidden(share_id: str) -> None:
    """In the background: the person who reported doesn't wait for an email."""
    async def tell():
        try:
            await alerts().hidden(share_id)
        except Exception as e:
            alerts().dirty = True
            log.warning("hidden share not announced: %s", type(e).__name__)
    t = asyncio.create_task(tell())
    _telling.add(t)
    t.add_done_callback(_telling.discard)


async def clock() -> None:
    """Runs as long as the server does: the emails, how many database rows were used, and what has run out."""
    n, cleared = 0, False
    while True:
        await asyncio.sleep(TICK_S)
        n += 1
        if n % ROWS_EVERY == 0:
            try:
                await main.usage().save_rows()
            except Exception as e:
                log.warning("row counts not saved: %s", type(e).__name__)
        if n % EXPIRE_EVERY == 1:
            try:
                if not cleared:
                    await main.usage()._ensure()
                    await asyncio.gather(blocks.drop_devices(q), invites.drop_devices(q))
                    cleared = True
                await asyncio.gather(main.usage().cleanup(), blocks.expire(q), main.accounts().expire())
                await invites.tick(q)
                await points.tick(q)
            except Exception as e:
                log.warning("nothing expired: %s", type(e).__name__)
            for job in (main.accounts().photos.sweep(), admin_ops.measure_storage(q, discover_api.store().store, MEASURE_S)):
                try:
                    await job
                except Exception as e:
                    log.warning("storage not looked after: %s", type(e).__name__)
        await move_photos()
        await alerts().tick()


async def move_photos() -> int:
    """A few wardrobe photos from the database to the picture storage, once the owner started it in the panel."""
    try:
        if not await maintenance.move_photos.on(q):
            return 0
        photos = main.accounts().photos
        moved = await photos.move_some()
        if not moved and not await photos.waiting():
            await maintenance.move_photos.set(q, False)  # done
        return moved
    except Exception as e:  # what wasn't moved is still in the database: tried again in a minute
        log.warning("wardrobe photos not moved: %s", type(e).__name__)
        return 0


# ---------------------------------------------------------------- the door
class KeyIn(BaseModel):
    key: str = Field(default="", max_length=300)


@router.get("/admin", response_class=HTMLResponse)
async def page(request: Request):
    if not main.ADMIN_KEY:
        raise HTTPException(status_code=404)
    inside = await admin_auth.session_ok(main.ADMIN_KEY, request, q)
    return HTMLResponse(PAGE if inside else admin_auth.LOGIN_PAGE, headers=admin_auth.PAGE_HEADERS)


@router.post("/admin/api/login", status_code=204)
async def login(body: KeyIn, request: Request, response: Response):
    if not admin_auth.from_the_panel(request) or not admin_auth.key_ok(main.ADMIN_KEY, body.key, main.client_ip(request)):
        raise HTTPException(status_code=404)
    admin_auth.set_cookie(response, admin_auth.new_session(main.ADMIN_KEY))
    try:
        await admin_ops.audit(q, "login")
    except Exception as e:  # a full database must not keep the owner out
        log.warning("sign-in not recorded: %s", type(e).__name__)


@router.post("/admin/api/logout", status_code=204)
async def logout(request: Request, response: Response):
    await admin_auth.end_session(main.ADMIN_KEY, request, q)
    admin_auth.drop_cookie(response)
    await admin_ops.audit(q, "logout")


# ---------------------------------------------------------------- looking
@router.get("/admin/api/stats")
async def stats():
    await main.usage()._ensure()
    numbers, limits = await asyncio.gather(admin.stats(q), _limits())
    return {**numbers, "limits": limits, "storage": admin_ops.storage_limits(main.usage())}


@router.get("/admin/api/activity")
async def activity():
    await main.usage()._ensure()
    return await admin.activity(q, main.FREE_RENDERS_DAILY_BUDGET)


@router.get("/admin/api/audit")
async def audit():
    return {"audit": await admin_ops.audit_list(q)}


# ---------------------------------------------------------------- reports
@router.get("/admin/api/queue")
async def queue():
    return await admin_ops.queue(main.accounts(), discover_api.store())


class QueueItem(BaseModel):
    kind: Literal["share", "report"]
    id: str = Field(max_length=40)


class QueueIn(BaseModel):
    action: Literal["approve", "remove"]
    items: list[QueueItem] = Field(min_length=1, max_length=100)


async def _share(sid: str, action: str) -> bool:
    d = discover_api.store()
    s = await d.share(sid)
    if not s or s["status"] == "removed":
        return False
    await (d.remove(s, by_admin=True) if action == "remove" else d.approve(s))
    await admin_ops.audit(q, f"share_{action}", "share", sid)
    return True


async def _report(rid: str, resolved: bool) -> bool:
    if not await main.accounts().resolve_report(rid, resolved):
        return False
    await admin_ops.audit(q, "report_resolve" if resolved else "report_reopen", "report", rid)
    return True


@router.post("/admin/api/queue")
async def queue_act(body: QueueIn):
    """"No problem" for anything, "take down" for shares only: reported AI content is in nobody else's view."""
    if body.action == "remove" and any(i.kind != "share" for i in body.items):
        raise HTTPException(status_code=422, detail="ONLY_SHARES")
    done = 0
    for i in {(i.kind, i.id): i for i in body.items}.values():
        done += await (_share(i.id, body.action) if i.kind == "share" else _report(i.id, True))
    return {"done": done}


@router.get("/admin/api/reports")
async def reports():
    return {"reports": await main.accounts().reports()}


class ResolveIn(BaseModel):
    id: str = Field(max_length=40)
    resolved: bool = True


@router.post("/admin/api/reports/resolve")
async def resolve(body: ResolveIn):
    if not await _report(body.id, body.resolved):
        raise HTTPException(status_code=404)
    return {"ok": True}


@router.get("/admin/api/discover")
async def discover():
    await discover_api.store().empty_trash()
    return await discover_api.store().admin_list()


class ShareIn(BaseModel):
    id: str = Field(max_length=40)
    action: Literal["remove", "approve"]


@router.post("/admin/api/discover/share")
async def discover_share(body: ShareIn):
    if not await _share(body.id, body.action):
        raise HTTPException(status_code=404)
    return {"ok": True}


class BanIn(BaseModel):
    id: str = Field(max_length=40)
    banned: bool


@router.post("/admin/api/discover/ban")
async def discover_ban(body: BanIn):
    await discover_api.store().ban(body.id, body.banned)
    await admin_ops.audit(q, "ban" if body.banned else "unban", "user", body.id)
    return {"ok": True}


# ---------------------------------------------------------------- accounts
class FindIn(BaseModel):
    email: str = Field(max_length=254)


class UserIn(BaseModel):
    id: str = Field(max_length=40)


class PlanIn(UserIn):
    tier: Literal["premium", "plus"] | None  # None = take it back
    days: int | None = Field(default=None, ge=1, le=3650)  # None = no end


class GivePointsIn(UserIn):
    n: int = Field(ge=1, le=20)
    reason: str = Field(min_length=2, max_length=200)


class BlockIn(UserIn):
    blocked: bool
    reason: str = Field(default="", max_length=200)


class BlockManyIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=50)
    reason: str = Field(default="", max_length=200)


class FreeDeviceIn(UserIn):
    device: str = Field(max_length=40)


class DeleteIn(UserIn):
    word: str = Field(max_length=10)


class TraceIn(BaseModel):
    who: str = Field(max_length=40)


class NameIn(UserIn):
    hidden: bool


@router.post("/admin/api/users/find")
async def find(body: FindIn):  # POST: an address must not end up in the server's log of requests
    return {"users": await admin_ops.find_users(q, body.email)}


@router.post("/admin/api/users/open")
async def user(body: UserIn):
    u = await main.accounts().user(body.id)
    if not u:
        raise HTTPException(status_code=404)
    store = await main._store_plan(u)
    plan = admin_ops.plan_of(u, store, int(time.time()))
    # the monthly counters run from this person's own renewal day, as in main._context
    entitlements.cycle.set(main.cycle_of(store, Accounts.server_plan(u)))
    entitlements.new_plans.set((await points.config(q)).on)
    limits = {**entitlements.limits(plan["tier"]), "render_month": entitlements.render_limit(plan["tier"])}
    if plan["tier"] != "free":
        limits["render_day"] = main.RENDER_ATTEMPTS_DAY
    page, links = await asyncio.gather(admin_ops.user_page(q, main.usage(), u["id"], plan, limits), admin_ops.linked(q, u["id"]))
    if not page:
        raise HTTPException(status_code=404)
    return {**page, **links, **_trace()}


@router.post("/admin/api/users/plan")
async def plan(body: PlanIn):
    if not await admin_ops.set_plan(q, body.id, body.tier, body.days):
        raise HTTPException(status_code=404)
    length = f"{body.days} gün" if body.days else "süresiz"
    await admin_ops.audit(q, "plan_give" if body.tier else "plan_take", "user", body.id, f"{body.tier} · {length}" if body.tier else "")
    return {"ok": True}


@router.post("/admin/api/users/points")
async def give_points(body: GivePointsIn):
    """A present with its reason in the record of what was done; the reason goes when the account is deleted."""
    if not await main.accounts().user(body.id):
        raise HTTPException(status_code=404)
    held = await points.give(q, body.id, body.n)
    await admin_ops.audit(q, "points_give", "user", body.id, f"{body.n} puan · {body.reason.strip()}")
    return held._asdict()


async def _block(uid: str, blocked: bool, reason: str = "") -> bool:
    if not await main.accounts().set_blocked(uid, blocked, reason):
        return False
    for sid in await discover_api.store().blocked_changed(uid):
        tell_hidden(sid)
    if blocked:
        await discover_api.store().new_links(uid)
    alerts().dirty = True  # reports may have come back into the queue
    # the reason stays with the account, where it goes when the account is deleted; the record of what was done lasts longer
    await admin_ops.audit(q, "block" if blocked else "unblock", "user", uid)
    return True


def _trace() -> dict:
    return {"trace": bool(blocks.KEY), "device": blocks.device_on()}


@router.post("/admin/api/block")
async def block(body: BlockIn):
    if not await _block(body.id, body.blocked, body.reason):
        raise HTTPException(status_code=404)
    return {"ok": True, **_trace()}


@router.post("/admin/api/block/many")
async def block_many(body: BlockManyIn):
    """The accounts the owner ticked among the linked ones. The store reviewers' account is never one of them."""
    review = await admin_ops.review_accounts(q)
    done = 0
    for uid in dict.fromkeys(body.ids):
        done += uid not in review and await _block(uid, True, body.reason)
    return {"done": done, **_trace()}


@router.post("/admin/api/block/device")
async def free_device(body: FreeDeviceIn):
    """The account stays blocked; new accounts can be opened on the device again (a family's shared phone)."""
    if not await blocks.free_device(q, body.id, body.device):
        raise HTTPException(status_code=404)
    await admin_ops.audit(q, "device_free", "user", body.id)
    return {"ok": True}


@router.post("/admin/api/users/delete")
async def delete_user(body: DeleteIn):
    """What "Delete my account" in the app does, for someone who asked by email and can't sign in."""
    if body.word.strip() != "SİL":
        raise HTTPException(status_code=422, detail="CONFIRM")
    if not await main.accounts().user(body.id):
        raise HTTPException(status_code=404)
    await admin_ops.audit(q, "user_delete", "user", body.id)  # first: the deletion takes the account's id out of it
    await main.delete_everything(body.id)
    return {"ok": True}


@router.post("/admin/api/traces/find")
async def find_trace(body: FindIn):
    return {"traces": await blocks.find(q, body.email), **_trace()}


@router.post("/admin/api/traces/lift")
async def lift_trace(body: TraceIn):
    """For an account that no longer exists; one that does is let back in on its own page."""
    if not body.who.startswith("x:") or not await q("SELECT 1 AS n FROM block_traces WHERE who=? LIMIT 1", (body.who,)):
        raise HTTPException(status_code=404)
    await blocks.forget(q, body.who)
    await admin_ops.audit(q, "trace_lift")
    return {"ok": True}


@router.post("/admin/api/users/name")
async def name(body: NameIn):
    """Hidden: every share of this account turns anonymous, the ones to come too."""
    u = await main.accounts().hide_name(body.id, body.hidden)
    if not u:
        raise HTTPException(status_code=404)
    await discover_api.store().refresh_name(u)
    await admin_ops.audit(q, "name_hide" if body.hidden else "name_show", "user", body.id)
    return {"ok": True}


# ---------------------------------------------------------------- the app
class DiscoverSwitchIn(BaseModel):
    on: bool


@router.get("/admin/api/discover/switch")
async def discover_switch():
    return {"on": await maintenance.discover.on(q, fresh=True)}


@router.post("/admin/api/discover/switch")
async def set_discover_switch(body: DiscoverSwitchIn):
    """Off: the app hides Discover and its endpoints answer 503. Nothing is deleted."""
    state = {"on": await maintenance.discover.set(q, body.on)}
    await admin_ops.audit(q, "discover_on" if body.on else "discover_off")
    return state


@router.get("/admin/api/invites/switch")
async def invite_rewards():
    return {"on": await invites.rewards.on(q, fresh=True)}


@router.post("/admin/api/invites/switch")
async def set_invite_rewards(body: DiscoverSwitchIn):
    """Off: invites go on being counted, but no new reward is given or promised. Back on, what was earned meanwhile is given."""
    await invites.rewards.set(q, body.on)
    await admin_ops.audit(q, "invites_on" if body.on else "invites_off")
    if body.on:
        await invites.give(q)
        await invites.give_months(q)
    return {"on": body.on}


@router.get("/admin/api/photos/move")
async def moving_photos():
    """How many wardrobe photos are still in the database, and whether they are on their way to the picture storage."""
    on, waiting = await asyncio.gather(maintenance.move_photos.on(q, fresh=True), main.accounts().photos.waiting())
    return {"on": on, "waiting": waiting, "storage": discover_api.store().store is not None}


@router.post("/admin/api/photos/move")
async def set_moving_photos(body: DiscoverSwitchIn):
    if body.on and discover_api.store().store is None:
        raise HTTPException(status_code=409, detail="NO_STORAGE")
    await maintenance.move_photos.set(q, body.on)
    await admin_ops.audit(q, "photos_move" if body.on else "photos_stop")
    return await moving_photos()


class PointsIn(BaseModel):
    """What isn't named stays as it is."""
    on: bool | None = None
    sell: bool | None = None
    earn: bool | None = None
    budget: float | None = Field(default=None, ge=0, le=1_000_000)
    cost: float | None = Field(default=None, gt=0, le=1000)
    open: list[str] | None = Field(default=None, max_length=10)
    normal: int | None = Field(default=None, ge=1, le=7)
    hard: int | None = Field(default=None, ge=1, le=7)
    weeks: int | None = Field(default=None, ge=1, le=2)


async def _points_state(c: points.Config) -> dict:
    books, image = await asyncio.gather(points.panel(q), admin_ops.image_cost(q))
    spent = await points.gifts_cost(q, c)
    return {**books, "image": image, **c._asdict(), "packs": points_rules.PACKS, "webhook": bool(points_api.WEBHOOK_SECRET), "trace": bool(blocks.KEY), "spent": round(spent, 2), "brake": points_rules.brake(spent, c.budget)}


@router.get("/admin/api/points")
async def points_state():
    return await _points_state(await points.config(q, fresh=True))


@router.post("/admin/api/points")
async def set_points(body: PointsIn):
    """The switch for the new plans and points, and its two halves (selling, earning). Off: the plans from before, while bought
    points still arrive, refunds are still handled and points people hold can still be spent."""
    change = body.model_dump(exclude_none=True)
    if not set(change.get("open", [])) <= set(points_rules.PACKS):
        raise HTTPException(status_code=422, detail="UNKNOWN_PACK")
    now = await points.config(q, fresh=True)
    if change.get("normal", now.normal) > change.get("hard", now.hard):  # the easier week can't ask for more
        raise HTTPException(status_code=422, detail="NORMAL_ABOVE_HARD")
    c = await points.configure(q, **change)
    await admin_ops.audit(q, "points", detail=", ".join(f"{k}={v}" for k, v in change.items()))
    return await _points_state(c)


class MaintenanceIn(BaseModel):
    on: bool
    tr: str = Field(default="", max_length=200)
    en: str = Field(default="", max_length=200)


@router.get("/admin/api/maintenance")
async def maintenance_state():
    return await maintenance.read(q, fresh=True)


@router.post("/admin/api/maintenance")
async def set_maintenance(body: MaintenanceIn):
    state = await maintenance.write(q, body.on, body.tr, body.en)
    await admin_ops.audit(q, "maintenance_on" if body.on else "maintenance_off")
    return state


class ReviewIn(BaseModel):
    email: str = Field(default="review@example.com", max_length=200)
    plan: Literal["plus", "free"] = "plus"  # a free one next to it, so reviewers can also see and buy the subscriptions
    locale: Literal["tr", "en"] = "tr"


@router.post("/admin/api/review-account")
async def review_account(body: ReviewIn):
    """Creates or resets the account store reviewers sign in with. The new password is returned once, to the
    admin only; it is never stored in plain text."""
    pw = "Rv-" + secrets.token_urlsafe(12)
    entries = main.review_entries(body.locale)
    u = await main.accounts().setup_review_account(body.email.strip().lower(), pw, "App Review", entries, body.plan == "plus")
    await discover_api.store().blocked_changed(u["id"])  # it is let back in when it was blocked
    await admin_ops.audit(q, "review_account", "user", u["id"])
    return {"email": u["email"], "password": pw, "tier": body.plan, "entries": len(entries)}
