"""What the panel works with besides the lists: the queue of reports, looking up an account, spending and limits, and the
record of what the admin did. `q` is the database (accounts().q).
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from datetime import datetime, timedelta, timezone

from . import d1, invites, points, storage
from .accounts import REVIEW_EMAIL, REVIEW_KEY, TIER_RANK

AUDIT_S = 365 * 86400
LATE_S, SOON_S = 24 * 3600, 20 * 3600  # the terms of use promise a look within 24 hours


def days(n: int) -> list[str]:
    today = datetime.now(timezone.utc).date()
    return [(today - timedelta(days=i)).isoformat() for i in range(n - 1, -1, -1)]


# ---------------------------------------------------------------- what the admin did
async def audit(q, action: str, kind: str = "", target: str = "", detail: str = "") -> None:
    now = int(time.time())
    await asyncio.gather(
        q("INSERT INTO admin_audit (ts, action, kind, target, detail) VALUES (?, ?, ?, ?, ?)", (now, action, kind, target, detail[:120])),
        q("DELETE FROM admin_audit WHERE ts<?", (now - AUDIT_S,)))


async def audit_list(q, limit: int = 100) -> list[dict]:
    rows = await q("SELECT a.ts, a.action, a.kind, a.target, a.detail, u.email AS email FROM admin_audit a "
                   "LEFT JOIN users u ON a.kind='user' AND u.id=a.target ORDER BY a.ts DESC, a.rowid DESC LIMIT ?", (limit,))
    return [{"ts": int(r["ts"]), "action": r["action"], "kind": r["kind"], "detail": r["detail"],
             # an account that was deleted leaves no id behind (Accounts.delete_user)
             "target": (r["email"] or r["target"] or "silinmiş hesap") if r["kind"] == "user" else r["target"]} for r in rows]


# ---------------------------------------------------------------- the queue
def level(since: int, now: int) -> str:
    return "late" if now - since >= LATE_S else "soon" if now - since >= SOON_S else "ok"


async def queue(accounts, discover) -> dict:
    """Reported shares and reported AI content in one list, the longest waiting first."""
    texts, shares = await asyncio.gather(accounts.open_reports(), discover.reported())
    now = int(time.time())
    items = [{"kind": "share", **s} for s in shares] + [{"kind": "report", "since": int(r["created"]), **r} for r in texts]
    for i in items:
        i["level"] = level(i["since"], now)
    items.sort(key=lambda i: (i["since"], i["id"]))
    return {"now": now, "items": items, "waiting": len(items), "late": sum(i["level"] == "late" for i in items)}


# ---------------------------------------------------------------- one account
async def find_users(q, text: str) -> list[dict]:
    """Accounts whose address is, or starts with, the text (the index on email answers both)."""
    text = text.strip().lower()
    if len(text) < 2:
        return []
    rows = await q(f"SELECT id, email, created, blocked, granted_tier, granted_until, stripe_tier, stripe_until, store_tier, store_until, {invites.MONTHS} "
                   "FROM users u WHERE email>=? AND email<? ORDER BY email LIMIT 20", (text, text + "\U0010ffff"))
    return [{"id": r["id"], "email": r["email"], "created": r["created"], "blocked": bool(r["blocked"]),
             "tier": best(r, int(time.time()))[0]} for r in rows]


def _live(tier, until, now: int) -> bool:
    return tier in ("premium", "plus") and (until is None or int(until) > now)


def best(u: dict, now: int, store: str | None = None) -> tuple[str, str | None]:
    """(plan, where it comes from). `store`: what the store says right now, when it was asked."""
    offers = [(store, "store")] if store in ("premium", "plus") else \
        [(u["store_tier"], "store")] if store is None and _live(u.get("store_tier"), u.get("store_until"), now) else []
    offers += [(t, src) for t, until, src in ((u.get("stripe_tier"), u.get("stripe_until"), "web"),
                                              (u.get("granted_tier"), u.get("granted_until"), "gift"),
                                              *((m.tier, m.until, "invite") for m in invites.months(u) if m.started is not None)) if _live(t, until, now)]
    return max(offers, key=lambda o: TIER_RANK[o[0]], default=("free", None))


COUNTERS = (("Kombin", "bugün", "recommend_day"), ("Parça değiştirme", "bugün", "swap_day"), ("Gerçekçi görsel", "bu hafta", "render_week"),
            ("Gerçekçi görsel", "bu dönem", "render_month"), ("Görsel denemesi", "bugün", "render_day"),
            ("Model üzerinde deneme", "bu dönem", "tryon_month"), ("Model üzerinde deneme", "bugün", "tryon_day"),
            ("Ürün fotoğrafı", "bu dönem", "product_month"), ("Ürün fotoğrafı denemesi", "bugün", "product_day"),
            ("Etiketleme", "bu dönem", "tag_month"), ("Arka plan temizleme", "bu dönem", "cutout_month"))


async def user_page(q, usage, uid: str, plan: dict, limits: dict) -> dict | None:
    """Everything the panel shows about one account. The columns are named one by one: password, tokens, network hashes and
    anything the person wrote or photographed are never read here."""
    user, now = f"u:{uid}", int(time.time())
    first = int(datetime.fromisoformat(days(30)[0]).replace(tzinfo=timezone.utc).timestamp())
    kinds = [c for c in COUNTERS if limits.get(c[2])]
    who, acts, nets, shares, got, sent, ban, credits, extra, held, *used = await asyncio.gather(
        q("SELECT id, email, created, providers, blocked, name_hidden, seen_day, granted_tier, granted_until, ref_rewards, blocked_at, block_reason FROM users WHERE id=?", (uid,)),
        q("SELECT date(ts, 'unixepoch') AS day, kind, COUNT(*) AS n, MAX(ts) AS last FROM activity WHERE user=? AND ts>=? "
          "GROUP BY day, kind", (user, first)),
        q("SELECT COUNT(DISTINCT ip) AS n FROM activity WHERE user=? AND ts>=? AND ip<>''", (user, first)),
        q("SELECT status, COUNT(*) AS n FROM discover_shares WHERE user_id=? GROUP BY status", (uid,)),
        q("SELECT COUNT(*) AS n FROM share_reports r JOIN discover_shares s ON s.id=r.share_id WHERE s.user_id=?", (uid,)),
        q("SELECT (SELECT COUNT(*) FROM reports WHERE user_id=?) AS texts, (SELECT COUNT(*) FROM share_reports WHERE user_id=?) AS shares",
          (uid, uid)),
        q("SELECT 1 AS n FROM share_bans WHERE user_id=?", (uid,)),
        usage.credits(user), invites.images_left(q, uid), points.balance(q, uid), *(usage.used(user, k) for *_, k in kinds))
    if not who:
        return None
    u, line, by_kind = who[0], {d: 0 for d in days(30)}, {}
    for r in acts:
        if r["day"] in line:
            line[r["day"]] += int(r["n"])
        k = by_kind.setdefault(r["kind"], {"n": 0, "last": 0})
        k["n"], k["last"] = k["n"] + int(r["n"]), max(k["last"], int(r["last"]))
    count = {r["status"]: int(r["n"]) for r in shares}
    return {"id": u["id"], "email": u["email"], "created": u["created"], "blocked": bool(u["blocked"]), "banned": bool(ban),
            "blocked_at": u["blocked_at"], "block_reason": u["block_reason"] or "",
            "name_hidden": bool(u["name_hidden"]),
            "providers": [p for p in (u["providers"] or "").split(",") if p], "seen_day": u["seen_day"], "plan": plan,
            "granted": {"tier": u["granted_tier"], "until": u["granted_until"], "invites": bool(u["ref_rewards"])} if u["granted_tier"] else None,
            "counters": [{"label": a, "period": b, "used": n, "limit": limits[k]} for (a, b, k), n in zip(kinds, used)],
            "credits": credits, "extra_images": extra, "points": held._asdict(), "activity": {"days": [{"day": d, "n": n} for d, n in line.items()], "networks": int(nets[0]["n"]),
                                             "kinds": [{"kind": k, **v} for k, v in sorted(by_kind.items(), key=lambda x: -x[1]["n"])]},
            "shares": {"live": count.get("live", 0), "pending": count.get("pending", 0), "removed": count.get("removed", 0)},
            "reports": {"sent": int(sent[0]["texts"]) + int(sent[0]["shares"]), "received": int(got[0]["n"])}}


async def review_accounts(q) -> set[str]:
    rows, named = await asyncio.gather(q("SELECT key FROM settings WHERE key>=? AND key<?", (REVIEW_KEY, REVIEW_KEY + "\U0010ffff")),
                                       q("SELECT id FROM users WHERE email=?", (REVIEW_EMAIL,)))
    return {r["key"][len(REVIEW_KEY):] for r in rows} | {r["id"] for r in named}


async def linked(q, uid: str) -> dict:
    """Accounts that signed in on the same device, and accounts that came over the same network, with the devices of a blocked
    account. The owner decides; nothing here blocks anyone by itself."""
    me = f"u:{uid}"
    mine = ("(SELECT device FROM activity WHERE user=? AND device IS NOT NULL UNION SELECT hash FROM block_traces WHERE who=? AND kind='device')")
    device, traced, network, devices, review = await asyncio.gather(
        q(f"SELECT user, MAX(ts) AS last FROM activity WHERE device IN {mine} AND user<>? AND user LIKE 'u:%' GROUP BY user ORDER BY last DESC LIMIT 50",
          (me, uid, me)),
        q(f"SELECT who, MAX(created) AS last FROM block_traces WHERE kind='device' AND hash IN {mine} AND who<>? AND who LIKE 'u_%' GROUP BY who LIMIT 50",
          (me, uid, uid)),
        q("SELECT user, MAX(ts) AS last FROM activity WHERE ip<>'' AND ip IN (SELECT DISTINCT ip FROM activity WHERE user=?) AND user<>? "
          "AND user LIKE 'u:%' GROUP BY user ORDER BY last DESC LIMIT 50", (me, me)),
        q("SELECT hash, created, expires, lifted FROM block_traces WHERE who=? AND kind='device' AND expires>? ORDER BY hash", (uid, int(time.time()))),
        review_accounts(q))
    same = {r["who"]: int(r["last"]) for r in traced} | {r["user"][2:]: int(r["last"]) for r in device}
    near = {r["user"][2:]: int(r["last"]) for r in network if r["user"][2:] not in same}
    ids = [*same, *near]
    who: dict[str, dict] = {}
    for i in range(0, len(ids), 50):
        part = ids[i:i + 50]
        for r in await q(f"SELECT id, email, created, blocked FROM users WHERE id IN ({','.join('?' * len(part))})", part):
            who[r["id"]] = r

    def rows(group: dict[str, int]) -> list[dict]:
        return [{"id": i, "email": who[i]["email"] or i, "created": who[i]["created"], "blocked": bool(who[i]["blocked"]),
                 "review": i in review, "last": last} for i, last in sorted(group.items(), key=lambda x: -x[1]) if i in who]
    return {"linked": {"device": rows(same), "network": rows(near)},
            "devices": [{"id": d["hash"], "since": int(d["created"]), "until": int(d["expires"]), "free": bool(d["lifted"])} for d in devices]}


async def set_plan(q, uid: str, tier: str | None, for_days: int | None) -> bool:
    """Gives a plan by hand, or takes a given or earned one back. A store subscription is out of reach from here."""
    until = int(time.time()) + for_days * 86400 if tier and for_days else None
    return bool(await q("UPDATE users SET granted_tier=?, granted_until=? WHERE id=? RETURNING id", (tier, until, uid)))


# ---------------------------------------------------------------- spending
USD_TRY = float(os.getenv("SENSEA_USD_TRY") or "51.3")
BASE_RATE = 51.3  # the prices below were written down at this rate; most bills come in dollars
# TL each, from the cost table in CLAUDE.md (the middle of a range). A try that failed is billed as well.
COST = {
    "srv_recommend": ("Kombin", 0.10), "srv_trial": ("Misafir denemesi", 0.10), "srv_swap": ("Parça değiştirme", 0.02),
    "srv_render_full": ("Gerçekçi görsel", 1.5), "srv_render_part": ("Gerçekçi görsel (parça değişince)", 1.5),
    "srv_render_redraw": ("Gerçekçi görsel (yeniden çizim)", 3.3),
    "srv_piece_redraw": ("Parça fotoğrafı yeniden çizim", 0.43),
    "product_cheap": ("Ürün fotoğrafı", 0.7), "product_fallback": ("Ürün fotoğrafı (yedek model)", 1.8),
    "product_failed": ("Ürün fotoğrafı (başarısız)", 2.8),
    "tryon_done": ("Model üzerinde dene", 1.5), "tryon_redrawn": ("Model üzerinde dene (yeniden çizim)", 3.75),
    "tryon_failed": ("Model üzerinde dene (başarısız)", 3.75),
    # not in the table, from list prices: about 3,000 tokens in and 300 out; BiRefNet $0.003
    "srv_tag": ("Etiketleme", 0.03), "srv_cutout": ("Arka plan temizleme", 0.15),
}


def costs(events: list[dict], rate: float | None = None) -> dict:
    """events: [{day, name, n}] of the last 30 days."""
    rate = (USD_TRY if rate is None else rate) / BASE_RATE
    line = days(30)
    week, per_day = set(line[-7:]), {d: 0.0 for d in line}
    n7, n30 = {k: 0 for k in COST}, {k: 0 for k in COST}
    for e in events:
        if e["name"] in COST and e["day"] in per_day:
            n = int(e["n"])
            per_day[e["day"]] += n * COST[e["name"]][1] * rate
            n30[e["name"]] += n
            n7[e["name"]] += n if e["day"] in week else 0
    items = [{"key": k, "label": label, "unit": round(tl * rate, 3), "n7": n7[k], "n30": n30[k], "tl7": round(n7[k] * tl * rate, 2),
              "tl30": round(n30[k] * tl * rate, 2)} for k, (label, tl) in COST.items()]
    return {"estimate": True, "rate": round(rate * BASE_RATE, 4), "days": [{"day": d, "tl": round(v, 2)} for d, v in per_day.items()],
            "today": round(per_day[line[-1]], 2), "week": round(sum(per_day[d] for d in week), 2), "month": round(sum(per_day.values()), 2),
            "items": sorted(items, key=lambda i: -i["tl30"])}


# A drawing with the comparison that follows it; the stronger model makes the second one (the parts of the two prices above).
DRAWING = {"draw": 1.5, "redraw": 3.3, "fallback": 3.3}


async def image_cost(q) -> dict:
    """What a finished image really costs on average over 30 days: every drawing that was paid for, those of failed images
    too, over the images that came out. Realistic images and the try-on together, as both cost one point. None: no image yet."""
    rows = {r["name"][4:]: int(r["n"]) for r in await q("SELECT name, SUM(n) AS n FROM events WHERE day>=? AND name IN "
                                                       "('img_draw', 'img_redraw', 'img_fallback', 'img_done', 'img_failed') GROUP BY name", (days(30)[0],))}
    n = {k: rows.get(k, 0) for k in (*DRAWING, "done", "failed")}
    paid = sum(n[k] * tl for k, tl in DRAWING.items()) * USD_TRY / BASE_RATE
    return {**n, "average": round(paid / n["done"], 2) if n["done"] else None}


# ---------------------------------------------------------------- limits
_last_known: dict[str, int] = {}  # for the hours in which the database answers nothing


async def limits(usage, free_budget: int, trial_budget: int) -> list[dict]:
    """How much of each daily limit is used. Never raises: once the database's own limit is reached every query fails, and
    that is exactly when this must still answer."""
    day, db = d1._today(), usage._d1
    try:
        rows, free, trial = await asyncio.gather(
            usage._q("SELECT name, SUM(n) AS n FROM events WHERE day=? AND name IN ('d1_read', 'd1_write') GROUP BY name", (day,)),
            usage.used("all", "free_render_day"), usage.used("all", "trial_budget_day"))
        saved = {r["name"]: int(r["n"]) for r in rows}
        _last_known.clear()
        _last_known.update({f"{day}:read": saved.get("d1_read", 0), f"{day}:write": saved.get("d1_write", 0),
                            f"{day}:free": free, f"{day}:trial": trial})
    except Exception:
        pass
    out = []
    for key, label, limit in (("d1_write", "Veritabanı yazma", d1.DAY_LIMIT["write"]), ("d1_read", "Veritabanı okuma", d1.DAY_LIMIT["read"]),
                              ("free_renders", "Ücretsiz görsel bütçesi", free_budget), ("trials", "Misafir deneme bütçesi", trial_budget)):
        what = {"d1_write": "write", "d1_read": "read", "free_renders": "free", "trials": "trial"}[key]
        used = _last_known.get(f"{day}:{what}", 0)
        if key.startswith("d1_"):
            used += db.rows.get((day, what), 0)  # counted, not written yet
            if db.used_up.get(what) == day:
                used = max(used, limit)
        out.append({"key": key, "label": label, "used": used, "limit": limit, "pct": round(100 * used / limit, 1) if limit else 0,
                    "d1": key.startswith("d1_"), "level": "full" if limit and used >= limit else "warn" if limit and used >= 0.8 * limit else "ok"})
    return out


STORE_WARN = 70  # percent: early, because making room takes longer than waiting for midnight
_stored: dict = {}  # {"bytes", "at"}: how full the picture storage was when last asked


async def measure_storage(q, store, every_s: int) -> None:
    """Listing the whole bucket takes a request for every 1,000 pictures, so it is done a few times a day and remembered."""
    if store is None:
        return
    if not _stored:
        rows = await q("SELECT value FROM settings WHERE key='storage_used'")
        _stored.update(json.loads(rows[0]["value"]) if rows else {})
    now = int(time.time())
    if now - _stored.get("at", 0) < every_s:
        return
    _stored.update(bytes=await store.used(), at=now)
    await q("INSERT INTO settings (key, value) VALUES ('storage_used', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (json.dumps(_stored),))


def storage_limits(usage) -> list[dict]:
    """How full the database and the picture storage are, in MB. `used` is None while it isn't known. Needs no query."""
    size = usage._d1.size if usage.d1 else os.path.getsize(usage.path)
    out = []
    for key, label, used, limit in (("d1_size", "Veritabanı (D1) doluluğu", size, d1.SIZE_LIMIT),
                                    ("r2_size", "Görsel deposu (R2) doluluğu", _stored.get("bytes"), storage.FREE_BYTES)):
        pct = round(100 * (used or 0) / limit, 1)
        out.append({"key": key, "label": label, "used": None if used is None else round(used / 1e6, 1), "limit": limit // 1_000_000, "pct": pct,
                    "level": "full" if pct >= 100 else "warn" if pct >= STORE_WARN else "ok"})
    return out


