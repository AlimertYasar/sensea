"""Web subscriptions with Stripe (Checkout + customer portal + webhooks), without the Stripe SDK.

App Store / Google Play subscriptions stay with RevenueCat; this is only for the website.
The account's web tier is stored on the account (users.stripe_tier / stripe_until) by the webhook.

Settings (Render → sensea-api → Environment):
  STRIPE_SECRET_KEY       sk_live_... (or sk_test_...)
  STRIPE_WEBHOOK_SECRET   whsec_...   (from the webhook endpoint .../v1/billing/webhook)
  STRIPE_PRICE_PREMIUM    price_...   (monthly Premium)
  STRIPE_PRICE_PLUS       price_...   (monthly Premium Plus)
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time

import httpx

SECRET = os.getenv("STRIPE_SECRET_KEY", "")
WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
PRICES = {"premium": os.getenv("STRIPE_PRICE_PREMIUM", ""), "plus": os.getenv("STRIPE_PRICE_PLUS", "")}
WEB_URL = os.getenv("SENSEA_WEB_URL", "https://sensea-web.onrender.com").rstrip("/")
ACTIVE = {"active", "trialing", "past_due"}  # past_due: Stripe is still retrying the card


class BillingError(Exception):
    pass


def enabled() -> bool:
    return bool(SECRET and WEBHOOK_SECRET and PRICES["premium"] and PRICES["plus"])


def tier_for_price(price_id: str | None) -> str | None:
    for tier, pid in PRICES.items():
        if pid and pid == price_id:
            return tier
    return None


async def _post(path: str, data: dict) -> dict:
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(f"https://api.stripe.com/v1/{path}", data=data, auth=(SECRET, ""))
    if r.status_code >= 300:
        raise BillingError(r.text[:300])
    return r.json()


async def checkout_url(user_id: str, email: str | None, customer: str | None, plan: str) -> str:
    data = {
        "mode": "subscription",
        "line_items[0][price]": PRICES[plan],
        "line_items[0][quantity]": "1",
        "client_reference_id": user_id,
        "metadata[user]": user_id,
        "subscription_data[metadata][user]": user_id,
        "allow_promotion_codes": "true",
        "success_url": f"{WEB_URL}/?paid=1",
        "cancel_url": f"{WEB_URL}/paywall",
    }
    if customer:
        data["customer"] = customer
    elif email:
        data["customer_email"] = email
    return (await _post("checkout/sessions", data))["url"]


async def portal_url(customer: str) -> str:
    return (await _post("billing_portal/sessions", {"customer": customer, "return_url": f"{WEB_URL}/profile"}))["url"]


def verify(payload: bytes, header: str | None, tolerance: int = 300) -> bool:
    """Check the Stripe-Signature header (HMAC-SHA256 of 't.payload' with the webhook secret)."""
    if not header or not WEBHOOK_SECRET:
        return False
    parts = dict(p.split("=", 1) for p in header.split(",") if "=" in p)
    sigs = [p.split("=", 1)[1] for p in header.split(",") if p.startswith("v1=")]
    try:
        ts = int(parts.get("t", "0"))
    except ValueError:
        return False
    if abs(time.time() - ts) > tolerance:
        return False
    expected = hmac.new(WEBHOOK_SECRET.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, s) for s in sigs)


def subscription_state(sub: dict) -> tuple[str | None, str | None, int | None, bool]:
    """(user id, tier, paid-until, active) from a Stripe subscription object."""
    user = (sub.get("metadata") or {}).get("user")
    items = (sub.get("items") or {}).get("data") or [{}]
    price = (items[0].get("price") or {}).get("id")
    # newer API versions keep the period end on the item
    until = sub.get("current_period_end") or items[0].get("current_period_end")
    active = sub.get("status") in ACTIVE
    return user, tier_for_price(price), int(until) + 86400 if until else None, active
