"""Who may open the owner's panel: SENSEA_ADMIN_KEY once, then a signed session cookie.

Everything under /admin/api/ passes `allowed` (main._gate), so an endpoint can't be left open by mistake. A refusal is always
the plain 404 of an address that doesn't exist, whatever the reason.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import time
from collections import deque
from urllib.parse import urlsplit

from fastapi import Request, Response

log = logging.getLogger("sensea")

COOKIE = "s_session"
SESSION_S = 30 * 86400
TRIES, WINDOW_S = 10, 600  # wrong keys per network
SAME_PAGE = "x-requested-by"  # sent by the panel's own code; another website can't add it to a request

_wrong: dict[str, deque[float]] = {}
_ended: dict[str, int] | None = None  # signed-out sessions until they would have run out anyway: id -> end


def _same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8", "replace"), b.encode("utf-8", "replace"))


def _sign(admin_key: str, body: str) -> str:
    """Signed with a key derived from the admin key: a new admin key ends every session."""
    derived = hmac.new(admin_key.encode(), b"panel session v1", hashlib.sha256).digest()
    return hmac.new(derived, body.encode(), hashlib.sha256).hexdigest()


def new_session(admin_key: str) -> str:
    body = f"{int(time.time()) + SESSION_S}.{secrets.token_urlsafe(18)}"
    return f"{body}.{_sign(admin_key, body)}"


def _read(admin_key: str, value: str | None) -> tuple[str, int] | None:
    """(session id, end) of a cookie signed with today's key and not run out."""
    parts = (value or "").split(".")
    if len(parts) != 3 or not _same(_sign(admin_key, f"{parts[0]}.{parts[1]}"), parts[2]):
        return None
    end = int(parts[0])
    return (parts[1], end) if end > time.time() else None


# ---------------------------------------------------------------- wrong keys
def _tries(who: str) -> deque[float]:
    now = time.monotonic()
    for k in [k for k, q in _wrong.items() if not q or now - q[-1] > WINDOW_S]:
        del _wrong[k]
    q = _wrong.get(who, deque())
    while q and now - q[0] > WINDOW_S:
        q.popleft()
    return q


def key_ok(admin_key: str, given: str | None, who: str | None) -> bool:
    """Is it the admin key? After TRIES wrong ones from a network not even the right one is taken, until ten minutes have
    passed. (Networks that can't be told apart share one count; a session that is already open is not affected.)"""
    if not admin_key or not given:
        return False
    who = who or "unknown"
    q = _tries(who)
    if len(q) >= TRIES:
        return False
    if _same(given, admin_key):
        return True
    q.append(time.monotonic())
    _wrong[who] = q
    if len(q) == TRIES:
        log.warning("panel: %d wrong keys from one network, closed to it for a while", TRIES)
    return False


# ---------------------------------------------------------------- sessions
async def _ended_sessions(q) -> dict[str, int]:
    global _ended
    if _ended is None:
        rows = await q("SELECT value FROM settings WHERE key='admin_ended'")
        _ended = {k: int(v) for k, v in json.loads(rows[0]["value"]).items()} if rows else {}
    return _ended


async def session_ok(admin_key: str, request: Request, q) -> bool:
    s = _read(admin_key, request.cookies.get(COOKIE)) if admin_key else None
    return bool(s) and s[0] not in await _ended_sessions(q)


async def end_session(admin_key: str, request: Request, q) -> None:
    """Signing out also ends the session here: a copy of the cookie no longer works."""
    s = _read(admin_key, request.cookies.get(COOKIE))
    if not s:
        return
    ended = await _ended_sessions(q)
    ended[s[0]] = s[1]
    for k in [k for k, end in ended.items() if end < time.time()]:
        del ended[k]
    await q("INSERT INTO settings (key, value) VALUES ('admin_ended', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (json.dumps(ended),))


def from_the_panel(request: Request) -> bool:
    """A change must come from the panel's own page (CSRF): its code adds a header that other sites can't, and the browser
    says where the request started. SameSite=Strict on the cookie is the first lock, this is the second."""
    if request.headers.get(SAME_PAGE) != "panel":
        return False
    origin = request.headers.get("origin")
    if origin:
        return urlsplit(origin).netloc.lower() == request.headers.get("host", "").lower()
    return request.headers.get("sec-fetch-site", "same-origin") == "same-origin"


async def allowed(admin_key: str, request: Request, who: str | None, q) -> bool:
    """The key in a header (scripts), or an open session."""
    given = request.headers.get("x-admin-key")
    if given is not None:
        return key_ok(admin_key, given, who)
    if request.method not in ("GET", "HEAD") and not from_the_panel(request):
        return False
    return await session_ok(admin_key, request, q)


def set_cookie(response: Response, value: str) -> None:
    response.set_cookie(COOKIE, value, max_age=SESSION_S, path="/admin", secure=True, httponly=True, samesite="strict")


def drop_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/admin", secure=True, httponly=True, samesite="strict")


PAGE_HEADERS = {
    "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' https: data:; "
                               "connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
}

# Says nothing about what is behind it. The field has no name and the form posts: without JavaScript nothing is sent, and
# the key can never end up in an address.
LOGIN_PAGE = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light dark"><title>Giriş</title>
<style>:root{--bg:#FCF9F3;--sf:#F5F1E9;--ln:#857F76;--tx:#13110F;--ac:#13110F;--ai:#FCF9F3;--er:#A32A1E}
@media(prefers-color-scheme:dark){:root{--bg:#040810;--sf:#080E18;--ln:#5C6875;--tx:#EDE9E1;--ac:#EDB980;--ai:#201307;--er:#F0958A}}
*{box-sizing:border-box}body{margin:0;min-height:100dvh;display:grid;place-items:center;background:var(--bg);color:var(--tx);
font:16px/1.4 system-ui,-apple-system,sans-serif;padding:20px}form{width:100%;max-width:320px;display:grid;gap:12px}
input,button{height:48px;border-radius:24px;font:inherit;width:100%}input{border:1px solid var(--ln);background:var(--sf);color:var(--tx);padding:0 18px}
button{border:0;background:var(--ac);color:var(--ai);font-weight:600;cursor:pointer}p{margin:0;min-height:22px;color:var(--er)}</style></head>
<body><form id="f" method="post"><label for="key">Anahtar</label><input id="key" type="password" autocomplete="current-password" autofocus>
<button>Aç</button><p id="err" role="alert"></p></form>
<script>const $=i=>document.getElementById(i);$('f').onsubmit=async e=>{e.preventDefault();$('err').textContent='';
const r=await fetch('/admin/api/login',{method:'POST',headers:{'Content-Type':'application/json','X-Requested-By':'panel'},body:JSON.stringify({key:$('key').value.trim()})}).catch(()=>null);
if(r&&r.ok)location.reload();else $('err').textContent=r&&r.status===404?'Olmadı.':'Sunucuya ulaşılamadı. Biraz sonra tekrar dene.'}</script></body></html>"""
