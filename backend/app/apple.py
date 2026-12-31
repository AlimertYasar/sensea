"""Apple's server side: short-lived tokens signed with the owner's key, and ending "Sign in with Apple" when an account is
deleted. One key from the Apple Developer account serves both this and the weather (weather.py).

Nothing here is needed to run: without the key an account is still deleted, and the app tells how to remove Sensea in the
Apple settings by hand (Apple's TN3194)."""

from __future__ import annotations

import logging
import os
import time

import httpx
import jwt

log = logging.getLogger("sensea")

TEAM_ID = os.getenv("APPLE_TEAM_ID", "").strip()
KEY_ID = os.getenv("APPLE_KEY_ID", "").strip()
# the .p8 file's text; a panel that keeps it on one line has "\n" written out
PRIVATE_KEY = os.getenv("APPLE_PRIVATE_KEY", "").replace("\\n", "\n").strip()
HOST = "https://appleid.apple.com"


def ready() -> bool:
    return bool(TEAM_ID and KEY_ID and PRIVATE_KEY)


def sign(sub: str, seconds: int, aud: str | None = None, **header: str) -> str:
    now = int(time.time())
    claims = {"iss": TEAM_ID, "iat": now, "exp": now + seconds, "sub": sub, **({"aud": aud} if aud else {})}
    return jwt.encode(claims, PRIVATE_KEY, algorithm="ES256", headers={"kid": KEY_ID, **header})


async def _post(path: str, client_id: str, **form: str) -> httpx.Response:
    async with httpx.AsyncClient(timeout=10) as c:
        return await c.post(HOST + path, data={"client_id": client_id, "client_secret": sign(client_id, 300, HOST), **form})


async def exchange(code: str, client_id: str, sub: str, redirect_uri: str = "") -> str | None:
    """The one-time code of a fresh sign-in for a refresh token. `sub`: whose it must be. None when it didn't work."""
    if not ready() or not code:
        return None
    try:
        r = await _post("/auth/token", client_id, code=code, grant_type="authorization_code",
                        **({"redirect_uri": redirect_uri} if redirect_uri else {}))
        if r.status_code != 200:
            log.warning("apple token exchange failed: %s", r.status_code)
            return None
        d = r.json()
        # straight from Apple over TLS, so its signature needn't be checked again
        who = jwt.decode(d.get("id_token", ""), options={"verify_signature": False}).get("sub")
        return d.get("refresh_token") if who == sub else None
    except (httpx.HTTPError, jwt.PyJWTError, ValueError) as e:
        log.warning("apple token exchange failed: %s", type(e).__name__)
        return None


async def revoke(token: str, client_id: str) -> bool:
    """Ends the person's "Sign in with Apple" for Sensea."""
    try:
        r = await _post("/auth/revoke", client_id, token=token, token_type_hint="refresh_token")
    except (httpx.HTTPError, jwt.PyJWTError, ValueError) as e:
        log.warning("apple revoke failed: %s", type(e).__name__)
        return False
    if r.status_code != 200:
        log.warning("apple revoke failed: %s", r.status_code)
    return r.status_code == 200
