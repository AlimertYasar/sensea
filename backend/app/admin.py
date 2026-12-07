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
 const names={app_open:'Uygulama açılışı',recommend:'Kombin',result_view:'Sonuç görüntüleme',outfit_like:'Beğeni',outfit_dislike:'Beğenmeme',outfit_worn:'Giydim',outfit_saved:'Kaydetme',share_card:'Paylaşım',render:'Gerçekçi görsel',swap:'Parça değiştirme',signup:'Kayıt',login:'Giriş',paywall_view:'Premium ekranı',purchase_start:'Satın alma başladı',purchase_done:'Satın alma',wardrobe_add:'Gardıroba ekleme',onboarding_done:'Karşılama bitti',reminder_on:'Hatırlatma açıldı',weekly_view:'Günlük görüntüleme',anchor_outfit:'Parçadan kombin',prefs_changed:'Tercih değişikliği',error:'Hata',account_deleted:'Hesap silme',invite_share:'Davet paylaşımı',report_view:'Aylık rapor'};
 $('#out').innerHTML='<div class="grid">'+k('Toplam kullanıcı',d.users,'+'+n(d.new_7d)+' son 7 gün')+k('Bugün aktif',d.dau)+k('Haftalık aktif',d.wau)+k('Aylık aktif',d.mau,n(d.returning_30d)+' kişi 2+ gün geldi')+
 k('Bugün kombin',d.outfits_today)+k('30 günde kombin',d.outfits_30d)+k('Premium',d.tiers.premium)+k('Premium Plus',d.tiers.plus,n(d.web_subscribers)+' web aboneliği')+'</div>'+
 '<h2>Son 30 gün</h2><div class="card">'+chart(d.series)+'</div>'+
 '<div class="two"><div><h2>Davetler</h2><div class="card"><table><tr><td>Toplam davet</td><td>'+n(d.invites.total)+'</td></tr><tr><td>İlk kombinini yapan</td><td>'+n(d.invites.qualified)+'</td></tr>'+
 d.invites.top.map(t=>'<tr><td class="muted">'+t.who+'</td><td>'+t.qualified+' / '+t.invited+'</td></tr>').join('')+'</table></div></div>'+
 '<div><h2>Son 7 günde olaylar</h2><div class="card"><table>'+(d.events_7d.length?d.events_7d.map(e=>'<tr><td>'+(names[e.name]||e.name)+'</td><td>'+n(e.n)+'</td></tr>').join(''):'<tr><td class="muted">Henüz yok</td><td></td></tr>')+'</table></div></div></div>'}
</script></main></body></html>"""
