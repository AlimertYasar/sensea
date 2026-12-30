"""Accounts: sign-up / sign-in (email + password, Google, Apple), sessions, password reset,
account deletion, and per-user sync storage.

Everything lives in the same database as the usage counters (Cloudflare D1 in production, SQLite locally).

- Passwords are hashed with scrypt (Python standard library), never stored or logged in clear text.
- Sessions are random tokens; only their SHA-256 hash is stored, so a database leak can't be replayed.
- Google and Apple sign-in send an ID token (a signed JWT) that is verified against the provider's public keys.
- Synced data is stored as small JSON documents keyed per item ("profile", "e:<entry id>", "w:<wardrobe id>",
  "p:<photo id>"), each with the client's modification time; the newest write wins.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx
import jwt

from . import blocks, consent, names
from .entitlements import StorePlan, Usage

SESSION_DAYS = int(os.getenv("SENSEA_SESSION_DAYS", "120"))
RESET_MINUTES = 30

GOOGLE_CLIENT_IDS = [c.strip() for c in os.getenv("GOOGLE_CLIENT_IDS", "").split(",") if c.strip()]
APPLE_WEB_SERVICE_ID = "com.alimertyasar.sensea.web"  # the website's Services ID (same as in providers.web.ts). Its domains (sensea.style and the old
# sensea-web.onrender.com) are listed in the Apple Developer account, not here.
APPLE_CLIENT_IDS = [c.strip() for c in os.getenv("APPLE_CLIENT_IDS", "com.alimertyasar.sensea").split(",") if c.strip()]
if APPLE_CLIENT_IDS and APPLE_WEB_SERVICE_ID not in APPLE_CLIENT_IDS:
    APPLE_CLIENT_IDS.append(APPLE_WEB_SERVICE_ID)
RESEND_KEY = os.getenv("RESEND_API_KEY", "")
MAIL_FROM = os.getenv("SENSEA_MAIL_FROM", "Sensea <onboarding@resend.dev>")

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$")

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT UNIQUE, pw TEXT, name TEXT, "
    "created INTEGER, providers TEXT)",
    "CREATE TABLE IF NOT EXISTS identities (provider TEXT, subject TEXT, user_id TEXT, PRIMARY KEY (provider, subject))",
    "CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id TEXT, created INTEGER, expires INTEGER)",
    "CREATE INDEX IF NOT EXISTS sessions_user ON sessions (user_id)",
    "CREATE TABLE IF NOT EXISTS resets (email TEXT PRIMARY KEY, code TEXT, expires INTEGER, tries INTEGER)",
    # value NULL = deleted (a tombstone, so the deletion reaches the user's other devices)
    "CREATE TABLE IF NOT EXISTS user_data (user_id TEXT, k TEXT, v TEXT, mtime INTEGER, rev INTEGER, "
    "PRIMARY KEY (user_id, k))",
    "CREATE INDEX IF NOT EXISTS user_data_rev ON user_data (user_id, rev)",
]

# Added after launch (ALTER TABLE ... ADD COLUMN, run once):
ADDED_COLUMNS = [
    "granted_tier TEXT",  # a tier given by hand or earned with invites
    "granted_until INTEGER",  # NULL = no end
    "ref_code TEXT",  # this user's invite code
    "invited_by TEXT",
    "ref_rewards TEXT",  # invite milestones already rewarded, e.g. "3,20"
    "stripe_customer TEXT",
    "stripe_tier TEXT",  # web subscription (Stripe)
    "stripe_until INTEGER",
    "consent_at INTEGER",  # when the KVKK explicit consent was given (NULL = not yet)
    "blocked INTEGER",  # 1 = blocked by the admin (abuse / bots)
    "blocked_at INTEGER",  # when, and the reason if one was written; both go when the block is taken back
    "block_reason TEXT",
    # What the store said last, for the admin's statistics only (never for what an account may do: that is best_tier).
    # NULL = no paid plan; test purchases are not written.
    "store_tier TEXT",
    "store_until INTEGER",
    "store_trial INTEGER",  # 1 = still in the free trial
    "seen_day TEXT",  # last day the app was used, YYYY-MM-DD (UTC)
    "name_hidden INTEGER",  # 1 = the admin hid the name: anonymous wherever others would see it
    # the consents in force (consent.py); every change is also written to `consents`
    "legal_v TEXT",  # version of the terms and privacy notice accepted (NULL = the old single box)
    "ai_v TEXT",  # version of the explicit consent for AI (NULL = not allowed)
    "ai_at INTEGER",
    "ai_off INTEGER",  # 1 = refused or taken back, so it isn't asked again by itself
    "email_verified INTEGER",  # 1 = the owner of the address proved it (Google/Apple, or a reset code sent to it)
]
LATER_SCHEMA = [
    # "is it blocked?" is asked with every like and every page of Discover: this keeps it from reading all accounts
    "CREATE INDEX IF NOT EXISTS users_blocked ON users (id) WHERE blocked=1",
    "CREATE UNIQUE INDEX IF NOT EXISTS users_ref ON users (ref_code)",
    # invitee is unique: an account can be invited once. qualified = made their first outfit.
    "CREATE TABLE IF NOT EXISTS referrals (invitee TEXT PRIMARY KEY, inviter TEXT, created INTEGER, qualified INTEGER)",
    "CREATE INDEX IF NOT EXISTS referrals_inviter ON referrals (inviter)",
    # an outfit shared for friends to vote on (no sign-in needed to vote)
    "CREATE TABLE IF NOT EXISTS shares (id TEXT PRIMARY KEY, user_id TEXT, created INTEGER, payload TEXT, "
    "up INTEGER DEFAULT 0, down INTEGER DEFAULT 0)",
    "CREATE INDEX IF NOT EXISTS shares_user ON shares (user_id)",
    # a user's report of AI content (an outfit text or its photo); the photo itself is never stored
    "CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY, user_id TEXT, created INTEGER, target TEXT, "
    "reason TEXT, note TEXT, summary TEXT, resolved INTEGER DEFAULT 0)",
    "CREATE INDEX IF NOT EXISTS reports_created ON reports (created)",
    # every consent given or taken back: which text, which version, when, and where ("signup", "guest", "app")
    "CREATE TABLE IF NOT EXISTS consents (user_id TEXT, kind TEXT, version TEXT, given INTEGER, at INTEGER, via TEXT)",
    "CREATE INDEX IF NOT EXISTS consents_user ON consents (user_id, at)",
    # switches set from the admin panel (value is JSON): "maintenance"
    "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)",
    # what the admin did, to which account / share / report (kept a year; see admin_ops.audit)
    "CREATE TABLE IF NOT EXISTS admin_audit (ts INTEGER, action TEXT, kind TEXT, target TEXT, detail TEXT)",
    "CREATE INDEX IF NOT EXISTS admin_audit_ts ON admin_audit (ts)",
    *blocks.SCHEMA,
]
SHARE_DAYS = 30
REVIEW_KEY = "review:"  # settings key + account id: made for store reviewers, left out of the statistics
REVIEW_EMAIL = "review@example.com"
REPORT_DAYS = 90

# well-known throwaway inbox domains (bots use them to farm free quotas)
DISPOSABLE = {
    "mailinator.com", "guerrillamail.com", "guerrillamail.net", "sharklasers.com", "10minutemail.com",
    "10minutemail.net", "tempmail.com", "temp-mail.org", "temp-mail.io", "yopmail.com", "yopmail.net",
    "trashmail.com", "getnada.com", "nada.email", "dispostable.com", "maildrop.cc", "throwawaymail.com",
    "fakeinbox.com", "mintemail.com", "mohmal.com", "emailondeck.com", "tempail.com", "moakt.com",
    "spamgourmet.com", "mailnesia.com", "mytemp.email", "tempmailo.com", "burnermail.io", "inboxkitten.com",
    "minuteinbox.com", "tmpmail.org", "tmpmail.net", "1secmail.com", "1secmail.org", "1secmail.net",
    "luxusmail.org", "emltmp.com", "tempr.email", "discard.email", "mailcatch.com",
}

# Invite rewards: (qualified invites, tier, days or None for no end)
INVITE_REWARDS = [(3, "premium", 30), (20, "plus", 30)]
TIER_RANK = {"free": 0, "premium": 1, "plus": 2}
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I

MAX_VALUE = 400_000  # bytes per synced item (a wardrobe photo thumbnail is ~50–150 KB)
MAX_ITEMS_PER_USER = 10_000  # deletions are not counted
PAGE_ITEMS = 300
PAGE_CHARS = 3_000_000  # a page of changes must reach a phone on a slow connection


class AuthError(Exception):
    def __init__(self, code: str, status: int = 400, **more):
        super().__init__(code)
        self.code, self.status, self.more = code, status, more


class Blocked(AuthError):
    """The person proved who they are, but the account is blocked."""

    def __init__(self, user: dict, identity: tuple[str, str] | None = None):
        super().__init__("ACCOUNT_BLOCKED", 403)
        self.user, self.identity = user, identity


def _now() -> int:
    return int(time.time())


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


# ---------------------------------------------------------------- passwords
def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def check_password(pw: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("scrypt$"):
        # still spend the time, so response timing doesn't tell whether an account exists
        hashlib.scrypt(pw.encode(), salt=b"0" * 16, n=2**14, r=8, p=1, dklen=32)
        return False
    _, salt, h = stored.split("$")
    got = hashlib.scrypt(pw.encode(), salt=base64.b64decode(salt), n=2**14, r=8, p=1, dklen=32)
    return hmac.compare_digest(got, base64.b64decode(h))


# scrypt is slow on purpose. In threads, so nobody else waits for it; two at a time, because each needs 16 MB.
_hashing = ThreadPoolExecutor(2, thread_name_prefix="scrypt")


async def in_hashing(fn, *args):
    return await asyncio.get_running_loop().run_in_executor(_hashing, fn, *args)


def valid_email(email: str) -> str:
    e = (email or "").strip().lower()
    if not EMAIL_RE.match(e):
        raise AuthError("EMAIL_INVALID")
    return e


def valid_password(pw: str) -> str:
    if not pw or len(pw) < 8:
        raise AuthError("PASSWORD_SHORT")
    if len(pw) > 200:
        raise AuthError("PASSWORD_LONG")
    return pw


# ---------------------------------------------------------------- provider tokens
class _Keys:
    """Caches a provider's public signing keys (JWKS) for an hour."""

    def __init__(self, url: str):
        self.url, self.at, self.client = url, 0.0, None

    def get(self) -> jwt.PyJWKClient:
        if self.client is None or time.time() - self.at > 3600:
            self.client = jwt.PyJWKClient(self.url, cache_keys=True, timeout=8)
            self.at = time.time()
        return self.client