# ---------------------------------------------------------------- numbers
async def plans(q) -> dict:
    """Who pays, who is trying, who was given a plan. For statistics only; what an account may do is best_tier's business."""
    now = int(time.time())
    rows, skip = await asyncio.gather(
        q(f"SELECT id, email, store_tier, store_until, store_trial, stripe_tier, stripe_until, granted_tier, granted_until, {invites.MONTHS} FROM users u "
          "WHERE store_tier IS NOT NULL OR stripe_tier IS NOT NULL OR granted_tier IS NOT NULL OR id IN (SELECT user FROM invite_rewards WHERE until>unixepoch())"),
        review_accounts(q))
    out = {k: {"premium": 0, "plus": 0} for k in ("paid", "trial", "gift")}
    for u in rows:
        if u["id"] in skip:
            continue
        bought = [(t, trial) for t, until, trial in ((u["store_tier"], u["store_until"], u["store_trial"]),
                                                     (u["stripe_tier"], u["stripe_until"], None)) if _live(t, until, now)]
        if bought:
            tier, trial = max(bought, key=lambda b: TIER_RANK[b[0]])
            out["trial" if trial and int(trial) else "paid"][tier] += 1
        elif (free := best({**u, "stripe_tier": None}, now, "free")[0]) != "free":
            out["gift"][free] += 1
    return out


