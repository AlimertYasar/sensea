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
    # wardrobe product shots by outcome (which model made it), to watch the cost
    prod = {r["name"]: int(r["n"] or 0) for r in await q(
        "SELECT name, SUM(n) AS n FROM events WHERE day >= ? AND name IN ('product_cheap', 'product_fallback', "
        "'product_failed') GROUP BY name", (days30[0],))}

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
table.act td{text-align:center;padding:10px 6px;vertical-align:top}button.sm{white-space:nowrap;height:32px;padding:0 12px;font-size:13px}
.tag{font-size:11px;background:#C0392B;color:#fff;border-radius:6px;padding:2px 6px}
</style></head><body><main>
<h1>Sensea · Kullanım paneli</h1><div class="sub" id="when">Panel anahtarını gir.</div>
<form id="f"><input id="key" type="password" placeholder="Panel anahtarı (SENSEA_ADMIN_KEY)" autocomplete="current-password"><button>Aç</button></form>
<div id="err" class="err"></div><div id="mnt"></div><div id="out"></div><div id="dis"></div><div id="rep"></div><div id="rev"></div><div id="act"></div>
<script>
const $=s=>document.querySelector(s);let key=localStorage.getItem('sensea-admin')||'';
if(key){$('#key').value=key;load()}
$('#f').onsubmit=e=>{e.preventDefault();key=$('#key').value.trim();localStorage.setItem('sensea-admin',key);load()};
async function load(){$('#err').textContent='';
 const r=await fetch('/admin/api/stats',{headers:{'X-Admin-Key':key}});
 if(!r.ok){$('#err').textContent=r.status===404?'Anahtar yanlış ya da panel kapalı.':'Sunucu hatası ('+r.status+'). Sunucu uyanıyorsa biraz bekleyip tekrar dene.';return}
 render(await r.json());loadMnt();loadDis();loadRep();showRev();loadAct()}
async function loadAct(){const r=await fetch('/admin/api/activity',{headers:{'X-Admin-Key':key}});if(r.ok)renderAct(await r.json())}
async function block(id,b){if(!confirm(b?'Bu hesap engellensin mi? Oturumu kapanır ve tekrar giremez.':'Engel kaldırılsın mı?'))return;
 await fetch('/admin/api/block',{method:'POST',headers:{'X-Admin-Key':key,'Content-Type':'application/json'},body:JSON.stringify({id,blocked:b})});loadAct()}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const field='width:100%;border-radius:10px;border:1px solid var(--ln);background:var(--bg);color:var(--tx);padding:10px 12px;font:inherit;resize:vertical';
async function loadMnt(){const r=await fetch('/admin/api/maintenance',{headers:{'X-Admin-Key':key}});
 if(r.ok)showMnt(await r.json());else $('#mnt').innerHTML='<h2>Bakım modu</h2><div class="card err">Durum okunamadı ('+r.status+').</div>'}
function showMnt(m){$('#mnt').innerHTML='<h2>Bakım modu · '+(m.on?'<span style="color:#C0392B">açık</span>':'kapalı')+'</h2><div class="card"'+(m.on?' style="border-color:#C0392B"':'')+'>'+
 '<p class="muted" style="margin:0 0 12px">'+(m.on?'Başlangıç: '+ago(m.since)+'. Uygulamayı kimse kullanamıyor; bu panel çalışmaya devam ediyor.':'Açınca herkes uygulama yerine logo ve aşağıdaki yazıyı görür. Kapatınca uygulama en geç yarım dakikada kendiliğinden geri gelir.')+'</p>'+
 '<label class="muted" for="mTr" style="font-size:12.5px">Yazı (Türkçe)</label><textarea id="mTr" rows="2" maxlength="200" placeholder="Kısa bir bakımdayız, birazdan döneceğiz." style="'+field+'">'+esc(m.tr)+'</textarea>'+
 '<label class="muted" for="mEn" style="font-size:12.5px;display:block;margin-top:8px">Yazı (İngilizce)</label><textarea id="mEn" rows="2" maxlength="200" placeholder="We’re doing a little maintenance. We’ll be right back." style="'+field+'">'+esc(m.en)+'</textarea>'+
 '<p class="muted" style="font-size:12.5px;margin:6px 0 12px">Boş bırakırsan kutuda soluk görünen hazır yazı çıkar.</p>'+
 '<div style="display:flex;gap:8px;flex-wrap:wrap">'+(m.on?'<button onclick="setMnt(false)">Bakımı bitir</button><button onclick="setMnt(true,true)" style="background:none;color:var(--tx);border:1px solid var(--ln)">Yazıyı güncelle</button>':'<button onclick="setMnt(true)" style="background:#C0392B;color:#fff">Bakımı başlat</button>')+'</div><div id="mErr" class="err"></div></div>'}
async function setMnt(on,textOnly){if(on&&!textOnly&&!confirm('Bakım başlasın mı? Bitirene kadar uygulamayı kimse kullanamaz.'))return;
 const r=await fetch('/admin/api/maintenance',{method:'POST',headers:{'X-Admin-Key':key,'Content-Type':'application/json'},body:JSON.stringify({on,tr:$('#mTr').value,en:$('#mEn').value})}).catch(()=>null);
 if(r&&r.ok)showMnt(await r.json());else $('#mErr').textContent='Kaydedilemedi'+(r?' ('+r.status+')':'')+'. Tekrar dene.'}
async function loadDis(){const r=await fetch('/admin/api/discover',{headers:{'X-Admin-Key':key}});
 if(r.ok)renderDis(await r.json());else $('#dis').innerHTML='<h2>Keşfet</h2><div class="card err">Okunamadı ('+r.status+').</div>'}
async function disPost(path,body){const r=await fetch('/admin/api/discover/'+path,{method:'POST',headers:{'X-Admin-Key':key,'Content-Type':'application/json'},body:JSON.stringify(body)}).catch(()=>null);
 if(!r||!r.ok)alert('Olmadı'+(r?' ('+r.status+')':'')+'. Tekrar dene.');loadDis()}
function disAct(b){const d=b.dataset;
 if(d.a==='ban'){if(confirm('Bu kullanıcı Keşfet’ten men edilsin mi? Paylaşımları görünmez olur ve yeni paylaşım yapamaz.'))disPost('ban',{id:d.id,banned:true})}
 else if(d.a==='unban')disPost('ban',{id:d.id,banned:false});
 else if(d.a==='remove'){if(confirm('Paylaşım kaldırılsın mı? Görselleri silinir, geri alınamaz.'))disPost('share',{id:d.id,action:'remove'})}
 else disPost('share',{id:d.id,action:'approve'})}
function renderDis(d){const why={inappropriate:'uygunsuz görsel',broken:'bozuk görsel',spam:'spam'};
 const b=(a,id,t)=>'<button class="sm" data-a="'+a+'" data-id="'+esc(id)+'" onclick="disAct(this)">'+t+'</button>';
 const row=(s,rep)=>'<tr><td style="text-align:left"><div style="display:flex;gap:12px">'+
  (s.image?'<a href="'+esc(s.image)+'" target="_blank" rel="noopener noreferrer"><img src="'+esc(s.image)+'" alt="" loading="lazy" referrerpolicy="no-referrer" style="width:64px;height:88px;object-fit:cover;border-radius:8px;background:var(--bg)"></a>':'')+
  '<div style="min-width:0"><b>'+esc(s.title)+'</b>'+(s.status==='pending'?' <span class="tag">gizli, onay bekliyor</span>':'')+
  (rep?'<div style="color:#C0392B;font-size:12.5px">'+Object.entries(s.reasons).map(([k,v])=>v+' '+esc(why[k]||k)).join(' · ')+'</div>':'')+
  '<div class="muted" style="font-size:12.5px">'+esc(s.email||s.user_id)+' · '+(s.author?'“'+esc(s.author)+'” adıyla':'anonim')+' · '+ago(s.created)+'</div>'+
  '<div class="muted" style="font-size:12.5px">'+esc(s.items.join(', '))+'</div>'+
  '<div class="muted" style="font-size:12.5px">'+s.likes+' beğeni · '+s.saves+' kaydetme · '+s.wears+' giyeceğim</div></div></div></td>'+
  '<td style="vertical-align:top"><div style="display:flex;flex-direction:column;gap:6px;align-items:flex-end">'+b('remove',s.id,'Kaldır')+(rep?b('approve',s.id,'Sorun yok'):'')+b('ban',s.user_id,'Men et')+'</div></td></tr>';
 const none=t=>'<tr><td class="muted" style="text-align:left">'+t+'</td></tr>',c=d.counts||{};
 $('#dis').innerHTML='<h2>Keşfet · '+d.reported.length+' bildirilen</h2>'+(d.storage?'':'<div class="card err">Görsel deposu (R2) ayarlı değil: görselli kombinler paylaşılamaz.</div>')+
  '<div class="card"><p class="muted" style="margin:0 0 8px">Yayında '+(c.live||0)+' · gizli '+(c.pending||0)+' · kaldırılan '+(c.removed||0)+(d.trash?' · silinmeyi bekleyen görsel '+d.trash:'')+'. 3 farklı kişinin bildirdiği paylaşım kendiliğinden gizlenir.</p>'+
  '<table class="act">'+(d.reported.length?d.reported.map(s=>row(s,true)).join(''):none('Bildirilen paylaşım yok'))+'</table>'+
  '<details style="margin-top:12px"><summary class="muted">Son paylaşımlar ('+d.recent.length+')</summary><table class="act">'+(d.recent.length?d.recent.map(s=>row(s,false)).join(''):none('Henüz paylaşım yok'))+'</table></details>'+
  '<details style="margin-top:12px"'+(d.bans.length?' open':'')+'><summary class="muted">Men edilenler ('+d.bans.length+')</summary><table class="act">'+
  (d.bans.length?d.bans.map(x=>'<tr><td style="text-align:left">'+esc(x.email)+'<div class="muted" style="font-size:12.5px">'+ago(x.created)+'</div></td><td>'+b('unban',x.id,'Geri al')+'</td></tr>').join(''):none('Men edilen yok'))+'</table></details></div>'}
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
 const row=u=>'<tr'+(u.flags.length?' style="background:rgba(192,57,43,.08)"':'')+'><td style="text-align:left"><b>'+esc(u.email)+'</b>'+(u.blocked?' <span class="tag">engelli</span>':'')+
  (u.flags.length?'<div style="color:#C0392B;font-size:12.5px">⚠ '+u.flags.join(' · ')+'</div>':'')+'<div class="muted" style="font-size:12.5px">'+(u.last?'Son işlem '+ago(u.last):'Son 7 günde işlem yok')+' · '+u.networks+' ağ</div></td>'+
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
 const names={app_open:'Uygulama açılışı',recommend:'Kombin',result_view:'Sonuç görüntüleme',outfit_like:'Beğeni',outfit_dislike:'Beğenmeme',outfit_worn:'Giydim',outfit_saved:'Kaydetme',share_card:'Paylaşım',render:'Gerçekçi görsel',swap:'Parça değiştirme',signup:'Kayıt',login:'Giriş',paywall_view:'Premium ekranı',purchase_start:'Satın alma başladı',purchase_done:'Satın alma',wardrobe_add:'Gardıroba ekleme',onboarding_done:'Karşılama bitti',reminder_on:'Hatırlatma açıldı',weekly_view:'Günlük görüntüleme',anchor_outfit:'Parçadan kombin',prefs_changed:'Tercih değişikliği',error:'Hata',account_deleted:'Hesap silme',invite_share:'Davet paylaşımı',report_view:'Aylık rapor',ask_friends:'Arkadaşına sor',challenge_done:'Görev tamamlandı',capsule_view:'Kapsül plan',content_report:'İçerik bildirimi',entries_deleted:'Günlük silme',trial_view:'Deneme ekranı',trial_outfit:'Deneme kombini',trial_signup:'Denemeden kayıt',trial_skip:'Hesapsız denemeyi atlama',trial_offer_view:'7 gün deneme teklifi',trial_offer_select:'Deneme seçildi',trial_purchase_start:'Deneme satın alma başladı',trial_purchase_done:'Deneme başladı',trial_purchase_cancel:'Deneme vazgeçildi',trial_purchase_fail:'Deneme hatası',trial_converted:'Denemeden ücretliye',trial_expired:'Deneme bitti (ücretsiz)',product_cheap:'Ürün fotoğrafı (ucuz model)',product_fallback:'Ürün fotoğrafı (yedek model)',product_failed:'Ürün fotoğrafı (başarısız)',product_capped:'Ürün fotoğrafı (günlük sınıra takıldı)',tag_failed:'Parça tanınamadı (yoğunluk/hata)',product_pack:'Ek ürün fotoğrafı paketi',tryon_view:'Model üzerinde dene ekranı',tryon_done:'Model üzerinde deneme',tryon_redrawn:'Model üzerinde deneme (2 çizim)',tryon_failed:'Model üzerinde deneme (başarısız)',tryon_saved:'Deneme kaydedildi',tryon_tuck_change:'Denemede içeride / dışarıda seçimi',discover_view:'Keşfet ekranı',discover_filter:'Keşfet filtresi',share_open:'Paylaşma önizlemesi',share_done:'Keşfet paylaşımı',share_blocked_tryon:'Engellenen deneme paylaşımı',share_failed_check:'Paylaşılamadı: kontrol',share_failed_picture:'Paylaşılamadı: görsel',share_failed_store:'Paylaşılamadı: kayıt',like:'Keşfet beğenisi',save_from_discover:'Keşfet kaydetme',will_wear:'Bunu giyeceğim',hide_less:'Daha az göster',report_share:'Paylaşım bildirimi'};
 const pr=d.products_30d||{cheap:0,fallback:0,failed:0},pt=pr.cheap+pr.fallback+pr.failed,pp=v=>pt?Math.round(v*100/pt):0;
 $('#out').innerHTML='<div class="grid">'+k('Toplam kullanıcı',d.users,'+'+n(d.new_7d)+' son 7 gün')+k('Bugün aktif',d.dau)+k('Haftalık aktif',d.wau)+k('Aylık aktif',d.mau,n(d.returning_30d)+' kişi 2+ gün geldi')+
 k('Bugün kombin',d.outfits_today)+k('30 günde kombin',d.outfits_30d)+k('Premium',d.tiers.premium)+k('Premium Plus',d.tiers.plus,n(d.web_subscribers)+' web aboneliği')+'</div>'+
 '<h2>Son 30 gün</h2><div class="card">'+chart(d.series)+'</div>'+
 '<div class="two"><div><h2>Davetler</h2><div class="card"><table><tr><td>Toplam davet</td><td>'+n(d.invites.total)+'</td></tr><tr><td>İlk kombinini yapan</td><td>'+n(d.invites.qualified)+'</td></tr>'+
 d.invites.top.map(t=>'<tr><td class="muted">'+esc(t.who)+'</td><td>'+t.qualified+' / '+t.invited+'</td></tr>').join('')+'</table></div></div>'+
 '<div><h2>Ürün fotoğrafı · 30 gün</h2><div class="card"><table><tr><td>Toplam deneme</td><td>'+n(pt)+'</td></tr><tr><td colspan="2">ürün fotoğrafı: ucuz model %'+pp(pr.cheap)+', yedek %'+pp(pr.fallback)+', başarısız %'+pp(pr.failed)+'</td></tr></table></div>'+
 '<h2>Son 7 günde olaylar</h2><div class="card"><table>'+(d.events_7d.length?d.events_7d.map(e=>'<tr><td>'+(names[e.name]||e.name)+'</td><td>'+n(e.n)+'</td></tr>').join(''):'<tr><td class="muted">Henüz yok</td><td></td></tr>')+'</table></div></div></div>'}
