"""The owner's panel: one page without libraries, made for a phone first. Only sent to an open session (admin_api.page).

Every value that comes from the server goes through esc(): titles, notes and addresses were typed by users.
"""

PAGE = r"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light dark"><title>Panel</title>
<style>
:root{--bg:#FCF9F3;--sf:#F5F1E9;--s2:#EAE5DB;--ln:#E0DCD4;--ol:#857F76;--tx:#13110F;--t2:#5E5A53;--ac:#035F5C;--bt:#13110F;--bi:#FCF9F3;--er:#A32A1E;--ei:#FFF;--wn:#8A4B00}
@media(prefers-color-scheme:dark){:root{--bg:#040810;--sf:#080E18;--s2:#0D1521;--ln:#1F2732;--ol:#5C6875;--tx:#EDE9E1;--t2:#9CA5B1;--ac:#EDB980;--bt:#EDB980;--bi:#201307;--er:#F0958A;--ei:#2A0A06;--wn:#F2C14E}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.45 system-ui,-apple-system,sans-serif}
main{max-width:960px;margin:0 auto;padding:max(16px,env(safe-area-inset-top)) 16px 96px}
header{display:flex;align-items:center;gap:10px}h1{font-size:24px;line-height:32px;margin:0;font-weight:500;flex:1;letter-spacing:-.02em}
h2{font-size:19px;line-height:26px;font-weight:500;margin:28px 0 10px;letter-spacing:-.01em}h3{font-size:16px;margin:0 0 8px;font-weight:600}
p{margin:0}.m{color:var(--t2);font-size:14px;line-height:20px}.e{color:var(--er)}.w{color:var(--wn)}
nav{display:flex;gap:6px;overflow-x:auto;position:sticky;top:0;background:var(--bg);margin:8px -16px 0;padding:8px 16px;z-index:2;scrollbar-width:none}nav::-webkit-scrollbar{display:none}
button,select,input,textarea{font:inherit;color:inherit}button{min-height:44px;border-radius:22px;border:1px solid var(--ol);background:none;padding:0 16px;font-weight:500;cursor:pointer;white-space:nowrap}
button.p{background:var(--bt);border-color:var(--bt);color:var(--bi)}button.d{border-color:var(--er);color:var(--er)}button:disabled{opacity:.45;cursor:default}
nav button{border-color:transparent;color:var(--t2);flex:none}nav button[aria-selected=true]{background:var(--s2);color:var(--tx)}
:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
input:not([type=checkbox]),select{height:48px;border-radius:14px;border:1px solid var(--ol);background:var(--sf);padding:0 14px;width:100%;min-width:0}textarea{width:100%;border-radius:14px;border:1px solid var(--ol);background:var(--sf);padding:10px 14px;resize:vertical}
input[type=checkbox]{width:22px;height:22px;margin:0;accent-color:var(--ac)}label.c{display:grid;place-items:center;width:44px;height:44px;margin:-8px 0 0 -10px;flex:none;cursor:pointer}
.card{background:var(--sf);border:1px solid var(--ln);border-radius:20px;padding:16px;overflow-wrap:anywhere}.card+.card{margin-top:10px}.row{display:flex;gap:8px;flex-wrap:wrap}.row>button{flex:1 1 auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px}.two .card+.card{margin:0}
.k b{display:block;font-size:23px;line-height:34px;font-weight:500;letter-spacing:-.02em}
.it{display:flex;gap:10px}.it>div{min-width:0;flex:1}.it img{width:64px;height:88px;object-fit:cover;border-radius:10px;background:var(--s2);float:right;margin:0 0 6px 10px}
.wait{font-size:14px;font-weight:600}.late{border-color:var(--er)}.tag{display:inline-block;font-size:13px;line-height:20px;border-radius:10px;padding:0 8px;background:var(--er);color:var(--ei)}
#bar{position:sticky;bottom:0;background:var(--bg);padding:10px 0 max(10px,env(safe-area-inset-bottom));display:flex;gap:8px;flex-wrap:wrap;align-items:center;border-top:1px solid var(--ln);margin-top:12px}#bar button{flex:1 1 auto}
table{width:100%;border-collapse:collapse;font-size:15px}td,th{padding:9px 0;border-bottom:1px solid var(--ln);text-align:left;font-weight:400;vertical-align:top}tr:last-child td{border:0}td+td,th+th{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;padding-left:12px}th{color:var(--t2);font-size:14px}
.ch{display:flex;align-items:flex-end;height:96px;margin-top:8px;border-bottom:1px solid var(--ol)}.ch i{flex:1;height:100%;display:flex;align-items:flex-end;padding:0 1px}.ch u{display:block;width:100%;background:var(--ac);border-radius:4px 4px 0 0}.ch i:hover u,.ch i.on u{background:var(--tx)}
.ax{display:flex;justify-content:space-between;color:var(--t2);font-size:13px;margin-top:4px}.cr{display:flex;justify-content:space-between;gap:10px;align-items:baseline}
.mt{height:8px;border-radius:4px;background:var(--s2);overflow:hidden;margin:6px 0 14px}.mt i{display:block;height:100%;background:var(--ac)}.mt.warn i{background:var(--wn)}.mt.full i{background:var(--er)}
summary{min-height:44px;display:flex;align-items:center;cursor:pointer;color:var(--t2)}summary:before{content:'+';width:20px}details[open]>summary:before{content:'–'}
section[hidden]{display:none}.gap{margin-top:10px}#warn:empty{display:none}#warn{margin-top:12px;border:1px solid var(--wn)}#warn.full{border-color:var(--er)}
</style></head><body><main>
<header><h1 id="h">Panel</h1><button id="out">Çıkış yap</button></header>
<div id="warn" class="card" role="status"></div>
<nav role="tablist"></nav><p id="err" class="e" role="alert"></p>
<section id="queue"></section><section id="sum" hidden></section><section id="cost" hidden></section><section id="users" hidden></section><section id="safe" hidden></section><section id="set" hidden></section>
</main><script>
const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n=x=>new Intl.NumberFormat('tr-TR').format(x),tl=x=>new Intl.NumberFormat('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2}).format(x)+'\u00a0TL';
const day=d=>new Date(d+'T12:00:00Z').toLocaleDateString('tr-TR',{day:'numeric',month:'long'}),date=t=>new Date(t*1000).toLocaleString('tr-TR',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
const span=m=>m<60?Math.max(0,Math.floor(m))+' dakika':m<2880?Math.floor(m/60)+' saat':Math.floor(m/1440)+' gün',ago=t=>{const m=(Date.now()/1000-t)/60;return m<1?'şimdi':span(m)+' önce'};
const PLAN={free:'Ücretsiz',premium:'Premium',plus:'Premium Plus'},SRC={store:'mağaza aboneliği',web:'web aboneliği',gift:'hediye ya da davet'};
const WHY={inappropriate:'uygunsuz',name:'uygunsuz ad',broken:'bozuk ya da yanlış',spam:'spam',other:'diğer'},KIND={recommend:'Kombin',swap:'Parça değiştirme',render:'Görsel',tag:'Etiketleme',product:'Ürün fotoğrafı',cutout:'Arka plan temizleme',signup:'Kayıt',login:'Giriş',trial:'Misafir denemesi',report:'Bildirim',discover_share:'Keşfet paylaşımı',credits:'Ek paket'};
const DID={login:'Panele giriş',logout:'Panelden çıkış',share_approve:'Paylaşım: sorun yok',share_remove:'Paylaşım kaldırıldı',report_resolve:'Bildirim çözüldü',report_reopen:'Bildirim yeniden açıldı',ban:'Keşfet’ten men',unban:'Men kaldırıldı',name_hide:'Ad gizlendi',name_show:'Ad yeniden gösterildi',discover_on:'Keşfet açıldı',discover_off:'Keşfet kapatıldı',block:'Hesap engellendi',unblock:'Engel kaldırıldı',plan_give:'Plan verildi',plan_take:'Plan geri alındı',maintenance_on:'Bakım açıldı',maintenance_off:'Bakım kapatıldı',review_account:'İnceleme hesabı yenilendi'};
const EV={app_open:'Uygulama açılışı',recommend:'Kombin',result_view:'Sonuç görüntüleme',outfit_like:'Beğeni',outfit_dislike:'Beğenmeme',outfit_worn:'Giydim',outfit_saved:'Kaydetme',share_card:'Paylaşım',render:'Gerçekçi görsel',swap:'Parça değiştirme',signup:'Kayıt',login:'Giriş',paywall_view:'Premium ekranı',purchase_start:'Satın alma başladı',purchase_done:'Satın alma',wardrobe_add:'Gardıroba ekleme',onboarding_done:'Karşılama bitti',reminder_on:'Hatırlatma açıldı',weekly_view:'Günlük görüntüleme',anchor_outfit:'Parçadan kombin',prefs_changed:'Tercih değişikliği',error:'Hata',account_deleted:'Hesap silme',invite_share:'Davet paylaşımı',report_view:'Aylık rapor',ask_friends:'Arkadaşına sor',challenge_done:'Görev tamamlandı',capsule_view:'Kapsül plan',content_report:'İçerik bildirimi',entries_deleted:'Günlük silme',trial_view:'Deneme ekranı',trial_outfit:'Deneme kombini',trial_signup:'Denemeden kayıt',trial_skip:'Hesapsız denemeyi atlama',trial_offer_view:'7 gün deneme teklifi',trial_offer_select:'Deneme seçildi',trial_purchase_start:'Deneme satın alma başladı',trial_purchase_done:'Deneme başladı',trial_purchase_cancel:'Deneme vazgeçildi',trial_purchase_fail:'Deneme hatası',trial_converted:'Denemeden ücretliye',trial_expired:'Deneme bitti (ücretsiz)',product_cheap:'Ürün fotoğrafı (ucuz model)',product_fallback:'Ürün fotoğrafı (yedek model)',product_failed:'Ürün fotoğrafı (başarısız)',product_again:'Ürün fotoğrafında "Tekrar dene"',product_capped:'Ürün fotoğrafı (günlük sınıra takıldı)',tag_failed:'Parça tanınamadı (yoğunluk/hata)',product_pack:'Ek ürün fotoğrafı paketi',tryon_view:'Model üzerinde dene ekranı',tryon_done:'Model üzerinde deneme',tryon_redrawn:'Model üzerinde deneme (2 çizim)',tryon_failed:'Model üzerinde deneme (başarısız)',tryon_saved:'Deneme kaydedildi',tryon_tuck_change:'Denemede içeride / dışarıda seçimi',discover_view:'Keşfet ekranı',discover_filter:'Keşfet filtresi',share_open:'Paylaşma önizlemesi',share_done:'Keşfet paylaşımı',share_blocked_tryon:'Engellenen deneme paylaşımı',share_failed_check:'Paylaşılamadı: kontrol',share_failed_picture:'Paylaşılamadı: görsel',share_failed_store:'Paylaşılamadı: kayıt',like:'Keşfet beğenisi',save_from_discover:'Keşfet kaydetme',will_wear:'Bunu giyeceğim',hide_less:'Daha az göster',report_share:'Paylaşım bildirimi'};
try{localStorage.removeItem('sensea-admin')}catch(e){} // earlier versions kept the key there

async function api(path,body){const r=await fetch('/admin/api/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Requested-By':'panel'},body:JSON.stringify(body)}).catch(()=>null);
 if(r&&r.status===404&&!(await fetch('/admin/api/audit').catch(()=>({ok:true}))).ok)location.reload(); // the session is over
 if(!r||!r.ok){$('#err').textContent='Olmadı'+(r?' ('+r.status+')':'')+'. Biraz sonra tekrar dene.';throw Error(path)}
 $('#err').textContent='';return r.status===204?null:r.json()}
const btn=(act,label,data={},cls='')=>'<button class="'+cls+'" data-act="'+act+'"'+Object.entries(data).map(([k,v])=>' data-'+k+'="'+esc(v)+'"').join('')+'>'+label+'</button>';
const rows=(list,none)=>'<table>'+(list.length?list.map(r=>'<tr>'+r.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join(''):'<tr><td class="m">'+(none||'Henüz yok')+'</td></tr>')+'</table>';
const more=(title,html,id='')=>'<details class="card gap"'+(id?' id="'+id+'"':'')+'><summary>'+title+'</summary>'+html+'</details>';
const tile=(a,b,c)=>'<div class="card k" style="margin:0"><span class="m">'+a+'</span><b>'+b+'</b>'+(c?'<span class="m">'+c+'</span>':'')+'</div>';
/* one measure, one colour; tap or hover a day to read it, or open the table */
function chart(title,list,fmt=n){const max=Math.max(...list.map(d=>d.v)),last=list[list.length-1];
 return '<div class="card"><div class="cr"><h3>'+title+'</h3><span class="m" data-read>'+day(last.day)+': '+fmt(last.v)+'</span></div><div class="ch" role="img" aria-label="'+esc(title)+', son 30 gün">'+
 list.map(d=>'<i data-t="'+esc(day(d.day)+': '+fmt(d.v))+'"><u style="height:'+(max?Math.max(d.v?3:0,d.v/max*100):0)+'%"></u></i>').join('')+'</div><div class="ax"><span>'+day(list[0].day)+'</span><span>'+day(last.day)+'</span></div>'+
 '<details><summary>Tablo</summary>'+rows([...list].reverse().map(d=>[day(d.day),fmt(d.v)]))+'</details></div>'}
const read=e=>{const i=e.target.closest?.('.ch i');if(!i)return;i.parentNode.querySelectorAll('.on').forEach(x=>x.classList.remove('on'));i.classList.add('on');i.closest('.card').querySelector('[data-read]').textContent=i.dataset.t};
document.addEventListener('pointerover',read);document.addEventListener('pointerdown',read);

/* ---- queue */
let Q={items:[]},picked=new Set();const keyOf=i=>i.kind+':'+i.id;
async function loadQueue(){Q=await api('queue');const there=new Set(Q.items.map(keyOf));picked=new Set([...picked].filter(k=>there.has(k)));showQueue();loadRest()}
function badge(){$('#h').textContent='Panel'+(Q.waiting?' · '+Q.waiting+' bekleyen':'');document.title=(Q.waiting?'('+Q.waiting+') ':'')+'Panel'}
const nameBtn=(id,hidden)=>btn('name',hidden?'Adı göster':'Adı gizle',{id,h:hidden?0:1});
const whose=i=>i.author?'“'+esc(i.author)+'” adıyla':i.name_hidden?'adı gizlendi':'anonim';
const pieces=l=>l&&l.length?'<div class="m">'+esc(l.join(', '))+'</div>':'';
function item(i){const m=(Q.now-i.since)/60,share=i.kind==='share',s=i.summary||{};
 return '<div class="card it'+(i.level==='late'?' late':'')+'" data-item="'+esc(keyOf(i))+'"><label class="c"><input type="checkbox" aria-label="Seç"'+(picked.has(keyOf(i))?' checked':'')+' data-pick="'+esc(keyOf(i))+'"></label><div>'+
 (i.image?'<a href="'+esc(i.image)+'" target="_blank" rel="noopener noreferrer"><img src="'+esc(i.image)+'" alt="Paylaşılan görsel" loading="lazy"></a>':'')+
 '<div class="wait'+(i.level==='ok'?'':' e')+'">'+(m<1?'Yeni geldi':span(m)+' bekliyor')+(i.level==='late'?' · 24 saati geçti':'')+'</div>'+
 (share?'<b>'+esc(i.title)+'</b>'+(i.status==='pending'?' <span class="tag">gizli</span>':'')+'<div>Keşfet · '+Object.entries(i.reasons).map(([k,v])=>v+' '+esc(WHY[k]||k)).join(', ')+'</div>'+pieces(i.items)+
  '<div class="m">'+esc(i.email||i.user_id)+' · '+whose(i)+'</div>'
 :'<b>'+(i.target==='image'?'Görsel bildirimi':'Açıklama bildirimi')+'</b><div>İçerik · '+esc(WHY[i.reason]||i.reason)+'</div>'+(i.note?'<div>“'+esc(i.note)+'”</div>':'')+
  '<div class="m">'+esc(i.email||i.user_id)+'</div><details><summary>Kombin özeti</summary><b>'+esc(s.title)+'</b>'+pieces(s.items)+(s.text?'<p class="gap">'+esc(s.text)+'</p>':'')+'</details>')+
 '<div class="row gap">'+btn('one','Sorun yok',{k:keyOf(i),v:'approve'})+(share?btn('one','Kaldır',{k:keyOf(i),v:'remove'},'d')+btn('ban','Men et',{id:i.user_id})+(i.named?nameBtn(i.user_id,i.name_hidden):''):'')+'</div></div></div>'}
function showQueue(){badge();const l=Q.items;$('#queue').innerHTML='<h2>Bekleyen bildirimler</h2>'+(l.length?l.map(item).join('')+'<div id="bar"></div>':'<div class="card m">Bekleyen bildirim yok.</div>')+'<div id="rest"></div>';bar()}
function bar(){const b=$('#bar');if(!b)return;const all=Q.items.length,texts=[...picked].some(k=>k.startsWith('report:')),c=picked.size;
 b.innerHTML='<button data-act="all">'+(c===all?'Seçimi kaldır':'Tümünü seç')+'</button><button class="p" data-act="bulk" data-v="approve"'+(c?'':' disabled')+'>Sorun yok'+(c?' ('+c+')':'')+'</button><button class="d" data-act="bulk" data-v="remove"'+(c&&!texts?'':' disabled')+'>Kaldır'+(c&&!texts?' ('+c+')':'')+'</button>'+
 (texts?'<span class="m" style="flex-basis:100%">İçerik bildiriminde kaldırılacak bir paylaşım yok, bu yüzden Kaldır kapalı.</span>':'')}
async function act(action,keys){if(action==='remove'&&!confirm((keys.length>1?keys.length+' paylaşım':'Paylaşım')+' kaldırılsın mı? Görselleri silinir, geri alınamaz.'))return;
 try{for(let i=0;i<keys.length;i+=100)await api('queue',{action,items:keys.slice(i,i+100).map(k=>{const j=k.indexOf(':');return{kind:k.slice(0,j),id:k.slice(j+1)}})})}finally{keys.forEach(k=>picked.delete(k));loadQueue()}}
async function loadRest(){const [d,r]=await Promise.all([api('discover'),api('reports')]),c=d.counts||{},done=r.reports.filter(x=>x.resolved);
 $('#rest').innerHTML=(d.storage?'':'<div class="card e gap">Görsel deposu (R2) ayarlı değil: görselli kombinler paylaşılamaz.</div>')+'<h2>Keşfet</h2><p class="m">Yayında '+(c.live||0)+' · gizli '+(c.pending||0)+' · kaldırılan '+(c.removed||0)+(d.trash?' · silinmeyi bekleyen görsel '+d.trash:'')+'. 3 farklı kişinin bildirdiği paylaşım kendiliğinden gizlenir.</p>'+
 more('Son paylaşımlar ('+d.recent.length+')',d.recent.map(s=>'<div class="gap" data-share="'+esc(s.id)+'">'+(s.image?'<img src="'+esc(s.image)+'" alt="" loading="lazy" style="width:44px;height:60px;object-fit:cover;border-radius:8px;float:right">':'')+'<b>'+esc(s.title)+'</b><div class="m">'+esc(s.email||s.user_id)+' · '+whose(s)+' · '+ago(s.created)+' · '+s.likes+' beğeni, '+s.saves+' kaydetme, '+s.wears+' giyeceğim</div><div class="row gap">'+btn('one','Kaldır',{k:'share:'+s.id,v:'remove'},'d')+btn('ban','Men et',{id:s.user_id})+(s.named?nameBtn(s.user_id,s.name_hidden):'')+'</div></div>').join('')||'<p class="m">Henüz paylaşım yok.</p>','recent')+
 more('Men edilenler ('+d.bans.length+')',rows(d.bans.map(b=>[esc(b.email)+'<div class="m">'+ago(b.created)+'</div>',btn('unban','Geri al',{id:b.id})]),'Men edilen yok'),'bans')+
 more('Çözülen içerik bildirimleri ('+done.length+')',rows(done.map(x=>[esc(WHY[x.reason]||x.reason)+(x.note?' · “'+esc(x.note)+'”':'')+'<div class="m">'+esc(x.email||x.user_id)+' · '+ago(x.created)+'</div>',btn('reopen','Geri al',{id:x.id})])),'done')}

/* ---- numbers */
async function loadStats(){const d=await api('stats'),l=d.limits.filter(x=>x.level!=='ok'),w=$('#warn');
 w.className='card'+(l.some(x=>x.level==='full')?' full':'');w.innerHTML=l.map(x=>'<div class="'+(x.level==='full'?'e':'w')+'"><b>'+(x.level==='full'?'Doldu: ':'Dolmak üzere: ')+'</b>'+esc(x.label)+' %'+n(x.pct)+'</div>').join('');
 const S=k=>d.series.map(x=>({day:x.day,v:x[k]})),P=d.plans,pr=d.products_30d,pt=pr.cheap+pr.fallback+pr.failed,pp=v=>pt?Math.round(v*100/pt):0;
 const steps=f=>rows(f.map((s,i)=>[esc(s.label),n(s.n)+(i&&f[0].n?' <span class="m">%'+Math.round(s.n*100/f[0].n)+'</span>':'')]));
 $('#sum').innerHTML='<h2>Genel</h2><div class="grid">'+tile('Toplam kullanıcı',n(d.users),'+'+n(d.new_7d)+' son 7 gün')+tile('Bugün aktif',n(d.dau))+tile('Haftalık aktif',n(d.wau))+tile('Aylık aktif',n(d.mau),n(d.returning_30d)+' kişi kayıttan sonra yine geldi')+tile('Bugün kombin',n(d.outfits_today))+tile('30 günde kombin',n(d.outfits_30d))+'</div>'+
 '<h2>Son 30 gün</h2>'+chart('Günlük aktif',S('active'))+chart('Yeni hesap',S('signups'))+chart('Kombin',S('outfits'))+
 '<h2>Planlar</h2><div class="card"><table><tr><th></th><th>Premium</th><th>Plus</th></tr>'+[['Ücretli abone','paid'],['Ücretsiz deneme (7 gün)','trial'],['Hediye ya da davet','gift']].map(([t,k])=>'<tr data-plan="'+k+'"><td>'+t+'</td><td>'+P[k].premium+'</td><td>'+P[k].plus+'</td></tr>').join('')+'</table><p class="m">Mağaza test satın almaları ve inceleme hesabı sayılmaz. Mağaza planı, kullanıcı uygulamayı açınca güncellenir.</p></div>'+
 '<h2>Kim kullanıyor?</h2><div class="two"><div class="card" id="ages"><h3>Yaş aralığı</h3>'+rows(d.ages.rows.map(a=>[a.label,n(a.n)+' <span class="m">%'+a.pct+'</span>']))+'<p class="m">'+n(d.ages.answered)+' kişi cevapladı, '+n(d.ages.declined)+' kişi belirtmek istemedi. Bütün zamanların toplamı; kimin ne dediği tutulmaz.</p></div>'+
 '<div class="card" id="sections"><h3>Giyim bölümü</h3>'+rows([['Kadın',n(d.sections.womenswear)],['Erkek',n(d.sections.menswear)],['Seçilmemiş',n(d.sections.none)]])+'</div></div>'+
 '<h2>Son 30 günde</h2><div class="two"><div class="card"><h3>Misafirden hesaba</h3>'+steps(d.funnels.guest)+'</div><div class="card"><h3>Deneme teklifinden satın almaya</h3>'+steps(d.funnels.offer)+'</div><div class="card"><h3>Özellik kullanımı</h3>'+rows(d.features.map(f=>[esc(f.label),n(f.n)]))+'</div>'+
 '<div class="card"><h3>Ürün fotoğrafı</h3>'+rows([['Toplam deneme',n(pt)],['Ucuz model','%'+pp(pr.cheap)],['Yedek model','%'+pp(pr.fallback)],['Başarısız','%'+pp(pr.failed)]])+'</div>'+
 '<div class="card"><h3>Davetler</h3>'+rows([['Toplam davet',n(d.invites.total)],['İlk kombinini yapan',n(d.invites.qualified)],...d.invites.top.map(t=>['<span class="m">'+esc(t.who)+'</span>',t.qualified+' / '+t.invited])])+'</div></div>'+
 more('Son 7 günde olaylar',rows(d.events_7d.map(e=>[esc(EV[e.name]||e.name),n(e.n)])));
 const c=d.costs;$('#cost').innerHTML='<h2>Tahmini harcama</h2><div class="grid">'+tile('Bugün (tahmini)',tl(c.today))+tile('Son 7 gün (tahmini)',tl(c.week))+tile('Son 30 gün (tahmini)',tl(c.month))+'</div><div class="gap"></div>'+chart('Günlük harcama (tahmini)',c.days.map(x=>({day:x.day,v:x.tl})),tl)+
 '<div class="card"><h3>Neye gitti? (tahmini)</h3><table><tr><th>İşlem</th><th>7 gün</th><th>30 gün</th></tr>'+c.items.filter(i=>i.n30).map(i=>'<tr><td>'+esc(i.label)+'<div class="m">'+n(i.n30)+' kez, tanesi '+tl(i.unit)+'</div></td><td>'+tl(i.tl7)+'</td><td>'+tl(i.tl30)+'</td></tr>').join('')+'</table><p class="m">Sayaçlar ve ortalama fiyatlarla hesaplanır, fatura değildir. Kur: 1 $ = '+n(c.rate)+' TL.</p></div>'+
 '<h2>Bugünkü sınırlar</h2><div class="card">'+d.limits.map(x=>'<div data-limit="'+x.key+'"><div class="cr"><span>'+esc(x.label)+(x.level==='full'?' <b class="e">doldu</b>':x.level==='warn'?' <b class="w">dolmak üzere</b>':'')+'</span><span class="m">%'+n(x.pct)+'</span></div><div class="m">'+n(x.used)+' / '+n(x.limit)+'</div><div class="mt '+x.level+'"><i style="width:'+Math.min(100,x.pct)+'%"></i></div></div>').join('')+'<p class="m">Her gece 03.00’te sıfırlanır. Veritabanı sayıları Cloudflare’in her cevapta bildirdiği satırlardan toplanır.</p></div>'}

/* ---- accounts */
$('#users').innerHTML='<h2>Kullanıcı bul</h2><form id="find" class="row"><input id="mail" type="search" inputmode="email" autocomplete="off" autocapitalize="none" placeholder="E-posta ya da başı" aria-label="E-posta" style="flex:1 1 200px"><button class="p">Ara</button></form><div id="found" class="gap"></div><div id="user"></div>';
$('#find').onsubmit=async e=>{e.preventDefault();$('#user').innerHTML='';const l=(await api('users/find',{email:$('#mail').value})).users;
 $('#found').innerHTML=l.length?'<div class="card">'+rows(l.map(u=>[esc(u.email)+(u.blocked?' <span class="tag">engelli</span>':'')+'<div class="m">'+PLAN[u.tier]+'</div>',btn('open','Aç',{id:u.id})]))+'</div>':'<div class="card m">Bu adresle başlayan hesap yok. En az 2 harf yaz.</div>';if(l.length===1)openUser(l[0].id)};
let U=null;
async function openUser(id){const u=U=await api('users/open',{id}),p=u.plan,a=u.activity,g=u.granted;
 $('#user').innerHTML='<h2>'+esc(u.email||u.id)+'</h2><div class="card"><p id="plan"><b>'+PLAN[p.tier]+'</b>'+(p.source?' · '+SRC[p.source]:'')+(p.trial?' · 7 günlük deneme':'')+(p.test?' · test satın alması':'')+'</p><p class="m">'+(p.source?(p.until?date(p.until)+' tarihine kadar':'Süresiz'):'')+'</p>'+
 '<p class="m">Kayıt: '+date(u.created)+' · '+esc(u.providers.map(x=>({password:'şifre',google:'Google',apple:'Apple'}[x]||x)).join(', '))+' · Son kullanım: '+(u.seen_day?day(u.seen_day):'bilinmiyor')+'</p>'+(u.blocked?'<p><span class="tag">engelli</span></p>':'')+(u.banned?'<p><span class="tag">Keşfet’ten men edildi</span></p>':'')+(u.name_hidden?'<p><span class="tag">adı gizli</span></p>':'')+
 '<h3 class="gap">Plan ver</h3><div class="row"><select id="tier" aria-label="Plan" style="flex:1 1 140px"><option value="premium">Premium</option><option value="plus">Premium Plus</option></select><select id="days" aria-label="Süre" style="flex:1 1 120px"><option value="7">7 gün</option><option value="30" selected>30 gün</option><option value="90">90 gün</option><option value="365">1 yıl</option><option value="">Süresiz</option></select>'+btn('give','Planı ver',{},'p')+'</div>'+
 (g?'<p class="m gap">Hesaptaki hediye: '+esc(PLAN[g.tier]||g.tier)+', '+(g.until?date(g.until)+' tarihine kadar':'süresiz')+(g.invites?' (davetle kazanılmış olabilir)':'')+'</p>':'')+
 '<div class="row gap">'+(g?btn('take','Hediye planı geri al'):'')+btn('block',u.blocked?'Engeli kaldır':'Hesabı engelle',{id:u.id,b:u.blocked?0:1},u.blocked?'':'d')+nameBtn(u.id,u.name_hidden)+'</div>'+(p.source==='store'?'<p class="m gap">Mağaza aboneliği buradan iptal edilemez.</p>':'')+'</div>'+
 '<div class="card"><h3>Sayaçlar</h3>'+rows(u.counters.map(c=>[esc(c.label)+' <span class="m">'+esc(c.period)+'</span>',n(c.used)+' / '+n(c.limit)]).concat(u.credits?[['Ek paketten kalan ürün fotoğrafı',n(u.credits)]]:[]))+'</div>'+
 chart('İşlem',a.days.map(d=>({day:d.day,v:d.n})))+'<div class="card"><h3>Son 30 gün</h3>'+rows(a.kinds.map(k=>[esc(KIND[k.kind]||k.kind)+'<div class="m">son: '+ago(k.last)+'</div>',n(k.n)]).concat([['Farklı ağ',n(a.networks)]]))+'</div>'+
 '<div class="card"><h3>Keşfet ve bildirimler</h3>'+rows([['Yayında paylaşım',n(u.shares.live)],['Gizli',n(u.shares.pending)],['Kaldırılan',n(u.shares.removed)],['Paylaşımlarına gelen bildirim',n(u.reports.received)],['Kendi gönderdiği bildirim',n(u.reports.sent)]])+'</div>'}

/* ---- security */
async function loadSafe(){const [a,g]=await Promise.all([api('activity'),api('audit')]),max=Math.max(1,...a.hours),bad=a.users.filter(u=>u.flags.length);
 const one=u=>'<div class="card" data-user="'+esc(u.id)+'"><b>'+esc(u.email)+'</b>'+(u.blocked?' <span class="tag">engelli</span>':'')+(u.flags.length?'<div class="e">'+esc(u.flags.join(' · '))+'</div>':'')+'<div class="m">'+(u.last?'Son işlem '+ago(u.last):'Son 7 günde işlem yok')+' · '+u.networks+' ağ</div><div class="m">24 saatte '+u.today.recommend+' kombin, '+u.today.swap+' değiştirme, '+u.today.render+' görsel, toplam '+u.total_24h+' · 7 günde '+u.total_7d+' · en yoğun saat '+u.peak_hour+'</div>'+
  (u.id.startsWith('u_')?'<div class="row gap">'+btn('open','Hesabı aç',{id:u.id})+btn('block',u.blocked?'Engeli kaldır':'Engelle',{id:u.id,b:u.blocked?0:1},u.blocked?'':'d')+'</div>':'')+'</div>';
 $('#safe').innerHTML='<h2>Son işlemler</h2><div class="card" id="audit">'+rows(g.audit.slice(0,20).map(did),'Henüz işlem yok')+(g.audit.length>20?'<details><summary>Daha eski</summary>'+rows(g.audit.slice(20).map(did))+'</details>':'')+'<p class="m">Paneldeki her değişiklik 1 yıl saklanır.</p></div>'+
 '<h2>Güvenlik · son 7 gün</h2><div class="grid">'+tile('Şüpheli hesap',bad.length,'işaretli kullanıcı')+tile('3+ hesaplı ağ',a.shared_networks.length,'aynı internet bağlantısı')+tile('Engelli hesap',a.blocked.length)+'</div>'+
 '<div class="card gap"><div class="cr"><h3>Saatlere göre işlem</h3><span class="m" data-read></span></div><div class="ch">'+a.hours.map((v,h)=>'<i data-t="'+h+'.00: '+v+'"><u style="height:'+v/max*100+'%"></u></i>').join('')+'</div><div class="ax"><span>0.00</span><span>12.00</span><span>23.00</span></div></div>'+
 '<h2>Kullanıcı etkinliği</h2><div id="act">'+(a.users.map(one).join('')||'<div class="card m">Henüz kayıt yok.</div>')+'</div><p class="m gap">İşlem kayıtları 30 gün tutulur; IP adresleri sadece tuzlanmış özet olarak saklanır.</p>'}
const did=x=>[esc(DID[x.action]||x.action)+(x.detail?' · '+esc(x.detail):'')+(x.target?'<div class="m">'+(x.kind==='user'?'':x.kind==='share'?'Paylaşım ':'Bildirim ')+esc(x.target)+'</div>':''),'<span class="m">'+date(x.ts)+'</span>'];

/* ---- settings */
async function loadSet(){const [m,s]=await Promise.all([api('maintenance'),api('discover/switch')]);showMnt(m);showSwitch(s)}
function showSwitch(s){$('#dsw').innerHTML='<h2>Keşfet · '+(s.on?'açık':'<span class="e">kapalı</span>')+'</h2><div class="card"><p class="m">'+(s.on?'Kapatınca uygulamada Keşfet’in bütün girişleri ve paylaşma düğmeleri kaybolur. Paylaşımlar, beğeniler ve kaydedilenler silinmez; açınca geri gelir.':'Keşfet uygulamada görünmüyor. Hiçbir şey silinmedi. Kuyruktaki bildirimlere bakmaya devam edebilirsin.')+'</p><div class="row gap">'+(s.on?btn('dsw','Keşfet’i kapat',{on:0},'d'):btn('dsw','Keşfet’i aç',{on:1},'p'))+'</div></div>'}
function showMnt(m){$('#mnt').innerHTML='<h2>Bakım modu · '+(m.on?'<span class="e">açık</span>':'kapalı')+'</h2><div class="card"><p class="m">'+(m.on?'Başlangıç: '+ago(m.since)+'. Uygulamayı kimse kullanamıyor; bu panel çalışmaya devam ediyor.':'Açınca herkes uygulama yerine logo ve aşağıdaki yazıyı görür. Kapatınca uygulama en geç yarım dakikada kendiliğinden geri gelir.')+'</p>'+
 '<p class="gap"><label for="mTr">Yazı (Türkçe)</label></p><textarea id="mTr" rows="2" maxlength="200" placeholder="Kısa bir bakımdayız, birazdan döneceğiz.">'+esc(m.tr)+'</textarea><p class="gap"><label for="mEn">Yazı (İngilizce)</label></p><textarea id="mEn" rows="2" maxlength="200" placeholder="We’re doing a little maintenance. We’ll be right back.">'+esc(m.en)+'</textarea><p class="m">Boş bırakırsan kutuda soluk görünen hazır yazı çıkar.</p>'+
 '<div class="row gap">'+(m.on?btn('mnt','Bakımı bitir',{on:0},'p')+btn('mnt','Yazıyı güncelle',{on:1,text:1}):btn('mnt','Bakımı başlat',{on:1},'d'))+'</div></div>'}
$('#set').innerHTML='<div id="mnt"></div><div id="dsw"></div><h2>Mağaza inceleme hesabı</h2><div class="card"><p class="m">Google Play ve App Store incelemesi için Premium Plus bir test hesabı kurar (örnek günlük girişleriyle). Her basışta şifre yenilenir ve eski oturumlar kapanır.</p><div class="row gap"><input id="revMail" value="review@example.com" aria-label="İnceleme e-postası" style="flex:1 1 220px"><select id="revLoc" aria-label="Dil" style="flex:1 1 120px"><option value="tr">Türkçe</option><option value="en">English</option></select>'+btn('review','Oluştur ya da yenile',{},'p')+'</div><div id="revOut"></div></div>';

/* ---- tabs and taps */
const TABS=[['queue','Kuyruk',loadQueue],['sum','Özet',loadStats],['cost','Maliyet',loadStats],['users','Kullanıcılar',null],['safe','Güvenlik',loadSafe],['set','Ayarlar',loadSet]];
$('nav').innerHTML=TABS.map(([id,t])=>'<button role="tab" data-tab="'+id+'">'+t+'</button>').join('');
function show(id,load=true){const t=TABS.find(x=>x[0]===id)||TABS[0];TABS.forEach(([x])=>{$('#'+x).hidden=x!==t[0];$('[data-tab='+x+']').setAttribute('aria-selected',x===t[0])});
 history.replaceState(null,'','#'+t[0]);$('[data-tab='+t[0]+']').scrollIntoView({block:'nearest',inline:'nearest'});if(load&&t[2])t[2]().catch(()=>{})}
const ACT={one:d=>act(d.v,[d.k]),bulk:d=>act(d.v,[...picked]),all:()=>{picked=picked.size===Q.items.length?new Set():new Set(Q.items.map(keyOf));document.querySelectorAll('[data-pick]').forEach(c=>c.checked=picked.has(c.dataset.pick));bar()},
 ban:async d=>{if(confirm('Bu kullanıcı Keşfet’ten men edilsin mi? Paylaşımları görünmez olur ve yeni paylaşım yapamaz.')){await api('discover/ban',{id:d.id,banned:true});loadQueue()}},
 name:async d=>{const h=d.h==='1';if(confirm(h?'Bu hesabın adı gizlensin mi? Bütün paylaşımları anonim olur, yenileri de adla paylaşılamaz.':'Ad yeniden görünsün mü?')){await api('users/name',{id:d.id,hidden:h});$('#queue').hidden?openUser(d.id):loadQueue()}},
 dsw:async d=>{const on=d.on==='1';if(!on&&!confirm('Keşfet kapansın mı? Uygulamada görünmez olur, hiçbir şey silinmez.'))return;showSwitch(await api('discover/switch',{on}))},
 unban:async d=>{await api('discover/ban',{id:d.id,banned:false});loadRest()},reopen:async d=>{await api('reports/resolve',{id:d.id,resolved:false});loadQueue()},
 open:async d=>{show('users');await openUser(d.id);$('#user').scrollIntoView()},
 give:async()=>{const tier=$('#tier').value,d=$('#days').value;if(confirm(PLAN[tier]+' planı '+(d?d+' gün':'süresiz')+' verilsin mi?')){await api('users/plan',{id:U.id,tier,days:d?+d:null});openUser(U.id)}},
 take:async()=>{if(confirm('Hediye plan geri alınsın mı?')){await api('users/plan',{id:U.id,tier:null});openUser(U.id)}},
 block:async d=>{const b=d.b==='1';if(confirm(b?'Bu hesap engellensin mi? Oturumu kapanır ve tekrar giremez.':'Engel kaldırılsın mı?')){await api('block',{id:d.id,blocked:b});$('#safe').hidden?openUser(d.id):loadSafe()}},
 mnt:async d=>{const on=d.on==='1';if(on&&!d.text&&!confirm('Bakım başlasın mı? Bitirene kadar uygulamayı kimse kullanamaz.'))return;showMnt(await api('maintenance',{on,tr:$('#mTr').value,en:$('#mEn').value}))},
 review:async()=>{if(!confirm('İnceleme hesabı kurulsun mu? Varsa şifresi değişir.'))return;const d=await api('review-account',{email:$('#revMail').value.trim(),locale:$('#revLoc').value});$('#revOut').innerHTML='<div class="card gap"><div>E-posta: <b>'+esc(d.email)+'</b></div><div>Şifre: <b style="font-family:ui-monospace,monospace">'+esc(d.password)+'</b></div><p class="m">Şifre sadece şimdi görünür. Play Console ve App Store Connect’teki inceleme notuna yaz.</p></div>'}};
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.tab)return show(b.dataset.tab);if(!b.dataset.act)return;b.disabled=true;try{await ACT[b.dataset.act](b.dataset)}catch(x){}finally{b.disabled=false;if(b.closest('#bar'))bar()}});
document.addEventListener('change',e=>{const k=e.target.dataset?.pick;if(k){e.target.checked?picked.add(k):picked.delete(k);bar()}});
$('#out').onclick=async()=>{await api('logout',{}).catch(()=>{});location.reload()};
const start=location.hash.slice(1);show(start||'queue',false);loadQueue().catch(()=>{});loadStats().catch(()=>{});if(!['','queue','sum','cost'].includes(start))show(start);
</script></body></html>"""