_GOOGLE = _Keys("https://www.googleapis.com/oauth2/v3/certs")
_APPLE = _Keys("https://appleid.apple.com/auth/keys")


def _verify(token: str, keys: _Keys, audiences: list[str], issuers: list[str]) -> dict:
    if not audiences:
        raise AuthError("PROVIDER_NOT_CONFIGURED", 503)
    try:
        key = keys.get().get_signing_key_from_jwt(token).key
        return jwt.decode(token, key, algorithms=["RS256"], audience=audiences, issuer=issuers,
                          options={"require": ["exp", "iat", "sub"]}, leeway=60)
    except jwt.PyJWKClientError as e:
        raise AuthError("PROVIDER_UNREACHABLE", 502) from e
    except jwt.PyJWTError as e:
        raise AuthError("TOKEN_INVALID", 401) from e


def verify_google(id_token: str) -> dict:
    claims = _verify(id_token, _GOOGLE, GOOGLE_CLIENT_IDS, ["https://accounts.google.com", "accounts.google.com"])
    return {"sub": claims["sub"], "iat": claims["iat"], "email": claims.get("email") if claims.get("email_verified") else None,
            "name": claims.get("given_name") or claims.get("name")}


def verify_apple(id_token: str, nonce: str | None) -> dict:
    claims = _verify(id_token, _APPLE, APPLE_CLIENT_IDS, ["https://appleid.apple.com"])
    if nonce is not None and claims.get("nonce") not in (nonce, _sha(nonce)):
        raise AuthError("TOKEN_INVALID", 401)
    verified = claims.get("email_verified") in (True, "true")
    return {"sub": claims["sub"], "iat": claims["iat"], "email": claims.get("email") if verified else None, "name": None}


