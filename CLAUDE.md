# Sensea

Duyguya göre kombin öneren uygulama. Kullanıcı nasıl hissettiğini yazar; Claude duyguları analiz eder, duygunun renk paletinden iki kombin kurar. İsteğe bağlı olarak gerçekçi bir model fotoğrafı ve beyaz fonda parça fotoğrafları üretilir.

- **Canlı web/PWA:** https://sensea-web.onrender.com
- **API:** https://sensea-api.onrender.com (`/health`, `/docs`, `/admin`, `/kvkk`, `/privacy`, `/terms`, `/account-deletion`)
- **Repo:** monorepo, `backend/` (FastAPI) + `mobile/` (Expo). Varsayılan dal `main`.

## Proje sahibiyle çalışma kuralları

- **Dil:** Kullanıcıyla her zaman **Türkçe**, sade ve anlaşılır konuş. Kod, commit mesajları ve kod yorumları İngilizce kalabilir.
- **Kendi yapabildiğini yap:** Yapabildiğin her şeyi kendin yap. Sadece kullanıcının yapması gerekenleri (hesap açmak, anahtar almak, Render'a değer girmek) adım adım, sohbette söyle.
- **Gereksiz dosya yok:** Rehber, özet ya da not için `.md` dosyası oluşturma; proje klasörünü doldurma. Talimatları sohbette ver.
- **Maliyetler TL olarak:** Maliyet sorulduğunda Türk lirası olarak söyle; güncel kuru araştır.
- **Arayüz testi:** Ekranları iPhone 13 (390×844) ve iPhone 17 Pro Max (440×956) boyutlarında, açık ve koyu temada dene. iPhone SE yeterli değil.
- **Bitmeden önce:** "Bitti" demeden önce `tsc`, `eslint`, `pytest` ve ilgili E2E testlerini (`e2e/`) çalıştır, ekranları kendin kontrol et.

## Güvenlik kuralları (kesin)

- **Anahtarlar:** API anahtarları ve token'lar asla sohbete, koda ya da git'e girmez. Sadece Render Environment, EAS env, GitHub Secrets veya yerel `.env` dosyalarında durur (`.env` git'te yok sayılıyor). Kullanıcının yapıştırdığı bir değeri tekrar etme, hiçbir yere kaydetme.
- **`SENSEA_DEV_TIERS`:** Canlı API'de **asla** açılmaz. Bu değişken `X-Dev-Tier` başlığıyla ücretli planları taklit etmeye izin verir; sadece yerel testte kullanılır.
- **Cloudflare token'ı:** Sadece D1 düzenleme yetkisine sahip.
- **Admin paneli:** `/admin` ve `/admin/api/*` sadece `SENSEA_ADMIN_KEY` ile açılır; anahtar yanlışsa 404 döner.

## Mimari

### Backend (`backend/app`)
| Dosya | Görevi |
|---|---|
| `main.py` | FastAPI uç noktaları, limitler, bot koruması, KVKK/gizlilik/kullanım koşulları/hesap silme HTML sayfaları, içerik bildirimi, inceleme hesabı |
| `llm.py` | Claude çağrıları (`claude-haiku-5-5`, tool use): öneri, parça değiştirme, parça açıklaması (EN), fotoğraf kontrolü, ürün fotoğrafı sadakat kontrolü (`check_product`), gardırop etiketleme (`details`: desen/logo, EN) |
| `postprocess.py` | Model çıktısını doğrulama ve temizleme: duygu normalizasyonu (`MIN_SHARE`), kaçınılan renkler, sızan tool-call etiketlerini temizleme (`clean_text`, `split_leak`) |
| `color_science.py`, `catalog.py` | Duygu → renk paleti, parça türleri |
| `color_validation/` | Deterministik renk doğrulama ve düzeltme (OKLCH): duygu rengi korunur, en fazla 2 canlı renk, uyumsuz canlı çiftler, birbirine çok yakın koyu tonlar, kaçınılan renkler, renk adı–hex uyumu |
| `weather_rules.py` | Hava kuralları (kodla zorunlu): dış giyim tercihi, ayakkabı, şort, sıcakta mont kaldırma |
| `outfit_pairs.py`, `seen_outfits.py` | Hangi parça hangi parçayla giyilir: Pinterest'te not edilen 936 kombin (tür + renk) ve ondan öğrenen kurallar |
| `coverage.py`, `recents.py` | Kombinin ne kadar açık olacağı (kadın bölümü); son 10 kombini tekrar önermeme |
| `taste.py` | Tanışma tercihleri: stil ağırlıkları ve kalıbın prompt satırları, kalıba yakın parça (`prefer_cut`), kaçınılan türün yerine başka tür (`replace_avoided`) |
| `wardrobe_first.py` | Gardırop öncelikli kombin: uyan gardırop parçası kullanılır, uymayan/eksik yer öneriyle dolar; parça değiştirme adayları (`swap_candidates` `postprocess.py`'de) |
| `images.py` | fal.ai (FLUX.2 pro model fotoğrafı; FLUX.2 turbo parça fotoğrafları, yedek schnell, son deneme pro), isteğe bağlı Gemini, gardırop ürün fotoğrafı (`product_photo`, ortak stil `PACKSHOT_STYLE`), gardırop arka plan temizleme (`remove_background`, `clean_cutout`), demo görseller |
| `garment_color.py` | Gardırop parçasının gerçek kumaş rengi: fotoğraftan ölçme (`measure`, `true_colour`) ve ürün fotoğrafını o renge çekme (`match_shot`) |
| `tryon.py` | "Model üzerinde dene": mankeni gardırop parçalarıyla adım adım giydirme (katmanlar), Claude karşılaştırması, tek yeniden çizim |
| `discover_api.py`, `discover.py`, `discover_feed.py` | Keşfet: uç noktalar; paylaşılan alanlar, görsel hazırlama ve veritabanı; filtre ve sıralama (saf fonksiyonlar) |
| `look_photos.py` | Kombinlerin gerçekçi görselleri hesapta: yükleme, sadece sahibine okuma, bir hafta kuralı |
| `storage.py` | Paylaşılan görsellerin deposu: gizli Cloudflare R2 (S3 imzası burada, SDK yok); yerelde `<db>.media` klasörü |
| `accounts.py` | Hesaplar: scrypt şifre, sha256 oturum token'ı, Google/Apple ID token (PyJWT JWKS), Resend ile şifre sıfırlama, davetler, paylaşımlar, engelleme, KVKK onayı |
| `entitlements.py` | Planlar (`LIMITS`), kullanım sayaçları (`_day`/`_week`/`_month`), olay sayımı, güvenlik kaydı (`activity`, 30 gün) |
| `admin.py` | Panel HTML'i, istatistikler, Bildirimler (çözüldü işareti), mağaza inceleme hesabı kartı, güvenlik/etkinlik görünümü, herkese açık oylama sayfası (`/s/<id>`) |
| `d1.py` | D1 istekleri: aynı anda bekleyen sorguları tek istekte birleştirir, isteklerin hızını sınırın altında tutar, güvenliyse tekrar dener |
| `guard.py` | Her isteğin geçtiği iki koruma: gövde boyutu sınırı ve bağlantı kopunca sonucu saklama |
| `maintenance.py` | Bakım modu: `settings` tablosundaki anahtar ve yazı (10 sn önbellek) |
| `billing.py` | Stripe (kapalı; Türkiye desteklenmiyor, web ödemesi bilerek kapalı tutuluyor) |

- **Veritabanı:** Yerelde SQLite. Canlıda Cloudflare D1 (`sensea_db`, id `c6efae3a-659b-4b4c-abd1-4d6f63399fbe`), REST üzerinden `_q` ile. D1 SQLite'tan katıdır: bir sorguda en fazla 5 `SELECT` birleşir (`UNION`), sayılar metin olarak gider (hesaplanan değerle karşılaştırırken `CAST(? AS INTEGER)`). Yerel veritabanı da aynı kurallarla çalışır (`tests/test_d1.py`); bu yüzden Keşfet canlıda hiç açılmamıştı.
- **D1 istek sınırı (`d1.py`, 26 Aralık 2026):** Cloudflare REST API'si bütün hesap için 5 dakikada 1200 isteğe izin verir; aşılınca 5 dakika boyunca **her** isteği reddeder. Eskiden her sorgu ayrı istekti: yük testinde 5 dakikada ~40 kişi sunucuyu kilitliyordu. Şimdi aynı anda bekleyen sorgular tek istekte gider (en çok 100 sorgu, tek transaction), hız `SENSEA_D1_BURST` (300) + saniyede `SENSEA_D1_RATE` (2,8) ile sınırlıdır; aynı test 20 saniyede 150 kişiyi (0,1 CPU) ve 350 kişiyi (0,5 CPU) hatasız taşıdı.
  - Birbirine bağlı olmayan sorguları döngüde tek tek bekleme, `asyncio.gather` ile birlikte sor: kendiliğinden tek istek olurlar. Cevabı büyük olabilecek sorguya `alone=True` ver (D1 cevabı en çok 50 MB, sunucunun belleği 512 MB).
  - Yazma sorgusu, ulaşıp ulaşmadığı belli değilse tekrarlanmaz (hak iki kez düşmesin). Veritabanı cevap vermiyorsa istek 503 `SERVER_BUSY` alır.
  - Sınır ve sayaçlar (`_burst`, `KeepResults`) bellekte durur: sunucu **tek kopya** çalışmalı. İkinci kopyadan önce bunlar ortak bir yere taşınmalı ve D1'e istekler bir Worker üzerinden gitmeli.
  - Ücretsiz Cloudflare planında günde 100.000 satır yazma, 5 milyon satır okuma, veritabanı başına 500 MB; aşılınca sorgular hata verir. Gardırop fotoğrafları (`p:`) D1'de durur, parça başına ~0,2 MB.
- **Kaybolmayan sonuç (`guard.KeepResults`, `mobile/src/lib/keepAsking.ts`):** Kombin, görsel, giydirme, ürün fotoğrafı ve etiketleme istekleri `X-Request-Key` taşır. Telefon kilitlenip bağlantı kopsa da sunucu işi bitirir, cevabı 10 dakika bellekte tutar (toplam 40 MB); uygulama aynı anahtarla en çok iki kez yeniden sorar ve aynı sonucu alır, ikinci hak düşmez. 5xx cevaplar saklanmaz. Uzun süren ve hak düşen yeni bir istek eklersen `callKept` kullan.
- **İstek boyutu:** 16 MB'tan büyük gövde 413 `TOO_LARGE` alır (`SENSEA_MAX_BODY_MB`).
- **Bağımlılıklar:** `requirements.txt` tam sürümlerle sabittir; yükseltirken testleri çalıştır.
- **Şema:** Yeni sütunlar `accounts.ADDED_COLUMNS` ile çalışma anında eklenir (sadece eksik olanlar). Kurulum komutları `Usage.setup` ile tek istekte gider: ücretsiz sunucu her uyandığında tekrar çalışır ve her D1 isteği bekletir, tek tek `_q` ile çalıştırma. Yeni tablolar `LATER_SCHEMA` ya da `Usage._ensure` içinde. Canlı D1'i yine de **merge'den önce** elle (D1 MCP aracıyla) migrate et.
- **Planlar:** `best_tier` = RevenueCat planı ile `Accounts.server_tier` (admin `granted_tier`/`granted_until`) arasından en yüksek olanı. Sıralama: `TIER_RANK` free 0, premium 1, plus 2.
- **Planlar ve fiyatlar (aylık, mağaza üzerinden):** Premium 149 TL, Premium Plus 299 TL. RevenueCat ürünleri `sensea_premium_monthly` ve `sensea_plus_monthly`; entitlement'lar `premium` ve `plus` (`mobile/src/lib/purchases.ts` ürün kimliğinde `plus` geçiyorsa Plus sayar).
- **Limitler (`entitlements.LIMITS`):**
  - Ücretsiz: günde 3 kombin, haftada 1 gerçekçi görsel (`render_week`, `SENSEA_FREE_RENDERS_WEEK`, sadece giriş yapmış hesaplar).
  - Premium: günde 60 kombin, ayda 30 görsel (`SENSEA_PREMIUM_RENDERS`); 7 günlük ücretsiz denemede 10 (`SENSEA_TRIAL_RENDERS`, `render_limit`).
  - Plus: günde 100 kombin, ayda **60** görsel (`SENSEA_PLUS_RENDERS`), ayda 400 gardırop etiketleme, ayda 60 ürün fotoğrafı (`product_month`, `SENSEA_PRODUCT_PHOTOS_PER_MONTH`), günde 60 ve ayda aylık hakkın 2 katı kadar ürün fotoğrafı denemesi (`product_day` / `product_try_month`, `SENSEA_PRODUCT_ATTEMPTS_PER_DAY` / `_PER_MONTH`; başarısız ve "Tekrar dene" dahil, geri verilmez; günde 20 iken 14 parçada bitiyor, kalan parçalar askılı ve kırışık kalıyordu, 26 Aralık 2026; paket hakkı aylık denemeden düşmez), ücretli ek paketler, ayda 200 ayrı arka plan kaldırma (`cutout_month`, `SENSEA_PLUS_CUTOUTS`), model üzerinde deneme 60 görselin içinden düşer (`tryon_month` 60, `SENSEA_PLUS_TRYONS`), günde 30 deneme çizimi (`tryon_day`, `SENSEA_TRYON_ATTEMPTS_PER_DAY`; başarısızlar dahil).
  - Ücretli planlarda günde 40 gerçekçi görsel denemesi (`render_day`, `SENSEA_RENDER_ATTEMPTS_PER_DAY`): başarısızlar dahil, geri verilmez; dolunca 429 `RENDER_DAILY_LIMIT` (`errRenderDaily`). Aylık hak başarısızlıkta geri verilir.
  - Aylık haklar takvim ayında değil, aboneliğin yenilenme gününde sıfırlanır (`entitlements.cycle`, `store_cycle`, `granted_cycle`; istek başına `main._context` ayarlar). Yoksa ayın sonunda abone olan iki aylık hakkı bir ayda kullanabiliyordu. Bitiş tarihi olmayan hediye plan, mağaza test ortamı ve yerel testte takvim ayı sayılır. Uygulamada "ay başında" yazma, "aboneliğin yenilenince" yaz.
  - Limit değişirse `i18n.ts`'deki paywall metinlerini ve `mobile/store/listing.md`'yi de güncelle. "Sınırsız" yazma.
- **Bot koruması:**
  - Ağ başına günde 3 yeni hesap (`SENSEA_SIGNUPS_PER_IP`).
  - Ağ başına haftada 6 ücretsiz görsel.
  - Tüm ücretsiz kullanıcılar için günlük görsel bütçesi (`SENSEA_FREE_RENDERS_DAILY_BUDGET`, varsayılan 50; dolunca 503 `FREE_RENDERS_PAUSED`).
  - Tek kullanımlık e-posta alan adları engelli.
  - 10 dakikalık istek sınırı (`main._burst`, bellekte): hesap başına 30 (`SENSEA_RATE_LIMIT`). Uygulamanın kendiliğinden gönderdiği `/v1/sync` ve `GET /v1/account` ayrı sayılır (`SENSEA_SYNC_RATE_LIMIT`, 300): eskiden aynı 30'dan düşüyor ve "Kombinimi oluştur"u kilitliyordu. Kendiliğinden giden yeni bir istek eklersen `_signed_in(..., background=True)` kullan. Uyarı metni `errRate`; günlük hak değildir, "bugünlük" yazma.
  - Admin hesap engelleyebiliyor.
  - Çekilemeyen ücretsiz görselde kişinin, ağın ve günlük bütçenin sayacı birlikte geri verilir; var olan hesaba Google/Apple ile giriş ağın yeni hesap hakkını yemez.
- **Hesapsız deneme (`POST /v1/trial`, `GET /v1/trial` uygunluk):**
  - İsteğe bağlıdır: "Şimdi değil" doğrudan hesap açmaya geçirir (sahibinin isteği, 24 Aralık 2026).
  - Karşılamadan sonra `trial` ekranı: tek cümle (≤200), tek kombin, sadece parçalar (`drawing` modu); parça değiştirme ve görsel yok (bunlar sunucuda giriş ister).
  - Sunucu karar verir: kurulum (`X-Install-Id` şart) ve ağ başına günde 1 (`SENSEA_TRIALS_PER_IP`), tüm misafirler için günlük bütçe (`SENSEA_TRIALS_DAILY_BUDGET`, dolunca 503 `TRIALS_PAUSED`). Sayaçlar `usage` tablosunda (`trial:<install>`, `ip:<hash>`), `activity`'de `trial` türü; ham IP saklanmaz.
  - Kombin `trial: true` günlük girişi olarak cihazda durur; hesap açılınca ilk senkronla hesaba taşınır (anahtar `e:<id>`, tekrar gönderim kopya yaratmaz). `profile.trialDone` (cihaza özel) deneme bitince/geçilince `auth`'u doğrudan açar.
  - Olaylar: `trial_view`, `trial_outfit`, `trial_signup`, `trial_skip`.
- **Hava durumu (`weather_rules.py`, `finalize` içinde):**
  - Profilde `outerwear` (true/false/null, senkronlanır, Ayarlar > Stil). Null "evet" sayılır. Bugün ekranında ≤15°C ilk günde bir kez sorulur.
  - Evet/null: ≤5°C ya da kar → kaban/şişme mont; 6–12°C → ceket/trençkot. Hayır: dış giyim eklenmez, ince üst triko/uzun kollu olur.
  - ≥26°C dış giyim kaldırılır (sabitlenen gardırop parçası hariç). Karda bot; yağmurda ya da ≤12°C kapalı ayakkabı (arkası açık kürklü terlik sayılmaz); ≥22°C kürklü ayakkabı yok (`LINED_SHOES`); yağmurda ya da ≤18°C sandalet yok; ≤12°C şort yok. Değişen parçanın rengi korunur.
  - Konum izni karşılamada değil ilk kombin isteğinde sorulur (`locationAsked`, cihaza özel). Reddedilirse kombin hava durumu olmadan üretilir.
  - Prompt aynı kuralları istekteki "Weather rules" satırıyla söyler; parça değiştirmede `weather_rules.piece_ok` uygulanır.
  - Konum ve tahmin süre sınırlıdır (`within`, `src/lib/timeout.ts`): hava servisi yanıt vermezse kombin en çok 10 sn sonra havasız istenir.
- **Kombin mevsimi (sahibinin isteği, 27 Aralık 2026; `mobile/src/lib/season.ts`, `schemas.Day`):**
  - Bugün'de Hava'nın yanında "Mevsim" satırı. Kendiliğinden seçili gelir: önce sıcaklığa, hava yoksa takvime göre (`autoSeason`). Başka mevsim seçilebilir (kışın bahar kombini).
  - İstekte ya gerçek hava ya `season` gider, ikisi birden değil (`dayFor`). `season` gelince sunucu gerçek havayı bırakır, o mevsimin olağan gününü koyar (`SEASON_DAY`); bütün hava kuralları, örnek kombinler ve gardırop seçimi oradan çalışır. Açıklamada derece yazılmaz, mevsim söylenir.
  - Kayıtta `entry.season` durur (o kayıtta `weather` yoktur); "Yeniden oluştur" ve parça değiştirme aynı mevsimi kullanır. Konum izni olmayan da artık takvimin mevsimine göre kombin alır.
  - Testler `backend/tests/test_season.py`, `mobile/tests/season.test.mjs`, `e2e/tests/today.spec.js`.
- **Renk doğrulama (`color_validation/`, `finalize`'da hava kurallarından sonra):**
  - Sadece rengi değiştirir, parça türünü asla değiştirmez; kombini asla atmaz; gardırop parçalarını boyamaz.
  - Öncelik: duygu paletinin vurgu rengi (redmean < 80, eval'deki eşik; ya da o rengin giyilen koyu/açık tonu, `shades.is_shade_of`) > kaçınılan renkler > uyum. Yedek renk önce stilin düzeninden ve nötrlerden, sonra paletten.
  - `color_science.py` ve `color_distance()` değişmedi. Kurallar ve eşikler: `docs/research/color-validation-spec.md`.
  - Ölçüm: `python -m evals.color_eval` (etiketli vakalar) ve `python -m evals.run` içindeki "colour:" satırları.
- **Yarını planla (`mobile/src/lib/planner.ts`, `PlannerSheet`):**
  - Bugün ekranındaki "Yarını planla" satırı; en fazla 7 gün sonrası. Etkinlik (iş, okul, günlük, davet, spor, seyahat), isteğe bağlı duygu ve not (≤80).
  - Akşam bildirimi "Yarın neyin var?" (Ayarlar > Hatırlatmalar, varsayılan 21:00, kapalı başlar). Planlı günün sabahında sabah saatinde bildirim: etkinlik + tahmin + stil.
  - Açılışta "Bugünün planı: Toplantı · 8°C" kartı. Kombin **asla** kendiliğinden üretilmez; sadece "Kombinimi oluştur" ile (planın etkinliği `OCCASION_FOR` ile kombin türüne çevrilir).
  - Planlar `t:<YYYY-MM-DD>` anahtarıyla senkronlanır; geçmiş günler budanır. Tahmin `weather.getForecast()` (Open-Meteo, sadece izin varsa).
  - Saf mantık testleri: `mobile/tests/*.test.mjs`, `npm test` (Node 22 `node --test`).
- **Günlük ve Kombinlerim (`journal.tsx`, `saved.tsx`, saf mantık `src/lib/journal.ts`):**
  - Günlük takvim odaklı: ay takvimi, kayıtlı günler o günün baskın duygusunun renginde dolu, hafif parlayan daireler (`dayDominant`: en sık duygu, eşitlikte toplam oran; yazı rengi `inkOn`). Bugün vurgu renginde halka, gelecek günler soluk. Birden çok kayıt olan günde küçük noktalar. Altında "ayın ışığı" bandı (ayın bütün duygularıyla `MoodLight`, `monthMoods`) ve üç rakam: en sık duygu, duygu kaydı, gün.
  - Güne dokununca: tek kayıt varsa kombin açılır, birden çoksa takvimin altında o günün listesi (seç/sil). Gün seçili değilken ayın özeti ve aylık rapor bağlantısı.
  - Kombinlerim (`/saved` rotası, ekran adı "Kombinlerim"): üstte "Tümü" (varsayılan) ve "Kaydedilenler" sekmesi (`?tab=saved`). Tümü = her girişin her kombini (deneme dahil), en yeni üstte, ay başlıklı iki sütunlu FlatList (`allOutfits`, `monthRows`).
  - Kart (`components/OutfitCard.tsx`): sadece parçalarla oluşturulan kombinde tepside 2x2 parça fotoğrafları; model fotoğrafı olan kombinde Instagram gönderisi gibi iki sayfa: önce model fotoğrafı, sola kaydırınca parçalar, altında iki nokta (sahibinin isteği, 24 Aralık 2026). Fotoğraf baştan ayağa görünsün diye fotoğraflı kartın satırı uzundur (`tall`, 3:4). Bugün'deki şeritte (`compact`) kart kaymaz, çünkü şeridin kendisi kayar. Kartta gardırop/kalp rozetleri; ad, duygu, kısa tarih. Kartta ışık şeridi yok (sahibi kaldırttı, 23 Aralık 2026). `o` parametresiyle doğru kombini açar.
  - Filtre çipleri (sadece listede olanlar, `facets`): duygu (renk noktalı, baskın duygu), etkinlik, "Görselli", "Gardırobumdan"; çoklu seçim, "Temizle" (`filterOutfits`: kategori içinde VEYA, kategoriler arası VE). Arama: kombin adı, parça adı, renk adı; büyük/küçük harf ve Türkçe karakter duyarsız (`fold`, `searchOutfits`).
  - Seçim modu iki sekmede: Kaydet (`saveMany`), Kaydedilenlerden çıkar (`unsave`), Sil (onaylı `removeEntries`, girişin tamamı).
  - Giriş noktaları: alt menüdeki "KOMBİNLER", Profil'deki "Kombinlerim" satırı, Bugün ekranının altındaki "Son kombinlerin" şeridi (son 6 + "Tümünü gör"; kombin yoksa gizli). Testler `mobile/tests/outfits.test.mjs`.
- **Keşfet (herkese açık kombin akışı; sunucu `discover*.py` + `storage.py`; uygulama `(tabs)/discover.tsx`, `discover/[id]`, `discover/mine`, `components/DiscoverCard.tsx`, `PublishSheet.tsx`, `src/lib/discoverStore.ts`, saf mantık `src/lib/discover.ts`):**
  - **Paylaşılan alanlar yalnızca `ShareOutfitIn`'dekiler** (`extra="forbid"`): model ve parça fotoğrafı, parça türü/adı/rengi, kombin adı, duygu oranları, stil, etkinlik, hava özeti, bölüm, tarih. Duygu metni, "neden" metni ve konum asla gitmez; buraya serbest metin alanı ekleme. Gardırop parçasının elle yazılmış adı atılır, yerine tür adı gösterilir.
  - **Kullanıcının fotoğrafı asla paylaşılmaz:** "Model üzerinde dene" kayıtları paylaşılamaz (`canShare`; düğme görünmez, sunucu 422 `SHARE_OWN_PHOTO`). Gardırop parçası olan kombin model fotoğrafı olmadan paylaşılır (o fotoğraf kullanıcının çektiği kıyafetten çizilir); parçada sadece ürün fotoğrafı/temiz kesim gider, `photoUri` asla.
  - Paylaşma: Sonuç ekranında düğme ve üç nokta menüsü, Kombinlerim'de tek kombin seçiliyken. Önizleme, "Anonim paylaş" (varsayılan) / "Adımla paylaş". Hesap başına günde 10 (`SENSEA_SHARES_PER_DAY`), başarısızlar dahil 30 deneme (`SENSEA_SHARE_TRIES_PER_DAY`). Aynı kombin ikinci kez paylaşılmaz.
  - Görseller webp'ye çevrilir, küçültülür, metadata silinir (`discover.prepare`), sonra Claude bakar (`llm.check_share`: giyinik mi, bozuk mu, yazı var mı). Kontrol yapılamazsa paylaşılmaz. R2 ayarlı değilse görselli paylaşım 503 `SHARING_OFF`. Bucket gizlidir; uygulama 2 gün geçerli imzalı bağlantı alır.
  - Tablolar (`discover.SCHEMA`): `discover_shares` (`shares` adı "Arkadaşlarına sor" sayfalarının), `share_likes`, `share_saves`, `share_wears`, `share_hidden`, `share_reports`, `share_blocks`, `share_bans`, `share_trash` (silinemeyen görseller, sonra yeniden denenir). Hesap silinince paylaşımlar ve görselleri de gider.
  - Sıralama (`discover_feed.score`): beğeni 1, kaydetme 2, giyeceğim 3 puan, yaşla azalır; `styleWeights` en çok %35 artırır, "daha az göster" sadece o kişinin akışında o stili düşürür. `spread` aynı kişinin kartlarını ayırır. Sonuç yoksa hangi filtrenin gevşetileceği önerilir (`relax`). "Beğenmedim" sayısı yok, kimse kendi paylaşımını oylayamaz.
  - Kaydet ve "Bunu giyeceğim" kombini `entry.discover` (`saved` / `wear`) alanlı bir kayıt olarak kopyalar; duygusu boştur ve sorulmaz. Duygu sayan her yer `hasFeeling` / `feelingEntries` kullanmalı. Detayda düğmeler "Bunu giyeceğim" ve "Favorilerime ekle" (= kaydet). "Gardırobumla kur" ve "Sen bugün nasıl hissediyorsun" kaldırıldı (sahibinin isteği, 24 Aralık 2026: gardıropta karşılığı olmayınca rastgele kombin çıkıyor); geri ekleme.
  - Filtreler tek satırda: Duygu, Stil, Etkinlik (her biri alt sayfada çoklu seçim), "Bugünün havasına uygun", Bölüm. Duyguları ayrı çip satırı olarak dizme (sahibi kalabalık buldu, 24 Aralık 2026). Görsellerin üstünde "Yapay zeka ile oluşturuldu" etiketi yok (sahibi kaldırttı, aynı gün). Fotoğrafsız paylaşımda (kart, önizleme, detay) duygu ışığı çizilmez, sadece parçalar durur (sahibinin isteği, 27 Aralık 2026); duygu adı ve noktası altta kalır.
  - Güvenlik: Bildir (uygunsuz, bozuk, spam), Engelle (adla paylaşımda). 3 farklı kişi bildirince paylaşım gizlenir (`HIDE_AT`), admin "Keşfet" bölümünde Kaldır / Sorun yok / Men et. Kurallar `/terms` "Keşfet kuralları"nda; orada bildirimlere 24 saat içinde bakılacağı yazıyor.
  - Girişler: bütün sekmelerin sol üstündeki pusula (`BrandBar`), Bugün'deki satır, Profil'deki "Paylaşımlarım" (kendi paylaşımları). Alt menüde yok (menü sahibinin isteğiyle 5 öğe).
  - Olaylar: uygulama `discover_view`, `discover_filter`, `share_open`; sunucu `share_done`, `share_blocked_tryon`, `share_failed_check` / `share_failed_picture` / `share_failed_store` (paylaşım neden olmadı: Claude kontrolü, okunamayan görsel, depo ya da veritabanı), `like`, `save_from_discover`, `will_wear`, `hide_less`, `report_share`. Testler `backend/tests/test_discover.py`, `mobile/tests/discover.test.mjs`, `e2e/tests/discover.spec.js`.
- **Gardırop modu (Premium Plus, `wardrobe_first.py`):**
  - Bugün ekranında mod sırası Parçalar / Gardırop / Gerçekçi. Gardırop seçilince gardırop ekranı açılmaz; Plus'ta gardırop (boş bile olsa) isteğe eklenir ve kombin doğrudan üretilir. Plus değilse paywall.
  - Gardırop parçası şu durumda kullanılır: türü havaya (`weather_rules`) ve etkinliğe (`OCCASION_BLOCK`) uyuyor, sıcaklığa göre kalınlığı uygun, rengi nötr/yumuşak ya da palete yakın (`PALETTE_NEAR`) ve diğer gardırop parçalarıyla çakışmıyor. Uymazsa başka uygun gardırop parçası, yoksa öneri (`suggest`: stil kataloğundan belirli bir parça, palet renginde; "düz beyaz tişört" gibi varsayılan parça yok).
  - Modelin önerdiği parça yerine uyan gardırop parçası varsa o kullanılır; iki kombin mümkünse farklı gardırop parçası kullanır. Hepsi gardıroptan ve duygu rengi yoksa vurgu renginde öneri aksesuar eklenir. Uydurma `wardrobe_id` = öneri.
  - Her parçada `source: "wardrobe" | "ai"` (eski kayıtlarda yok; uygulama `wardrobe_id`'den çıkarır, `isOwnPiece`). Sonuç ekranında "Gardırobundan" / "Öneri" etiketi ve galeride parça altyazısı.
  - Eksik tür notu (`wardrobeGap`): öneri, gardıropta o yuvada hiç parça olmadığı için geldiyse "Gardırobunda ayakkabı yok · Ekle" (`/wardrobe/add`); gardırop boşsa "Gardırobuna parça ekle".
  - Parça değiştirme: önce uygun gardırop alternatifleri (`swap_candidates`; model bunlardan birini seçmek zorunda, seçmezse kod seçer), yoksa öneri. Yedek motor da `finalize` içinden aynı kuralları uygular. Testler `backend/tests/test_wardrobe_first.py`.
- **Premium 7 gün deneme teklifi (`mobile/src/lib/trialOffer.ts`, `paywall?offer=trial`):**
  - Ücretsiz kullanıcı haftalık görsel sınırına (`RENDER_LIMIT` → `quota`) takılınca, haftada en fazla bir kez (`profile.trialOfferWeek`, cihaza özel) "Bu haftaki ücretsiz görsellerin bitti. Premium'u 7 gün ücretsiz dene." ekranı. Ücretli kullanıcıya hiç gösterilmez.
  - Deneme sadece mağaza gerçekten veriyorsa vaat edilir: iOS'ta Premium aylık ürünün ücretsiz 7 günlük tanıtım teklifi + RevenueCat `checkTrialOrIntroductoryPriceEligibility` = ELIGIBLE (UNKNOWN sayılmaz); Android'de Play'in listelediği ücretsiz 7 günlük teklif (ölçüt "Yeni müşteri edinme" olmalı; `rc-ignore-offer` etiketli teklifler atlanır). Yoksa normal paywall açılır.
  - Ekranda otomatik yenileme ve iptal metni, geri yükleme, koşullar/gizlilik bağlantıları ve "Tüm planları gör" var. Web'de mağaza yok; `EXPO_PUBLIC_FAKE_TRIAL=1` sadece yerel web derlemesinde örnek teklif gösterir, canlıda kullanma.
  - Olaylar (sadece sayaç, ödeme bilgisi yok): `trial_offer_view`, `trial_offer_select`, `trial_purchase_start`, `trial_purchase_done`, `trial_purchase_cancel`, `trial_purchase_fail`, `trial_converted`, `trial_expired` (son ikisi uygulama açılınca RevenueCat `periodType` TRIAL'dan çıkınca, `profile.inTrial`).
  - Sunucu planı RevenueCat'ten doğrular; deneme süresince Premium sayılır ama 10 görsel hakkı vardır (teklif ekranında yazar). "free" yanıtı 20 sn, ücretli yanıt 5 dk önbellekte durur (satın alma sonrası hemen geçerli olsun diye).
- **Kalp = kaydet + beğen (`src/lib/journal.ts`, `HeartButton`):**
  - Tek kalp: dolu kalp = Kombinlerim > Kaydedilenler'de VE "beğendim" sinyali. Veride `feedback[idx] = 'like'`; `favorite` = ilk kaydedilen kombinin indeksi (eski kod ve eski sürümler için, `withFeedback` hep eşitler). Tekrar dokununca ikisi de geri alınır.
  - Üç nokta menüsü: Bunu bana önerme (`dislike`, kalbi kaldırır), Bildir, Paylaş, Sil.
  - Taşıma (`normalizeEntry`): eski favori → kaydedildi + beğenildi (aynı kombindeki beğenmeme yerine kaydetme korunur), eski beğeni → Kaydedilenler, beğenmeme aynen kalır. Persist `migrate` (v13) ve senkronla gelen her kayıtta çalışır; D1'de şema değişikliği yok (kayıtlar `user_data` içinde JSON).
- **İlk açılış tanıtımı (`components/Intro.tsx`, `onboarding.tsx` 0. adım):** Kaydırılan 4 sayfa (duygudan kombine, gardırop + model üzerinde dene "Premium Plus" notuyla, duygu takvimi, "Stilini bul."). Üstte dil seçimi, yanında ay-güneş tema düğmesi (`components/ThemeSwitch.tsx`; ayar adımlarında da var; dokununca simgeler dönerek birbirine geçer, Profil > Görünüm ile aynı ayarı değiştirir, dokunulmazsa telefonun temasına uyar; tema cihaza özeldir, hesapla senkronlanmaz: giriş ya da kayıt ekranın temasını değiştirmez) ve "Geç", altta noktalar, "Devam" ve "Zaten hesabım var". Son sayfada "Hemen stilini bul" isteğe bağlı stil testini açar, "Daha sonra" atlar. Ardından 2 ayar adımı (giyim bölümü + ad, hava/hatırlatma); testi çözene bölüm yeniden sorulmaz, yalnızca ad. Stil elle sorulmaz, test çözülmezse casual kalır. Işık sabit durur, yalnızca sayfalar kayar; kaydırma sürerken ışık bekler (`MoodLight` `paused`). `contentOffset` açık sayfaya bağlanmaz: telefonda değeri değişince kaydırmanın ortasında sayfa sıçrıyordu, `page` yalnızca `onScroll`'dan gelir. Yazılar kaydırmadan sığmalı (sahibinin isteği, 24 Aralık 2026): yazı alanı ölçülür, örnek kutu kalan yeri alır (bütün sayfalarda aynı boy); çentik payını unutma, web'de `Emulation.setSafeAreaInsetsOverride` ile denenir. Görseller herkese hitap etmeli ve lüks durmalı (sahibinin isteği, 24 Aralık 2026): gardırop sayfasında aynı kombini giyen bir kadın ve bir erkek (`LOOK_PHOTOS` `w-old-knit`, `m-old-knit`) ve altında o kombinin parçaları; atletli manken ya da kadın ve erkek parçalarını karıştıran liste koyma.
- **Tanışma akışı (`src/app/welcome/*`, `components/WelcomeFrame.tsx`, saf mantık `src/lib/styleQuiz.ts`, test sürerken bellek `src/lib/quizStore.ts`):**
  - Yeni hesap açılınca `profile.tasteDone: false` olur ve sekmeler `/welcome`'a yönlendirir; bitince `true`. `null` = önceden var olan hesap, akış zorla açılmaz. Hesap bazında senkronlanır; yeni cihazda giriş yapan eski kullanıcı görmez, yarım bırakan yeni kullanıcı görür. Hesapsız deneme değişmez, sonrasında hesap açılınca akış gelir.
  - Adımlar: 1) giyim bölümü (`profile.fit`; sadece Kadın / Erkek, görselsiz ve zorunlu; "cinsiyet" kelimesi hiçbir yerde kullanılmaz. `unisex` seçenek değil, "henüz seçilmedi" ya da eski hesap demektir: test açılırken önce bölüm sorulur), 2) kalıp (`profile.fitPref` `{top, bottom}`: `slim`/`regular`/`relaxed`, null = fark etmez), 3) sevilmeyenler (`avoidTypes`, `avoidColors`; Ayarlar > Önerilmeyecekler ile aynı listeler), "Hazırız". Bölüm tanıtımda seçildiyse 1. adım atlanır (`short=1`, 2 adım). Stil testi burada zorla açılmaz (sahibinin isteği, 24 Aralık 2026). Cinsiyet, beden, ölçü sorulmaz ve saklanmaz.
  - Test: 16 kart. İlk 12 kart bölümün her stilini en az bir kez gösterir (`OPENING`), sonrakiler öndeki 3 stili en iyi ayıran kartlardır. Giyerim +1, Emin değilim 0, Giymem −0,6 (kartın stil ağırlığıyla çarpılır). Hepsi "Giymem" ise casual. Kartta stil adı yazmaz, renkler nötrdür.
  - Kartlar gerçekçi model fotoğrafıdır (sahibinin isteği: parçalar tek tek gösterilmez). 74 fotoğraf (40 kadın, 34 erkek), bir kez çekilir, uygulamanın içinde durur: `mobile/assets/looks/<w|m>-<kart id>.webp`, eşleme `src/lib/lookPhotos.ts`, çizim `components/Look.tsx`. "Senin stilin" ve `StylePicker` stilin o bölümdeki ilk kartını gösterir (`styleLook`). Çekim: `backend/evals/look_photos.py` (gerçek `FAL_KEY`, tanesi ~1,5 TL, önce sahibine sor), sonra `--build`. Ham çekimler git'e girmez.
  - Kaydırma (`components/SwipeDeck.tsx`): gesture-handler + Reanimated, hepsi UI thread'inde; sıradaki kart(lar) alttan hazır bekler ve öne geçerken `key`'i değişmez (fotoğraf yeniden yüklenmesin). `PanResponder` telefonda takılıyordu, geri dönme. Testte ışık sabittir (`stillLight`). `welcome` ekranında kökte de `gestureEnabled: false`: kartı sağa atmak iPhone'da geri hareketini tetikliyordu.
  - Kayıt: `profile.styleWeights` (bütün stiller 0–1) ve `profile.styles` = ilk 3. Stil elle değişirse ağırlıklar da değişir (`withStyles`).
  - Yeni stil eklenince test `STYLES`'tan kendiliğinden genişler: kartı olmayan stil `STYLE_PREVIEW` parçalarıyla gösterilir. İyi ayırsın diye `CARDS`'a bölüm başına en az 2 kart ve her karta model fotoğrafı ekle; 8'den çok stilde açılış kartları ağırlıklarla birden çok stili göstermeli.
  - Stil testi (16 kart, sonra "Senin stilin") isteğe bağlıdır ve iki yerden açılır: tanıtımın son sayfası ve Ayarlar > Stil'in üstündeki "Testi çözmeye başla" / "Testi yeniden çöz" (`openQuiz(from)`; bitince ya da "Şimdi değil"de `from`'a döner). Kadın/Erkek her seferinde testten hemen önce sorulur (önceki seçim işaretli gelir), kartlar seçilen bölümün modelleridir; tanıtımda ikinci kez sorulmaz (sahibinin isteği, 24 Aralık 2026). Bugün'de test kartı yok. `welcome` ekranları tanıtım bitmeden de açık olduğundan `welcome/index` tanıtımı bitmemiş kişiyi `/onboarding`'e yollar. Ayarlar > Stil'de ayrıca: giyim bölümü, kalıp, önerilmeyecekler.
  - İstek alanları (hepsi isteğe bağlı; öneri ve parça değiştirmede): `style_weights`, `fit_pref`, `prefs.avoid_types`. Bilinmeyen stil/tür/kalıp sessizce atılır. Eski uygulama göndermezse davranış aynı kalır.
  - `finalize` sırası: hava → gardırop → `replace_avoided` → renk doğrulama. Kaçınılan tür aynı yuvada, aynı renkte başka türle değişir (gardırop parçası hariç); yer kalmazsa önce etkinlik, sonra hava kuralı gevşer. Duygu paleti her zaman önceliklidir. Yedek motor ve `suggest` aynı tercihleri uygular.
  - Çok şeyi eleyen kişi de her zaman tam kombin alır: stilin parçaları kalmayınca bütün stillerden seçilir (`fallback._pick`), hiç tür kalmayan zorunlu yer yine doldurulur (`taste.stand_in`), palet en az 3 renktir (`SPARE_TONES`). Erkek bölümünde hiçbir yedek yol `MENSWEAR_BLOCK` türü önermez. Bot elendiyse karda kapalı ayakkabı.
  - Olaylar: `taste_start`, `taste_fit_done`, `taste_quiz_done`, `taste_quiz_skip`, `taste_fitpref_done`, `taste_avoid_done`, `taste_done`. Testler `backend/tests/test_taste.py`, `mobile/tests/styleQuiz.test.mjs`, `e2e/tests/taste.spec.js` (her adımın görünümü dahil).
- **Yardım ve iletişim (`settings/help`):** Profil > Diğer'de; sık sorular (`helpFaq`) ve `EXPO_PUBLIC_CONTACT_EMAIL` adresine e-posta düğmesi (adres yoksa bölüm gizli). Aynı bölümde "Kullanım Koşulları" bağlantısı. Limit rakamı yazma, paywall'a yönlendir.
- **Oturumlar ve engel:** Şifre değişince o cihaz dışındaki bütün oturumlar kapanır. Engelli hesap her giriş yolunda (şifre, Google, Apple, kod) 403 `ACCOUNT_BLOCKED` alır ve uygulama nedenini söyler; admin panelinde işlemi olmasa da listede kalır ki engeli kaldırılabilsin. Açılamayan hesap (adres kullanımda, kısa şifre) ağın günlük hesap hakkını yemez.
- **Plan önbelleği (`account.applyTier`, `storeTier`):** Uygulamadaki `tier`, mağazanın bu açılışta söylediği plan ile hesabın kendi planından yüksek olanıdır. Eski önbellek tek başına plan vermez: süresi biten davet ödülü ya da hediye plan uygulamada da biter.
- **Hesap bağlama (`accounts.social`, `_claim_email`):** E-postayla açılan hesabın adresi doğrulanmış sayılmaz (`users.email_verified`). Aynı e-postanın sahibi Google/Apple ile girince hesap ona geçer: eski şifre silinir, açık oturumlar kapanır, yanıtta `password_removed: true` döner ve uygulama bunu söyler. Google/Apple ile açılan hesap ve e-postaya gelen kodla şifre sıfırlayan doğrulanmış sayılır; onların şifresi korunur.
- **Web'de Apple ile giriş (`providers.web.ts`):** Apple Developer'daki Services ID `com.alimertyasar.sensea.web` (gizli değil) hem sitede hem API'de (`accounts.APPLE_WEB_SERVICE_ID`) kodda durur; Render'a değer girmek gerekmez. Kayıtta alan adı `sensea-web.onrender.com`, dönüş adresi `https://sensea-web.onrender.com/` (sondaki `/` dahil); alan adı değişirse orada da ekle. Apple'ın betiği giriş ekranı açılınca yüklenir: Safari, dokunuştan sonra beklenirse pencereyi engeller. Test `e2e/tests/apple.spec.js`.
- **Yeniden oluştur:** Aynı isteği tekrarlar: metin, etkinlik, o güne özel stil (`entry.todayStyle`), seçilen gardırop parçası (`entry.anchors`) ve görünüm modu. Görsel kendiliğinden çekilmez (hak harcamasın).
- **"Neden bu kombin" (`why_colors` + `why_pieces`):**
  - Claude her kombin için iki kısa bölüm yazar: Renkler (renk–duygu çağrışımı, doygunluk–uyarılma, açıklık–hoşluk; "uyumlu" duyguyu yansıtır, "moral yükselt" daha açık/orta doygun tonlara yönelir) ve Parçalar (hava, etkinlik, kesim/doku, rahatlık, renk dengesi).
  - Dil dürüst: ortalama eğilim, sağlık/terapi iddiası yok, çalışma adı yazılmaz. Kaynaklar uygulamada "Kaynaklar" açılırında (Jonauskaite 2020, Wilms & Oberfeld 2018, Valdez & Mehrabian 1994).
  - `why` ikisinin birleşimi olarak hâlâ dönüyor (eski uygulama sürümleri ve eski kayıtlar için; eski kayıtta tek paragraf gösterilir). Parça değiştirmede (`/v1/swap`) iki bölüm de yeniden yazılır. Yedek motor (`fallback.py`) da iki bölüm üretir.
- **İçerik bildirimi:** Sonuç ekranında görsel ve açıklama için "Bildir" (`ReportSheet`). `POST /v1/report` giriş ister, hesap başına günde 20 (`SENSEA_REPORTS_PER_DAY`). `reports` tablosunda sebep, not ve kombin özeti tutulur; görsel asla gönderilmez/saklanmaz, 90 gün sonra silinir, hesap silinince gider. Admin: `/admin/api/reports`, `/admin/api/reports/resolve`.
- **Mağaza inceleme hesabı:** Admin panelindeki "Mağaza inceleme hesabı" kartı (`POST /admin/api/review-account`) varsayılan `review@example.com` hesabını kurar ya da sıfırlar: yeni rastgele şifre (sadece o ekranda bir kez görünür), süresiz Plus, 6 örnek günlük girişi (yerel motorla, maliyetsiz). Her basış şifreyi yeniler ve oturumları kapatır. Şifre sohbete, koda ya da git'e girmez.
- **Oylama sayfası (`/s/<id>`, `admin.share_page`) ve "Arkadaşlarına sor":**
  - Sayfa: büyük model fotoğrafı (yoksa duygu bandı + parça renkleri şeridinden oluşan kombin kartı), yatay kaydırılan parça kartları, iki büyük oy düğmesi. Kombin başlığı bilerek gösterilmez.
  - Oydan sonra teşekkür, animasyonlu yüzde çubukları ("Giysin %75 · 9 oy"), toplam oy ve "Sen de dene" (davet kodlu bağlantı). Açık/koyu tema `prefers-color-scheme`, Geist, uygulama renkleri. Aynı tarayıcıdan daha önce oy verildiyse doğrudan sonuçlar açılır.
  - Parça değişince ya da sayfanın 30 günü dolunca sonraki "Arkadaşlarına sor" yeni bir bağlantı açar.
  - Uygulamadaki "Arkadaşlarına sor" düğmesi (Sonuç'ta "Bunu giydim"in yanında) aynı çubukları altında gösterir (`AskFriends` > `VoteBars`).
- **Gardırop ürün fotoğrafı (`images.product_photo`, Plus):**
  - Gardırop fotoğrafı aynı kıyafetin beyaz fonda, insansız (yüz/el/askı yok), düz serilmiş ya da görünmez mankenli, ütülenmiş gibi e-ticaret fotoğrafına dönüşür. Stil cümleleri `render_pieces` ile ortak (`PACKSHOT_FRAME`, `PACKSHOT_STYLE`).
  - Prompt İngilizce, etiketten: tür, renk adı + hex, `details` (Claude etiketlemesindeki desen/logo/yaka açıklaması). Duruş yuvaya göre: üst/dış giyim kollar iki yana; alt giyimde kol lafı geçmez (FLUX pantolona kol ekliyordu), takılı kemer çıkarılır (kontrol bunu hata saymaz; `_bottom_notes` kemer ve arka taraf ayrıntılarını hem prompt'tan hem kontrolden siler; yoksa kemer kalıyor ya da kontrol "kemer yok" diye doğru fotoğrafı reddediyordu; `check_product` ayrıca `broken` sebebini seçer, `belt_left_out` asla ret sayılmaz); ayakkabı yandan tek tek; aksesuar dik.
  - Modeller `SENSEA_PRODUCT_MODELS` sırasıyla (varsayılan `fal-ai/flux-2/flash/edit,fal-ai/flux-2/edit`; Aralık 2026 karşılaştırması, 9 gerçek fotoğraf: flash 9/9, turbo 8/9, flux-2 9/9, nano-banana 9/9; yedek flux-2 edit, Nano Banana'nın ~%60 fiyatına aynı sadakat). 1024 px çizim bilerek korunuyor: küçük logo/yazı/düğme daha doğru çıkıyor, 768'de yedeğe düşme riski artar, en fazla 2 model (`PRODUCT_MAX_MODELS`), en fazla 3 deneme (`PRODUCT_MAX_TRIES`): önce ucuz model, Claude kontrolü (`check_product`: orijinal + sonuç; aynı parça, renk/desen/logo korunmuş, insan yok, parça tam; uydurma logo/yazı = wrong) "wrong" derse ya da istek hata verirse sıradaki (güçlü) model; o da "wrong" alırsa bir kez daha. Kontrolün ret sebebi (`problem`, zorunlu alan) sonraki denemenin prompt'una eklenir. Kontrol çağrısı hata verirse fotoğraf verilmez. Doğru ama kırışık ya da fonu temiz olmayan sonuç `untidy` sayılır: bir kez güçlü modelle yeniden çizilir, o daha kötüyse ilki verilir. "Tekrar dene" (`again: true`) doğrudan güçlü modelle başlar (en fazla 2 çizim); başarısız olursa ekrandaki fotoğraf kaybolmaz. Fotoğraf fal storage'a yüklenir (URL), 1024x1024, `sync_mode: true`; telefonda 768 px.
  - **Renk (`garment_color.py`):** Claude rengi adlandırır ve kumaşta noktalar gösterir (`fabric_points`), renk o noktalarda ölçülür: ton fotoğraftan, parlaklık ölçüm ile Claude'un okuması arasından. Siyah/gri/beyazda, desenlide (`patterned`; ekose ölçümü griye dönüyordu) ve noktalar tutmayınca Claude'un rengi kalır. Loş fotoğrafta (parlaklık farkı 0,12'yi geçince) ölçümün ağırlığı azalır, 0,30'da biter. Ürün fotoğrafı farklı tonda çıkarsa (model koyulaştırıyordu) kanal eğrileriyle ölçülen renge çekilir; beyaz fon ve logo değişmez, desenli/çok açık parçaya dokunulmaz. `details`'siz istekte (eski parça) sunucu önce fotoğrafı yeniden okur. Deneme: `evals.product_pipeline --tag-only`. Testler `test_garment_color.py`.
  - Beyaz fon her renkte `remove_background` ile şeffaf yapılır (sahibinin isteği, 24 Aralık 2026: parçalar tepside kare içinde durmasın). Açık renkli parçada (`is_light`) fon silinmeden önce beyazlatılmaz (kumaş da yanıyordu) ve kesim kumaşı yemişse (`_eaten`: yarı saydam piksel oranı) reddedilir; hiçbir model temiz kesemezse beyaz fonlu JPEG kalır. Aksesuarda bu kontrol yok (kolye, gözlük doğal olarak saydam).
  - Eskiden beyaz fonla kaydedilmiş parçalar: gardırop ya da Sonuç ekranı açılınca (`src/lib/clearCuts.ts`, Plus) sırayla, arka planda `POST /v1/wardrobe/cutout`'a `shot: true` ile gider ve saydam döner. Zaten saydam olana `already_clear` denir, hak düşmez. `clear` / `clearTries` (en çok 3 deneme) parçada durur ve senkronlanır.
  - Tepside gardırop parçasına gölge verme: gölge görselin karesini çiziyordu.
  - Akış: `/v1/wardrobe/tag` önce etiketler, sonra (`product: true` ise) ürün fotoğrafı; yanıtta `product_image`, `product_failed`, `product_limit`, `product_remaining`, `details`; `product_image` varsa `cutout` = o (eski sürümler). Olmazsa arka plan silmeye düşer (loglanır). Uygulama etiketlemeyi `product: false` ile çağırır, ürün fotoğrafını ayrıca `POST /v1/wardrobe/product` ile ister (iptal edilebilir, "Tekrar dene", eski parçalar). Başarısız dönüşüm aylık haktan/paketten düşmez (`give_back`/`refund_credit`) ama günlük denemeye sayılır. Sıra (`main._take_product`): günlük deneme → aylık deneme → aylık hak → paket hakkı. Yanıttaki `today` bugün kalan denemedir, 10 ve altında uygulamada görünür. Sınır dolunca etiketleme çalışır (`product_limit` / `product_daily_limit`), uç nokta 429 `PRODUCT_LIMIT` / `PRODUCT_DAILY_LIMIT`. `/v1/me` `products_left` ve `product_credits` döner.
  - **Ek paketler (tüketilebilir mağaza ürünü, sadece Plus):** `sensea_products_30` (30 fotoğraf, 79,99 TL) ve `sensea_products_100` (100 fotoğraf, 249,99 TL; daha ucuzu maliyetin altında kalıyor); `SENSEA_PRODUCT_PACKS` (`id:adet`) ve `mobile/src/lib/purchases.ts` `PRODUCT_PACKS` aynı olmalı. Haklar süresiz, aylık haklar bitince kullanılır. Uygulama satın alır (`buyPack`), sonra `POST /v1/wardrobe/credits` sunucuda RevenueCat `non_subscriptions`'tan okuyup her mağaza işlemini bir kez ekler (`product_credits`, `credit_purchases` tabloları). Gardırop ekranı açılınca da senkronlanır (ödemeden hemen sonra kapanan uygulama için). Paywall paneli aylık hak + paket bittiğinde (günlük sınırda değil) gardırop ekranında çıkar. Web'de mağaza yok; `EXPO_PUBLIC_FAKE_PACKS=1` sadece yerel web derlemesinde örnek paket gösterir. Olay: `product_pack`.
  - Sayaç: `events` tablosunda `product_cheap` / `product_fallback` / `product_failed`; admin panelinde "Ürün fotoğrafı · 30 gün" kartı (ucuz %x, yedek %y, başarısız %z).
  - Uygulama (`wardrobe/add.tsx`): "Ürün fotoğrafı hazırlanıyor" katmanı (Vazgeç), Önce/Sonra paneli ("Bunu kullan" / "Tekrar dene" / "Orijinal fotoğrafı kullan"); seçilen `cutoutUri`, orijinal `photoUri`. Eski parçada "Ürün fotoğrafına çevir" + "Bu ay N hakkın kaldı". Betikler (gerçek anahtar ister, ücretli): `python -m evals.product_compare` (model karşılaştırma), `python -m evals.product_pipeline` (canlıdaki akışın aynısı, aynı fotoğrafı `--repeat` kez; ret sebepleri ve reddedilen görseller dahil). Testler `backend/tests/test_product_photo.py`.
- **Model üzerinde dene (`tryon.py`; `components/TryOnTab.tsx`, `src/lib/tryonStore.ts`, saf mantık `src/lib/tryon.ts`; Plus):**
  - Gardırop ekranında ikinci sekme (`/wardrobe?tab=try`). Üstte sade atlet ve şortlu manken, altında gardıropta olan her tür için bir yuva, açık yuvanın parçaları, altta sabit "Giydir": seçilenlerin hepsi tek çizimde giydirilir, sonra aynı düğme "Kombinlerime kaydet" olur. Manken asla çıplak gösterilmez (mağaza kuralı). Sahibi parçaları görselin üstüne yerleştiren anında sürümü denedi ve istemedi.
  - Tek tek giydirme (dokunulan parça hemen giydirilir) sahibinin isteğiyle demo olarak kodda duruyor, kullanıcıya kapalı: `EXPO_PUBLIC_TRYON_ONE_BY_ONE=1` ile açılır.
  - Katmanlar (`layerOf` / `tryon_layer`, ikisi aynı olmalı): `base` (tişört, gömlek, bluz), `mid` (kazak, sweat, hırka), `outer`, `bottom`, `one_piece` (`base` ve `bottom` yerine), `shoes`, `accessory`. Katman başına bir parça; aynı katmandaki yeni parça eskisinin yerine geçer.
  - Her görünüm boş mankenden, giyilen **bütün** parçaların orijinal fotoğraflarıyla baştan çizilir. Eldeki görselin üstüne sıradaki parçayı çizmek denendi (23 Aralık 2026) ve bırakıldı: önceki parçalar bozuluyordu (fermuarlı kazak cekete, logosu başka markaya döndü) ve kontrol fark etmiyordu. Çizilmiş görünümler bellekte durur (`made`): geri alma ve aynı parçalara dönme ücretsiz ve anında. Çizim sürerken sekme değişse de devam eder.
  - `POST /v1/wardrobe/tryon`: 1–6 parça, tek çizim, 1 deneme + 1 görsel hakkı; olmazsa 502 `TRYON_FAILED`, ikisi de geri verilir (günlük sayaç hariç). Modeller en fazla 4 referans alır (biri manken); 3'ten çok parçada bazıları ikişer ikişer aynı fotoğrafta yan yana gider (`_groups`, `_side_by_side`); iki üst parça asla yan yana konmaz (logoları karışıyordu). Modeller `SENSEA_TRYON_MODELS` (varsayılan `fal-ai/flux-2/flash/edit,fal-ai/flux-2/edit`; `flux-2-pro/edit` prompt'u reddetti). Ciddi hatada (parça yok, başka parça, yanlış renk, başka markanın logosu, bozuk vücut, kapalı kazağın açık ceket gibi çizilmesi, çift kol) bir kez güçlü modelle yeniden çizilir; küçük farklar sadece yazılır.
  - Kapalı üstler (23 Aralık 2026, sahibinin denemesi): altında tişört olunca model kazağı ve kapüşonluyu fermuarlı ceket gibi açıyordu. Claude her üstün önünü fotoğraftan okur (`fronts`: `closed`, `half_zip`, `full_opening`); kapalı olan prompt'ta "pullover, önü tek parça" diye yazılır. Kapalı üstün altındaki yakasız parça (`HIDEABLE`: tişört, uzun kollu, atlet) modele hiç gösterilmez, en fazla yaka kenarı görünür, kontrolü "karşılaştırılmadı" olur. Kontrolde ön açıklığı fotoğraf ve çizim için ayrı ayrı sorulur, kararı kod verir (`_opened` → `closure`).
  - Çift kol ve renk (24 Aralık 2026, sahibinin denemesi): ceket iki boş kolla birlikte, kahverengi yerine zeytin yeşili çizilmişti. Prompt "her kolda tek ceket kolu" der; kontrol kolları ayrı bir soru olarak sorar (`sleeves`). Renk prompt'ta gardıroptaki ölçülmüş renkle (`color_hex`) verilir, fotoğrafın ışığıyla değil; Claude çizimde kumaş noktaları gösterir (`drawn_points`), kod orada rengi ölçer: ton 15°'den fazla kaymışsa (`garment_color.other_hue`) hatadır. Parlaklık sayılmaz (stüdyo ışığı). Eksik gelen kontrol yanıtı bir kez daha istenir (`_by_number`).
  - Manken profildeki giyim bölümüne (`profile.fit`: Kadın, Erkek; seçilmediyse unisex manken) göre gelir; profil değişince sıradaki giydirme yeni mankende çizilir (`isDrawn`).
  - Manken fotoğrafları `backend/app/assets/tryon/<fit>.jpg`, `GET /v1/tryon/model/{fit}`. Üretme ve gerçek anahtarla deneme (ücretli): `python -m evals.tryon_models`.
  - Kaydedilen deneme `tryon` alanlı bir günlük girişidir ama duygusu yoktur: Kombinlerim'de görünür (kalp dolu), günlük, rapor, haftalık özet, görevler ve duygu/etkinlik filtrelerine girmez (`feelingEntries`, `!e.tryon`). Kartlar `outfitHref` ile doğru ekrana gider. Kayıtlı deneme `wardrobe/try.tsx`'te açılır, "Bununla devam et" sekmeye taşır; görseli de hesapta saklanır.
  - Olaylar: `tryon_view`, `tryon_saved`; sunucu sayar: `tryon_done`, `tryon_redrawn`, `tryon_failed`. Testler `backend/tests/test_tryon.py`, `mobile/tests/tryon.test.mjs`.
- **Yoğunluk (fal ve Claude; `images.fal_post`, `images.off_loop`):**
  - fal hesabın eş zamanlı istek sınırını (yeni hesapta 2) aşan çağrıyı hemen 429 ile geri çevirir. Bütün `fal.run` çağrıları `fal_post`'tan geçer: 30 saniyeye kadar bekleyip yeniden sorar. Yeni bir fal çağrısını doğrudan `client.post` ile yazma.
  - Görsel işleme (Pillow) `off_loop` ile ayrı iki iş parçacığında çalışır, yoksa bir fotoğraf işlenirken herkes bekler.
  - Etiketleme başarısız olursa sunucu tahmin yürütmez, 503 `TAG_BUSY` döner (eskiden her parçaya "tişört" deniyordu); uygulama "Tekrar dene" gösterir. Yerel tahmin (`tag_locally`) sadece anahtarsız çalışırken. Sayaçlar: `tag_failed`, `product_capped`.
- **Toplu parça ekleme (`components/BatchAdd.tsx`, saf mantık `src/lib/batch.ts`, Plus):**
  - `wardrobe/add` ekranında "Birden fazla fotoğraf seç": tek seferde en fazla 20 (`BATCH_MAX`), her fotoğrafta tek parça, kırpma yok (tekli seçimde var).
  - Parçalar tek tek, tekli eklemedeki Önce/Sonra paneliyle gelir: "Bunu kullan" ya da "Orijinal fotoğrafı kullan" parçayı hemen gardıroba ekler ve sıradaki kart gelir. Sağa kaydırmak (ya da "Bu parçayı atla") eklemeden geçer, "Geri al" son atlananı getirir. Sahibi liste görünümünü istemedi.
  - Her fotoğraf etiketlenir → ürün fotoğrafı → olmazsa arka plan silme. Sadece ekrandaki ve sonraki iki fotoğraf hazırlanır (`BATCH_AHEAD`), yarıda bırakınca hak boşa gitmesin. Ürün fotoğrafı beklenmeden orijinal seçilebilir. Günlük/aylık sınıra takılınca kalanların sadece arka planı temizlenir. Yarıda çıkışta onay (`usePreventRemove`).
  - Sunucu: Plus'ın `tag`/`product`/`cutout` istekleri ayrı sayaçta (`SENSEA_WARDROBE_RATE_LIMIT`, varsayılan 10 dakikada 100); genel 30'luk sınırı doldurmaz. Testler `mobile/tests/batch.test.mjs`, `test_accounts.py`.
- **Yeni stiller ve ayrıntılı türler (`garment_types.py`, `style_pieces.py`; uygulama `src/lib/garmentTypes.ts`):**
  - Sahibinin gönderdiği görsellerden 16 stil ve 98 tür eklendi (27 Aralık 2026). O görseller sadece ilham: içlerindeki kişi ve markalar uygulamaya ya da depoya girmez.
  - Her ayrıntılı tür bir temel türe bağlıdır (`knee_boots` → `boots`). Hava, etkinlik, bölüm ve giydirme kuralları temel tür için yazılır, `family()` ayrıntılılara taşır; yeni kuralı tek tek türlerle yazma.
  - Uygulama `all_types: true` göndermezse sunucu sadece 32 temel türü sunar ve yanıtta temel türe çevirir (`postprocess.shown`): eski sürümlerde o türün fotoğrafı yok.
  - Sonradan eklenen türler `garment_types.BATCHES`'te, sürüm numarasıyla; uygulama hangilerinin fotoğrafı olduğunu `types_version` (`TYPES_VERSION`, şu an 3) ile söyler, bilmeyene temel tür gider (yoksa telefon ayakkabı yerine tişört çizer). Yeni parça grubu eklerken sürümü artır ve `BATCHES`'e yeni numarayla ekle.
  - Çekim tarifleri `evals/garment_photos.py` ve `evals/look_photos.py`; modeller ve fiyatlar `evals/shot_models.py` (`--model`, `--ledger`: harcama defteri, sınırı geçen çekimi yapmaz). Dört model yan yana denendi (27 Aralık 2026): parçalar `flux31` (kürk, süet, dantel en gerçek), model fotoğrafları `gpt26` (tarif edilen kombini en doğru giydiren).
  - Bölüme özel stiller: erkek 14, kadın 17 stil görür (`stylesFor`).
  - "Etek önerme" bütün etek türlerini kapsar; Ayarlar'daki liste temel türleri gösterir.
  - Testler `backend/tests/test_garment_types.py`, `mobile/tests/garmentTypes.test.mjs`.
- **Stil başına örnek kombinler (`style_looks.py`; parça listeleri `style_pieces.py`):**
  - 22 stilin hepsinde örnek kombin var (625; 27 Aralık 2026, sahibinin isteği). Pinterest'te yaklaşık 1.200 kombin incelendi; sadece hangi parçaların birlikte giyildiği yazıldı, görsel, kişi ya da marka alınmadı. Bölüme özel stillerde yalnız o bölümün örnekleri bulunur.
  - Hedef genç ve orta yaş (sahibinin kararı, 27 Aralık 2026): örnek ararken yaş belirten kelime (grandmother, elder, young) yazma, yaşlı birinin üstündeki kombini alma.
  - Parça listeleri: `WIDER_PIECES` (altı eski stil), `WORN_PIECES` (16 yeni stil; türün adı ortak `_COMMON` listesinden, stil başına sadece tür yazılır).
  - Her mevsimde, 5°C altında bile (yalnız kaban ya da şişme montlu örnekler kalır), en az 2 örnek uymalı; test bunu denetler.
  - Her istekte havaya, bölüme, etkinliğe ve elenen türlere uyan en çok 4 örnek rastgele seçilip prompt'a girer; hiçbiri uymuyorsa stilin kendi listesinden rastgele parçalar gösterilir. Gardırop modunda girmez.
  - Pinterest'te sık görülüp uygulamada olmayan 16 parça ayrıca çekildi (27 Aralık 2026, sahibinin onayıyla, `flux31`): `LATER_PIECES`. Aynı gün 7 parça daha (sahibi listeden seçti): `layered_tee`, `rugby_shirt`, `flannel_shirt`, `striped_polo`, `kimono`, `lined_boots`, `skate_shoes`; sonra 3 kürklü ayakkabı (UGG tarzı; marka adı ve logo yok): `shearling_boots`, `platform_shearling`, `shearling_slippers`. Çekimde o iş için onaylanan tutarı `--budget` ile ver.
  - Bir örnekte geçen her tür o stilin parça listesinde de olmalı. Testler `backend/tests/test_style_looks.py`.
- **Stilin renk düzeni (`style_colors.py`, sahibinin isteği, 27 Aralık 2026: "kombinler zipteki gibi uyumlu renklerden oluşsun"):**
  - Her stilin birkaç hazır renk düzeni var (`WAYS`: üst, alt, dış, ayakkabı, aksesuar için sakin tonlar). Kombin en yakın düzene oturur, duygunun vurgu rengi **tek** parçada kalır. Gardırop parçaları boyanmaz.
  - Sıra: `finalize`'da renk doğrulamadan önce; doğrulama yedek rengi de düzenden seçer (`base=`). Parça değiştirme (`swap_colours`) ve yedek motor aynı düzeni kullanır. Yeni stil eklenince `WAYS`'e de ekle.
  - **En fazla üç renk (sahibinin isteği, 27 Aralık 2026: "Pinterest'tekiler gibi, birçok renk bir araya gelmesin"):** nötrler de sayılır (`harmony.tone`: açık, siyah, gri, kahve, mavi = lacivert + denim, ya da kendi rengi). Fazlaysa kombinde en az yer kaplayan renk (`WEIGHT`) gider, o renkteki parçalar kalan renklerden birini tekrarlar (`quiet`); çanta ve kemer kahverengi ya da siyah ayakkabının rengini alır (Pinterest'te 10 kombinin 8-9'u). Erkekte duygunun rengi pantolona gelmez. Takı, saat ve gözlük sayılmaz. `WAYS`'e üçten çok renkli düzen ekleme.
  - **Üç renk bile olsa renkli durmasın (sahibinin isteği, 27 Aralık 2026: "3 renk ve renkler colorful'sa kombin kötü gözüküyor"):** en fazla iki göz alan renk (`lively`, `MAX_LIVELY`: kendi rengi olan parça, mavi denim, camel/taba); üçüncüsü sakin tona döner. Not edilen 936 kombinin %72'sinde hiç renkli parça yok, %27'sinde tek renk var.
  - Duygunun rengi orta parlaklıkta değil, koyu ya da açık kumaş tonunda giyilir (`color_validation/shades.py`: bordo, orman yeşili, kiremit, tereyağı, pudra pembesi, buz mavisi…); hangisi olacağını düzenin o yerdeki açıklığı seçer (`_accent`). Renk üstte ya da küçük bir parçadadır: ayakkabıya ve monta gelmez, onu yalnızca aksesuar tekrarlayabilir. Uygulamada gösterilen palet değişmedi.
  - Düzenler elle yazılan `WAYS` ve `seen_outfits.py`'den kurulan `WORN`'dur (kurallara uymayanlar alınmaz). `ways_for` parçaların türüne ve rengine en yakın olanı seçer; prompt'a o düzenin gerçekte giyilen parçaları da yazılır.
  - Gardırop parçaları yine boyanmaz: dördüncü renk getiren parça sıralamada geriye düşer (`_crowd_cost`), başka seçenek yoksa kullanılır. Parça değiştirmede renk kodla da oturtulur (`settle_swap`).
  - Testler `backend/tests/test_style_colors.py`.
- **Parça uyumu (`outfit_pairs.py`, sahibinin isteği, 27 Aralık 2026: "özensiz parça seçimi oluyor"):**
  - Yaklaşık 1.500 kombinden (`LOOKS` + `SEEN`) hangi iki türün birlikte giyildiği sayılır (`match`). `finalize`'da tercihlerden sonra, renkten önce `settle`: diğerleriyle hiç giyilmeyen önerilen parça, aynı yerde onlarla en çok giyilen parçaya döner. Gardırop parçası değişmez; hava, etkinlik ve kaçınılan türler korunur. Az görülen tür (`SEEN_ENOUGH`, ör. erkekte sandalet) için karar verilmez.
  - Yedek motor kombine gerçek bir örnekten başlar (`starts`); parça değiştirmede de uyan türler önce gelir (`swap_line`, `swap_fallback`).
  - `seen_outfits.py`'ye satır eklerken sadece tür ve `CLOTH`'taki renk kelimesi yazılır; kişi, marka, görsel yazılmaz. Testler `backend/tests/test_outfit_pairs.py`.
- **Yaka, kol ve boy tercihi (`coverage.py`, `components/CoveragePicker.tsx`; sahibinin isteği, 27 Aralık 2026: kadınlar dekolteye önem veriyor):**
  - `profile.coverage`: `covered` (Ölçülü), `balanced` (Dengeli), `bold` (İddialı); null = "Duyguma göre" (varsayılan). Sadece kadın bölümünde görünür ve gönderilir: tanışmanın kalıp adımı ve Ayarlar > Stil. Arayüzde seçenek adı olarak "Kapalı" yazma: Türkçede inanç çağrıştırır, KVKK'da özel nitelikli veri sayılabilir.
  - Açık parçalar `NECK` ve `LEGS`; `limit` bir kombinde kaç tane olabileceğini söyler. Null iken yorgun/üzgün/kaygılıda 0, özgüvenli/heyecanlı ve akşam çıkışında 2, işte 0, diğerlerinde 1. "Ölçülü" kolsuz ve diz üstü türleri de `avoid_types`'a ekler (`schemas.NOT_COVERED`). "İddialı"da 18°C ve üstünde, iş ve spor dışında en az bir açık parça aranır (`open_up`).
  - Gardırop parçası değişmez ama sayılır. Yeni tür eklerken bu listelere de bak. Testler `backend/tests/test_coverage.py`.
- **Tekrar önleme (`recents.py`, uygulamada `prefs.recentOutfits`; sahibinin isteği, 27 Aralık 2026):**
  - İstekte son 10 kombin `recent` olarak gider (sadece tür ve renk). Aynı üst + alt (ya da aynı elbise + ayakkabı) yeniden önerilmez: prompt söyler, kod garanti etmeye çalışır (`outfit_pairs.renew`; uyan başka parça kalmazsa kalabilir). Gardırop parçası bu yüzden değiştirilmez.
  - Duygunun rengi de döner: son kombinlerde geçen ton geriye düşer (`style_colors._accent`, `lately`), palet dışına çıkmaz. Testler `backend/tests/test_recents.py`, `mobile/tests/prefs.test.mjs`.
- **Desenler (`patterns.py`; uygulama `components/garments.tsx`, `src/lib/garmentPatterns.ts`):**
  - Dört desen (sahibinin seçimi): ince çizgi, ekose, puantiye, leopar. Fotoğraf çekilmez, kodla çizilir: `python -m evals.build_patterns` parça fotoğrafının üstüne `<tür>-<desen>.webp` katmanını ve `garmentPatterns.ts`'i yazar (ücretsiz). Parça fotoğrafı yenilenirse yeniden çalıştır.
  - Kombinde en fazla bir önerilen parça desenli olur; hangi parça, stil ve etkinlikte olabileceğine kod karar verir (`TYPES`, `STYLES`, `allowed`). Parçanın adı ile resmi hep aynı deseni söyler (`settle`). Leopar kendi renklerinde kalır. Gardırop parçasına dokunulmaz.
  - Deseni fotoğrafında olan parçalar (`patterns.BUILT_IN`: rugby, oduncu gömleği, çizgili polo) kombinin tek desenli parçası sayılır; adlarına dokunulmaz.
  - İstekte `patterns: true` göndermeyen eski uygulama desen almaz. `lookOf` ve Keşfet paylaşımı deseni taşır.
  - Testler `backend/tests/test_patterns.py`.
- **Orijinal fotoğrafla kalan parça:** Etiket (tür, renk, kalınlık) ve gerçekçi görselin referansı her zaman orijinal `photoUri`'den gelir; ürün fotoğrafı sadece gösterim içindir (`cutoutUri`). `cutoutUri` yoksa panoda orijinal, beyaz çerçeveli fotoğraf olarak durur. "Orijinal fotoğrafı kullan" (tekli, toplu ve kayıtlı parça) temizlenmiş görseli silmez, `cleanUri`'ye ayırır; "Temizlenmiş fotoğrafa dön" beklemeden ve hak harcamadan geri getirir. İkisi de senkronlanır (`p:` kaydında `cutout` ya da `clean`). Önce/Sonra paneli açıkken "Bunu kullan"a basmadan kaydedilirse ekrandaki ürün fotoğrafı kullanılır; hazırlanırken kaydet düğmesi kapalıdır (26 Aralık 2026: fotoğraf kayboluyor, parça askılı kalıyor ve ikinci bir hak harcanıyordu). Fotoğraf uzun kenarı 1024 px saklanır ve gönderilir (`wardrobePhoto`).
- **Cihazdaki görsellerin adresi (`src/lib/localFiles.ts`):** Kayıtta tam `file://` adresi durur; iOS güncellemede uygulama klasörünün adını değiştirebildiği için her açılışta (`store.ts` `merge`) bugünkü belgeler klasörüne çevrilir. Yeni bir yerel görsel alanı eklersen `relocateAll`'a da ekle. Testler `mobile/tests/localFiles.test.mjs`.
  - Hiçbir kaydın göstermediği görseller açılışta silinir (`sweepPictures`), çıkışta hepsi (`clearPictures`). Süpürme kaydın tamamına bakar; görsel adresini kaydın dışında tutma.
- **Parça kalıbı (`WardrobeItem.cut`, `components/PieceCut.tsx`):**
  - `slim` / `regular` / `relaxed` ya da boş (isteğe bağlı, kaydı engellemez). Adları pantolonda Slim, Regular, Baggy; üstte Slim, Regular, Oversize. Sahibinin kararı (24 Aralık 2026): pantolonlar, tişört, gömlek ve sweatshirt; ayakkabı, aksesuar ve dış giyimde yok. Türler `CUT_TYPES` (`catalog.py` ve `catalog.ts`, ikisi aynı olmalı); `longsleeve` ve `knit` listede, çünkü kapüşonsuz sweatshirt bazen öyle etiketleniyor.
  - `/v1/wardrobe/tag` kalıbı fotoğraftan tahmin eder (`cut`); katlı ya da kırpılmış fotoğrafta boş döner. Tekli eklemede ve düzenlemede "Kalıp" alanı, toplu eklemede kartın üstünde; seçiliye tekrar dokununca temizlenir. Tür başka yuvaya geçince (pantolon → tişört) sıfırlanır.
  - Kullanımı: öneri ve parça değiştirme prompt'unda `CUT_RULE` (bol pantolonla dar/normal üst; streetwear ve sporty hariç), kod seçerken yumuşak puan (`wardrobe_first._cut_cost`: `fit_pref` ve bol üstüne bol), model fotoğrafında `images.with_cuts`, model üzerinde denemede `build_prompt` ve kontrol. Kalıbı düzeltilen parça denemede yeniden çizilir (`lookKey`). Hiçbir parça kalıbı yüzünden tamamen elenmez.
  - Testler `backend/tests/test_cut.py`, `e2e/tests/wardrobe.spec.js`.
- **Eksik tür satırı (gardırop ekranı):** "Henüz parça yok" sadece gardırop boşken. Parça var ama baştan ayağa kombin çıkmıyorsa `missingSlots` (`journal.ts`) ile "Gardırobunda ayakkabı yok · Ekle"; renk dağılımı ve unutulan parçalar eksik kalmayınca görünür.
- **Cihaz kaydı (`src/lib/bigStorage*.ts`):** Telefonda AsyncStorage, web'de IndexedDB (`sensea` / `kv`), çünkü web'de gardırop fotoğrafları kaydın içinde durur ve localStorage ~5 MB'ta dolup hiçbir şeyi kaydedemez. Eski localStorage kaydı ilk açılışta taşınır ve silinir. IndexedDB okunamazsa o oturumda yazılmaz (boş kayıt eskisinin üstüne geçmesin).
- **Gardırop arka plan kaldırma (`images.remove_background`):**
  - Fotoğraf önce fal storage'a yüklenir (REST: `storage/auth/token` → `v3.fal.media/files/upload`, yedek `storage/upload/initiate`; 1 saat sonra silinir), modele URL gider (data URI değil), `sync_mode: true`.
  - Modeller sırayla: `SENSEA_BG_MODELS` (varsayılan `fal-ai/birefnet,fal-ai/bria/background/remove`; BiRefNet "General Use (Light)", png, `refine_foreground`).
  - Sonuç `clean_cutout` ile doğrulanır: alfa kanalı ve piksellerin en az %5'i şeffaf, boş ya da tamamen siyah değil; şeffaf kenarlar kırpılır (%4 boşluk). Olmazsa sıradaki model.
  - Her başarısızlık loglanır (model, HTTP durumu, yanıtın ilk 300 karakteri; data URI'ler silinir, görüntü verisi asla loglanmaz).
  - `TagResponse.cutout_failed`: istendi ama temiz kesim çıkmadı (FAL_KEY yoksa false). Uygulamada (`wardrobe/add.tsx`) "Arka plan kaldırılamadı · Tekrar dene"; eski parçada cutout yoksa "Arka planı kaldır". İkisi de `POST /v1/wardrobe/cutout` (Plus, ayda 200, etiketleme kotasını düşürmez). Testler `backend/tests/test_cutout.py`.
- **Davetler:** Davet edilen kişi ilk kombinini yapınca davet sayılır. 3 davet → 1 ay Premium, 20 davet → 1 ay Plus (`INVITE_REWARDS`; daha önce süresiz kazanan korur).
- **Gerçekçi görsel akışı:**
  1. Parçalar Claude ile İngilizce açıklamaya çevrilir.
  2. Model fotoğrafı stüdyo fonunda çekilir.
  3. Her parça beyaz fonda ayrı çekilir.
  4. Claude her parça fotoğrafını kontrol eder (`check_piece`: ok/minor/wrong). Hatalı fotoğraf 3 kereye kadar yeniden çizilir.
  5. Parça değişince sadece model ve değişen parça yeniden çizilir (`piece_indexes`).

### Mobil (`mobile/`, Expo SDK 58, expo-router, zustand persist)
- **Önce oku:** `mobile/AGENTS.md`. Expo API'leri sürümden sürüme değişiyor, ezberden yazma.
- **Ekranlar `src/app/`:**
  - `(tabs)/` (alt menülü ana ekranlar): `index` (Bugün), `journal`, `saved` (Kombinlerim), `wardrobe`, `profile`; `discover` (Keşfet, alt menüde düğmesi yok)
  - Alt menünün üstüne açılan sayfalar (kök Stack, `_layout.tsx`'te `PAGES`): `settings/*`, `report`, `challenges`, `capsule`, `discover/[id]`, `discover/mine`. Yeni sayfa eklersen `PAGES`'e de ekle.
  - `result/[id]`, `auth`, `onboarding` (tanıtım + ayarlar), `trial`, `paywall`, `welcome/*` (yeni hesabın tanışma akışı)
  - Sonuç ekranı: sıkı düzen (sahibinin isteği, 24 Aralık 2026: kombin kaydırmadan görünsün, yazı ve kartlar küçük kalsın). Kısa gece alanında ışık, altında "Bugünkü duygu, 19 Aralık", duygu adı (`T.feeling`) ve tek cümle özet; gece yazı kadar uzar (`onLayout`), özet `nightInk` renginde ve her zaman koyu zeminde durur (son `HERO_FADE` pikselde yazı yok). Duygu karışımı tek satırlık seviyeler (ad, duygu rengiyle dolan ince yuva, sayı; oranlar gösterilen duygular içinde normalize). Kombin paneli: Uyumlu/Moral yükselt segmenti, başlık, vibe, pano, renkler kabarık yuvarlak kapaklar. Parçalar: renk kapağı + ad + renk adı + "Değiştir" hapı. "Neden bu kombin": ilk cümle `T.title`, devamı `T.small` (`ink2`). Altta "Bunu giydim" + "Arkadaşlarına sor" (`AskFriends` `lead`). Üç nokta menüsü sağ üstte açılan panel.
  - Sonuç panosu (`plateView`, `src/lib/journal.ts`): Gerçekçi/Gardırop modunda sadece ilk kombin (Uyumlu) kendiliğinden çekilir. Fotoğrafı olmayan kombin her zaman parçalarıyla açılır, altında "Gerçekçi görsel oluştur" düğmesi; boş fotoğraf alanı gösterilmez. Çekim durumu ve mesajı kombin başınadır.
  - Paywall'da fiyat (mağazadan, yoksa 149/299 TL), "aylık otomatik yenilenir" notu, "Satın alımları geri yükle" düğmesi, `/terms` ve `/privacy` bağlantıları zorunlu; kayıt onayı `/terms` ve `/kvkk`'ya bağlanır.
- **Alt menü ve açılış (sahibinin isteği, Les Benjamins uygulaması örnek):**
  - Alt menü (`components/TabBar.tsx`, `expo-router/js-tabs`): GÜNLÜK, KOMBİNLER, ortada logo (Bugün), GARDIROP, PROFİL. Büyük harfli yazı bilerek (metinler `nav*`); açık sekmenin altı çizili. Logo (`components/LogoMark.tsx`) Bugün'de kendi renklerinde, diğer sekmelerde düz mürekkep renginde. Açık sekmeye tekrar dokununca sayfa başa kayar. Kombin hazırlanırken ve Android'de klavye açıkken menü gizlenir.
  - Ana ekranların üstünde geri oku yok; ortada "SENSEA" yazısı (`components/BrandBar.tsx`, `T.brand`: Nunito Sans 800, sadece bu yazı için).
  - Sekmeler açık kalır: ekrana parametreyle gelen istekleri (`?plan=1`, `?focus=1`) ilk değer olarak değil, geldikçe işle. Üstteki bir sayfadan ya da bildirimden sekme açmak için `openTab` (`src/lib/openTab.ts`) kullan; `router.navigate` ikinci bir menü açar.
  - Açılış: gece zemininde ortada logo, uygulama hazır olana kadar yanıp söner (en az 1,4 sn), sonra solarak kaybolur. Telefonda yerel açılış ekranı (`app.json`) → `components/LaunchScreen.tsx`; web'de `public/index.html` içindeki `#boot` (JS inmeden görünür), `LaunchScreen.web.tsx` kaldırır. Süreler `src/lib/launch.ts` ve `index.html`'de aynı olmalı. "Hareketi azalt" açıksa logo sabit durur.
- **Bakım ve "sunucuya ulaşılamıyor" ekranı (`components/ServiceScreen.tsx`, `src/lib/serviceWatch.ts`, saf kurallar `src/lib/service.ts`):**
  - Sayfa renginde boş ekran, ortada yanıp sönen gri logo ve altında yazı; menü yok. Uygulama altta açık kalır (yazılan metin silinmez), sorun bitince ekran kendiliğinden kapanır (20 sn'de bir sorulur).
  - Bakım admin panelindeki "Bakım modu" kartından açılır, yazısı (TR/EN, ≤200) oradan değişir; boşsa `serviceMaintenance` metni. Açıkken `/v1/*` 503 `MAINTENANCE` döner (`/v1/status` ve Stripe webhook hariç); `/admin`, `/health` ve herkese açık sayfalar çalışır.
  - Sunucuya ulaşılamıyor: 90 sn boyunca hiç yanıt yoksa ve telefonun interneti çalışıyorsa (Open-Meteo'ya sabit bir nokta sorulur). Süre bilerek uzun: ücretsiz Render sunucusunun uyanması ~1 dk sürer. "Yine de uygulamayı aç" ile cihazdaki kayıtlara girilir.
  - iOS'ta `FullWindowOverlay` (açık modal ekranların da üstünde), Android ve web'de `Modal`. Testler `backend/tests/test_maintenance.py`, `mobile/tests/service.test.mjs`.
- **Bugün ekranı (`(tabs)/index.tsx`, `components/OutfitOptions.tsx`):**
  - Üstte gece + ışık (son kaydın duyguları; kayıt yoksa sakin, nötr şeritler). Üst bar: ortada "SENSEA" yazısı. Tarih ("Cumartesi, 19 Aralık", selamlama yok) ve soru (`T.question`); şeritler sorunun altında. Üst alan kısa tutulur: iPhone 13/Pro boyunda ilk ekran, mod açıklamasıyla ("Her parça kendi renginde…") düğmenin hemen üstünde biter (sahibinin isteği, 25 Aralık 2026).
  - Yazı alanı + duygu hapları (renkli parlayan nokta) gecenin üstüne binen panelde. Altında ayar paneli: Görünüm (`ModePicker`: Parçalar / Gardırop / Gerçekçi segmenti; kilitli modda kilit/hediye ikonu, seçilinin açıklaması altta), Etkinlik ve Stil satırları (`OptionRow`; dokununca `Sheet` içinde `OccasionPicker` ızgarası / `TodayStylePicker` kartları), Hava satırı (kapalıysa "Kapalı · Aç").
  - Sonra plan/görev satırları, "Son kombinlerin" şeridi (`OutfitCard`), altta sabit "Kombinimi oluştur".
- **Durum ve çeviri:**
  - Durum `src/lib/store.ts`'de (persist sürümü 15). Yeni profil alanı eklersen `migrate` içine de varsayılan değerini ekle ve sürümü artır.
  - Bütün metinler `src/lib/i18n.ts`'de TR ve EN olarak. İkisini de ekle; aynı anahtarı iki kez yazma.
- **Senkron:** `src/lib/sync.ts`. Öğe bazında, son yazan kazanır; silinenler tombstone olarak tutulur. Anahtarlar `profile`, `e:`, `w:`, `p:`, `t:` (planlar). Render fotoğrafları (`renders`, `pieces`) kaydın içinde gitmez, ayrı yoldan saklanır (aşağıda "Görseller hesapta"). Cihazda kaybolan ama hesapta duran öğeler geri gelir (`syncRepair.ts`): `meta.gone` bilinen silmelerdir; senkronlanmış bir öğe ne cihazda ne `gone`'da ise hesap baştan okunur. Hesapta sadece küçük fotoğraf durur; cihazdaki net orijinalin üstüne yazılmaz. Testler `mobile/tests/syncRepair.test.mjs`.
  - Okuma sayfa sayfadır (`Accounts.pull`: en çok 300 öğe ve ~3 MB; gardırop fotoğrafları büyük). Hesapta en çok 10.000 öğe durur; dolu hesap yeni öğe almaz (413 `SYNC_FULL`) ama değişiklik ve silmeyi kabul eder.
  - Hesap değişince (`resetSync`) süren tur sonucunu yazmaz (`epoch`, `live()`). `round()`'a yeni bir `await` eklersen ardından `live()` sor. Cihaz başka bir hesabın kayıtlarını taşıyorsa giriş onları önce siler (`leaveOtherAccount`).
  - Cihazda en çok `MAX_ENTRIES` kayıt durur; yer açmak için düşen kayıt (`fitEntries`, `madeRoom`) hesaptan silinmez. Kalpliler düşmez.
  - Gönderilemeyen değişiklik varken `signOut()` `false` döner ve ekran ikinci kez sorar; `signOut(true)` yine de çıkar.
- **Zamana bağlı ekranlar:** Sekmeler günlerce açık kalır; "bugün" için `new Date()` değil `useNow()` (`src/lib/useNow.ts`) kullan.
- **Gerçekçi görsel işi (`src/lib/renderStore.ts`):** Çekim Sonuç ekranından bağımsız sürer; çıkıp dönünce aynı iş gösterilir, ikinci istek gitmez. Çekim sürerken parça değiştirme kapalıdır; kombin yine de değiştiyse görsel atılır (`lookOf`).
- **Satın alma (`purchases.ts`):** Mağaza işlemi her zaman giriş yapan hesabın kimliğiyle yapılır (`asAccount`). Oturum okunmadan mağaza başlatılmaz.
- **Görseller hesapta (sahibinin isteği, 24 Aralık 2026; sunucu `look_photos.py`, uygulama `src/lib/accountPhotos.ts`, saf mantık `src/lib/photoSync.ts`):**
  - Model ve parça fotoğrafları gizli R2'de (`photos/<rastgele>/…`), satırları `look_photos` tablosunda. Sadece sahibinin oturumuyla API üzerinden okunur; R2 bağlantısı verilmez. R2 ayarlı değilse özellik sessizce kapalıdır.
  - Favori (kalp) olmayan kombinin görselleri bir hafta sonra hesaptan ve cihazdan silinir; **kombin, duygu kaydı ve takvim kalır** (sahibinin seçimi). Süre yüklemeyle ya da kalp geri alınınca başlar. Satır `gone=1` olarak durur ki cihaz kendi kopyasını silsin, geri yüklemesin. Uygulamayı açmayanlar için saatte bir süpürme (`sweep`).
  - Her senkron turundan sonra çalışır, senkronu bekletmez; yeni görsel yoksa 10 dakikada bir sorar. `lookOf` görselin hangi kombini gösterdiğini tutar: parça değişince eski görsel geri gelmez.
  - Kombin ya da hesap silinince görseller de silinir. Günde 200 yükleme (`look_photo_day`). Sonuç ekranında kalp yokken "Görsel 1 hafta sonra silinir" notu. Testler `backend/tests/test_look_photos.py`, `mobile/tests/photoSync.test.mjs`, `e2e/tests/photos.spec.js`.
- **Tasarım ("atmosferik", `src/lib/theme.ts`):**
  - Fikir: duygu ışığa dönüşür. Bugün ve Sonuç gece mavisi bir zeminle açılır; duygular kendi renginde ışık şeritleri olarak akar. Gece zemini açık temada da koyu kalır, altta sayfa rengine erir.
  - Koyu tema ("gece iki"): paper `#040810`, paper2 `#080E18`, paper3 `#0D1521`, ink `#EDE9E1`, ink2 `#D5D0C7`, muted `#9CA5B1`, rule `#1F2732`, accent `#EDB980` (amber), accentInk `#201307`, accentSoft `#49331A`, action `#EDB980`, actionInk `#201307`, segOn `#2A323D`, segInk `#EDE9E1`, outline `#2C3643`, nightTop `#02040C`, nightLow `#040C17`.
  - Açık tema ("şafak"): paper `#FCF9F3`, paper2 `#F5F1E9`, paper3 `#EAE5DB`, ink `#13110F`, ink2 `#302D29`, muted `#5E5A53`, rule `#E0DCD4`, accent `#035F5C` (koyu turkuaz), accentInk `#FAF8F4`, accentSoft `#D1EBE9`, action ve segOn `#13110F` (mürekkep), actionInk ve segInk `#FCF9F3`, outline `#CBC5BA`, nightTop `#040913`, nightLow `#091521`. Gece üstünde metin nightInk `#EFEBE2` / nightMuted `#A9B2BE`.
  - Eski adlar (`bg`, `surface`, `line`, `text`, `textDim`, `textFaint`, `brand`, `onBrand`) yeni değerlere bağlı; diğer ekranlar da yeni paleti alır. Kıyafet panosu (`board`) iki temada da `#EFEBE4`; parça tepsisi `trayHi`/`trayLo` temaya göre.
  - Tek vurgu rengi (accent) sadece odak halkası, seçim ve ilerlemede; birincil düğme `action` (açıkta mürekkep siyahı, koyuda amber). Web odak halkası `public/index.html`'de `--sensea-accent` ile; yazı alanlarına (`input`, `textarea`) uygulanmaz, onların odağını panelin kenarlığı gösterir (iOS PWA'da köşeli sarı çerçeve çıkıyordu).
  - Yazı: başlıklar Instrument Sans 400 (küçük başlık 500), harf aralığı -0.035em; metin Figtree 400/500 (`@expo-google-fonts/instrument-sans`, `@expo-google-fonts/figtree`). Büyük harfli aralıklı etiket (alt menü ve SENSEA yazısı hariç), italik, emoji yok.
  - Yazı ölçeği (`T`, boyut/satır): mood 64/79, feeling 44/55 (Sonuç'taki duygu adı), display 40/49, question 35/43 (sadece Bugün'deki soru), h1 30/37, h2 22/27, h3 17/22 (500), title 17/22, lead 19/26, input 18/27, body 16/24, small 14/20, tiny 13/17, label 13/17, nav 12/16 (alt menü), brand 22/28 (SENSEA yazısı). Ham `fontSize` yazma, `<Txt v=...>` ya da `...T.x` kullan. `adjustsFontSizeToFit` kullanma. Instrument Sans başlıkta satır yüksekliği boyutun en az 1,22 katı olmalı: daha sıkısı iPhone'da Ö, Ü, İ noktalarını kesiyordu.
  - Sistem yazı boyutu: `Txt` `MAX_SCALE` kadar büyür (büyük başlıklar 1.1–1.45, metin 2). Web'de denemek için derlemede `EXPO_PUBLIC_TEST_FONT_SCALE=1.5` (sadece yerel).
  - Yüzeyler: paneller radius 20, üstten ışık (`lit(C)`: üstte 1px `edge` çizgisi + yumuşak gölge, paper2→paper3 gradyan; `Panel` bileşeni). Açık temada panel gölgesi hafiftir. Düğmeler, haplar ve segmentler tam yuvarlak ve **düzdür**: gölge, geçiş ve kabartma yok (sahibi açık temada şişkin buldu ve "Mürekkep" seçeneğini seçti, 24 Aralık 2026). Birincil düğme 48px (`BUTTON_H`), kapalıyken açık temada gri (`paper3` + `muted`), koyuda soluk amber; ikincil düğme sadece `outline` çerçeve. Seçili segment düz kapak (`SegmentItem`, `segOn`/`segInk`), segment 44px. Okunan bölümlerde kutu yerine 1px çizgi. `Sheet` = alt sayfa (Bugün'de Etkinlik/Stil seçimi).
  - İkonlar Feather (20–22 px). Gardırop ikonu `components/HangerIcon.tsx`. Dokunma alanı en az 44px.
  - Renkleri `useColors()` ve `makeStyles` ile kullan, ham hex ve sabit `#fff` yazma.
  - Renk örnekleri (nokta, çubuk, kapak): `rimOf(C, hex)` ekle; zemine karışan renge (açık temada beyaz, koyu temada siyah) ince çerçeve verir, diğerlerine vermez.
  - Erişilebilirlik: web `accessibilityState`'i yok sayar; seçili/işaretli/açık durumunu `aria-selected` / `aria-checked` / `aria-expanded` ile de yaz. Sayfa kapatırken `router.back()` yerine `goBack()` (`src/lib/openTab.ts`) kullan; yenilenmiş ya da bağlantıyla açılmış sayfada geri gidecek yer yoktur.
- **Parça fotoğrafları (`components/garments.tsx`, sahibinin kararı: çizim yok, gerçek kumaş fotoğrafı):**
  - `Garment({type, color, size, tight?})`, `memo`'lu. 156 türün her biri iki katman (`mobile/assets/garments/`, 440 px webp, eşleme `src/lib/garmentPhotos.ts`): `<tür>-cloth` parçanın silueti, uygulamada parçanın rengine boyanır; `<tür>-light` kıvrımlar, parlamalar ve rengi değişmeyen yerler (taban, metal, cam). Boyama cihazda, ücretsiz. Çok koyu renkler biraz açılır (`clothColour`).
  - Boyama `components/Cloth.tsx` (telefonda expo-image `tintColor`) ve `Cloth.web.tsx` (web'de CSS mask).
  - Yeni tür eklemek: `backend/evals/garment_photos.py`'deki `SHOTS`'a ekle, çek (gerçek `FAL_KEY` ister, çekim başına ~1,5 TL, önce sahibine sor), `python -m evals.build_garments --shots <klasör> --pick tür=çekim --sheet <önizleme.jpg>` ile katmanları üret (numpy ister), `garmentPhotos.ts`'e ekle. Tabanı/metali olan türler yeşil çekilir (yeşil = boyanacak yer). Ham çekimleri git'e koyma.
  - Tepsi (`components/Tray.tsx`): radyal `trayHi`→`trayLo` (koyu `#1B2431`→`#0E1520`, açık `#EFEAE1`→`#E4DED3`). Sonuç panosu (`OutfitBoard`) ve Kombinlerim kartları (`MiniBoard`) sahibinin istediği sabit yerlerle: sol üst dış giyim, yanında üst giyim (ya da elbise), sol alt alt giyim, sağ alt ayakkabı. Aksesuar boş kalan yere, yer yoksa ayakkabının üstüne küçük (`src/lib/tray.ts` `traySeats`, çizimi `components/TraySeats.tsx`; kartta en fazla 4 parça). Parça listesi de aynı sırada (`wornOrder`), testler `tests/tray.test.mjs`. Diğer ekranlar (stil kartları, gardırop) hâlâ `board` `#EFEBE4` kullanır.
- **Işık (`components/MoodLight.tsx`, imza):**
  - Props: `moods` ({key, share}[]), `seed`, `horizon`, `height`, `fadeTo` (alt kısım sayfa rengine erir), `solid` (gecenin tam koyu kaldığı oran; üstünde yazı varsa ver), `animate`, `radius`. Şerit sayısı pay×10 (en az 2), en fazla 4 duygu; koyu duygu renkleri gecede görünsün diye açılır (`glowColor`).
  - Telefonda `@shopify/react-native-skia`, web'de `MoodLight.web.tsx` tarayıcının 2D canvas'ı (CanvasKit yüklenmez: ~7 MB wasm, gzip 2,9 MB tasarruf). En fazla 30 fps; ekran odakta değilken (web'de de), ışık kaydırılıp görünmez olunca, `paused` iken ve uygulama arka plandayken durur, "Hareketi azalt" açıksa tek kare.
  - **Telefonu ısıtma (26 Aralık 2026'da düzeltildi):** Skia'nın `usePathValue`'sunu kullanma: yazdığı yolu kendisi dinlediği için ışık dursa bile her ekran yenilemesinde (120 Hz) yeniden çiziyordu, bütün sekmelerde. Yollar `useAnimatedReaction` ile sadece zaman ilerleyince hesaplanır, zamanı `useFrameCallback` değil düz zamanlayıcı yürütür. Kare ucuz kalsın: gren bir kez üretilen döşeme (`FractalNoise` her karede hesaplanmaz), bütün şeritlere tek bulanıklık, sayfaya erime maske yerine üstüne sayfa rengi.
  - Sonsuz animasyon (`withRepeat(-1)`) kuran bileşen işi bitince ekrandan kalkmalı (unmount); sadece `null` döndürmek animasyonu durdurmaz (açılış logosu böyle sürüyordu).
  - Saf hesap `src/lib/moodLight.ts` (`buildRibbons`, `ribbonY`, `moodsOf`, `monthMoods`, `seedOf`, `CALM_MOODS`), testler `mobile/tests/moodLight.test.mjs`. Kombin kartlarında ışık yok.
- **Klavye ve durum çubuğu (`Screen`, `components/ui.tsx`):**
  - Klavye açılınca odaktaki alan görünür yere kaydırılır (`src/lib/useKeyboardReveal.ts`, saf hesap `keyboard.ts`; `KeyboardAvoidingView` tek başına kaydırmaz). `Screen` dışındaki kaydırılan formlara (alt sayfalar) aynı kancayı ekle. `fieldRoom`: alanın altında görünür kalacak pay; `sheet`: iOS'ta kart gibi açılan (`presentation: 'modal'`) ekran.
  - Düğmeler klavye açıkken de çalışır (`keyboardShouldPersistTaps`), bu yüzden klavye kendiliğinden kapanmaz: bekleme ekranı (`DyeLoader`) ve `Sheet` açılınca kapatır. Sayfada kalan yeni bir düğme de gerekiyorsa `Keyboard.dismiss()` çağırmalı.
  - Gece zeminli ekranda `<StatusBar style="light" />` yazma: sekmeler açık kaldığı için açık renkli sayfalarda saat okunmaz oluyordu. `Screen nightHeight` ya da `NightStatusBar` kullan.
- **Tarayıcının doldurduğu alanlar (web):** Tarayıcı kayıtlı ad/e-posta/şifreyi doldurunca alanı kendi rengine boyar (telefonun temasına göre, uygulamanınkine değil). `public/index.html`'deki `:-webkit-autofill` kuralı bunu `--sensea-field` / `--sensea-ink` ile örter (`_layout.tsx` temayla birlikte yazar). Ad, e-posta ve şifre dışındaki yeni yazı alanlarına (duygu, not, arama) `autoComplete="off"` ver. Test `e2e/tests/autofill.spec.js`.
- **ESLint (React Compiler kuralları):**
  - Render sırasında `ref.current` yazma.
  - Bileşeni başka bir bileşenin içinde tanımlama.
  - `window.location.href =` yerine `assign()` kullan.
  - Animasyon değerini `useState(() => new Animated.Value(0))` ile tut.

### Mağaza yapılandırması (`mobile/`)
- **İzin metinleri:** `locales/tr.json` ve `locales/en.json` SDK 58 biçiminde (`{ "ios": {...}, "android": { "app_name" } }`). İngilizce varsayılanlar `app.json`'da (`infoPlist` ve eklenti seçenekleri). Konum yalnızca hava durumu için (yaklaşık, Open-Meteo); bildirim izni yalnızca hatırlatmalar açılınca istenir.
- **Engelli Android izinleri:** ince/arka plan konum, `RECORD_AUDIO`, `READ_MEDIA_*`, `SYSTEM_ALERT_WINDOW`. Fotoğraf seçici izin istemez; yeni bir galeri izni ekleme (Play fotoğraf politikası).
- **EAS (`eas.json`):** `appVersionSource: remote`. Profiller: `development` (dev client, APK), `preview` (iç dağıtım APK), `preview-aab` (Play iç/kapalı test için AAB, sürüm otomatik artar), `production` (AAB, sürüm otomatik artar). Submit, Play'de `internal` kanalına taslak olarak gider. Paket adı `com.alimertyasar.sensea`.
- **EAS ortam değişkenleri (EAS panelinde, `preview` ve `production`):** `EXPO_PUBLIC_RC_ANDROID_KEY`, `EXPO_PUBLIC_RC_IOS_KEY`, `EXPO_PUBLIC_APP_KEY` (API'deki `SENSEA_APP_KEY` ile aynı), `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID`, `EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID`, `EXPO_PUBLIC_CONTACT_EMAIL`, `EXPO_PUBLIC_SENTRY_DSN`.
- **Mağaza içerikleri:** `mobile/store/listing.md` (TR/EN metinler, Veri Güvenliği tablosu), `mobile/store/screenshots/<tr|en>/<boyut>/` (Android 1080×1920 ve 1080×2400, iPhone 6.9" 1320×2868), `play-feature-graphic-<tr|en>.png` (1024×500). Ekran görüntüleri yerel web derlemesinden Playwright ile, `deviceScaleFactor: 3` (360×640, 360×800, 440×956) ve "Parçalar" modunda alınır, böylece demo görsel etiketi görünmez.

## Komutlar

```bash
# Backend
cd backend && pip install -r requirements-dev.txt
python -m pytest -q
SENSEA_DEV_TIERS=1 SENSEA_DB=/tmp/s.db python -m uvicorn app.main:app --port 8000   # yerel; anahtarsız demo modunda çalışır

# Mobil
cd mobile
npx tsc --noEmit && npx eslint src
npm test                                   # saf mantık testleri (planlayıcı, deneme teklifi)
npx expo start
EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 EXPO_PUBLIC_DEV_TIER=plus npx expo export -p web --output-dir /tmp/webdist   # yerel web derlemesi
```

```bash
# E2E (e2e/ içinde): gerçek API + gerçek web derlemesi, tarayıcıda. Anahtarsız çalışır, ücretsizdir.
cd e2e && npm install && npx playwright install chromium   # ilk kez
npm run build                                              # mobil kod her değiştiğinde web derlemesini yenile
npm test                                                   # hepsi (~8 dk); tek dosya: npm test -- wardrobe
E2E_SHOTS=/tmp/shots npm test -- layout                    # her ekranın görüntüsü (iki boyut, iki tema, TR/EN)
```

E2E notları: API boş bir SQLite ile 8123'te, web 8124'te açılır (`E2E_PYTHON` ile Python seçilir). Hava durumu ve çalışan fotoğraf servisi yanıtları testte taklit edilir; Claude/fal kalitesi, Google/Apple girişi, mağaza ödemesi ve telefona özel davranışlar burada denenmez. Hesap, plan, sayaç ve hazır kayıt kurma yardımcıları `e2e/lib/fixtures.mjs`'de. `reliability.spec.js` aksaklıkları dener: kapanan oturum, donan ağ, yarıda bırakılan ekran, gece yarısı. `service.spec.js` (bakım modu) API'yi herkese kapattığı için en son ve tek başına çalışır. Gardırop ve Sonuç ekranı açılınca saydam yapma isteği (`cutout`, `shot: true`) arka planda gider; çağrı sayan testler bunu ayırmalı. İkinci cihazı açmadan önce değişikliğin hesaba ulaştığını `/v1/sync` ile bekle. Yeni özellik ya da hata düzeltmesi kendi senaryosuyla gelir.

```bash
# EAS (mobile/ içinde)
npx eas-cli@latest login
npx eas-cli@latest init                              # ilk kez: projeyi EAS'e bağlar
npx eas-cli@latest build:version:set -p android      # ilk kez: uzak sürüm numarası
npx eas-cli@latest build -p android --profile preview      # telefona kurulacak APK
npx eas-cli@latest build -p android --profile production   # Play için AAB
npx eas-cli@latest submit -p android --profile production  # Play iç test kanalına taslak
npx eas-cli@latest credentials -p android            # imza anahtarı ve SHA-1
```

Yerel web derlemesi bir SPA sunucusuyla (bilinmeyen yollar `index.html`'e düşmeli) ve Playwright ile iPhone boyutlarında test edilir.

## Yayın

1. Yeni dal aç (`feat/...`, `fix/...`). Commit'i ve PR'ı yap, **squash merge** et.
2. `.github/workflows/render-deploy.yml` değişen klasöre göre Render deploy hook'larını tetikler (`RENDER_HOOK_WEB`, `RENDER_HOOK_API`). Hook hata verirse tekrar dener; API adımı web adımı başarısız olsa da çalışır.
3. Render Blueprint dosyası `render.yaml`. API ücretli `0.5c-512mb` planında (eski adı Starter) çalışır (sahibinin kararı, 26 Aralık 2026: ayda 7 $, uyumaz, 0,5 CPU / 512 MB); web sitesi ücretsizdir. Yeni ortam değişkeni eklenirse oraya `sync: false` ile yaz ve değeri kullanıcıya Render panelinden girdir.
4. Web derlemesi deploy'dan sonra 5 dakikaya kadar sürebilir. Telefondaki PWA eski sürümü önbellekte tutabilir; kullanıcıya uygulamayı kapatıp açmasını söyle.
5. **iPhone (TestFlight):** GitHub > Actions > "iOS TestFlight" > Run workflow (`.github/workflows/ios-testflight.yml`). GitHub'ın Mac'inde `expo prebuild` + `xcodebuild` ile derlenir, Apple bulutta imzalar, TestFlight'a yüklenir; Mac, Xcode ya da Expo hesabı gerekmez, depo herkese açık olduğu için ücretsizdir. "Send to TestFlight" kapalıysa sadece derleme denenir. Yapı numarası çalıştırma numarasından gelir (`IOS_BUILD_NUMBER`, `app.config.ts`); sürüm `app.json`'dan. Arşiv ad hoc imzalanır (kayıtlı cihaz gerekmesin), Apple imzası dışa aktarırken atılır. Derleme ~25 dakika sürer. "The job was not acquired by Runner" hatası GitHub'da boş Mac olmadığı anlamına gelir: yeniden çalıştır ya da "Which Mac" seçeneğinden `macos-26-intel`'i seç (ayrı havuz, daha yavaş). Nisan 2027'den itibaren Apple iOS 27 SDK ister: `mac` seçenekleri `xcode-27`'ye geçmeli.
   - GitHub Secrets, zorunlu: `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8` (Admin yetkili Team API anahtarı), `APPLE_TEAM_ID`, `EXPO_PUBLIC_APP_KEY` (Render'daki `SENSEA_APP_KEY` ile aynı).
   - İsteğe bağlı (yoksa o özellik gizli kalır): `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID`, `EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID`, `EXPO_PUBLIC_RC_IOS_KEY`, `EXPO_PUBLIC_CONTACT_EMAIL`, `EXPO_PUBLIC_SENTRY_DSN`.

## Önemli ortam değişkenleri (değerleri Render'da)

- **sensea-api:**
  - Yapay zeka: `ANTHROPIC_API_KEY`, `FAL_KEY` (ya da `GEMINI_API_KEY`), `SENSEA_BG_MODELS` (isteğe bağlı, arka plan modelleri sırası), `SENSEA_PRODUCT_MODELS` (isteğe bağlı, ürün fotoğrafı modelleri, ucuzdan güçlüye)
  - Admin ve veritabanı: `SENSEA_ADMIN_KEY`, `CF_ACCOUNT_ID` + `CF_D1_DATABASE_ID` + `CF_API_TOKEN` (D1)
  - Keşfet görselleri (R2): `CF_R2_BUCKET`, `CF_R2_ACCESS_KEY_ID`, `CF_R2_SECRET_ACCESS_KEY` (hesap `CF_ACCOUNT_ID`'den; farklıysa `CF_R2_ACCOUNT_ID`)
  - E-posta ve iletişim: `RESEND_API_KEY`, `SENSEA_MAIL_FROM`, `SENSEA_CONTACT_EMAIL`
  - Giriş: `GOOGLE_CLIENT_IDS`, `APPLE_CLIENT_IDS`
  - Limitler: `SENSEA_FREE_RENDERS_DAILY_BUDGET`, `SENSEA_SIGNUPS_PER_IP`, `SENSEA_FREE_RENDERS_WEEK` (varsayılan 1), `SENSEA_TRIAL_RENDERS` (10), `SENSEA_RENDER_ATTEMPTS_PER_DAY` (40), `SENSEA_PRODUCT_PHOTOS_PER_MONTH` (varsayılan 60), `SENSEA_PRODUCT_ATTEMPTS_PER_DAY` (varsayılan 60), `SENSEA_PRODUCT_ATTEMPTS_PER_MONTH` (varsayılan: aylık hakkın 2 katı), `SENSEA_PRODUCT_PACKS`, `SENSEA_WARDROBE_RATE_LIMIT` (isteğe bağlı, varsayılan 100), `SENSEA_SYNC_RATE_LIMIT` (isteğe bağlı, varsayılan 300), `SENSEA_PLUS_TRYONS` (60), `SENSEA_TRYON_ATTEMPTS_PER_DAY` (30), `SENSEA_SHARES_PER_DAY` (10), `SENSEA_SHARE_TRIES_PER_DAY` (30), `SENSEA_DISCOVER_RATE_LIMIT` (300), `SENSEA_D1_BURST` (300), `SENSEA_D1_RATE` (2,8), `SENSEA_MAX_BODY_MB` (16); model `SENSEA_TRYON_MODELS` (isteğe bağlı)
  - Abonelik: `REVENUECAT_SECRET_KEY` (RevenueCat V1 gizli anahtarı; planı sunucuda doğrular)
  - Uygulama anahtarı: `SENSEA_APP_KEY` (doluysa web ve mobil derlemeler aynı değeri `EXPO_PUBLIC_APP_KEY` olarak göndermeli)
  - Stripe: `STRIPE_*` (boş, kapalı)
- **sensea-web:** `EXPO_PUBLIC_API_URL`, `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID` (derleme sırasında okunur; değişince yeniden deploy gerekir)

## Maliyet referansı (yaklaşık)

| İşlem | Maliyet |
|---|---|
| Kombin önerisi (Claude) | ~0,10 TL |
| Parça değiştirme | ~0,02 TL |
| Tam görünüm (model + 4 parça + kontroller) | ~3,3 TL |
| Parça değişince yeniden çekim | ~2 TL |
| Model üzerinde deneme, görünüm başına (FLUX.2 flash + Claude; tahmin, gerekirse FLUX.2 edit) | ~1–2 TL (en kötü ~5,5 TL) |
| Gardırop ürün fotoğrafı (FLUX.2 flash + kontrol + şeffaf fon; gerekirse FLUX.2 edit) | ~0,6–0,8 TL (en kötü ~2,8 TL) |

Fiyatlar ve kur değişir; kullanıcıya rakam vermeden önce güncel değerleri kontrol et.

## Bekleyen işler

- **Alan adı ve e-posta:** Kendi alan adı alınınca Resend'de doğrula ve `SENSEA_MAIL_FROM`'u ayarla. Şu an şifre sıfırlama e-postası sadece sahibine gidebiliyor. Bu yapılınca e-posta doğrulaması da eklenebilir.
- **Mağaza sürümü:** Play Console kapalı testi (12 test kullanıcısı, 14 gün), RevenueCat ürünleri (abonelikler + tüketilebilir `sensea_products_30`, `sensea_products_100`), Android OAuth istemcisi (SHA-1), ilk Android derlemesi, App Store (ilk TestFlight yüklemesi 23 Aralık 2026'da yapıldı; App Store Connect'teki sürüm 1.0, uygulamanınki `app.json`'da 2.2.0: yayından önce eşitle).
- **Ürün fikirleri:**
  - Takvim/etkinlik günlerine göre hava durumunu da hesaba katan kombin (ruh hali isteğe bağlı).
  - Renk uyumu kontrolünü koda bağlamak.
  - Hava durumunu varsayılan olarak açmak; soğukta dış giyimi zorunlu kılmak.