</script></main></body></html>"""


# ---------------------------------------------------------------- public "ask friends" page
SHARE_TEXT = {
    "tr": {"ask": "{name} bugün {emotion} hissediyor ve bu kombini düşünüyor. Sence nasıl?",
           "ask_anon": "Bugünün ruh hali: {emotion}. Bu kombin sence nasıl?",
           "up": "Giysin", "down": "Bence olmamış", "thanks": "Oyun iletildi, teşekkürler!",
           "votes": "{n} oy", "cta": "Sen de hislerine göre kombin al.", "cta_btn": "Sen de dene",
           "pieces": "Parçalar", "total": "Toplam {n} oy",
           "gone": "Bu kombin artık oylamada değil.", "mood": "Bugünün ruh hali", "og_title": "Bu kombin sence nasıl?", "gone_hint": "Paylaşılan kombinler 30 gün sonra kaldırılır."},
    "en": {"ask": "{name} is feeling {emotion} today and thinking about this outfit. What do you think?",
           "ask_anon": "Today's mood: {emotion}. What do you think of this outfit?",
           "up": "Wear it", "down": "Not this one", "thanks": "Vote sent, thank you!",
           "votes": "{n} votes", "cta": "Get outfits for how you feel.", "cta_btn": "Try it yourself",
           "pieces": "Pieces", "total": "{n} votes in total",
           "gone": "This outfit is no longer up for votes.", "mood": "Today's mood", "og_title": "What do you think of this outfit?", "gone_hint": "Shared outfits are removed after 30 days."},
}


def _readable(hex_: str) -> str:
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "#141414" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 else "#FFFFFF"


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
    '.cta p{color:var(--d);margin:0 0 14px}'
    '@media(prefers-reduced-motion:reduce){.tr i{transition:none}.res.on{animation:none}}'
)

_SHARE_JS = """
const $=id=>document.getElementById(id);
function line(n,p){return PCT.replace("{p}",p)+" · "+VOTES.replace("{n}",n)}
function show(r,voted){$("ask").style.display="none";$("res").classList.add("on");$("th").style.display=voted?"flex":"none";
const n=r.up+r.down,pu=n?Math.round(r.up*100/n):0,pd=n?100-pu:0;
$("pu").textContent=line(r.up,pu);$("pd").textContent=line(r.down,pd);$("tot").textContent=TOTAL.replace("{n}",n);
requestAnimationFrame(()=>requestAnimationFrame(()=>{$("bu").style.width=pu+"%";$("bd").style.width=pd+"%";}));}
async function vote(v,b){b.disabled=true;try{const r=await fetch("/s/"+SID+"/vote",{method:"POST",
headers:{"Content-Type":"application/json"},body:JSON.stringify({v})});const j=await r.json();
try{localStorage.setItem(KEY,"1")}catch(e){}show(j,true);}catch(e){b.disabled=false}}
try{if(localStorage.getItem(KEY))fetch("/v1/share/"+SID).then(r=>r.json()).then(j=>show(j,false))}catch(e){}
"""


def share_page(sh: dict | None, web_url: str, api_url: str = '') -> str:
    import json
    from html import escape as e
    loc = (sh or {}).get("locale", "tr") if (sh or {}).get("locale") in SHARE_TEXT else "tr"
    t = SHARE_TEXT[loc]
    head = ('<!doctype html><html lang="LANG"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="color-scheme" content="light dark">'
            '<title>Sensea</title><meta name="robots" content="noindex">OGTAGS'
            '<link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&display=swap" rel="stylesheet">'
            '<style>' + _SHARE_CSS + '</style></head><body><main><div class="brand">Sensea</div>').replace("LANG", loc)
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
        return head + (f'<div class="cta" style="text-align:left"><b>{e(t["gone"])}</b><p style="margin:6px 0 0">'
                       f'{e(t["gone_hint"])}</p></div><div class="cta"><a class="btn" href="{e(web_url)}">'
                       f'{e(t["cta_btn"])}</a></div></main></body></html>')
    color = sh.get("color") or "#999999"
    items = sh.get("items", [])
    emotion = sh.get("emotion", "")
    emo = e(emotion.lower())
    q = (t["ask"].format(name=e(sh["name"]), emotion=emo) if sh.get("name") else t["ask_anon"].format(emotion=emo))
    link = f'{web_url}/?ref={sh.get("ref", "")}'
    sid = e(sh["id"])
    # the outfit's title ("Uyumlu Ton") is an in-app label, so the page leads with the photo and the mood instead
    if sh.get("image"):  # the model photo, big; the mood as a band under it
        hero = (f'<img class="photo" src="/s/{sid}/img.jpg" alt="">'
                f'<div class="tag"><b style="background:{e(color)}"></b>{e(t["mood"])}</div><h1>{e(emotion)}</h1>')
    else:  # no photo: an outfit card (mood band, then the pieces' colours side by side)
        stripes = "".join(f'<i style="background:{e(i["color_hex"])}"></i>' for i in items)
        hero = (f'<div class="look"><div class="mood" style="background:{e(color)};color:{_readable(color)}">'
                f'<small>{e(t["mood"])}</small><strong>{e(emotion)}</strong></div>'
                f'<div class="stripes">{stripes}</div></div>')
    cards = "".join(f'<div class="pc"><i style="background:{e(i["color_hex"])}"></i><span>{e(i["name"])}</span></div>'
                    for i in items)
    consts = {"SID": sh["id"], "KEY": f'sensea-vote-{sh["id"]}', "PCT": "%{p}" if loc == "tr" else "{p}%",
              "VOTES": t["votes"], "TOTAL": t["total"]}
    js = "".join(f"const {k}={json.dumps(v, ensure_ascii=False)};" for k, v in consts.items()).replace("</", "<\\/")
    return head + (
        f'{hero}<h3>{e(t["pieces"])}</h3><div class="rail">{cards}</div><p class="q">{q}</p>'
        f'<div class="btns" id="ask"><button class="up" onclick="vote(\'up\',this)"><span class="e">👍</span>{e(t["up"])}</button>'
        f'<button onclick="vote(\'down\',this)"><span class="e">👎</span>{e(t["down"])}</button></div>'
        f'<div class="res" id="res" aria-live="polite"><div class="thanks" id="th"><i>✓</i>{e(t["thanks"])}</div>'
        f'<div class="vr up"><div class="vh"><b>👍 {e(t["up"])}</b><span id="pu"></span></div><div class="tr"><i id="bu"></i></div></div>'
        f'<div class="vr down"><div class="vh"><b>👎 {e(t["down"])}</b><span id="pd"></span></div><div class="tr"><i id="bd"></i></div></div>'
        f'<div class="tot" id="tot"></div></div>'
        f'<div class="cta"><p>{e(t["cta"])}</p><a class="btn" href="{e(link)}">{e(t["cta_btn"])}</a></div>'
        f'</main><script>{js}{_SHARE_JS}</script></body></html>')