AGES = ("15-17", "18-24", "25-34", "35-44", "45+")  # the same as in the app (types.ts)


async def people(q) -> dict:
    """Totals only: how many accounts chose which age range (optional, in their profile) and which clothing section."""
    def by(field):
        return q(f"SELECT json_extract(d.v, '$.{field}') AS x, COUNT(*) AS n FROM users u "
                 "LEFT JOIN user_data d ON d.user_id=u.id AND d.k='profile' GROUP BY x")
    ages, fits = await asyncio.gather(by("age"), by("fit"))
    n, f = {r["x"]: int(r["n"]) for r in ages}, {r["x"]: int(r["n"]) for r in fits}
    answered = sum(n.get(k, 0) for k in AGES)
    return {"ages": {"answered": answered, "none": sum(n.values()) - answered,
                     "rows": [{"label": k.replace("-", "–"), "n": n.get(k, 0), "pct": round(100 * n.get(k, 0) / answered) if answered else 0} for k in AGES]},
            "sections": {"womenswear": f.get("womenswear", 0), "menswear": f.get("menswear", 0),
                         "none": sum(c for k, c in f.items() if k not in ("womenswear", "menswear"))}}


FUNNELS = {
    "guest": (("trial_outfit", "Misafir kombini"), ("trial_signup", "Hesap açtı")),
    "offer": (("trial_offer_view", "Teklifi gördü"), ("trial_offer_select", "Denemeyi seçti"), ("trial_purchase_start", "Mağazayı açtı"),
              ("trial_purchase_done", "Denemeyi başlattı"), ("trial_converted", "Ücretliye geçti")),
}
FEATURES = (("Gerçekçi görsel", ("srv_render_full", "srv_render_part")), ("Gardıropla kombin", ("srv_recommend_wardrobe",)), ("Duygusuz kombin", ("srv_recommend_plain",)),
            ("Gardıroba parça", ("wardrobe_add",)), ("Model üzerinde dene", ("tryon_done", "tryon_redrawn")),
            ("İçinde / dışında değişikliği", ("tryon_tuck_change",)), ("Keşfet paylaşımı", ("share_done",)))


