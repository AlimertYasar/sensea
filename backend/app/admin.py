"""Owner's usage dashboard: /admin (page) and /admin/api/stats (numbers), behind SENSEA_ADMIN_KEY.

Numbers only — no emails, texts or outfits leave the database (top inviters are shown masked).
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone


def _days(n: int) -> list[str]:
    today = datetime.now(timezone.utc).date()
    return [(today - timedelta(days=i)).isoformat() for i in range(n - 1, -1, -1)]


def _mask(email: str | None) -> str:
    if not email or "@" not in email:
        return "—"
    name, dom = email.split("@", 1)
    return f"{name[:2]}…@{dom}"


async def stats(q) -> dict:
    """q: async (sql, params) -> rows. Works on SQLite and D1."""
    now = int(time.time())
    days30 = _days(30)
    start30 = int(datetime.fromisoformat(days30[0]).replace(tzinfo=timezone.utc).timestamp())

    users = (await q("SELECT COUNT(*) AS n FROM users", ()))[0]["n"]
    new = await q("SELECT created FROM users WHERE created >= ?", (start30,))
    signups = {d: 0 for d in days30}
    for r in new:
        d = datetime.fromtimestamp(int(r["created"]), timezone.utc).date().isoformat()
        if d in signups:
            signups[d] += 1

    # activity: one row per (account, day) with the number of outfits made
    act = await q("SELECT user, period, n FROM usage WHERE kind='recommend_day' AND user LIKE 'u:%' AND period >= ?",
                  (days30[0],))
    dau = {d: 0 for d in days30}
    outfits = {d: 0 for d in days30}
    per_user_days: dict[str, int] = {}
    for r in act:
        if r["period"] in dau:
            dau[r["period"]] += 1
            outfits[r["period"]] += int(r["n"])
            per_user_days[r["user"]] = per_user_days.get(r["user"], 0) + 1
    wau = len({r["user"] for r in act if r["period"] >= days30[-7]})
    mau = len(per_user_days)
    returning = sum(1 for v in per_user_days.values() if v >= 2)

    tiers = {"premium": 0, "plus": 0}
    rows = await q("SELECT granted_tier, granted_until, stripe_tier, stripe_until FROM users "
                   "WHERE granted_tier IS NOT NULL OR stripe_tier IS NOT NULL", ())
    paying_web = 0
    for r in rows:
        best = None
        for t, until in ((r["granted_tier"], r["granted_until"]), (r["stripe_tier"], r["stripe_until"])):
            if t in tiers and (until is None or int(until) > now):
                best = t if best is None or (best == "premium" and t == "plus") else best
        if best:
            tiers[best] += 1
        if r["stripe_tier"] and (r["stripe_until"] is None or int(r["stripe_until"]) > now):
            paying_web += 1

    ref = (await q("SELECT COUNT(*) AS n, SUM(qualified) AS qn FROM referrals", ()))[0]
    top = await q("SELECT r.inviter AS id, u.email AS email, COUNT(*) AS n, SUM(r.qualified) AS qn FROM referrals r "
                  "LEFT JOIN users u ON u.id = r.inviter GROUP BY r.inviter ORDER BY qn DESC, n DESC LIMIT 5", ())

    ev = await q("SELECT name, SUM(n) AS n FROM events WHERE day >= ? GROUP BY name ORDER BY n DESC", (days30[-7],))

    return {
        "generated": now,
        "users": int(users),
        "new_7d": sum(signups[d] for d in days30[-7:]),
        "new_30d": sum(signups.values()),
        "dau": dau[days30[-1]],
        "wau": wau,
        "mau": mau,
        "returning_30d": returning,
        "outfits_today": outfits[days30[-1]],
        "outfits_30d": sum(outfits.values()),
        "series": [{"day": d, "signups": signups[d], "active": dau[d], "outfits": outfits[d]} for d in days30],
        "tiers": tiers,
        "web_subscribers": paying_web,
        "invites": {"total": int(ref["n"] or 0), "qualified": int(ref["qn"] or 0),
                    "top": [{"who": _mask(r["email"]), "invited": int(r["n"]), "qualified": int(r["qn"] or 0)} for r in top]},
        "events_7d": [{"name": r["name"], "n": int(r["n"])} for r in ev],
    }


PAGE = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Sensea · Panel</title>
<style>
:root{--bg:#F5F2ED;--sf:#FBFAF7;--ln:#E2DDD4;--tx:#141414;--t2:#6E6A63;--ac:#EF7433}
@media(prefers-color-scheme:dark){:root{--bg:#111;--sf:#1A1A1A;--ln:#2E2E2E;--tx:#F3F1EC;--t2:#97938C}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.45 -apple-system,system-ui,sans-serif}
main{max-width:1040px;margin:0 auto;padding:28px 20px 60px}h1{font-size:28px;margin:0;letter-spacing:-.02em}
.sub{color:var(--t2);font-size:13px;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:22px}
.k{background:var(--sf);border:1px solid var(--ln);border-radius:12px;padding:14px}
.k b{display:block;font-size:28px;letter-spacing:-.02em;margin-top:2px}.k span{color:var(--t2);font-size:12.5px}
h2{font-size:16px;margin:30px 0 10px}
.card{background:var(--sf);border:1px solid var(--ln);border-radius:12px;padding:16px}
svg{display:block;width:100%;height:180px}.legend{display:flex;gap:16px;font-size:12.5px;color:var(--t2);margin-top:8px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}
table{width:100%;border-collapse:collapse;font-size:14px}td{padding:8px 0;border-bottom:1px solid var(--ln)}td:last-child{text-align:right;font-variant-numeric:tabular-nums}
.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:720px){.two{grid-template-columns:1fr}}
form{display:flex;gap:8px;margin-top:20px}input{flex:1;height:44px;border-radius:10px;border:1px solid var(--ln);background:var(--sf);color:var(--tx);padding:0 12px;font-size:15px}
button{height:44px;border:0;border-radius:10px;background:var(--tx);color:var(--bg);padding:0 18px;font-weight:600;font-size:15px;cursor:pointer}
.err{color:#C0392B;margin-top:10px}.muted{color:var(--t2)}
</style></head><body><main>
<h1>Sensea · Kullanım paneli</h1><div class="sub" id="when">Panel anahtarını gir.</div>
<form id="f"><input id="key" type="password" placeholder="Panel anahtarı (SENSEA_ADMIN_KEY)" autocomplete="current-password"><button>Aç</button></form>
<div id="err" class="err"></div><div id="out"></div>
<script>
const $=s=>document.querySelector(s);let key=localStorage.getItem('sensea-admin')||'';
if(key){$('#key').value=key;load()}
$('#f').onsubmit=e=>{e.preventDefault();key=$('#key').value.trim();localStorage.setItem('sensea-admin',key);load()};
async function load(){$('#err').textContent='';
 const r=await fetch('/admin/api/stats',{headers:{'X-Admin-Key':key}});
 if(!r.ok){$('#err').textContent=r.status===404?'Anahtar yanlış ya da panel kapalı.':'Sunucu hatası ('+r.status+'). Sunucu uyanıyorsa biraz bekleyip tekrar dene.';return}
 render(await r.json())}
function n(x){return new Intl.NumberFormat('tr-TR').format(x)}
function chart(series){const W=1000,H=180,P=24,max=Math.max(1,...series.map(s=>Math.max(s.outfits,s.active,s.signups)));
 const x=i=>P+i*(W-2*P)/(series.length-1),y=v=>H-P-(v/max)*(H-2*P);
 const line=(k,c)=>'<polyline fill="none" stroke="'+c+'" stroke-width="2.5" points="'+series.map((s,i)=>x(i)+','+y(s[k])).join(' ')+'"/>';
 const bars=series.map((s,i)=>'<rect x="'+(x(i)-6)+'" y="'+y(s.outfits)+'" width="12" height="'+(H-P-y(s.outfits))+'" fill="var(--ln)" rx="2"/>').join('');
 const labels=series.filter((s,i)=>i%5===0||i===series.length-1).map(s=>{const i=series.indexOf(s);return '<text x="'+x(i)+'" y="'+(H-6)+'" font-size="11" text-anchor="middle" fill="var(--t2)">'+s.day.slice(5)+'</text>'}).join('');
 return '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none">'+bars+line('active','#3F49D8')+line('signups','#EF7433')+labels+'</svg>'+
 '<div class="legend"><span><i style="background:var(--ln)"></i>Kombin</span><span><i style="background:#3F49D8"></i>Aktif kullanıcı</span><span><i style="background:#EF7433"></i>Yeni kayıt</span></div>'}
function render(d){$('#f').style.display='none';$('#when').textContent='Son güncelleme: '+new Date(d.generated*1000).toLocaleString('tr-TR');
 const k=(label,v,sub)=>'<div class="k"><span>'+label+'</span><b>'+n(v)+'</b>'+(sub?'<span>'+sub+'</span>':'')+'</div>';
 const names={app_open:'Uygulama açılışı',recommend:'Kombin',result_view:'Sonuç görüntüleme',outfit_like:'Beğeni',outfit_dislike:'Beğenmeme',outfit_worn:'Giydim',outfit_saved:'Kaydetme',share_card:'Paylaşım',render:'Gerçekçi görsel',swap:'Parça değiştirme',signup:'Kayıt',login:'Giriş',paywall_view:'Premium ekranı',purchase_start:'Satın alma başladı',purchase_done:'Satın alma',wardrobe_add:'Gardıroba ekleme',onboarding_done:'Karşılama bitti',reminder_on:'Hatırlatma açıldı',weekly_view:'Günlük görüntüleme',anchor_outfit:'Parçadan kombin',prefs_changed:'Tercih değişikliği',error:'Hata',account_deleted:'Hesap silme',invite_share:'Davet paylaşımı',report_view:'Aylık rapor',ask_friends:'Arkadaşına sor',challenge_done:'Görev tamamlandı',capsule_view:'Kapsül plan'};
 $('#out').innerHTML='<div class="grid">'+k('Toplam kullanıcı',d.users,'+'+n(d.new_7d)+' son 7 gün')+k('Bugün aktif',d.dau)+k('Haftalık aktif',d.wau)+k('Aylık aktif',d.mau,n(d.returning_30d)+' kişi 2+ gün geldi')+
 k('Bugün kombin',d.outfits_today)+k('30 günde kombin',d.outfits_30d)+k('Premium',d.tiers.premium)+k('Premium Plus',d.tiers.plus,n(d.web_subscribers)+' web aboneliği')+'</div>'+
 '<h2>Son 30 gün</h2><div class="card">'+chart(d.series)+'</div>'+
 '<div class="two"><div><h2>Davetler</h2><div class="card"><table><tr><td>Toplam davet</td><td>'+n(d.invites.total)+'</td></tr><tr><td>İlk kombinini yapan</td><td>'+n(d.invites.qualified)+'</td></tr>'+
 d.invites.top.map(t=>'<tr><td class="muted">'+t.who+'</td><td>'+t.qualified+' / '+t.invited+'</td></tr>').join('')+'</table></div></div>'+
 '<div><h2>Son 7 günde olaylar</h2><div class="card"><table>'+(d.events_7d.length?d.events_7d.map(e=>'<tr><td>'+(names[e.name]||e.name)+'</td><td>'+n(e.n)+'</td></tr>').join(''):'<tr><td class="muted">Henüz yok</td><td></td></tr>')+'</table></div></div></div>'}
</script></main></body></html>"""


