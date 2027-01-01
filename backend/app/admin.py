"""The numbers and the security view of the owner's panel, and the public vote page (/s/<id>).

The panel's page is admin_page.py, its endpoints admin_api.py, the sign-in admin_auth.py.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone

from . import admin_ops, entitlements, invites


def _mask(email: str | None) -> str:
    if not email or "@" not in email:
        return "—"
    name, dom = email.split("@", 1)
    return f"{name[:2]}…@{dom}"


HIDDEN_EVENTS = ("d1_read", "d1_write", "active_user", "srv_", "img_")  # shown elsewhere on the panel, or counted twice


async def stats(q) -> dict:
    """q: async (sql, params) -> rows. Works on SQLite and D1. Reads the daily counters (`events`) and one row per account,
    never the usage or activity tables: those grow with every tap."""
    now = int(time.time())
    line = admin_ops.days(30)
    start = int(datetime.fromisoformat(line[0]).replace(tzinfo=timezone.utc).timestamp())
    users, new, seen, ref, top, events, plans, people = await asyncio.gather(
        q("SELECT COUNT(*) AS n FROM users", ()),
        q("SELECT date(created, 'unixepoch') AS day, COUNT(*) AS n FROM users WHERE created >= ? GROUP BY day", (start,)),
        q("SELECT SUM(seen_day >= ?) AS wau, SUM(seen_day >= ?) AS mau, SUM(seen_day >= ? AND seen_day > date(created, 'unixepoch')) AS back "
          "FROM users", (line[-7], line[0], line[0])),
        invites.panel(q, admin_ops.COST["srv_render_full"][1] * admin_ops.USD_TRY / admin_ops.BASE_RATE,
                      {t: entitlements.LIMITS[t]["render_month"] for t in invites.GOALS}),
        q("SELECT r.inviter AS id, u.email AS email, COUNT(*) AS n, SUM(r.qualified) AS qn FROM referrals r "
          "JOIN users u ON u.id = r.inviter GROUP BY r.inviter ORDER BY qn DESC, n DESC LIMIT 5", ()),
        q("SELECT day, name, SUM(n) AS n FROM events WHERE day >= ? GROUP BY day, name", (line[0],)),
        admin_ops.plans(q), admin_ops.people(q))
    signups = {d: 0 for d in line} | {r["day"]: int(r["n"]) for r in new if r["day"] in line}
    outfits, week, prod = {d: 0 for d in line}, {}, {}
    for e in events:
        n, name = int(e["n"]), e["name"]
        if name == "srv_recommend" and e["day"] in outfits:
            outfits[e["day"]] += n
        if name in ("product_cheap", "product_fallback", "product_failed"):
            prod[name] = prod.get(name, 0) + n
        if e["day"] >= line[-7] and not name.startswith(HIDDEN_EVENTS):
            week[name] = week.get(name, 0) + n
    more = admin_ops.numbers(events)
    active, today = more.pop("active"), line[-1]
    return {
        "generated": now,
        "users": int(users[0]["n"]),
        "new_7d": sum(signups[d] for d in line[-7:]),
        "new_30d": sum(signups.values()),
        "dau": active[today],
        "wau": int(seen[0]["wau"] or 0),
        "mau": int(seen[0]["mau"] or 0),
        "returning_30d": int(seen[0]["back"] or 0),  # used the app again on a day after signing up
        "outfits_today": outfits[today],
        "outfits_30d": sum(outfits.values()),
        "series": [{"day": d, "signups": signups[d], "active": active[d], "outfits": outfits[d]} for d in line],
        "plans": plans,
        **people,
        **more,
        "costs": admin_ops.costs(events),
        "invites": {**ref, "top": [{"who": _mask(r["email"]), "invited": int(r["n"]), "qualified": int(r["qn"] or 0)} for r in top]},
        "events_7d": [{"name": k, "n": n} for k, n in sorted(week.items(), key=lambda x: -x[1])],
        "products_30d": {k: prod.get(f"product_{k}", 0) for k in ("cheap", "fallback", "failed")},
    }


TZ_OFFSET = 3 * 3600  # panel shows Istanbul time
KINDS = ("recommend", "swap", "render", "tag", "signup", "login")


async def activity(q, free_budget: int) -> dict:
    """Security view: who did how much, when, from how many networks; with simple bot signals."""
    now = int(time.time())
    day_ago, week_ago = now - 86400, now - 7 * 86400
    rows = await q("SELECT ts, user, kind, ip FROM activity WHERE ts >= ?", (week_ago,))
    per: dict[str, dict] = {}
    hours = [0] * 24
    ip_users: dict[str, set] = {}
    for r in rows:
        u, ts, kind, ip = r["user"], int(r["ts"]), r["kind"], r["ip"] or ""
        p = per.setdefault(u, {"d1": {k: 0 for k in KINDS}, "d7": 0, "last": 0, "first": ts, "ips": set(),
                               "hourly": {}})
        p["d7"] += 1
        p["last"] = max(p["last"], ts)
        p["first"] = min(p["first"], ts)
        if ip:
            p["ips"].add(ip)
            ip_users.setdefault(ip, set()).add(u)
        if ts >= day_ago:
            p["d1"][kind] = p["d1"].get(kind, 0) + 1
            h = ts // 3600
            p["hourly"][h] = p["hourly"].get(h, 0) + 1
        if kind in ("recommend", "swap", "render"):
            hours[((ts + TZ_OFFSET) // 3600) % 24] += 1

    ids = [u[2:] for u in per if u.startswith("u:")]
    info: dict[str, dict] = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        for r in await q(f"SELECT id, email, created, blocked, granted_tier, stripe_tier FROM users WHERE id IN "
                         f"({','.join('?' * len(chunk))})", tuple(chunk)):
            info[r["id"]] = r

    shared = {ip: us for ip, us in ip_users.items() if len(us) >= 3}
    users = []
    for u, p in per.items():
        d1 = p["d1"]
        total1 = sum(d1.values())
        peak = max(p["hourly"].values(), default=0)
        acct = info.get(u[2:], {}) if u.startswith("u:") else {}
        flags = []
        if peak >= 20:
            flags.append(f"1 saatte {peak} işlem")
        if d1.get("recommend", 0) + d1.get("swap", 0) >= 60:
            flags.append("günlük işlem çok yüksek")
        if len(p["ips"]) >= 6:
            flags.append(f"{len(p['ips'])} farklı ağ")
        if any(u in us for us in shared.values()):
            flags.append("ağını 3+ hesap paylaşıyor")
        users.append({
            "id": u[2:] if u.startswith("u:") else u, "email": acct.get("email") or u,
            "created": acct.get("created"), "blocked": bool(acct.get("blocked")),
            "today": d1, "total_24h": total1, "total_7d": p["d7"], "peak_hour": peak,
            "networks": len(p["ips"]), "last": p["last"], "flags": flags,
        })
    users.sort(key=lambda x: (len(x["flags"]) > 0, x["total_24h"], x["total_7d"]), reverse=True)

    budget_used = await q("SELECT n FROM usage WHERE user='all' AND kind='free_render_day' AND period=?",
                          (datetime.now(timezone.utc).strftime("%Y-%m-%d"),))
    blocked = await q("SELECT id, email FROM users WHERE blocked=1", ())
    # a blocked account makes no requests, so it would drop off the list and could never be unblocked: always show it
    shown, top = {u["id"]: u for u in users}, users[:60]
    listed = {u["id"] for u in top}
    top += [shown.get(b["id"]) or {
        "id": b["id"], "email": b["email"] or b["id"], "created": None, "blocked": True,
        "today": {k: 0 for k in KINDS}, "total_24h": 0, "total_7d": 0, "peak_hour": 0, "networks": 0, "last": None,
        "flags": []} for b in blocked if b["id"] not in listed]
    return {
        "generated": now, "users": top, "hours": hours,
        "shared_networks": [{"net": ip[:8], "accounts": len(us)} for ip, us in
                            sorted(shared.items(), key=lambda kv: -len(kv[1]))[:10]],
        "free_renders_today": int(budget_used[0]["n"]) if budget_used else 0, "free_budget": free_budget,
        "blocked": [{"id": b["id"], "email": b["email"]} for b in blocked],
    }


# ---------------------------------------------------------------- public "ask friends" page
SHARE_TEXT = {
    "tr": {"ask": "{name} bugün {emotion} hissediyor ve bu kombini düşünüyor. Sence nasıl?",
           "ask_anon": "Bugünün ruh hali: {emotion}. Bu kombin sence nasıl?",
           "ask_plain": "{name} bu kombini düşünüyor. Sence nasıl?", "ask_plain_anon": "Bu kombin sence nasıl?",
           "up": "Giysin", "down": "Bence olmamış", "thanks": "Oyun iletildi, teşekkürler!",
           "votes": "{n} oy", "cta": "Sen de hislerine göre kombin al.", "cta_btn": "Sen de dene",
           "pieces": "Parçalar", "total": "Toplam {n} oy",
           "gone": "Bu kombin artık oylamada değil.", "mood": "Bugünün ruh hali", "og_title": "Bu kombin sence nasıl?", "gone_hint": "Paylaşılan kombinler 30 gün sonra kaldırılır.",
           "report": "Bu sayfayı bildir", "report_subject": "Oylama sayfası bildirimi"},
    "en": {"ask": "{name} is feeling {emotion} today and thinking about this outfit. What do you think?",
           "ask_anon": "Today's mood: {emotion}. What do you think of this outfit?",
           "ask_plain": "{name} is thinking about this outfit. What do you think?", "ask_plain_anon": "What do you think of this outfit?",
           "up": "Wear it", "down": "Not this one", "thanks": "Vote sent, thank you!",
           "votes": "{n} votes", "vote1": "1 vote", "cta": "Get outfits for how you feel.", "cta_btn": "Try it yourself",
           "pieces": "Pieces", "total": "{n} votes in total", "total1": "1 vote in total",
           "gone": "This outfit is no longer up for votes.", "mood": "Today's mood", "og_title": "What do you think of this outfit?", "gone_hint": "Shared outfits are removed after 30 days.",
           "report": "Report this page", "report_subject": "Vote page report"},
}


def _readable(hex_: str) -> str:
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "#141414" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 else "#FFFFFF"


# Served from here (main.font): fetching it from a font service would hand every voter's address to that company.
_FONT = "".join(
    f"@font-face{{font-family:Geist;font-weight:100 900;font-display:swap;src:url(/fonts/{name}.woff2) format('woff2');unicode-range:{letters}}}"
    for name, letters in (("geist-latin", "U+20-FF,U+131,U+152-153,U+2BC,U+2C6,U+2DA,U+2DC,U+2000-206F,U+20AC,U+2122"),
                          ("geist-latin-ext", "U+100-130,U+132-151,U+154-2BB,U+20BA")))

# The vote page (/s/<id>) follows the app: warm paper / near-black, Geist, 16px cards, 12px buttons, light and dark.
_SHARE_CSS = (
    ':root{--bg:#F5F2ED;--s:#FBFAF7;--sh:#ECE8E1;--l:#E2DDD4;--t:#141414;--d:#57534D;--b:#1A1A1A;--ob:#FFF;--board:#EFEBE4}'
    '@media(prefers-color-scheme:dark){:root{--bg:#111;--s:#1A1A1A;--sh:#262626;--l:#2E2E2E;--t:#F3F1EC;--d:#B1ADA6;'
    '--b:#F3F1EC;--ob:#111;--board:#1C1C1C}}'
    '*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}'
    'body{margin:0;background:var(--bg);color:var(--t);font-family:Geist,system-ui,sans-serif;font-size:16px;line-height:22px;'
    'min-height:100dvh;display:flex;justify-content:center;'
    'padding:max(16px,env(safe-area-inset-top)) 20px max(32px,env(safe-area-inset-bottom))}'
    'main{width:100%;max-width:440px}'
    '.brand{font-weight:600;font-size:17px;letter-spacing:-.2px;text-align:center;margin:4px 0 16px}'
    '.photo{display:block;width:100%;aspect-ratio:3/4;object-fit:cover;border-radius:16px;background:var(--board)}'
    '.tag{display:flex;align-items:center;gap:8px;margin-top:14px;font-size:14px;line-height:19px;color:var(--d)}'
    '.tag b{width:10px;height:10px;border-radius:5px;display:inline-block;flex:none}'
    'h1{font-size:26px;line-height:32px;letter-spacing:-.6px;margin:4px 0 0}'
    '.look{border-radius:16px;overflow:hidden;background:var(--board);border:1px solid var(--l)}'
    '.look .mood{padding:16px 18px}.look .stripes{display:flex;height:220px}.look .stripes i{flex:1;display:block}'
    '.mood small{font:600 12px/16px Geist,system-ui;letter-spacing:.08em;text-transform:uppercase;opacity:.75}'
    '.mood strong{display:block;font-size:26px;line-height:32px;letter-spacing:-.6px;margin-top:2px}'
    'h3{font-size:17px;line-height:22px;margin:24px 0 10px;letter-spacing:-.1px}'
    '.rail{display:flex;gap:10px;overflow-x:auto;scroll-snap-type:x mandatory;margin:0 -20px;padding:0 20px 4px;scroll-padding:0 20px;'
    'scrollbar-width:none;-webkit-overflow-scrolling:touch}.rail::-webkit-scrollbar{display:none}'
    '.pc{flex:none;width:128px;scroll-snap-align:start;background:var(--s);border:1px solid var(--l);border-radius:16px;padding:10px}'
    '.pc i{display:block;height:84px;border-radius:10px;border:1px solid rgba(128,128,128,.25)}'
    '.pc span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;'
    'font:500 14px/19px Geist,system-ui;margin-top:8px}'
    'p.q{color:var(--d);margin:22px 0 14px}'
    '.btns{display:grid;grid-template-columns:1fr 1fr;gap:10px}'
    'button,a.btn{font:600 16px/20px Geist,system-ui;border-radius:12px;min-height:64px;padding:10px 8px;border:1px solid var(--l);'
    'background:var(--s);color:var(--t);cursor:pointer;text-align:center;text-decoration:none;display:flex;align-items:center;'
    'justify-content:center;gap:6px;-webkit-tap-highlight-color:transparent;transition:transform .12s}'
    'button:active,a.btn:active{transform:scale(.98)}button:disabled{opacity:.5}'
    'button.up,a.btn{background:var(--b);color:var(--ob);border-color:var(--b)}button .e{font-size:20px;flex:none}'
    '.res{display:none}.res.on{display:block;animation:in .35s ease-out}'
    '@keyframes in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}'
    '.thanks{display:flex;align-items:center;gap:10px;font-weight:600;font-size:17px;line-height:22px;margin:22px 0 6px}'
    '.thanks i{width:28px;height:28px;border-radius:14px;background:var(--b);color:var(--ob);display:grid;place-items:center;'
    'font-style:normal;font-size:15px;flex:none}'
    '.vr{margin-top:14px}.vh{display:flex;justify-content:space-between;align-items:baseline;gap:12px}'
    '.vh b{font-weight:600}.vh span{color:var(--d);font-size:14px;white-space:nowrap}'
    '.tr{height:12px;border-radius:6px;background:var(--sh);overflow:hidden;margin-top:6px}'
    '.tr i{display:block;height:100%;width:0;border-radius:6px;transition:width .9s cubic-bezier(.2,.8,.2,1)}'
    '.vr.up .tr i{background:var(--b)}.vr.down .tr i{background:var(--d);opacity:.55}'
    '.tot{color:var(--d);font-size:14px;line-height:19px;margin-top:12px}'
    '.cta{margin-top:28px;padding:20px;border-radius:16px;background:var(--s);border:1px solid var(--l);text-align:center}'
    '.rep{display:block;margin:20px auto 0;padding:12px;text-align:center;color:var(--d);font-size:13px}'
    '.cta p{color:var(--d);margin:0 0 14px}'
    '@media(prefers-reduced-motion:reduce){.tr i{transition:none}.res.on{animation:none}}'
)

_SHARE_JS = """
const $=id=>document.getElementById(id);
function line(n,p){return PCT.replace("{p}",p)+" · "+(n===1?VOTE1:VOTES).replace("{n}",n)}
function show(r,voted){$("ask").style.display="none";$("res").classList.add("on");$("th").style.display=voted?"flex":"none";
const n=r.up+r.down,pu=n?Math.round(r.up*100/n):0,pd=n?100-pu:0;
$("pu").textContent=line(r.up,pu);$("pd").textContent=line(r.down,pd);$("tot").textContent=(n===1?TOTAL1:TOTAL).replace("{n}",n);
requestAnimationFrame(()=>requestAnimationFrame(()=>{$("bu").style.width=pu+"%";$("bd").style.width=pd+"%";}));}
async function vote(v,b){b.disabled=true;try{const r=await fetch("/s/"+SID+"/vote",{method:"POST",
headers:{"Content-Type":"application/json"},body:JSON.stringify({v})});const j=await r.json();
try{localStorage.setItem(KEY,"1")}catch(e){}show(j,true);}catch(e){b.disabled=false}}
try{if(localStorage.getItem(KEY))fetch("/v1/share/"+SID).then(r=>r.json()).then(j=>show(j,false))}catch(e){}
"""


def share_page(sh: dict | None, web_url: str, api_url: str = '', expired: bool = True) -> str:
    import json
    from html import escape as e
    from urllib.parse import quote

    from . import legal
    loc = (sh or {}).get("locale", "tr") if (sh or {}).get("locale") in SHARE_TEXT else "tr"
    t = SHARE_TEXT[loc]
    head = ('<!doctype html><html lang="LANG"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="color-scheme" content="light dark">'
            '<title>Sensea</title><meta name="robots" content="noindex">OGTAGS'
            '<style>' + _FONT + _SHARE_CSS + '</style></head><body><main><div class="brand">Sensea</div>').replace("LANG", loc)
    og = ""
    emotion = (sh or {}).get("emotion", "")  # empty: made without a feeling, so the page speaks of none
    anon = t["ask_anon"].format(emotion=emotion.lower()) if emotion else t["ask_plain_anon"]
    if sh:
        og = (f'<meta property="og:title" content="{e(t["og_title"])}">'
              f'<meta property="og:description" content="{e(anon)}">')
        if sh.get("image"):
            og += (f'<meta property="og:image" content="{e(api_url)}/s/{e(sh["id"])}/img.jpg">'
                   '<meta property="og:image:width" content="720"><meta property="og:image:height" content="960">'
                   '<meta name="twitter:card" content="summary_large_image">')
    head = head.replace("OGTAGS", og)
    if not sh:
        hint = f'<p style="margin:6px 0 0">{e(t["gone_hint"])}</p>' if expired else ""  # its days aren't over: say nothing untrue
        return head + (f'<div class="cta" style="text-align:left"><b>{e(t["gone"])}</b>{hint}</div><div class="cta"><a class="btn" href="{e(web_url)}">'
                       f'{e(t["cta_btn"])}</a></div></main></body></html>')
    color = sh.get("color") or "#999999"
    items = sh.get("items", [])
    q = t["ask" if emotion else "ask_plain"].format(name=e(sh["name"]), emotion=e(emotion.lower())) if sh.get("name") else e(anon)
    link = f'{web_url}/?ref={sh.get("ref", "")}'
    sid = e(sh["id"])
    # the outfit's title ("Uyumlu Ton") is an in-app label, so the page leads with the photo and the mood instead
    if sh.get("image"):  # the model photo, big; the mood as a band under it
        hero = f'<img class="photo" src="/s/{sid}/img.jpg" alt="">'
        if emotion:
            hero += (f'<div class="tag"><b style="background:{e(color)}"></b>{e(t["mood"])}</div><h1>{e(emotion)}</h1>')
    else:  # no photo: an outfit card (mood band, then the pieces' colours side by side)
        stripes = "".join(f'<i style="background:{e(i["color_hex"])}"></i>' for i in items)
        band = (f'<div class="mood" style="background:{e(color)};color:{_readable(color)}">'
                f'<small>{e(t["mood"])}</small><strong>{e(emotion)}</strong></div>') if emotion else ""
        hero = (f'<div class="look">{band}'
                f'<div class="stripes">{stripes}</div></div>')
    cards = "".join(f'<div class="pc"><i style="background:{e(i["color_hex"])}"></i><span>{e(i["name"])}</span></div>'
                    for i in items)
    consts = {"SID": sh["id"], "KEY": f'sensea-vote-{sh["id"]}', "PCT": "%{p}" if loc == "tr" else "{p}%",
              "VOTES": t["votes"], "TOTAL": t["total"],
              "VOTE1": t.get("vote1", t["votes"]), "TOTAL1": t.get("total1", t["total"])}
    js = "".join(f"const {k}={json.dumps(v, ensure_ascii=False)};" for k, v in consts.items()).replace("</", "<\\/")
    return head + (
        f'{hero}<h3 id="pcs" aria-level="2">{e(t["pieces"])}</h3><div class="rail" tabindex="0" role="group" aria-labelledby="pcs">{cards}</div>'
        f'<p class="q" role="heading" aria-level="{2 if "<h1>" in hero else 1}">{q}</p>'
        f'<div class="btns" id="ask"><button class="up" onclick="vote(\'up\',this)"><span class="e">👍</span>{e(t["up"])}</button>'
        f'<button onclick="vote(\'down\',this)"><span class="e">👎</span>{e(t["down"])}</button></div>'
        f'<div class="res" id="res" aria-live="polite"><div class="thanks" id="th"><i>✓</i>{e(t["thanks"])}</div>'
        f'<div class="vr up"><div class="vh"><b>👍 {e(t["up"])}</b><span id="pu"></span></div><div class="tr"><i id="bu"></i></div></div>'
        f'<div class="vr down"><div class="vh"><b>👎 {e(t["down"])}</b><span id="pd"></span></div><div class="tr"><i id="bd"></i></div></div>'
        f'<div class="tot" id="tot"></div></div>'
        f'<div class="cta"><p>{e(t["cta"])}</p><a class="btn" href="{e(link)}">{e(t["cta_btn"])}</a></div>'
        f'<a class="rep" href="mailto:{e(legal.contact())}?subject={quote(t["report_subject"] + " " + sh["id"])}">{e(t["report"])}</a>'
        f'</main><script>{js}{_SHARE_JS}</script></body></html>')
