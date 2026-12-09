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
    return {
        "generated": now, "users": users[:60], "hours": hours,
        "shared_networks": [{"net": ip[:8], "accounts": len(us)} for ip, us in
                            sorted(shared.items(), key=lambda kv: -len(kv[1]))[:10]],
        "free_renders_today": int(budget_used[0]["n"]) if budget_used else 0, "free_budget": free_budget,
        "blocked": [{"id": b["id"], "email": b["email"]} for b in blocked],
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
table.act td{text-align:center;padding:10px 6px;vertical-align:top}button.sm{height:32px;padding:0 12px;font-size:13px}
.tag{font-size:11px;background:#C0392B;color:#fff;border-radius:6px;padding:2px 6px}
</style></head><body><main>
<h1>Sensea · Kullanım paneli</h1><div class="sub" id="when">Panel anahtarını gir.</div>
<form id="f"><input id="key" type="password" placeholder="Panel anahtarı (SENSEA_ADMIN_KEY)" autocomplete="current-password"><button>Aç</button></form>
<div id="err" class="err"></div><div id="out"></div><div id="rep"></div><div id="rev"></div><div id="act"></div>
<script>
const $=s=>document.querySelector(s);let key=localStorage.getItem('sensea-admin')||'';
if(key){$('#key').value=key;load()}
$('#f').onsubmit=e=>{e.preventDefault();key=$('#key').value.trim();localStorage.setItem('sensea-admin',key);load()};
async function load(){$('#err').textContent='';
 const r=await fetch('/admin/api/stats',{headers:{'X-Admin-Key':key}});
 if(!r.ok){$('#err').textContent=r.status===404?'Anahtar yanlış ya da panel kapalı.':'Sunucu hatası ('+r.status+'). Sunucu uyanıyorsa biraz bekleyip tekrar dene.';return}
 render(await r.json());loadRep();showRev();loadAct()}
async function loadAct(){const r=await fetch('/admin/api/activity',{headers:{'X-Admin-Key':key}});if(r.ok)renderAct(await r.json())}
async function block(id,b){if(!confirm(b?'Bu hesap engellensin mi? Oturumu kapanır ve tekrar giremez.':'Engel kaldırılsın mı?'))return;
 await fetch('/admin/api/block',{method:'POST',headers:{'X-Admin-Key':key,'Content-Type':'application/json'},body:JSON.stringify({id,blocked:b})});loadAct()}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function loadRep(){const r=await fetch('/admin/api/reports',{headers:{'X-Admin-Key':key}});if(r.ok)renderRep((await r.json()).reports)}
async function resolveRep(id,v){await fetch('/admin/api/reports/resolve',{method:'POST',headers:{'X-Admin-Key':key,'Content-Type':'application/json'},body:JSON.stringify({id,resolved:v})});loadRep()}
function renderRep(list){const why={inappropriate:'Uygunsuz',broken:'Yanlış / bozuk görsel',other:'Diğer'},what={image:'Görsel',text:'Açıklama'};
 const open=list.filter(r=>!r.resolved).length;
 const row=r=>{const s=r.summary||{};return '<tr'+(r.resolved?' style="opacity:.55"':'')+'><td style="text-align:left"><b>'+esc(why[r.reason]||r.reason)+'</b> · '+esc(what[r.target]||r.target)+
  '<div class="muted" style="font-size:12.5px">'+esc(r.email||r.user_id)+' · '+ago(r.created)+'</div>'+
  (r.note?'<div style="margin-top:4px">“'+esc(r.note)+'”</div>':'')+
  '<details style="margin-top:4px;font-size:13px"><summary class="muted">Kombin özeti</summary><div><b>'+esc(s.title)+'</b> '+(s.emotion?'· '+esc(s.emotion):'')+'</div><div class="muted">'+esc((s.items||[]).join(', '))+'</div>'+(s.text?'<div style="margin-top:4px">'+esc(s.text)+'</div>':'')+'</details></td>'+
  '<td style="vertical-align:top"><button class="sm" data-id="'+esc(r.id)+'" data-v="'+(r.resolved?0:1)+'" onclick="resolveRep(this.dataset.id,this.dataset.v==1)">'+(r.resolved?'Geri al':'Çözüldü')+'</button></td></tr>'};
 $('#rep').innerHTML='<h2>Bildirimler · '+open+' açık</h2><div class="card"><table class="act">'+
  (list.length?list.map(row).join(''):'<tr><td class="muted" style="text-align:left">Henüz bildirim yok</td></tr>')+'</table></div>'+
  '<p class="muted" style="font-size:12.5px;margin-top:10px">Kullanıcıların bildirdiği yapay zeka içerikleri. Görseller saklanmaz; kayıtlar 90 gün sonra silinir.</p>'}
function showRev(){$('#rev').innerHTML='<h2>Mağaza inceleme hesabı</h2><div class="card"><p class="muted" style="margin:0 0 10px">Google Play ve App Store incelemesi için Premium Plus bir test hesabı kurar (örnek günlük girişleriyle). Her basışta şifre yenilenir ve eski oturumlar kapanır.</p>'+
 '<div style="display:flex;gap:8px;flex-wrap:wrap"><input id="revMail" value="review@example.com" style="min-width:220px"><select id="revLoc" style="height:44px;border-radius:10px;border:1px solid var(--ln);background:var(--sf);color:var(--tx);padding:0 10px"><option value="tr">Türkçe örnekler</option><option value="en">English samples</option></select><button onclick="makeRev()">Oluştur / şifreyi yenile</button></div><div id="revOut"></div></div>'}
async function makeRev(){if(!confirm('İnceleme hesabı kurulsun mu? Varsa şifresi değişir.'))return;
 const r=await fetch('/admin/api/review-account',{method:'POST',headers:{'X-Admin-Key':key,'Content-Type':'application/json'},body:JSON.stringify({email:$('#revMail').value.trim(),locale:$('#revLoc').value})});
 if(!r.ok){$('#revOut').innerHTML='<p class="err">Olmadı ('+r.status+').</p>';return}const d=await r.json();
 $('#revOut').innerHTML='<div style="margin-top:12px;padding:12px;border:1px dashed var(--ln);border-radius:10px"><div>E-posta: <b>'+esc(d.email)+'</b></div><div>Şifre: <b style="font-family:ui-monospace,monospace">'+esc(d.password)+'</b></div><div class="muted" style="font-size:12.5px;margin-top:6px">Plan: Premium Plus · '+d.entries+' örnek giriş. Bu şifre bir daha gösterilmez; mağaza formuna hemen kopyala ve kimseyle sohbette paylaşma.</div></div>'}
function ago(ts){const m=Math.round((Date.now()/1000-ts)/60);return m<1?'şimdi':m<60?m+' dk önce':m<1440?Math.round(m/60)+' sa önce':Math.round(m/1440)+' gün önce'}
function renderAct(a){const max=Math.max(1,...a.hours);
 const bars=a.hours.map((v,h)=>'<div title="'+h+':00 · '+v+'" style="flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:4px"><div style="width:70%;height:'+(v/max*110)+'px;background:#3F49D8;border-radius:3px;min-height:2px"></div><span style="font-size:10px;color:var(--t2)">'+(h%3===0?h:'')+'</span></div>').join('');
 const pct=Math.round(a.free_renders_today/Math.max(1,a.free_budget)*100);
 const row=u=>'<tr'+(u.flags.length?' style="background:rgba(192,57,43,.08)"':'')+'><td style="text-align:left"><b>'+u.email+'</b>'+(u.blocked?' <span class="tag">engelli</span>':'')+
  (u.flags.length?'<div style="color:#C0392B;font-size:12.5px">⚠ '+u.flags.join(' · ')+'</div>':'')+'<div class="muted" style="font-size:12.5px">Son işlem '+ago(u.last)+' · '+u.networks+' ağ</div></td>'+
  '<td>'+u.today.recommend+'</td><td>'+u.today.swap+'</td><td>'+u.today.render+'</td><td>'+u.total_24h+'</td><td>'+u.total_7d+'</td><td>'+u.peak_hour+'</td>'+
  '<td>'+(u.id.startsWith('u_')?'<button class="sm" data-id="'+u.id+'" data-b="'+(u.blocked?0:1)+'" onclick="block(this.dataset.id,this.dataset.b==1)">'+(u.blocked?'Engeli kaldır':'Engelle')+'</button>':'')+'</td></tr>';
 $('#act').innerHTML='<h2>Güvenlik · son 7 gün</h2><div class="grid">'+
  '<div class="k"><span>Bugün ücretsiz görsel</span><b>'+a.free_renders_today+' / '+a.free_budget+'</b><span>%'+pct+' günlük bütçe</span></div>'+
  '<div class="k"><span>Şüpheli hesap</span><b>'+a.users.filter(u=>u.flags.length).length+'</b><span>işaretli kullanıcı</span></div>'+
  '<div class="k"><span>3+ hesaplı ağ</span><b>'+a.shared_networks.length+'</b><span>aynı internet bağlantısı</span></div>'+
  '<div class="k"><span>Engelli hesap</span><b>'+a.blocked.length+'</b></div></div>'+
  '<h2>Saatlere göre işlem (kombin, değiştirme, görsel)</h2><div class="card"><div style="display:flex;height:130px;align-items:flex-end">'+bars+'</div></div>'+
  '<h2>Kullanıcı etkinliği</h2><div class="card" style="overflow-x:auto"><table class="act"><tr class="muted"><td style="text-align:left">Hesap</td><td>Kombin<br>24 sa</td><td>Değiştir<br>24 sa</td><td>Görsel<br>24 sa</td><td>Toplam<br>24 sa</td><td>Toplam<br>7 gün</td><td>En yoğun<br>1 saat</td><td></td></tr>'+
  (a.users.length?a.users.map(row).join(''):'<tr><td class="muted" style="text-align:left">Henüz kayıt yok</td></tr>')+'</table></div>'+
  '<p class="muted" style="font-size:12.5px;margin-top:10px">İşlem kayıtları 30 gün tutulur; IP adresleri sadece tuzlanmış özet olarak saklanır ("ağ" sayısı bundan gelir).</p>'}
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
 const names={app_open:'Uygulama açılışı',recommend:'Kombin',result_view:'Sonuç görüntüleme',outfit_like:'Beğeni',outfit_dislike:'Beğenmeme',outfit_worn:'Giydim',outfit_saved:'Kaydetme',share_card:'Paylaşım',render:'Gerçekçi görsel',swap:'Parça değiştirme',signup:'Kayıt',login:'Giriş',paywall_view:'Premium ekranı',purchase_start:'Satın alma başladı',purchase_done:'Satın alma',wardrobe_add:'Gardıroba ekleme',onboarding_done:'Karşılama bitti',reminder_on:'Hatırlatma açıldı',weekly_view:'Günlük görüntüleme',anchor_outfit:'Parçadan kombin',prefs_changed:'Tercih değişikliği',error:'Hata',account_deleted:'Hesap silme',invite_share:'Davet paylaşımı',report_view:'Aylık rapor',ask_friends:'Arkadaşına sor',challenge_done:'Görev tamamlandı',capsule_view:'Kapsül plan',content_report:'İçerik bildirimi',entries_deleted:'Günlük silme',trial_view:'Deneme ekranı',trial_outfit:'Deneme kombini',trial_signup:'Denemeden kayıt',trial_offer_view:'7 gün deneme teklifi',trial_offer_select:'Deneme seçildi',trial_purchase_start:'Deneme satın alma başladı',trial_purchase_done:'Deneme başladı',trial_purchase_cancel:'Deneme vazgeçildi',trial_purchase_fail:'Deneme hatası',trial_converted:'Denemeden ücretliye',trial_expired:'Deneme bitti (ücretsiz)'};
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