# ---------------------------------------------------------------- public "ask friends" page
SHARE_TEXT = {
    "tr": {"ask": "{name} bugün {emotion} hissediyor ve bu kombini düşünüyor. Sence nasıl?",
           "ask_anon": "Bugünün ruh hali: {emotion}. Bu kombin sence nasıl?",
           "up": "Giysin", "down": "Bence olmamış", "thanks": "Oyun iletildi, teşekkürler.",
           "votes": "{n} oy", "cta": "Sen de hislerine göre kombin al", "cta_btn": "Sensea'yı dene",
           "gone": "Bu kombin artık oylamada değil.", "mood": "Bugünün ruh hali", "og_title": "Bu kombin sence nasıl?", "gone_hint": "Paylaşılan kombinler 30 gün sonra kaldırılır."},
    "en": {"ask": "{name} is feeling {emotion} today and thinking about this outfit. What do you think?",
           "ask_anon": "Today's mood: {emotion}. What do you think of this outfit?",
           "up": "Wear it", "down": "Not this one", "thanks": "Vote sent, thank you.",
           "votes": "{n} votes", "cta": "Get outfits for how you feel", "cta_btn": "Try Sensea",
           "gone": "This outfit is no longer up for votes.", "mood": "Today's mood", "og_title": "What do you think of this outfit?", "gone_hint": "Shared outfits are removed after 30 days."},
}


