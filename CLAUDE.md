# Sensea

Duyguya göre kombin öneren uygulama. Kullanıcı nasıl hissettiğini yazar; Claude duyguları analiz eder, duygunun renk paletinden iki kombin kurar. İsteğe bağlı olarak gerçekçi bir model fotoğrafı ve beyaz fonda parça fotoğrafları üretilir.

- **Canlı web/PWA:** https://sensea-web.onrender.com
- **API:** https://sensea-api.onrender.com (`/health`, `/docs`, `/admin`, `/kvkk`, `/privacy`)
- **Repo:** monorepo, `backend/` (FastAPI) + `mobile/` (Expo). Varsayılan dal `main`.

## Proje sahibiyle çalışma kuralları

- **Dil:** Kullanıcıyla her zaman **Türkçe**, sade ve anlaşılır konuş. Kod, commit mesajları ve kod yorumları İngilizce kalabilir.
- **Kendi yapabildiğini yap:** Yapabildiğin her şeyi kendin yap. Sadece kullanıcının yapması gerekenleri (hesap açmak, anahtar almak, Render'a değer girmek) adım adım, sohbette söyle.
- **Gereksiz dosya yok:** Rehber, özet ya da not için `.md` dosyası oluşturma; proje klasörünü doldurma. Talimatları sohbette ver.
- **Maliyetler TL olarak:** Maliyet sorulduğunda Türk lirası olarak söyle; güncel kuru araştır.
- **Arayüz testi:** Ekranları iPhone 13 (390×844) ve iPhone 17 Pro Max (440×956) boyutlarında, açık ve koyu temada dene. iPhone SE yeterli değil.
- **Bitmeden önce:** "Bitti" demeden önce `tsc`, `eslint` ve `pytest` çalıştır, ekranları kendin kontrol et.

## Güvenlik kuralları (kesin)

- **Anahtarlar:** API anahtarları ve token'lar asla sohbete, koda ya da git'e girmez. Sadece Render Environment, EAS env, GitHub Secrets veya yerel `.env` dosyalarında durur (`.env` git'te yok sayılıyor). Kullanıcının yapıştırdığı bir değeri tekrar etme, hiçbir yere kaydetme.
- **`SENSEA_DEV_TIERS`:** Canlı API'de **asla** açılmaz. Bu değişken `X-Dev-Tier` başlığıyla ücretli planları taklit etmeye izin verir; sadece yerel testte kullanılır.
- **Cloudflare token'ı:** Sadece D1 düzenleme yetkisine sahip.
- **Admin paneli:** `/admin` ve `/admin/api/*` sadece `SENSEA_ADMIN_KEY` ile açılır; anahtar yanlışsa 404 döner.

## Mimari

### Backend (`backend/app`)
| Dosya | Görevi |
|---|---|
| `main.py` | FastAPI uç noktaları, limitler, bot koruması, KVKK/gizlilik/hesap silme HTML sayfaları |
| `llm.py` | Claude çağrıları (`claude-haiku-5-5`, tool use): öneri, parça değiştirme, parça açıklaması (EN), fotoğraf kontrolü, gardırop etiketleme |
| `postprocess.py` | Model çıktısını doğrulama ve temizleme: duygu normalizasyonu (`MIN_SHARE`), kaçınılan renkler, sızan tool-call etiketlerini temizleme (`clean_text`, `split_leak`) |
| `color_science.py`, `catalog.py` | Duygu → renk paleti, parça türleri |
| `images.py` | fal.ai (FLUX.2 pro model fotoğrafı; FLUX.2 turbo parça fotoğrafları, yedek schnell, son deneme pro), isteğe bağlı Gemini, arka plan temizleme, demo görseller |
| `accounts.py` | Hesaplar: scrypt şifre, sha256 oturum token'ı, Google/Apple ID token (PyJWT JWKS), Resend ile şifre sıfırlama, davetler, paylaşımlar, engelleme, KVKK onayı |
| `entitlements.py` | Planlar (`LIMITS`), kullanım sayaçları (`_day`/`_week`/`_month`), olay sayımı, güvenlik kaydı (`activity`, 30 gün) |
| `admin.py` | Panel HTML'i, istatistikler, güvenlik/etkinlik görünümü, herkese açık oylama sayfası (`/s/<id>`) |
| `billing.py` | Stripe (kapalı; Türkiye desteklenmiyor, web ödemesi bilerek kapalı tutuluyor) |

- **Veritabanı:** Yerelde SQLite. Canlıda Cloudflare D1 (`sensea_db`, id `c6efae3a-659b-4b4c-abd1-4d6f63399fbe`), REST üzerinden `_q` ile.
- **Şema:** Yeni sütunlar `accounts.ADDED_COLUMNS` ile çalışma anında eklenir (`try/except ALTER`). Yeni tablolar `LATER_SCHEMA` ya da `Usage._ensure` içinde. Canlı D1'i yine de **merge'den önce** elle (D1 MCP aracıyla) migrate et.
- **Planlar:** `best_tier` = RevenueCat planı ile `Accounts.server_tier` (admin `granted_tier`/`granted_until`) arasından en yüksek olanı. Sıralama: `TIER_RANK` free 0, premium 1, plus 2.
- **Ücretsiz plan:** Günde 3 kombin, haftada 3 gerçekçi görsel (`render_week`, sadece giriş yapmış hesaplar).
- **Bot koruması:**
  - Ağ başına günde 3 yeni hesap (`SENSEA_SIGNUPS_PER_IP`).
  - Ağ başına haftada 6 ücretsiz görsel.
  - Tüm ücretsiz kullanıcılar için günlük görsel bütçesi (`SENSEA_FREE_RENDERS_DAILY_BUDGET`; dolunca 503 `FREE_RENDERS_PAUSED`).
  - Tek kullanımlık e-posta alan adları engelli.
  - Admin hesap engelleyebiliyor.
- **Davetler:** Davet edilen kişi ilk kombinini yapınca davet sayılır. 3 davet → 1 ay Premium, 20 davet → süresiz Plus (`INVITE_REWARDS`).
- **Gerçekçi görsel akışı:**
  1. Parçalar Claude ile İngilizce açıklamaya çevrilir.
  2. Model fotoğrafı stüdyo fonunda çekilir.
  3. Her parça beyaz fonda ayrı çekilir.
  4. Claude her parça fotoğrafını kontrol eder (`check_piece`: ok/minor/wrong). Hatalı fotoğraf 3 kereye kadar yeniden çizilir.
  5. Parça değişince sadece model ve değişen parça yeniden çizilir (`piece_indexes`).

### Mobil (`mobile/`, Expo SDK 58, expo-router, zustand persist)
- **Önce oku:** `mobile/AGENTS.md`. Expo API'leri sürümden sürüme değişiyor, ezberden yazma.
- **Ekranlar `src/app/`:**
  - `(tabs)/`: `index` (Bugün), `journal`, `wardrobe`, `profile`, `settings/*`, `report`, `challenges`, `capsule`
  - `result/[id]`, `auth`, `onboarding`, `paywall`
- **Durum ve çeviri:**
  - Durum `src/lib/store.ts`'de (persist sürümü 8). Yeni profil alanı eklersen `migrate` içine de varsayılan değerini ekle ve sürümü artır.
  - Bütün metinler `src/lib/i18n.ts`'de TR ve EN olarak. İkisini de ekle; aynı anahtarı iki kez yazma.
- **Senkron:** `src/lib/sync.ts`. Öğe bazında, son yazan kazanır; silinenler tombstone olarak tutulur. Anahtarlar `profile`, `e:`, `w:`, `p:`. Render fotoğrafları (`renders`, `pieces`) sadece cihazda kalır.
- **Tasarım:**
  - Açık tema: bg `#F5F2ED`, surface `#FBFAF7`, line `#E2DDD4`, text `#141414`, brand `#1A1A1A`.
  - Koyu tema: bg `#111111`, brand `#F3F1EC`.
  - Font Geist. Köşe yarıçapları: chip 999, button 12, input 14, card 16.
  - Sade ve minimal; renkleri `useColors()` ve `makeStyles` ile kullan, sabit `#fff` yazma.
- **ESLint (React Compiler kuralları):**
  - Render sırasında `ref.current` yazma.
  - Bileşeni başka bir bileşenin içinde tanımlama.
  - `window.location.href =` yerine `assign()` kullan.
  - Animasyon değerini `useState(() => new Animated.Value(0))` ile tut.

## Komutlar

```bash
# Backend
cd backend && pip install -r requirements-dev.txt
python -m pytest -q
SENSEA_DEV_TIERS=1 SENSEA_DB=/tmp/s.db python -m uvicorn app.main:app --port 8000   # yerel; anahtarsız demo modunda çalışır

# Mobil
cd mobile
npx tsc --noEmit && npx eslint src
npx expo start
EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 EXPO_PUBLIC_DEV_TIER=plus npx expo export -p web --output-dir /tmp/webdist   # yerel web derlemesi
```

Yerel web derlemesi bir SPA sunucusuyla (bilinmeyen yollar `index.html`'e düşmeli) ve Playwright ile iPhone boyutlarında test edilir.

## Yayın

1. Yeni dal aç (`feat/...`, `fix/...`). Commit'i ve PR'ı yap, **squash merge** et.
2. `.github/workflows/render-deploy.yml` değişen klasöre göre Render deploy hook'larını tetikler (`RENDER_HOOK_WEB`, `RENDER_HOOK_API`). Hook hata verirse tekrar dener; API adımı web adımı başarısız olsa da çalışır.
3. Render Blueprint dosyası `render.yaml`. Yeni ortam değişkeni eklenirse oraya `sync: false` ile yaz ve değeri kullanıcıya Render panelinden girdir.
4. Web derlemesi deploy'dan sonra 5 dakikaya kadar sürebilir. Telefondaki PWA eski sürümü önbellekte tutabilir; kullanıcıya uygulamayı kapatıp açmasını söyle.

## Önemli ortam değişkenleri (değerleri Render'da)

- **sensea-api:**
  - Yapay zeka: `ANTHROPIC_API_KEY`, `FAL_KEY` (ya da `GEMINI_API_KEY`)
  - Admin ve veritabanı: `SENSEA_ADMIN_KEY`, `CF_ACCOUNT_ID` + `CF_D1_DATABASE_ID` + `CF_API_TOKEN` (D1)
  - E-posta ve iletişim: `RESEND_API_KEY`, `SENSEA_MAIL_FROM`, `SENSEA_CONTACT_EMAIL`
  - Giriş: `GOOGLE_CLIENT_IDS`, `APPLE_CLIENT_IDS`
  - Limitler: `SENSEA_FREE_RENDERS_DAILY_BUDGET`, `SENSEA_SIGNUPS_PER_IP`
  - Stripe: `STRIPE_*` (boş, kapalı)
- **sensea-web:** `EXPO_PUBLIC_API_URL`, `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID` (derleme sırasında okunur; değişince yeniden deploy gerekir)

## Maliyet referansı (yaklaşık)

| İşlem | Maliyet |
|---|---|
| Kombin önerisi (Claude) | ~0,10 TL |
| Parça değiştirme | ~0,02 TL |
| Tam görünüm (model + 4 parça + kontroller) | ~3,3 TL |
| Parça değişince yeniden çekim | ~2 TL |

Fiyatlar ve kur değişir; kullanıcıya rakam vermeden önce güncel değerleri kontrol et.

## Bekleyen işler

- **Alan adı ve e-posta:** Kendi alan adı alınınca Resend'de doğrula ve `SENSEA_MAIL_FROM`'u ayarla. Şu an şifre sıfırlama e-postası sadece sahibine gidebiliyor. Bu yapılınca e-posta doğrulaması da eklenebilir.
- **Mağaza sürümü:** EAS build, RevenueCat ürünleri, Android/iOS için Google Client ID'leri.
- **Ürün fikirleri:**
  - Takvim/etkinlik günlerine göre hava durumunu da hesaba katan kombin (ruh hali isteğe bağlı).
  - Renk uyumu kontrolünü koda bağlamak.
  - Hava durumunu varsayılan olarak açmak; soğukta dış giyimi zorunlu kılmak.