def numbers(events: list[dict]) -> dict:
    """The 30-day totals the panel draws. events: [{day, name, n}]."""
    total: dict[str, int] = {}
    active = {d: 0 for d in days(30)}
    for e in events:
        total[e["name"]] = total.get(e["name"], 0) + int(e["n"])
        if e["name"] == "active_user" and e["day"] in active:
            active[e["day"]] += int(e["n"])
    return {"active": active, "funnels": {k: [{"label": label, "n": total.get(name, 0)} for name, label in steps] for k, steps in FUNNELS.items()},
            "refused_signups": total.get("signup_refused", 0),
            "features": [{"label": label, "n": sum(total.get(x, 0) for x in names)} for label, names in FEATURES]}


def plan_of(u: dict, store, now: int) -> dict:
    """The plan the app works with, and why (`store`: entitlements.StorePlan, asked just now)."""
    tier, source = best(u, now, store.tier if store.known or store.tier != "free" else None)
    until = {"store": store.until.timestamp() if store.until else u.get("store_until"), "web": u.get("stripe_until"),
             "gift": u.get("granted_until"), "invite": next((m.until for m in invites.months(u) if m.started is not None and m.tier == tier), None)}.get(source or "")
    return {"tier": tier, "source": source, "until": int(until) if until else None, "trial": bool(source == "store" and store.trial),
            "test": bool(source == "store" and not store.counts)}

