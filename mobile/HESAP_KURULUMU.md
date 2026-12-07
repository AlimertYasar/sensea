# Hesap sistemi: kurulum

Sensea'da giriş zorunlu. E-posta + şifre ile giriş **ek ayar gerektirmez**, hemen çalışır.
Google, Apple ve "Şifremi unuttum" e-postası için aşağıdaki anahtarları bir kez girmen gerekiyor.
Bir yol ayarlanmadıysa o düğme uygulamada görünmez; uygulama yine çalışır.

Anahtarları sohbete yapıştırma; yalnızca aşağıda yazan yerlere gir.

## 1. Şifremi unuttum e-postası (Resend, ücretsiz)

1. resend.com'da hesap aç → **API Keys → Create API Key** (izin: *Sending access*).
2. Render → **sensea-api → Environment**:
   - `RESEND_API_KEY` = oluşturduğun anahtar
   - `SENSEA_MAIL_FROM` = `Sensea <onboarding@resend.dev>`
     (Kendi alan adın olursa Resend'de doğrulayıp `Sensea <no-reply@alanadin.com>` yap; `onboarding@resend.dev`
     yalnızca Resend hesabının kendi e-postasına gönderebilir, gerçek kullanıcılar için alan adı gerekir.)

## 2. Google ile giriş

1. console.cloud.google.com → yeni proje "Sensea" → **APIs & Services → OAuth consent screen**:
   uygulama adı Sensea, destek e-postan, kapsamlar: `email`, `profile`, `openid`. Yayın durumunu **In production** yap.
2. **Credentials → Create credentials → OAuth client ID**, üç tane oluştur:
   - **Web application** — Authorized JavaScript origins: `https://sensea-web.onrender.com`;
     Authorized redirect URIs: `https://sensea-web.onrender.com/auth-callback.html`
   - **iOS** — Bundle ID: `com.alimertyasar.sensea`
   - **Android** — Package: `com.alimertyasar.sensea`, SHA-1: `npx eas-cli@latest credentials` → Android → production
     keystore'daki SHA-1 (Play'e yüklediysen Play Console → App integrity → *App signing key* SHA-1'ini de ekle).
3. Render → **sensea-api → Environment**: `GOOGLE_CLIENT_IDS` = web, iOS ve Android client ID'leri virgülle.
4. Render → **sensea-web → Environment**: `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID` = web client ID.
5. Telefon derlemeleri için (EAS):
   ```bash
   npx eas-cli@latest env:create --name EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID --value "WEB_CLIENT_ID" --environment preview --environment production --visibility plaintext
   npx eas-cli@latest env:create --name EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID --value "IOS_CLIENT_ID" --environment preview --environment production --visibility plaintext
   ```

## 3. Apple ile giriş

App Store kuralı: uygulamada Google ile giriş varsa Apple ile giriş de olmalı. iOS uygulamasında kendiliğinden
çalışır (`usesAppleSignIn` açık); yalnızca Apple Developer hesabında uygulamanın **Sign in with Apple**
yeteneği açık olmalı (EAS derlerken bunu kendisi açar).

İsteğe bağlı, **web sitesinde** Apple ile giriş:
1. developer.apple.com → Identifiers → **Services IDs** → yeni (ör. `com.alimertyasar.sensea.web`),
   Sign in with Apple'ı aç: Domain `sensea-web.onrender.com`, Return URL `https://sensea-web.onrender.com/`.
2. Render → sensea-web: `EXPO_PUBLIC_APPLE_SERVICE_ID` = bu Services ID.
3. Render → sensea-api: `APPLE_CLIENT_IDS` = `com.alimertyasar.sensea,com.alimertyasar.sensea.web`.

## Mağaza formları için

- **Hesap silme bağlantısı** (Google Play "Data safety" ve App Store isterler):
  `https://sensea-api.onrender.com/account-deletion`
- **Gizlilik politikası:** `https://sensea-api.onrender.com/privacy`
- App Store incelemesi için bir **deneme hesabı** oluştur (e-posta + şifre) ve "App Review Information"a yaz.
