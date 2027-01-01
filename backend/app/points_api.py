"""Points over HTTP: what a person has, what they can buy, and what the store says about purchases."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from . import entitlements, invites, main, points
from .points_rules import PACKS

log = logging.getLogger("sensea")
router = APIRouter()

# The signing secret of the webhook in RevenueCat ("HMAC webhook signing"). Without it every notification is refused.
WEBHOOK_SECRET = os.getenv("REVENUECAT_WEBHOOK_SECRET", "").strip()
WEBHOOK_S = 300  # how old a signature may be; every retry is signed anew


def _q(sql: str, params: list | tuple = (), alone: bool = False):
    return main.accounts().q(sql, params, alone)


async def _load(uid: str) -> int:
    """Asks RevenueCat what this account bought and adds what is missing."""
    return await points.credit(_q, uid, await entitlements.rc_pack_purchases(uid, PACKS))


@router.get("/v1/points")
async def my_points(request: Request, x_sensea_key: str | None = Header(default=None)):
    u = await main._signed_in(request, x_sensea_key, background=True)
    c = await points.config(_q)
    if c.on:
        await points.move_old(_q, u["id"])
    return {**await points.view(_q, u), "invite_offer": c.on and await invites.offer(_q, u["id"])}


@router.post("/v1/points/load")
async def load_points(request: Request, x_sensea_key: str | None = Header(default=None)):
    """Right after a purchase, and when the app opens: a payment whose app was closed is found here. Works with points off too."""
    u = await main._signed_in(request, x_sensea_key, background=True)
    added = await _load(u["id"])
    b = await points.balance(_q, u["id"])
    return {"added": added, "gift": b.gift, "bought": b.bought, "total": b.total}


class CalmIn(BaseModel):
    calm: bool


@router.post("/v1/points/calm")
async def calm(body: CalmIn, request: Request, x_sensea_key: str | None = Header(default=None)):
    """Three days a week instead of five. This week's task stays as it was shown."""
    u = await main._signed_in(request, x_sensea_key)
    await points.set_calm(_q, u["id"], body.calm)
    return {"calm": body.calm}


def signed(body: bytes, header: str, now: float) -> bool:
    """`t=<seconds>,v1=<HMAC-SHA256 of "<t>.<body>">`"""
    parts = dict(p.strip().split("=", 1) for p in header.split(",") if "=" in p)
    at = parts.get("t", "")
    if not WEBHOOK_SECRET or not at.isascii() or not at.isdigit() or abs(now - int(at)) > WEBHOOK_S:
        return False
    want = hmac.new(WEBHOOK_SECRET.encode(), at.encode() + b"." + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want.encode(), parts.get("v1", "").encode())


@router.post("/v1/store/webhook")
async def store_webhook(request: Request, x_revenuecat_webhook_signature: str = Header(default="")):
    """RevenueCat's notifications. Refunds of points arrive only here. What each does is keyed by the store's transaction, so one
    that comes twice is handled once; an answer other than 200 makes RevenueCat send it again."""
    body = await request.body()
    if not signed(body, x_revenuecat_webhook_signature, time.time()):
        raise HTTPException(status_code=401, detail="BAD_SIGNATURE")
    try:
        e = json.loads(body)["event"]
        kind, uid, pid, tx = (str(e.get(k) or "") for k in ("type", "app_user_id", "product_id", "transaction_id"))
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="BAD_EVENT") from None
    entitlements._cache.pop(uid, None)  # a plan may have changed: the next request asks the store
    if pid in PACKS and tx and e.get("environment") == "PRODUCTION":
        if kind == "CANCELLATION":
            await points.refund(_q, tx, pid)
        elif kind == "REFUND_REVERSED":
            await points.refund_reversed(_q, uid, tx, pid)
        elif kind == "NON_RENEWING_PURCHASE" and await main.accounts().user(uid):
            await _load(uid)
    return {"ok": True}