# ---------------------------------------------------------------- store
class Accounts:
    def __init__(self, db: Usage):
        self.db = db
        self._ready = False
        self._setting_up = asyncio.Lock()

    async def _ensure(self) -> None:
        if not self._ready:
            async with self._setting_up:  # everybody waiting for the server to wake up needs this, once
                if not self._ready:
                    await self._create_tables()
                    self._ready = True

    async def _create_tables(self) -> None:
        await self.db.setup(SCHEMA)
        there = {r["name"] for r in await self.db._q("SELECT name FROM pragma_table_info('users')")}
        for col in ADDED_COLUMNS:  # columns added after launch
            if col.split()[0] not in there:
                try:
                    await self.db._q(f"ALTER TABLE users ADD COLUMN {col}")
                except Exception:  # "duplicate column": another request added it a moment ago
                    pass
        await self.db.setup(LATER_SCHEMA)

    async def setup(self, stmts: list[str]) -> None:
        await self._ensure()
        await self.db.setup(stmts)

    async def q(self, sql: str, params: list | tuple = (), alone: bool = False) -> list[dict]:
        await self._ensure()
        return await self.db._q(sql, params, alone)

    # -- users
    @staticmethod
    def server_plan(u: dict) -> tuple[str | None, int | None]:
        """Plan from the account itself and when it ends (None = no end): a (still valid) granted/earned tier or a web
        (Stripe) subscription."""
        now = _now()
        best, end = None, None
        for tier, until in ((u.get("granted_tier"), u.get("granted_until")), (u.get("stripe_tier"), u.get("stripe_until"))):
            if tier in TIER_RANK and (until is None or int(until) > now):
                if best is None or TIER_RANK[tier] > TIER_RANK[best]:
                    best, end = tier, None if until is None else int(until)
        return best, end

    @staticmethod
    def server_tier(u: dict) -> str | None:
        return Accounts.server_plan(u)[0]

    @staticmethod
    def public(u: dict) -> dict:
        return {"id": u["id"], "email": u.get("email"), "name": u.get("name") or "",
                "providers": [p for p in (u.get("providers") or "").split(",") if p],
                "has_password": bool(u.get("pw")), "granted_tier": Accounts.server_tier(u),
                "web_billing": bool(u.get("stripe_customer")), "consent": bool(u.get("consent_at")),
                "ai": consent.ai_state(u),
                "ai_at": int(u["ai_at"]) if consent.ai_state(u) and u.get("ai_at") else None}

    async def user(self, user_id: str) -> dict | None:
        rows = await self.q("SELECT * FROM users WHERE id=?", (user_id,))
        return rows[0] if rows else None

    async def user_by_email(self, email: str) -> dict | None:
        rows = await self.q("SELECT * FROM users WHERE email=?", (email,))
        return rows[0] if rows else None

    async def _create(self, email: str | None, pw: str | None, name: str, provider: str) -> dict:
        uid = "u_" + secrets.token_urlsafe(12)
        if email:
            rows = await self.q(
                "INSERT INTO users (id, email, pw, name, created, providers, consent_at, email_verified) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(email) DO NOTHING RETURNING id",
                (uid, email, pw or "", name[:40], _now(), provider, _now(), 0 if provider == "password" else 1))
            if not rows:
                raise AuthError("EMAIL_TAKEN", 409)
        else:
            await self.q("INSERT INTO users (id, email, pw, name, created, providers, consent_at) "
                         "VALUES (?, NULL, ?, ?, ?, ?, ?)", (uid, pw or "", name[:40], _now(), provider, _now()))
        return (await self.user(uid))  # type: ignore[return-value]

    async def _add_provider(self, u: dict, provider: str) -> dict:
        have = [p for p in (u.get("providers") or "").split(",") if p]
        if provider not in have:
            have.append(provider)
            await self.q("UPDATE users SET providers=? WHERE id=?", (",".join(have), u["id"]))
            u = {**u, "providers": ",".join(have)}
        return u

    async def _claim_email(self, u: dict) -> dict:
        """The real owner of the address signs in to an account nobody proved the address for. Whoever opened it with
        a password may be someone else, so that password and its open sessions stop working before the link is made."""
        had_pw = bool(u.get("pw"))
        have = ",".join(p for p in (u.get("providers") or "").split(",") if p and p != "password")
        await self.q("UPDATE users SET pw='', providers=?, email_verified=1 WHERE id=?", (have, u["id"]))
        await self.end_all_sessions(u["id"])
        return {**u, "pw": "", "providers": have, "email_verified": 1, "password_removed": had_pw}

    async def _welcome(self, **known) -> None:
        """A new account is refused when the address, the Google/Apple ID or the device belongs to a blocked one."""
        if await blocks.match(self.q, blocks.marks(**known)):
            raise AuthError("SIGNUP_REFUSED", 403)

    async def register(self, email: str, pw: str, name: str, agreed: bool = False, device: str | None = None) -> dict:
        if not agreed:
            raise AuthError("CONSENT_REQUIRED", 400)
        email, pw = valid_email(email), valid_password(pw)
        if email.rsplit("@", 1)[-1] in DISPOSABLE:  # throwaway inboxes are how bots farm free quotas
            raise AuthError("EMAIL_INVALID", 400)
        if not await self.user_by_email(email):  # an address that has an account is told so, blocked or not
            await self._welcome(email=email, device=device)
        return await self._create(email, await in_hashing(hash_password, pw), (name or "").strip(), "password")

    async def login(self, email: str, pw: str) -> dict:
        email = (email or "").strip().lower()
        u = await self.user_by_email(email) if EMAIL_RE.match(email) else None
        if not await in_hashing(check_password, pw or "", (u or {}).get("pw")):
            raise AuthError("LOGIN_FAILED", 401)
        if (u or {}).get("blocked"):
            raise Blocked(u)
        return u  # type: ignore[return-value]

    async def social(self, provider: str, info: dict, name: str | None = None,
                     agreed: bool = False, device: str | None = None) -> tuple[dict, bool]:
        """Sign in with a verified provider identity; links to an existing account with the same verified email."""
        rows = await self.q("SELECT user_id FROM identities WHERE provider=? AND subject=?", (provider, info["sub"]))
        if rows:
            u = await self.user(rows[0]["user_id"])
            if u and u.get("blocked"):
                raise Blocked(u, (provider, info["sub"]))
            if u:
                return u, False
        u = await self.user_by_email(info["email"]) if info.get("email") else None
        created = False
        if u:
            if not u.get("email_verified"):
                u = await self._claim_email(u)
            u = await self._add_provider(u, provider)
        else:
            await self._welcome(email=info.get("email"), identity=(provider, info["sub"]), device=device)
            if not agreed:  # a new account needs the terms and the notice first
                raise AuthError("CONSENT_REQUIRED", 400)
            u = await self._create(info.get("email"), None, (name or info.get("name") or "").strip(), provider)
            created = True
        await self.q("INSERT OR REPLACE INTO identities (provider, subject, user_id) VALUES (?, ?, ?)",
                     (provider, info["sub"], u["id"]))
        if u.get("blocked"):
            raise Blocked(u, (provider, info["sub"]))
        return u, created

    async def update_name(self, user_id: str, name: str) -> None:
        await self.q("UPDATE users SET name=? WHERE id=?", (name.strip()[:40], user_id))

    async def profile_name(self, user_id: str) -> str:
        rows = await self.q("SELECT json_extract(v, '$.name') AS name FROM user_data WHERE user_id=? AND k='profile'", (user_id,))
        name = rows[0]["name"] if rows else ""
        return name if isinstance(name, str) else ""

    async def hide_name(self, user_id: str, hidden: bool) -> dict | None:
        """The admin's "hide the name": this account is anonymous wherever others would see it, until it is taken back."""
        await self.q("UPDATE users SET name_hidden=? WHERE id=?", (1 if hidden else None, user_id))
        return await self.user(user_id)

    async def set_password(self, user_id: str, pw: str) -> None:
        await self.q("UPDATE users SET pw=? WHERE id=?", (await in_hashing(hash_password, valid_password(pw)), user_id))
        u = await self.user(user_id)
        if u:
            await self._add_provider(u, "password")

    async def identity_owner(self, provider: str, subject: str) -> str | None:
        rows = await self.q("SELECT user_id FROM identities WHERE provider=? AND subject=?", (provider, subject))
        return rows[0]["user_id"] if rows else None

    async def has_identity(self, provider: str, subject: str) -> bool:
        return bool(await self.q("SELECT 1 FROM identities WHERE provider=? AND subject=?", (provider, subject)))

    async def set_blocked(self, user_id: str, blocked: bool, reason: str = "") -> bool:
        """Nothing of the account is deleted but its sessions: whoever reads looks at `blocked`, so taking the block back
        brings everything back. The rewards friends earned for them meanwhile are given then."""
        if blocked:
            now = _now()
            rows = await self.q("UPDATE users SET blocked=1, blocked_at=CASE WHEN blocked=1 AND blocked_at IS NOT NULL THEN blocked_at ELSE ? END, "
                                "block_reason=? WHERE id=? RETURNING *", (now, reason.strip()[:200] or None, user_id))
            if rows:
                blocks.stop(user_id)  # what is running for them right now gives and takes nothing any more
                await asyncio.gather(self.q("DELETE FROM sessions WHERE user_id=?", (user_id,)),  # signs them out everywhere
                                     blocks.keep(self.q, rows[0], int(rows[0]["blocked_at"])))
            return bool(rows)
        # a sign-in that crossed with the block may have left a session: it doesn't come back to life
        await self.q("DELETE FROM sessions WHERE user_id=?", (user_id,))
        rows = await self.q("UPDATE users SET blocked=0, blocked_at=NULL, block_reason=NULL WHERE id=? RETURNING id", (user_id,))
        if rows:
            blocks.resume(user_id)
            await asyncio.gather(blocks.forget(self.q, user_id), self.reward(user_id))
        return bool(rows)

    async def note_store_plan(self, u: dict, plan: StorePlan) -> None:
        """Keeps what the store said for the statistics; writes only when it changed."""
        if not plan.known:
            return
        paid = plan.tier != "free" and plan.counts
        new = (plan.tier if paid else None, int(plan.until.timestamp()) if paid and plan.until else None,
               1 if paid and plan.trial else None)
        old = (u.get("store_tier"), *(int(u[k]) if u.get(k) is not None else None for k in ("store_until", "store_trial")))
        if new != old:
            await self.q("UPDATE users SET store_tier=?, store_until=?, store_trial=? WHERE id=?", (*new, u["id"]))

    async def note_seen(self, u: dict) -> bool:
        """The first request of the day: True once per account and day."""
        today = time.strftime("%Y-%m-%d", time.gmtime())
        if (u.get("seen_day") or "") >= today:
            return False
        return bool(await self.q("UPDATE users SET seen_day=? WHERE id=? AND COALESCE(seen_day, '')<? RETURNING id",
                                 (today, u["id"], today)))

    async def give_consent(self, user_id: str) -> None:
        """The single box of older app versions. It counts for nothing new: no texts accepted, no AI allowed."""
        await self.q("UPDATE users SET consent_at=COALESCE(consent_at, ?) WHERE id=?", (_now(), user_id))

    async def _write_consent(self, user_id: str, kind: str, version: str | None, given: bool, at: int, via: str) -> None:
        await self.q("INSERT INTO consents (user_id, kind, version, given, at, via) VALUES (?, ?, ?, ?, ?, ?)",
                     (user_id, kind, version, 1 if given else 0, at, via))

    async def accept_texts(self, user_id: str, version: str, via: str) -> None:
        now = _now()
        await asyncio.gather(
            self.q("UPDATE users SET legal_v=?, consent_at=COALESCE(consent_at, ?) WHERE id=?", (version, now, user_id)),
            *(self._write_consent(user_id, kind, version, True, now, via) for kind in ("terms", "notice")))

    async def set_ai(self, user_id: str, on: bool, version: str, via: str, at: int | None = None) -> None:
        """`at`: when a guest allowed it, before there was an account (never later than now)."""
        at = min(at or _now(), _now())
        await asyncio.gather(
            self.q("UPDATE users SET ai_v=?, ai_at=?, ai_off=? WHERE id=?", (version if on else None, at, 0 if on else 1, user_id)),
            self._write_consent(user_id, "ai", version, on, at, via))

    async def consents(self, user_id: str) -> list[dict]:
        return await self.q("SELECT kind, version, given, at, via FROM consents WHERE user_id=? ORDER BY at, rowid", (user_id,))

    # -- shared outfits (friends vote without signing in)
    async def create_share(self, user_id: str, payload: dict) -> str:
        sid = secrets.token_urlsafe(8)
        await self.q("DELETE FROM shares WHERE created<?", (_now() - SHARE_DAYS * 86400,))
        await self.q("INSERT INTO shares (id, user_id, created, payload, up, down) VALUES (?, ?, ?, ?, 0, 0)",
                     (sid, user_id, _now(), json.dumps(payload, ensure_ascii=False)))
        return sid

    async def share(self, sid: str) -> dict | None:
        rows = await self.q("SELECT s.*, u.name AS who, u.name_hidden AS name_hidden FROM shares s LEFT JOIN users u ON u.id=s.user_id "
                            "WHERE s.id=? AND s.created>=? AND COALESCE(u.blocked, 0)=0", (sid, _now() - SHARE_DAYS * 86400))
        if not rows:
            return None
        r, p = rows[0], json.loads(rows[0]["payload"] or "{}")
        # the name is read now, not when it was shared: a changed or hidden one is right at once (older pages hold a name)
        name = names.shown({"name": r["who"], "name_hidden": r["name_hidden"]}) if p.get("named", bool(p.get("name"))) else ""
        return {"id": r["id"], "user_id": r["user_id"], "created": r["created"], "up": r["up"] or 0,
                "down": r["down"] or 0, **p, "name": name.split(" ")[0]}

    async def share_paused(self, sid: str) -> bool:
        """Closed because its owner is blocked, not because its days are over."""
        return bool(await self.q("SELECT 1 AS n FROM shares s JOIN users u ON u.id=s.user_id WHERE s.id=? AND s.created>=? AND u.blocked=1",
                                 (sid, _now() - SHARE_DAYS * 86400)))

    async def vote(self, sid: str, up: bool) -> None:
        col = "up" if up else "down"
        await self.q(f"UPDATE shares SET {col}=COALESCE({col},0)+1 WHERE id=?", (sid,))

    # -- store review account (App Review / Google Play review)
    async def setup_review_account(self, email: str, pw: str, name: str, entries: list[dict]) -> dict:
        """Create (or reset) the review account: new password, Premium Plus with no end, sample journal entries.
        Every call rotates the password and signs the account out everywhere."""
        email = valid_email(email)
        u = await self.user_by_email(email)
        if u is None:
            u = await self._create(email, await in_hashing(hash_password, valid_password(pw)), name, "password")
        else:
            await self.set_password(u["id"], pw)
            await self.end_all_sessions(u["id"])
        await self.q("INSERT INTO settings (key, value) VALUES (?, '1') ON CONFLICT(key) DO NOTHING", (REVIEW_KEY + u["id"],))
        await self.q("UPDATE users SET granted_tier='plus', granted_until=NULL, consent_at=COALESCE(consent_at, ?) WHERE id=?", (_now(), u["id"]))
        await self.set_blocked(u["id"], False)  # its trace goes too: reviewers must get in
        now_ms = _now() * 1000
        await self.push(u["id"], [{"k": f"e:{e['id']}", "v": e, "mtime": now_ms} for e in entries])
        return (await self.user(u["id"]))  # type: ignore[return-value]

    # -- reports of AI content (kept 90 days)
    async def add_report(self, user_id: str, target: str, reason: str, note: str, summary: dict) -> str:
        rid = secrets.token_urlsafe(8)
        await self.q("DELETE FROM reports WHERE created<?", (_now() - REPORT_DAYS * 86400,))
        await self.q("INSERT INTO reports (id, user_id, created, target, reason, note, summary, resolved) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
                     (rid, user_id, _now(), target, reason, note, json.dumps(summary, ensure_ascii=False)))
        return rid

    async def _reports(self, where: str, order: str, limit: int) -> list[dict]:
        await self.q("DELETE FROM reports WHERE created<?", (_now() - REPORT_DAYS * 86400,))
        rows = await self.q(f"SELECT r.*, u.email AS email FROM reports r LEFT JOIN users u ON u.id = r.user_id WHERE {where} "
                            f"ORDER BY {order} LIMIT ?", (limit,))
        return [{"id": r["id"], "user_id": r["user_id"], "email": r["email"], "created": r["created"],
                 "target": r["target"], "reason": r["reason"], "note": r["note"] or "",
                 "summary": json.loads(r["summary"] or "{}"), "resolved": bool(r["resolved"])} for r in rows]

    async def reports(self, limit: int = 100) -> list[dict]:
        return await self._reports("1=1", "r.resolved ASC, r.created DESC", limit)

    async def open_reports(self, limit: int = 200) -> list[dict]:
        """What still waits for the admin, the oldest first. Those of a blocked account wait until it is let back in."""
        return await self._reports("r.resolved=0 AND COALESCE(u.blocked, 0)=0", "r.created ASC", limit)

    async def resolve_report(self, rid: str, resolved: bool) -> bool:
        if not await self.q("SELECT id FROM reports WHERE id=?", (rid,)):
            return False
        await self.q("UPDATE reports SET resolved=? WHERE id=?", (1 if resolved else 0, rid))
        return True

    async def delete_user(self, user_id: str) -> None:
        u = await self.user(user_id)
        email = (u or {}).get("email") or ""
        if u and u.get("blocked"):  # deleting must not be a way around the block
            await blocks.keep(self.q, u, int(u.get("blocked_at") or _now()))
            await blocks.let_go(self.q, user_id)
        # An invite this person already earned for a friend stays counted there, with nothing left that points to them.
        await self.q("UPDATE referrals SET invitee=?, created=NULL WHERE invitee=? AND qualified=1",
                     ("gone:" + secrets.token_urlsafe(9), user_id))
        key = f"u:{user_id}"
        await asyncio.gather(*(self.q(sql, params) for sql, params in (
            ("DELETE FROM user_data WHERE user_id=?", (user_id,)), ("DELETE FROM sessions WHERE user_id=?", (user_id,)),
            ("DELETE FROM reports WHERE user_id=?", (user_id,)), ("DELETE FROM consents WHERE user_id=?", (user_id,)),
            ("DELETE FROM referrals WHERE invitee=? OR inviter=?", (user_id, user_id)),
            ("UPDATE users SET invited_by=NULL WHERE invited_by=?", (user_id,)),
            ("DELETE FROM shares WHERE user_id=?", (user_id,)), ("DELETE FROM identities WHERE user_id=?", (user_id,)),
            ("UPDATE admin_audit SET target='' WHERE target=?", (user_id,)),
            ("DELETE FROM settings WHERE key=?", (REVIEW_KEY + user_id,)),
            ("DELETE FROM resets WHERE email=?", (email,)),
            ("DELETE FROM activity WHERE user=?", (key,)),
            ("DELETE FROM usage WHERE user IN (?, ?, ?)", (key, f"login:{email}", f"reset:{email}")),
            ("DELETE FROM product_credits WHERE user=?", (key,)),
        )))
        await self.q("DELETE FROM users WHERE id=?", (user_id,))  # last: a failure above can be tried again

    # -- invites
    async def invite_code(self, user_id: str) -> str:
        u = await self.user(user_id)
        if u and u.get("ref_code"):
            return u["ref_code"]
        for _ in range(8):
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
            try:
                rows = await self.q("UPDATE users SET ref_code=? WHERE id=? AND ref_code IS NULL RETURNING ref_code",
                                    (code, user_id))
            except Exception:
                continue  # code taken (unique index); try another
            if rows:
                return code
            u = await self.user(user_id)
            if u and u.get("ref_code"):
                return u["ref_code"]
        raise AuthError("SERVER", 500)

    async def attach_invite(self, invitee_id: str, code: str | None) -> None:
        """Remember who invited a new account (ignored if the code is unknown, their own, or of a blocked account)."""
        code = (code or "").strip().upper()[:12]
        if not code:
            return
        rows = await self.q("SELECT id FROM users WHERE ref_code=? AND COALESCE(blocked, 0)=0", (code,))
        if not rows or rows[0]["id"] == invitee_id:
            return
        await self.q("INSERT OR IGNORE INTO referrals (invitee, inviter, created, qualified) VALUES (?, ?, ?, 0)",
                     (invitee_id, rows[0]["id"], _now()))
        await self.q("UPDATE users SET invited_by=? WHERE id=? AND invited_by IS NULL", (rows[0]["id"], invitee_id))

    async def invite_stats(self, user_id: str) -> dict:
        rows = await self.q("SELECT COUNT(*) AS n, SUM(qualified) AS q FROM referrals WHERE inviter=?", (user_id,))
        return {"invited": int(rows[0]["n"] or 0), "qualified": int(rows[0]["q"] or 0)}

    async def qualify(self, invitee_id: str) -> None:
        """The invited account made its first outfit: count it for the inviter and hand out rewards. It counts for a blocked
        inviter too, whose reward waits until the block is taken back."""
        rows = await self.q("UPDATE referrals SET qualified=1 WHERE invitee=? AND qualified=0 RETURNING inviter",
                            (invitee_id,))
        if not rows:
            return
        await self.reward(rows[0]["inviter"])

    async def reward(self, inviter: str) -> None:
        """Gives what the inviter earned and hasn't got yet. Each milestone is taken in the statement that gives its plan,
        and only while the account isn't blocked: friends qualifying at the same moment, or a block in between, can neither
        double a reward nor slip one through."""
        for _ in range(8):
            u, stats = await asyncio.gather(self.user(inviter), self.invite_stats(inviter))
            if not u or u.get("blocked"):
                return
            had = u.get("ref_rewards") or ""
            done = set(had.split(",")) - {""}
            need, tier, days = next((r for r in INVITE_REWARDS if stats["qualified"] >= r[0] and str(r[0]) not in done), (0, "", None))
            if not need:
                return
            cur, until = u.get("granted_tier"), u.get("granted_until")
            valid = cur in TIER_RANK and (until is None or int(until) > _now())
            better = valid and (TIER_RANK[cur] > TIER_RANK[tier] or (cur == tier and until is None))  # they keep what they have
            start = int(until) if valid and cur == tier and until is not None else _now()
            new = (cur, until) if better else (tier, None if days is None else start + days * 86400)
            await self.q("UPDATE users SET ref_rewards=?, granted_tier=?, granted_until=? WHERE id=? AND COALESCE(ref_rewards, '')=? "
                         "AND COALESCE(blocked, 0)=0", (",".join(sorted(done | {str(need)}, key=int)), *new, inviter, had))

    # -- web subscriptions (Stripe)
    async def set_stripe(self, user_id: str, customer: str | None = None, tier: str | None = None,
                         until: int | None = None, clear: bool = False) -> None:
        if customer:
            await self.q("UPDATE users SET stripe_customer=? WHERE id=?", (customer, user_id))
        if clear:
            await self.q("UPDATE users SET stripe_tier=NULL, stripe_until=NULL WHERE id=?", (user_id,))
        elif tier:
            await self.q("UPDATE users SET stripe_tier=?, stripe_until=? WHERE id=?", (tier, until, user_id))

    # -- sessions
    async def new_session(self, user_id: str) -> str:
        token = "s_" + secrets.token_urlsafe(32)
        now = _now()
        await self.q("INSERT INTO sessions (token, user_id, created, expires) VALUES (?, ?, ?, ?)",
                     (_sha(token), user_id, now, now + SESSION_DAYS * 86400))
        return token

    async def session_user(self, token: str | None) -> dict | None:
        if not token or not token.startswith("s_") or len(token) > 100:
            return None
        # one query for both: every request of the app starts here
        rows = await self.q("SELECT u.*, s.expires AS session_expires FROM sessions s JOIN users u ON u.id = s.user_id "
                            "WHERE s.token=?", (_sha(token),))
        if not rows:
            return None
        u = rows[0]
        exp = int(u.pop("session_expires"))
        if exp < _now() or u.get("blocked"):
            return None
        if exp - _now() < (SESSION_DAYS - 7) * 86400:  # sliding expiry, refreshed at most weekly
            await self.q("UPDATE sessions SET expires=? WHERE token=?", (_now() + SESSION_DAYS * 86400, _sha(token)))
        return u

    async def end_session(self, token: str) -> None:
        await self.q("DELETE FROM sessions WHERE token=?", (_sha(token),))

    async def end_all_sessions(self, user_id: str, keep: str | None = None) -> None:
        """Signs the account out everywhere, except on the device whose session token is `keep`."""
        await self.q("DELETE FROM sessions WHERE user_id=? AND token<>?", (user_id, _sha(keep) if keep else ""))

    # -- password reset (6-digit code by email, so it works in the app without deep links)
    async def start_reset(self, email: str, locale: str) -> None:
        email = valid_email(email)
        u = await self.user_by_email(email)
        if not u:
            return  # don't reveal whether the address has an account
        if not RESEND_KEY:
            raise AuthError("EMAIL_NOT_CONFIGURED", 503)
        code = f"{secrets.randbelow(1_000_000):06d}"
        await self.q("INSERT OR REPLACE INTO resets (email, code, expires, tries) VALUES (?, ?, ?, 0)",
                     (email, _sha(code), _now() + RESET_MINUTES * 60))
        await send_reset_mail(email, code, locale)

    async def finish_reset(self, email: str, code: str, pw: str) -> dict:
        email, pw = valid_email(email), valid_password(pw)
        rows = await self.q("SELECT code, expires, tries FROM resets WHERE email=?", (email,))
        if not rows or int(rows[0]["expires"]) < _now() or int(rows[0]["tries"]) >= 5:
            raise AuthError("CODE_INVALID")
        if not hmac.compare_digest(rows[0]["code"], _sha((code or "").strip())):
            await self.q("UPDATE resets SET tries = tries + 1 WHERE email=?", (email,))
            raise AuthError("CODE_INVALID")
        await self.q("DELETE FROM resets WHERE email=?", (email,))
        u = await self.user_by_email(email)
        if not u:
            raise AuthError("CODE_INVALID")
        await self.set_password(u["id"], pw)
        await self.q("UPDATE users SET email_verified=1 WHERE id=?", (u["id"],))  # the code reached their inbox
        await self.end_all_sessions(u["id"])  # sign out everywhere else
        return u

    # -- sync
    async def pull(self, user_id: str, since: int) -> tuple[list[dict], int, bool]:
        """The next page of changes: (items, revision reached, more to come). Wardrobe photos make items very uneven,
        so a page ends at a size as well as at a count; one page always moves on by at least one item."""
        rows = await self.q(f"SELECT rev, LENGTH(v) AS size FROM user_data WHERE user_id=? AND rev>? ORDER BY rev LIMIT {PAGE_ITEMS}",
                            (user_id, since))
        if not rows:
            return [], since, False
        size, n = 0, 0
        for r in rows:
            size += int(r["size"] or 0)
            if n and size > PAGE_CHARS:
                break
            n += 1
        upto = int(rows[n - 1]["rev"])
        page = await self.q("SELECT k, v, mtime FROM user_data WHERE user_id=? AND rev>? AND rev<=? ORDER BY rev",
                            (user_id, since, upto), alone=True)
        items = [{"k": r["k"], "v": json.loads(r["v"]) if r["v"] is not None else None, "mtime": int(r["mtime"])}
                 for r in page]
        return items, upto, n < len(rows) or len(rows) >= PAGE_ITEMS

    async def _room(self, user_id: str, items: list[dict]) -> set[str]:
        """Keys that no longer fit. A full account still takes changes and deletions of what it already has."""
        fresh = [it["k"] for it in items if it.get("v") is not None]
        if not fresh:
            return set()
        count = await self.q("SELECT COUNT(*) AS n FROM user_data WHERE user_id=? AND v IS NOT NULL", (user_id,))
        free = MAX_ITEMS_PER_USER - int(count[0]["n"])
        if len(fresh) <= free:
            return set()
        marks = ",".join("?" * len(fresh))
        have = {r["k"] for r in await self.q(
            f"SELECT k FROM user_data WHERE user_id=? AND v IS NOT NULL AND k IN ({marks})", (user_id, *fresh))}
        new = [k for k in fresh if k not in have]
        return set(new[max(0, free):])

    async def push(self, user_id: str, items: list[dict]) -> int:
        """Store items whose mtime is newer than what we have. Returns how many were stored."""
        refused = await self._room(user_id, items)
        now = time.time_ns() // 1000  # microseconds: revisions are unique and increasing on one server

        async def one(n: int, it: dict) -> bool:
            v = None if it.get("v") is None else json.dumps(it["v"], ensure_ascii=False, separators=(",", ":"))
            if it["k"] in refused or (v is not None and len(v.encode()) > MAX_VALUE):
                return False
            value = "NULL" if v is None else "?"  # D1 takes every parameter as text: a deletion is written out
            rows = await self.q(
                f"INSERT INTO user_data (user_id, k, v, mtime, rev) VALUES (?, ?, {value}, ?, ?) "
                "ON CONFLICT(user_id, k) DO UPDATE SET v=excluded.v, mtime=excluded.mtime, rev=excluded.rev "
                "WHERE excluded.mtime >= user_data.mtime RETURNING rev",
                (user_id, it["k"], *([] if v is None else [v]), int(it["mtime"]), now + n),
            )
            return bool(rows)

        # sent together: one round trip to the database instead of one per item
        stored = sum(await asyncio.gather(*(one(n, it) for n, it in enumerate(items))))
        if refused:
            raise AuthError("SYNC_FULL", 413)
        return stored