def _readable(hex_: str) -> str:
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "#141414" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 else "#FFFFFF"


def share_page(sh: dict | None, web_url: str, api_url: str = '') -> str:
    from html import escape as e
    loc = (sh or {}).get("locale", "tr") if (sh or {}).get("locale") in SHARE_TEXT else "tr"
    t = SHARE_TEXT[loc]
    head = ('<!doctype html><html lang="LANG"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<title>Sensea</title><meta name="robots" content="noindex">OGTAGS'
            '<link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&display=swap" rel="stylesheet">'
            '<style>'
            ':root{--bg:#F5F2ED;--s:#FBFAF7;--l:#E2DDD4;--t:#141414;--d:#6B665E;--b:#1A1A1A;--ob:#FFF}'
            '@media(prefers-color-scheme:dark){:root{--bg:#111;--s:#1A1A1A;--l:#2A2A2A;--t:#F3F1EC;--d:#A09A90;--b:#F3F1EC;--ob:#111}}'
            '*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--t);font-family:Geist,system-ui,sans-serif;'
            'min-height:100dvh;display:flex;justify-content:center;padding:max(24px,env(safe-area-inset-top)) 20px 32px}'
            'main{width:100%;max-width:440px}.brand{font-weight:600;letter-spacing:-.3px;text-align:center;margin-bottom:20px}'
            '.hero{border-radius:16px;padding:22px}.hero small{font-size:12px;letter-spacing:.08em;text-transform:uppercase;opacity:.75}'
            '.hero h1{font-size:28px;line-height:1.1;letter-spacing:-.8px;margin:10px 0 0}'
            '.card{background:var(--s);border:1px solid var(--l);border-radius:16px;padding:6px 18px;margin-top:14px}'
            '.it{display:flex;align-items:center;gap:12px;padding:12px 0;border-top:1px solid var(--l)}.it:first-child{border:0}'
            '.sw{width:28px;height:28px;border-radius:8px;border:1px solid var(--l);flex:none}'
            'p.q{color:var(--d);line-height:1.5;margin:18px 2px}'
            '.btns{display:flex;gap:10px}button,a.btn{flex:1;font:600 16px Geist,system-ui;border-radius:12px;padding:15px;'
            'border:1px solid var(--l);background:var(--s);color:var(--t);cursor:pointer;text-align:center;text-decoration:none}'
            'button.up,a.btn{background:var(--b);color:var(--ob);border-color:var(--b)}'
            '.res{display:none}.bar{display:flex;height:10px;border-radius:5px;overflow:hidden;gap:2px;margin:14px 0 8px}'
            '.bar i{display:block}.row{display:flex;justify-content:space-between;color:var(--d);font-size:14px}'
            '.cta{margin-top:28px;padding-top:22px;border-top:1px solid var(--l);text-align:center}'
            '.cta p{color:var(--d);margin:0 0 12px}a.btn{display:block}'
            '.photo{display:block;width:100%;aspect-ratio:3/4;object-fit:cover;border-radius:16px;margin-bottom:14px;background:var(--l)}'
            '</style></head><body><main><div class="brand">Sensea</div>').replace("LANG", loc)
    og = ""
    if sh:
        og = (f'<meta property="og:title" content="{e(t["og_title"])}">'
              f'<meta property="og:description" content="{e(t["ask_anon"].format(emotion=sh.get("emotion", "").lower()))}">')
        if sh.get("image"):
            og += (f'<meta property="og:image" content="{e(api_url)}/s/{e(sh["id"])}/img.jpg">'
                   '<meta property="og:image:width" content="720"><meta property="og:image:height" content="960">'
                   '<meta name="twitter:card" content="summary_large_image">')
    head = head.replace("OGTAGS", og)
    if not sh:
        return head + (f'<div class="card" style="padding:22px"><b>{e(t["gone"])}</b><p class="q" style="margin-bottom:0">'
                       f'{e(t["gone_hint"])}</p></div><div class="cta"><a class="btn" href="{e(web_url)}">'
                       f'{e(t["cta_btn"])}</a></div></main></body></html>')
    color = sh.get("color") or "#999999"
    items = "".join(f'<div class="it"><span class="sw" style="background:{e(i["color_hex"])}"></span>{e(i["name"])}</div>'
                    for i in sh.get("items", []))
    emo = e(sh.get("emotion", "").lower() if loc == "en" else sh.get("emotion", "").lower())
    q = (t["ask"].format(name=e(sh["name"]), emotion=emo) if sh.get("name") else t["ask_anon"].format(emotion=emo))
    link = f'{web_url}/?ref={sh.get("ref", "")}'
    sid = e(sh["id"])
    photo = (f'<img class="photo" src="/s/{sid}/img.jpg" alt="">' if sh.get("image") else "")
    return head + f'''{photo}
<div class="hero" style="background:{e(color)};color:{_readable(color)}"><small>{e(t["mood"])}</small>
<h1>{e(sh.get("emotion", ""))}</h1></div>
<div class="card">{items}</div>
<p class="q">{q}</p>
<div class="btns" id="ask"><button class="up" onclick="vote('up')">👍 {e(t["up"])}</button>
<button onclick="vote('down')">👎 {e(t["down"])}</button></div>
<div class="res" id="res"><b>{e(t["thanks"])}</b><div class="bar"><i id="bu" style="background:var(--b)"></i>
<i id="bd" style="background:var(--l)"></i></div><div class="row"><span id="nu"></span><span id="nd"></span></div></div>
<div class="cta"><p>{e(t["cta"])}</p><a class="btn" href="{e(link)}">{e(t["cta_btn"])}</a></div>
</main><script>
const K="sensea-vote-{sid}";
function show(r){{document.getElementById("ask").style.display="none";document.getElementById("res").style.display="block";
const n=r.up+r.down||1;document.getElementById("bu").style.flex=r.up||0.001;document.getElementById("bd").style.flex=r.down||0.001;
document.getElementById("nu").textContent="👍 "+r.up;document.getElementById("nd").textContent="👎 "+r.down;}}
async function vote(v){{try{{const r=await fetch("/s/{sid}/vote",{{method:"POST",headers:{{"Content-Type":"application/json"}},
body:JSON.stringify({{v}})}});const j=await r.json();try{{localStorage.setItem(K,"1")}}catch(e){{}}show(j);}}catch(e){{}}}}
try{{if(localStorage.getItem(K))fetch("/v1/share/{sid}").then(r=>r.json()).then(show)}}catch(e){{}}
</script></body></html>'''
