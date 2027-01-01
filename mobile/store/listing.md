# Sensea mağaza içerikleri

Bu metinler puan sistemi ve yeni planlar **açıkken** geçerlidir (admin paneli > Puan). Anahtar açılmadan mağazaya girme: eski planların hakları başka.

Görseller bu klasörde:

- `screenshots/<tr|en>/android-1080x1920/` ve `android-1080x2400/`: Google Play telefon ekran görüntüleri (6 adet: Bugün, kombin, Keşfet, gardırop, günlük, Kombinlerim)
- `screenshots/<tr|en>/ios-6.9-1320x2868/`: App Store 6.9" iPhone ekran görüntüleri
- Hepsi `e2e/tests/store.spec.js` ile gerçek uygulamadan çekilir (`npm run build`, sonra `STORE_SHOTS=1 npm test -- store --workers 1`). Görsellerde fiyat ve mağaza adı olmaz; ücretli özelliğin ekranında hangi plan gerektiği yazar. Uygulamanın görünümü değişince yeniden çek.
- `play-feature-graphic-tr.png`, `play-feature-graphic-en.png`: Google Play tanıtım görseli (1024×500)
- `play-icon-512.png`: Google Play uygulama simgesi (512×512)

Kategori: Yaşam Tarzı / Lifestyle (iki mağazada da; Google Play'de "Sosyal" seçme). İçerik derecelendirmesi: uygulamada **herkese açık kullanıcı içeriği** var (Keşfet). Anketleri doldururken:

- Google Play (IARC): "Kullanıcılar birbiriyle etkileşime girebiliyor ya da içerik paylaşabiliyor mu?" → **Evet** (kombin görselleri; mesajlaşma, yorum ve serbest metin yok). "Bildirme, engelleme ve kaldırma var mı?" → **Evet**. "Konum paylaşılıyor mu?" → **Hayır**. Şiddet, cinsellik, kumar, uyuşturucu → Hayır. Play'de "Etkileşimli öğeler: Kullanıcılar etkileşime girer" etiketi çıkması normaldir. Hedef yaş grubu: yalnızca **16-17** ve **18 ve üzeri**. 13-15 grubunu işaretleme: içinde 13 ve 14 yaş da var, Kullanım Koşulları ise en az 15 yaş ister.
- App Store (yaş derecelendirmesi): "User-Generated Content" → **Yes**; sosyal medya sorusu (paylaşımları bir akışta gösterme, beğenme) → **Yes** (Keşfet); "Messaging and Chat" → No; "Advertising" → No; olgun içerik soruları → None. "Age Categories and Override" → **Override to Higher Age Rating** → **16+**. Apple, koşullardaki en küçük yaş hesapladığı dereceden büyükse yükseltmeni şart koşuyor; 15 seçeneği olmadığı için bir üstü 16+.
- App Store'un Ocak 2027'de eklenen iki sorusu (12 Ocak 2027'ye kadar cevaplanmalı): "Shared Location" → **No**; "Dating and Relationships" → **No**.
- Google Play "Sağlık uygulamaları" beyanı: "Uygulamamda sağlık özelliği yok".
- App Store 1.2 ve Play kullanıcı içeriği kuralları için: yayından önce otomatik kontrol, "Bildir", "Kullanıcıyı engelle" (adıyla ya da anonim paylaşan), 3 bildirimde otomatik gizleme, admin panelinden kaldırma/men, Kullanım Koşulları'nda "Keşfet kuralları", Yardım ekranında iletişim adresi.

Mağaza formlarındaki iletişim alanları: web sitesi (Play "Web sitesi", App Store "Marketing URL") https://sensea.style, destek e-postası destek@sensea.style, App Store "Support URL" https://sensea-api.onrender.com/support. Gizlilik politikası adresi https://sensea-api.onrender.com/privacy olarak kalır.

---

## Türkçe

**Uygulama adı (≤30):** Sensea: Ruh Haline Göre Stil

**App Store alt başlığı (≤30):** Hissettiğin gibi giyin

**Kısa açıklama (≤80):** Nasıl hissettiğini yaz; ruh haline ve stiline uygun renkleri ve kombini al.

**Uzun açıklama:**

Bazı sabahlar ne giyeceğini bilmezsin ama nasıl hissettiğini bilirsin. Sensea ikisini buluşturur.

Bugün nasıl hissettiğini birkaç kelimeyle yaz: "Uykusuz kalktım ama akşamki konser için heyecanlıyım." Sensea yazdığındaki duygu karışımını okur, bunu bir renk paletine dönüştürür ve stiline uygun iki kombin önerir:

• Uyumlu: Hissettiğinle aynı tonda bir görünüm
• Moral yükselt: Gününe biraz enerji katan bir alternatif

Neler var:
• Karışık duyguları anlayan, Türkçe ve İngilizce yazılabilen yapay zeka
• Her okumada sana özel bir renk paleti
• Casual, Old Money, Klasik, Minimal, Streetwear, Sportif, Clean, Vintage ve Y2K dahil 22 stil
• İş, buluşma, spor, gece ve seyahat için öneriler
• Hava durumuna göre kombin (soğukta dış giyim eklenir)
• Dijital gardırop: kıyafetlerini fotoğrafla, Sensea türünü ve rengini tanısın, kombinler kendi dolabından kurulsun
• Model üzerinde dene: mankeni kendi kıyafetlerinle giydir (puanla ya da planınla)
• Beğenmediğin parçayı tek dokunuşla değiştirme
• Duygu günlüğü: haftalarını renklerle gör, aylık raporunu oku
• Arkadaşlarına sor: kombinini paylaş, giriş yapmadan oy versinler
• Keşfet: senin gibi hissedenler ne giymiş gör, beğen, kaydet; kombinini istersen anonim paylaş

Sensea Premium (aylık ya da yıllık):
• Günde 60 kombin önerisi
• Ayda 30 gerçekçi yapay zeka görseli ya da model üzerinde deneme
• Gardırobunda 50 parça, arka planları kendiliğinden temizlenir
• Ayda 10 stüdyo fotoğrafı: kıyafetin beyaz fonda, mağaza tarzı

Sensea Premium Plus (aylık ya da yıllık):
• Günde 100 kombin önerisi
• Ayda 50 gerçekçi yapay zeka görseli ya da model üzerinde deneme
• Gardırobunda 400 parça, arka planları kendiliğinden temizlenir
• Ayda 60 stüdyo fotoğrafı

Puan:
• 1 puanla 1 gerçekçi görsel ya da 3 stüdyo fotoğrafı oluştur
• Haftalık görevle ve arkadaşlarını davet ederek puan kazan, istersen puan paketi al
• Satın aldığın puanların süresi dolmaz; abonelik şart değil

Aylık abonelik her ay, yıllık abonelik her yıl otomatik yenilenir; yıllık abonelikte de haklar her ay yenilenir; istediğin zaman mağaza hesabının abonelikler bölümünden iptal edebilirsin. Ücretsiz planda ayda 100 (günde en çok 10) kombin ve 15 gardırop parçası var; gerçekçi görseller puanla oluşturulur.

Günlüğün ve gardırobun hesabında saklanır, tüm cihazlarında görünür. Hesabını ve verilerini uygulamadan tek adımda silebilirsin.

Sensea bir stil uygulamasıdır. Öneriler yapay zekayla üretilir ve tavsiye niteliğindedir; tıbbi ya da psikolojik destek yerine geçmez.

Web sitesi: https://sensea.style
Kullanım Koşulları: https://sensea-api.onrender.com/terms
Gizlilik Politikası: https://sensea-api.onrender.com/privacy

**App Store anahtar kelimeleri (≤100):** kombin,stil,moda,ruh hali,kıyafet,renk,gardırop,günlük,outfit,giyim,palet

**Yenilikler:**
Sensea mağazada! Bu sürümde:
• Ruh haline göre iki kombin ve sana özel renk paleti
• Hava durumuna göre kombin
• Duygu günlüğü ve aylık rapor
• Dijital gardırop ve model üzerinde deneme
• Premium ve Premium Plus abonelikleri, puanlar
• Keşfet: kombinini paylaş, başkalarından ilham al
• Yapay zeka içeriğini "Bildir" ile bize iletebilirsin

---

## English

**App name (≤30):** Sensea: Style for Your Mood

**App Store subtitle (≤30):** Wear how you feel

**Short description (≤80):** Write how you feel and get colors and an outfit that fit your mood and style.

**Full description:**

Some mornings you don't know what to wear, but you do know how you feel. Sensea brings the two together.

Write a few words about your day: "Slept badly, but excited about tonight's concert." Sensea reads your mix of feelings, turns it into a color palette and suggests two outfits in your style:

• In tune: a look that matches how you feel
• Lift: an alternative that adds a little energy to your day

What's inside:
• AI that understands mixed feelings, in English and Turkish
• A personal color palette for every reading
• 22 styles, including Casual, Old Money, Classic, Minimal, Streetwear, Sporty, Clean, Vintage and Y2K
• Suggestions for work, dates, workouts, nights out and travel
• Weather-aware outfits (an outer layer when it's cold)
• Digital wardrobe: photograph your clothes, Sensea recognizes type and color and builds outfits from your own closet
• Try on a model: dress a model in your own clothes (with points or your plan)
• Swap any piece you don't like with one tap
• Mood journal: see your weeks in color and read your monthly report
• Ask friends: share an outfit and let them vote without signing in
• Discover: see what people who feel like you wore, like and save it, and share yours, anonymously if you want

Sensea Premium (monthly or yearly):
• Up to 60 outfit suggestions a day
• 30 realistic AI images or try-ons a month
• 50 wardrobe pieces, with backgrounds removed for you
• 10 studio photos a month: your clothes on white, shop style

Sensea Premium Plus (monthly or yearly):
• Up to 100 outfit suggestions a day
• 50 realistic AI images or try-ons a month
• 400 wardrobe pieces, with backgrounds removed for you
• 60 studio photos a month

Points:
• 1 point makes 1 realistic image or 3 studio photos
• Earn points with a weekly task and by inviting friends, or buy a point pack
• Points you buy don't expire, and you don't need a subscription

Monthly subscriptions renew every month and yearly ones every year; with a yearly one your limits still start anew each month. Cancel any time in the subscriptions section of your store account. The free plan includes 100 outfits a month (up to 10 a day) and 15 wardrobe pieces; realistic images are made with points.

Your journal and wardrobe are kept with your account and appear on all your devices. You can delete your account and data from the app in one step.

Sensea is a style app. Suggestions are made by AI and are for guidance only; it is not a substitute for medical or psychological support.

Website: https://sensea.style
Terms of Use: https://sensea-api.onrender.com/terms
Privacy Policy: https://sensea-api.onrender.com/privacy

**App Store keywords (≤100):** outfit,style,fashion,mood,clothes,color,wardrobe,journal,ootd,palette,what to wear

**What's new:**
Sensea is here! In this version:
• Two outfits and a personal color palette for your mood
• Weather-aware outfits
• Mood journal and monthly report
• Digital wardrobe and trying on a model
• Premium and Premium Plus subscriptions, and points
• Discover: share your outfits and get ideas from others
• Report AI content with "Report"

---

## App Store Connect: abonelikler ve paketler

- Premium ve Premium Plus **aynı abonelik grubunda**, sırayla: Plus yıllık (seviye 1), Plus aylık (2), Premium yıllık (3), Premium aylık (4). Yoksa bir kişi ikisini birden alabilir; yıllık, aylıkla aynı seviyede olursa yıllığa geçiş hemen değil dönem sonunda başlar.
- Abonelikler: `sensea_premium_monthly`, `sensea_premium_yearly`, `sensea_plus_monthly`, `sensea_plus_yearly`. 3 günlük deneme yalnızca `sensea_premium_monthly`'de.
- Puan paketleri (tüketilebilir / consumable): `sensea_points_10` (79,99 TL), `sensea_points_50` (369,99 TL), `sensea_points_100` (699,99 TL). `sensea_points_500` ve `sensea_points_1000` kapalıdır; mağazada açmadan panelden açma. Eski `sensea_products_30` ve `sensea_products_100` artık satılmaz, mağazaya girme.
- Her ürün (dört abonelik, üç puan paketi) bir "Review Screenshot" ister ve ilk sürümle **birlikte** incelemeye gönderilir. Aboneliklerde ödeme ekranı, paketlerde Puan ekranındaki "Puan al" bölümü.
- Mağaza metinleri iki mağazada da aynıdır ve başka mağazanın adını anmaz; değiştirirken de yazma.

## App Store inceleme notu

"App Review Information" alanına. İki hesap da admin panelindeki "Mağaza inceleme hesabı" kartından kurulur (Plus ve Ücretsiz); şifreler yalnızca o ekranda görünür, buraya yazılmaz. İnceleme sürerken Keşfet açık, bakım modu kapalı olmalı.

```
Two accounts are ready. Passwords are in the fields above / below.
1) review@example.com: Premium Plus is on. Use it for the wardrobe, photos on a model and Discover.
2) review-free@example.com: free plan. Use it to see and buy the subscriptions (Profile > "See the plans").

Where things are
- Subscriptions: "See the plans" (free plan) or "Manage" in Profile, or any locked feature. "Restore purchases", Terms of Use and Privacy are on the same screen.
- Point packs (consumables): Profile > Points > "Get points". Open to everyone, no subscription needed. 1 point makes 1 realistic image or 3 studio photos. Bought points never expire. Points from tasks and invites are free gifts and are used first.
- Discover (public outfits): compass icon at the top left. Every picture is checked before it is published. In the three-dot menu of an outfit: Report, and Block (also for people who share anonymously). Three reports hide an outfit; we look at reports within 24 hours. There are no comments or messages.
- Account deletion: Profile > Account > Delete account. For accounts made with Sign in with Apple the link to Apple is ended as well.

Why an account is needed: one outfit can be made without it. After that outfits, the journal, the wardrobe and Discover are stored in the account so that they appear on all devices.
AI permission: the text a person writes and the photos they add are sent to our AI providers (Anthropic, fal.ai) only after they allow it in the window that names them. It can be taken back in Profile > Privacy.
Invites: friends who join with an invite and really use the app earn both sides 1 point each, and the inviter a free month of Premium at 10 invites. Codes are never sold and unlock nothing by themselves.
Location (approximate) is optional and only used for the weather, from Apple Weather. Sensea is a style app and gives no medical advice.
```

Türkçesi (bilgi için): iki hesap hazır (Plus ve ücretsiz); abonelikler Profil'deki "Planları gör" / "Yönet" düğmesinde, puan paketleri Profil > Puan'daki "Puan al" bölümünde, herkese açık; Keşfet'te bildirme ve engelleme (anonim paylaşan dahil) üç nokta menüsünde; hesap silme Profil > Hesap'ta; hesapsız bir kombin yapılabilir, sonrası cihazlar arasında saklandığı için hesap ister; yapay zekaya izinsiz hiçbir şey gitmez; davet kodu satılmaz, tek başına bir şey açmaz; konum yalnızca hava durumu içindir.

## App Store "App Privacy" formu

"Do you or your third-party partners collect data?" → **Yes**. Hiçbiri takip (Tracking) için kullanılmaz: "Used to track you" → hepsinde **No**.

| Veri (Apple) | Ne | Amaç | Kimliğe bağlı mı |
|---|---|---|---|
| Contact Info > Name | Kullanıcının yazdığı ad | App Functionality, Product Personalization | Evet |
| Contact Info > Email Address | Hesap e-postası | App Functionality | Evet |
| Location > Coarse Location | Hava durumu için yaklaşık konum; saklanmaz | App Functionality | **Hayır** |
| User Content > Photos or Videos | Gardırop fotoğrafları, kombin görselleri | App Functionality | Evet |
| User Content > Other User Content | His metni, günlük, kombinler, Keşfet paylaşımları, "Bildir" notları | App Functionality, Product Personalization | Evet |
| User Content > Customer Support | Destek adresine yazılan e-posta | App Functionality | Evet |
| Identifiers > User ID | Hesap kimliği, Google/Apple kimlik numarası, uygulama kurulum kimliği | App Functionality | Evet |
| Identifiers > Device ID | Hesap güvenliği için cihaz kimliği; yalnızca `SENSEA_DEVICE_TRACE` açıksa işaretle | App Functionality | Evet |
| Purchases > Purchase History | Abonelik ve puan paketleri; kazanılan ve harcanan puanların kaydı | App Functionality | Evet |
| Usage Data > Product Interaction | Son kullanım günü ve sınır sayaçları (hesapta); toplam olay sayıları | App Functionality, Analytics | Evet |
| Diagnostics > Crash Data | Sentry çökme raporu | App Functionality | Hayır |
| Other Data > Other Data Types | İsteğe bağlı yaş aralığı, giyim bölümü ve stil tercihleri | App Functionality, Product Personalization, Analytics | Evet |

"Health & Fitness" ve "Sensitive Info" işaretlenmez: his metni kombin önerisi için yazılan kullanıcı içeriğidir.

---

## Google Play Veri Güvenliği formu

Genel cevaplar:

- **Uygulama kullanıcı verisi topluyor veya paylaşıyor mu?** Evet.
- **Aktarım sırasında şifreleniyor mu?** Evet (tüm bağlantılar HTTPS).
- **Kullanıcı verilerinin silinmesini isteyebilir mi?** Evet. Uygulamada Profil > Hesap > Hesabı sil; web: https://sensea-api.onrender.com/account-deletion
- **Paylaşım (sharing):** Hayır. Veriler yalnızca hizmeti bizim adımıza sunan sağlayıcılara (Anthropic, fal.ai, Cloudflare, Render, Resend, RevenueCat, Sentry, Apple Weather) gider. Anthropic ve fal.ai'ye yalnızca kullanıcı yapay zekaya izin verdiyse gider; izin Profil > Gizlilik'ten geri alınır. Google'ın tanımına göre bu "paylaşım" sayılmaz. Reklam ağı veya veri satışı yok. Keşfet'te bir kombini herkese açık yapan kullanıcının kendisidir (kullanıcının başlattığı, açıkça bilgilendirildiği aktarım); Google bunu da "paylaşım" saymaz.
- **Hesap oluşturma:** E-posta/şifre, Google veya Apple ile. Hesap silme bağlantısı yukarıda.

Toplanan veriler (hepsi "toplanır", hiçbiri "paylaşılmaz", hiçbiri reklam için kullanılmaz):

| Kategori (Play) | Veri | Neden | Zorunlu mu | Silinebilir mi |
|---|---|---|---|---|
| Kişisel bilgiler > E-posta adresi | Hesap e-postası | Hesap yönetimi, şifre sıfırlama | Zorunlu | Evet, hesap silinince |
| Kişisel bilgiler > Ad | Kullanıcının yazdığı ad | Hesap yönetimi, kişiselleştirme | İsteğe bağlı | Evet |
| Kişisel bilgiler > Diğer bilgiler | Kullanıcının profilinde isterse belirttiği yaş aralığı (ör. 25-34; doğum tarihi değil). Yalnızca toplam sayılar için kullanılır | Analiz | İsteğe bağlı | Evet |
| Kişisel bilgiler > Kullanıcı kimlikleri | Hesap kimliği; Google/Apple ile girişte o hesabın kimlik numarası; kabul edilen metinlerin ve yapay zeka izninin sürümü ile zamanı | Hesap yönetimi | Zorunlu | Evet |
| Konum > Yaklaşık konum | Hava durumu için yaklaşık konum (~10 km). Sunucumuz üzerinden Apple Weather'a gider, hesaba bağlanmaz, saklanmaz (geçici işleme) | Uygulama işlevi | İsteğe bağlı | Saklanmıyor |
| Fotoğraflar ve videolar > Fotoğraflar | Gardıroba eklenen kıyafet fotoğrafları; küçültülmüş kopya hesapta | Uygulama işlevi | İsteğe bağlı | Evet |
| Fotoğraflar ve videolar > Fotoğraflar | Keşfet'te kullanıcının paylaştığı kombin görselleri (yapay zeka ile üretilmiş model ve parça görselleri, temizlenmiş gardırop parçaları); herkese açık | Uygulama işlevi | İsteğe bağlı | Evet, paylaşımı kaldırınca ya da hesap silinince |
| Fotoğraflar ve videolar > Fotoğraflar | "Arkadaşlarına sor" ile oylatılan kombinin yapay zeka ile üretilmiş model görseli (kombinin adı, parçaları ve duygu etiketiyle); bağlantıya sahip herkes görebilir | Uygulama işlevi | İsteğe bağlı | Evet; 30 gün sonra kendiliğinden ya da hesap silinince |
| Fotoğraflar ve videolar > Fotoğraflar | Kombinlerin yapay zeka ile üretilmiş gerçekçi görselleri; hesapta gizli | Uygulama işlevi (yedek ve senkron) | İsteğe bağlı | Evet; favori değilse ~1 hafta sonra kendiliğinden, yoksa kombin ya da hesap silinince |
| Uygulama etkinliği > Diğer kullanıcı tarafından oluşturulan içerik | Kombin için yazılan his metni, duygu günlüğü, kaydedilen kombinler, "Bildir" notları (90 gün) | Uygulama işlevi, kişiselleştirme | İsteğe bağlı (his metni yazmadan da gardıroptan kombin oluşturulabilir) | Evet |
| Uygulama etkinliği > Uygulama etkileşimleri | Anonim olay sayıları (ör. "kombin oluşturuldu"), kimliğe bağlı değil | Analiz | Zorunlu | Günlük toplam sayı, kişiye bağlı değil |
| Uygulama etkinliği > Uygulama etkileşimleri | Hesabın uygulamayı en son kullandığı gün | Analiz | Zorunlu | Evet, hesap silinince |
| Finansal bilgiler > Satın alma geçmişi | Abonelik durumu ve puan paketleri (RevenueCat, mağaza) | Uygulama işlevi (abonelik, puan) | İsteğe bağlı | Kısmen: puan paketlerinin mağaza işlem kaydı ile RevenueCat ve mağazadaki kayıtlar kalır |
| Uygulama bilgileri ve performans > Kilitlenme günlükleri, Teşhis | Sentry çökme raporu (cihaz modeli, sistem sürümü, hata); metin ve fotoğraf eklenmez | Uygulama işlevi, hata ayıklama | Zorunlu | Sentry'de süre dolunca silinir |
| Cihaz veya diğer kimlikler | Rastgele uygulama kurulum kimliği (kullanım sınırları ve abonelik eşleşmesi) | Uygulama işlevi, kötüye kullanımı önleme | Zorunlu | Evet |
| Cihaz veya diğer kimlikler | Hesap güvenliği için cihaz kimliği (iPhone'da rastgele üretilir, Android'de ANDROID_ID); kayıt, giriş, hesapsız deneme ve davet ekranında gider, sunucuda yalnızca özeti durur (30 gün; davetle katılanlarda 90 gün; hesap engellenirse 1 yıl). Yalnızca `SENSEA_DEVICE_TRACE` açıkken; reklam ya da takip için kullanılmaz | Kötüye kullanımı önleme, güvenlik | Zorunlu | Süre dolunca kendiliğinden; engelli hesapta hesap silinse de süre dolana kadar kalır |
| Kişisel bilgiler > E-posta adresi, Kullanıcı kimlikleri | Hesap engellenirse e-posta ile Google/Apple kimliğinin özeti (1 yıl), engelleme tarihi ve sebebi | Kötüye kullanımı önleme, güvenlik | Zorunlu | Özetler süre dolunca kendiliğinden, tarih ve sebep hesap silinince |
| Kişisel bilgiler > Kullanıcı kimlikleri; Uygulama etkinliği > Diğer işlemler | Davetler: davet kodu, davet edenin hesap kimliği, davetin sayılması için kombin oluşturulan gün sayısı, kazanılan ödüller; davetle katılanların ağının, e-postasının ve Google/Apple kimliğinin özeti (90 gün) | Uygulama işlevi, kötüye kullanımı önleme | İsteğe bağlı (davetle katılma) | Hesap silinince; özetler süre dolunca kendiliğinden. Silinen hesabın davet kodu hesap bilgisi olmadan kalır |
| Uygulama etkinliği > Diğer işlemler | Puan hareketleri (kazanılan, satın alınan, harcanan, iade edilen; tarih ve neden), haftalık görevdeki gün sayısı, son 30 günün görsellerinin kayıt numarası | Uygulama işlevi | İsteğe bağlı | Evet, hesap silinince |
| Kişisel bilgiler > E-posta adresi, Kullanıcı kimlikleri | Hoş geldin ve davet hediyesi aynı kişiye bir kez verilsin diye e-posta ile Google/Apple kimliğinin özeti | Kötüye kullanımı önleme | Zorunlu | Hesap silindikten 90 gün sonra kendiliğinden |

Notlar:
- Aşağıdaki cümleler dört gizlilik metniyle aynıdır (`backend/app/legal.py`, test eder):
  - Anthropic, gönderilen metin ve fotoğrafları en fazla 30 gün içinde siler. Kullanım kurallarının ihlali olarak işaretlenen içeriği 2 yıla, buna ait güvenlik puanlarını 7 yıla kadar saklayabilir; yasal zorunluluklar bu süreleri değiştirebilir. Verilerini modellerini eğitmek için kullanamaz.
  - fal.ai’ye gönderdiğimiz istekleri geçmişinde saklamamasını, yüklenen fotoğrafları da bir saat sonra silmesini isteriz.
  - Yapay zeka için açık rıza vermeden de hesap açabilirsin. Rıza vermezsen yalnızca gardırobundan, duygu yazmadan kombin oluşturabilirsin. Rızanı Profil > Gizlilik’ten, hesabını silmeden geri alabilirsin.
  - Gerçekçi görsellerin hesabınla birlikte, yalnızca senin açabildiğin gizli bir alanda (Cloudflare R2) saklanır. Favori olmayanlar yaklaşık bir hafta sonra silinir.
  - Hesabını sildiğinde hesap verilerin uygulamanın veritabanından ve görsel deposundan silinir. Veritabanı sağlayıcımızın otomatik yedeklerinde en fazla 30 gün daha bulunabilir.
  - Kalan puanların, satın aldıkların dahil, hesabınla birlikte silinir ve geri gelmez. Satın alma yaptıysan puan paketlerinin mağaza işlem kaydı ile RevenueCat ve mağazadaki satın alma kayıtların hesabını sildikten sonra da kalır.
  - Hava durumunu açarsan yaklaşık konumun (yaklaşık 10 km) hava bilgisini almak için sunucumuz üzerinden Apple Weather’a (Apple, ABD) gönderilir. Hesabınla birlikte saklanmaz, Apple’a kim olduğun iletilmez.
  - Hesabında uygulamayı en son kullandığın gün ve abonelik planın tutulur.
  - Kabul ettiğin metinlerin ve yapay zeka izninin sürümü ile zamanı hesabında tutulur.
  - IP adresinin kendisi saklanmaz; tuzlanmış özeti kullanım sayaçlarıyla en geç iki ay, güvenlik kayıtlarıyla 30 gün tutulur.
  - Hesap açarken, giriş yaparken, hesapsız denemede ve davet ekranında uygulama cihazına ait bir kimlik gönderir (iPhone’da rastgele üretilen kimlik, Android’de ANDROID_ID). Kimliğin kendisi saklanmaz; gizli anahtarla üretilen özeti güvenlik kayıtlarında 30 gün tutulur. Yalnızca kötüye kullanımı önlemek için kullanılır, reklam ya da takip için kullanılmaz. Web sitesinde böyle bir kimlik alınmaz. (Yalnızca sunucuda `SENSEA_DEVICE_TRACE` açıkken; web sitesindeki metinlerde de o zaman görünür.)
  - Hesabın engellenirse yeniden hesap açılmasını önlemek için e-posta adresinin, Google/Apple kimliğinin ve cihaz kimliğinin özetleri engelleme gününden itibaren 1 yıl tutulur; hesabın silinse de bu süre dolana kadar kalır.
  - Cihaz izi kapalıyken: Hesabın engellenirse yeniden hesap açılmasını önlemek için e-posta adresinin ve Google/Apple kimliğinin özetleri engelleme gününden itibaren 1 yıl tutulur; hesabın silinse de bu süre dolana kadar kalır.
  - Davet kodun, seni kimin davet ettiği, davetinle katılanların sayısı, bir davetin sayılması için kaç ayrı günde kombin oluşturulduğu ve kazandığın ödüller hesabında tutulur. Seni davet eden kişi adını, e-postanı ya da duygularını görmez; yalnızca davetinin sayılıp sayılmadığını ve neyi beklediğini görür.
  - Puan kullanıyorsan kazandığın, satın aldığın, harcadığın ve iade edilen puanların tarihi ve nedeni, haftalık görevindeki gün sayısı ve son 30 günde oluşturduğun görsellerin kayıt numarası hesabında tutulur.
  - Hoş geldin ve davet hediyelerinin aynı kişiye bir kez verilmesi için e-posta adresinin ve Google/Apple kimliğinin gizli anahtarla üretilen özetleri hesabın açık olduğu sürece ve sildikten sonra 90 gün tutulur; yalnızca aynı hediyenin yeniden verilmesini önler, yeni hesap açmanı engellemez.
  - Davetle katıldığında, aynı kişinin birden çok kez sayılmasını önlemek için ağının, cihazının, e-posta adresinin ve Google/Apple kimliğinin özetleri 90 gün tutulur; hesabını silsen de bu süre dolana kadar kalır. Silinen hesabın davet kodu, hesap bilgisi olmadan saklanır ve başkasına verilmez. (Yalnızca `SENSEA_DEVICE_TRACE` açıkken.)
  - Cihaz izi kapalıyken: Davetle katıldığında, aynı kişinin birden çok kez sayılmasını önlemek için ağının, e-posta adresinin ve Google/Apple kimliğinin özetleri 90 gün tutulur; hesabını silsen de bu süre dolana kadar kalır. Silinen hesabın davet kodu, hesap bilgisi olmadan saklanır ve başkasına verilmez.
  - Giriş ve şifre sıfırlama denemelerini sınırlamak için yazılan e-posta adresinin yalnızca tuzlanmış özeti, en fazla iki gün tutulur.
  - Aboneliğin varsa aylık kullanım sayaçların mağaza aboneliğinin tuzlanmış özetine bağlanır; hesabını silsen de en geç iki ay içinde silinir.
  - Abonelik durumunu ve paket satın alımlarını RevenueCat doğrular; ona yalnızca hesabının (hesap açmadıysan uygulama kurulumunun) rastgele kimlik numarası ile satın alma bilgisi iletilir.
  - Bir kombini arkadaşlarına oylatmak için paylaştığında kombinin adı, parçaları, varsa model fotoğrafı, duygu etiketi ve adınla paylaşmayı seçtiysen ilk adın, bağlantıya sahip herkesin görebileceği bir sayfada 30 gün tutulur.
  - Engelleme tarihi ve sebebi hesabında tutulur.
  - Verilerini Profil > Gizlilik’ten tek bir ZIP dosyası olarak indirebilirsin.
  - Sensea 15 yaş altı çocuklara yönelik değildir.
  - Hesap açmak için en az 15 yaşında olmalısın; 18 yaşından küçüksen velinin izni gerekir.
  - Yaş aralığını profilinde belirtirsen (isteğe bağlı) hesabında saklanır, yalnızca toplam sayılar için kullanılır; önerilerini değiştirmez, yapay zekaya gönderilmez ve başkalarına gösterilmez. İstediğin zaman “Belirtilmedi” yapabilirsin. Giyim bölümü seçimlerine istatistik için yalnızca toplam sayı olarak bakarız.
  - Keşfet’te paylaşırken kombinin ve parçalarının adı, adınla paylaşıyorsan adın da yayından önce kontrol edilmek üzere Anthropic’e gönderilir.
- His metinleri ruh haline dair bilgi içerebilir. Sensea sağlık uygulaması değildir; bu metinler yalnızca kombin önerisi için işlenir. Formda "Sağlık bilgisi" yerine "Diğer kullanıcı tarafından oluşturulan içerik" olarak işaretlenmesi önerilir.
- Kullanıcı Keşfet'te kendisi paylaşırsa ayrı bir kopyası herkese açık olur. Duygu metni, açıklama ve konum hiçbir zaman paylaşılmaz.
- "Arkadaşına sor" ile kullanıcı kendi isteğiyle paylaştığı kombin 30 gün herkese açık bir sayfada durur (kullanıcının başlattığı paylaşım).