# ---------------------------------------------------------------- mail
RESET_TEXT = {
    "tr": ("Sensea şifre sıfırlama kodun", "Şifreni sıfırlamak için bu kodu uygulamaya yaz:",
           "Kod 30 dakika geçerli. Bu isteği sen yapmadıysan bu e-postayı yok sayabilirsin."),
    "en": ("Your Sensea password reset code", "Enter this code in the app to reset your password:",
           "The code is valid for 30 minutes. If you didn't ask for this, you can ignore this email."),
}


async def send_reset_mail(email: str, code: str, locale: str) -> None:
    subject, lead, foot = RESET_TEXT["tr" if locale == "tr" else "en"]
    html = (f"<div style='font-family:system-ui,sans-serif;max-width:480px;margin:auto;padding:24px'>"
            f"<h2 style='margin:0 0 12px'>Sensea</h2><p>{lead}</p>"
            f"<p style='font-size:32px;letter-spacing:8px;font-weight:700;margin:20px 0'>{code}</p>"
            f"<p style='color:#666;font-size:13px'>{foot}</p></div>")
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post("https://api.resend.com/emails", headers={"Authorization": f"Bearer {RESEND_KEY}"},
                             json={"from": MAIL_FROM, "to": [email], "subject": subject, "html": html,
                                   "text": f"{lead} {code}\n\n{foot}"})
        if r.status_code >= 300:
            raise AuthError("EMAIL_FAILED", 502)
    except httpx.HTTPError as e:
        raise AuthError("EMAIL_FAILED", 502) from e


def public_config() -> dict[str, Any]:
    from . import billing
    return {"google": bool(GOOGLE_CLIENT_IDS), "apple": bool(APPLE_CLIENT_IDS), "reset": bool(RESEND_KEY),
            "billing": billing.enabled(),
            "device": blocks.device_on()}  # may the app send its device ID?
