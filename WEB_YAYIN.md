# Sensea'yı web sitesi olarak yayınlama

Web sitesi ve API ikisi de **Render**'da, kullanım sayaçları **Cloudflare D1**'de çalışır. Hepsi ücretsiz planlarla başlar. Sadece Claude kullanımı ücretli; Anthropic Console'da harcama limiti koy.

| Parça | Nerede | Plan |
|---|---|---|
| Web sitesi (`mobile/`, Expo web, ana ekrana eklenebilir) | Render Static Site | Ücretsiz, uyumaz |
| API (`backend/`) | Render Web Service, Frankfurt | Ücretsiz: 15 dk boşta kalınca uyur, ~1 dk'da uyanır |
| Günlük/aylık sayaçlar, anonim istatistik | Cloudflare D1 | Ücretsiz |

> Önce GitHub'daki açık pull request'leri `main`'e merge et. Render, `main` dalındaki koddan yayınlar.

---

## 1. Cloudflare D1 (10 dk)

1. **dash.cloudflare.com** → sol menü **Storage & databases → D1 SQL database** → **Create database**.
   Adı: `sensea`. Konum seçeneği varsa **Eastern Europe** ya da otomatik.
2. Açılan sayfada **Database ID**'yi kopyala bir yere not et.
3. **Account ID**: Cloudflare ana sayfasında hesabının adının yanındaki menüden "Copy account ID" (ya da Workers & Pages sayfasının sağ tarafında).
4. **API token**: sağ üstte profil → **My Profile → API Tokens → Create Token → Create Custom Token**
   - Permissions: **Account → D1 → Edit**
   - Account Resources: **Include → senin hesabın**
   - Oluştur ve token'ı kopyala. Sadece bir kez gösterilir.

Tabloları kendin oluşturmana gerek yok; API ilk istekte oluşturur.

## 2. Anahtarlar

| Değişken | Nereden | Zorunlu mu |
|---|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com → API Keys | Evet (yoksa yapay zekâsız yedek motor çalışır) |
| `CF_ACCOUNT_ID`, `CF_D1_DATABASE_ID`, `CF_API_TOKEN` | 1. adım | Evet |
| `FAL_KEY` | fal.ai → Keys | Hayır: gerçekçi fotoğraf ve arka plan temizleme için |
| `SENSEA_CONTACT_EMAIL` | Senin iletişim e-postan (gizlilik sayfasında görünür) | Önerilir |

Bu değerleri **hiçbir zaman sohbete, koda ya da GitHub'a yazma**; sadece Render'daki ilgili alanlara gir.

## 3. Render (10 dk)

1. **render.com** → GitHub ile giriş yap → **New → Blueprint**.
2. `AlimertYasar/sensea` reposunu seç, dal **main**. Render `render.yaml`'ı okuyup iki servis gösterir: `sensea-api` ve `sensea-web`.
3. Sorulan değerleri 2. adımdaki tablodan doldur. `REVENUECAT_SECRET_KEY` şimdilik boş kalabilir (web'de ödeme yok).
   `SENSEA_APP_KEY`, `SENSEA_ADMIN_KEY`, `SENSEA_IP_SALT` otomatik üretilir; web sitesi uygulama anahtarını API'den kendisi alır.
4. **Apply**. İlk kurulum 5-10 dk sürer.
5. Kontrol:
   - `https://sensea-api.onrender.com/health` → `"engine": "ai"` ve `"storage": "d1"` görmelisin.
   - `https://sensea-web.onrender.com` → site açılır.
   (Render isimler doluysa adreslere bir ek koyar; gerçek adresleri servis sayfalarında görürsün.)

> **Asla** `SENSEA_DEV_TIERS` değişkenini canlı API'ye ekleme: herkes Premium'u bedava kullanır.

## 4. iPhone'da uygulama gibi kullanma

1. Siteyi **Safari**'de aç.
2. **Paylaş** simgesi → **Ana Ekrana Ekle** → **Ekle**.
3. Ana ekrandaki Sensea simgesiyle açılır: tam ekran, adres çubuğu yok, çentik ve alt çubuk hesaba katılmış.

Android'de Chrome sitede "Ana ekrana ekle" önerisi gösterir; uygulamadaki "Ana ekrana ekle" kartı da aynı işi yapar.

## 5. Güncelleme

`main`'e her push'ta Render ilgili servisi yeniden yayınlar: `mobile/` değiştiyse site, `backend/` değiştiyse API. Ana ekrana eklenmiş site bir sonraki açılışta yeni sürümü alır.

## Web sürümünde şimdilik olmayanlar

- **Ödeme / Premium:** Abonelik ekranı "yakında" der. Gardırop ve gerçekçi fotoğraf web'de kapalı.
- **Sabah hatırlatması:** Telefona planlanan bildirimler web'de yok (ileride web push ile eklenebilir).
- Veriler (günlük, tercihler) **tarayıcıda** tutulur. Safari verilerini silersen günlüğün de silinir. Hesap sistemi gelince bulutla eşitlenecek.

## Sorun giderme

| Belirti | Neden / çözüm |
|---|---|
| İlk kombin 30-60 sn sürüyor | API uyuyordu. Site açılırken uyandırmaya çalışır; sürekli açık kalsın istersen API planını **Starter** yap. |
| `/health` → `"storage": "sqlite"` | Cloudflare değişkenlerinden biri eksik ya da yanlış. |
| Site "Bir sorun oldu" diyor | `sensea-api` → Logs. 401 görüyorsan siteyi yeniden yayınla (Manual Deploy) ki yeni uygulama anahtarını alsın. |
| Cloudflare "daily limit" hatası | D1 ücretsiz günlük okuma/yazma sınırı doldu; ertesi gün (UTC gece yarısı) açılır ya da Workers Paid plana geç. |
