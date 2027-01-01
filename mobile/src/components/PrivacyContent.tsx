import { useEffect, useState } from 'react';
import { Linking, Platform, View } from 'react-native';

import { IconButton, Screen, Txt } from './ui';
import { deviceWanted } from '@/lib/api';
import { CONTACT } from '@/lib/contact';
import { useLocale } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { S, useColors } from '@/lib/theme';

const DATA_CONTACT = 'kvkk@sensea.style'; // personal data requests; same as DATA_EMAIL in the API's legal.py

// Sentences shared with /kvkk, /privacy, /terms and the store text live in the API's legal.py (SAID) and are repeated here
// word for word; backend/tests/test_legal_texts.py fails when one of them differs.
// The sentences name both stores, as on the website; the app shows only the store it came from.
const ownStore = (text: string) => {
  const name = Platform.select({ ios: 'App Store', android: 'Google Play', default: '' });
  return name ? text.replace('App Store veya Google Play', name).replace('the App Store or Google Play', name === 'App Store' ? 'the App Store' : name) : text;
};

const CONTENT = {
  tr: {
    title: 'Gizlilik',
    // follows the paragraph marked 'blocked': the first while the server takes device IDs, else the second
    blocked: [
      'Hesap açarken, giriş yaparken, hesapsız denemede ve davet ekranında uygulama cihazına ait bir kimlik gönderir (iPhone’da rastgele üretilen kimlik, Android’de ANDROID_ID). Kimliğin kendisi saklanmaz; gizli anahtarla üretilen özeti güvenlik kayıtlarında 30 gün tutulur. Yalnızca kötüye kullanımı önlemek için kullanılır, reklam ya da takip için kullanılmaz. Web sitesinde böyle bir kimlik alınmaz. Hesabın engellenirse yeniden hesap açılmasını önlemek için e-posta adresinin, Google/Apple kimliğinin ve cihaz kimliğinin özetleri engelleme gününden itibaren 1 yıl tutulur; hesabın silinse de bu süre dolana kadar kalır. Davetle katıldığında, aynı kişinin birden çok kez sayılmasını önlemek için ağının, cihazının, e-posta adresinin ve Google/Apple kimliğinin özetleri 90 gün tutulur; hesabını silsen de bu süre dolana kadar kalır. Silinen hesabın davet kodu, hesap bilgisi olmadan saklanır ve başkasına verilmez.',
      'Hesabın engellenirse yeniden hesap açılmasını önlemek için e-posta adresinin ve Google/Apple kimliğinin özetleri engelleme gününden itibaren 1 yıl tutulur; hesabın silinse de bu süre dolana kadar kalır. Davetle katıldığında, aynı kişinin birden çok kez sayılmasını önlemek için ağının, e-posta adresinin ve Google/Apple kimliğinin özetleri 90 gün tutulur; hesabını silsen de bu süre dolana kadar kalır. Silinen hesabın davet kodu, hesap bilgisi olmadan saklanır ve başkasına verilmez.',
    ],
    // while points are on: what takes the place of a sentence below (POINTS_SAID and WITH_POINTS in legal.py)
    points: [
      ['Yapay zeka için açık rıza vermeden de hesap açabilirsin. Rıza vermezsen yalnızca gardırobundan, duygu yazmadan kombin oluşturabilirsin (Premium Plus). Rızanı Profil > Gizlilik’ten, hesabını silmeden geri alabilirsin.', 'Yapay zeka için açık rıza vermeden de hesap açabilirsin. Rıza vermezsen yalnızca gardırobundan, duygu yazmadan kombin oluşturabilirsin. Rızanı Profil > Gizlilik’ten, hesabını silmeden geri alabilirsin.'],
      ['Satın alma yaptıysan ek paketlerin mağaza işlem kaydı ile RevenueCat ve mağazadaki satın alma kayıtların hesabını sildikten sonra da kalır.', 'Kalan puanların, satın aldıkların dahil, hesabınla birlikte silinir ve geri gelmez. Satın alma yaptıysan puan paketlerinin mağaza işlem kaydı ile RevenueCat ve mağazadaki satın alma kayıtların hesabını sildikten sonra da kalır.'],
      ['Davet kodun, seni kimin davet ettiği, davetinle katılanların sayısı, bir davetin sayılması için kaç ayrı günde kombin oluşturulduğu ve kazandığın ödüller hesabında tutulur. Seni davet eden kişi adını, e-postanı ya da duygularını görmez; yalnızca davetinin sayılıp sayılmadığını ve neyi beklediğini görür.', 'Davet kodun, seni kimin davet ettiği, davetinle katılanların sayısı, bir davetin sayılması için kaç ayrı günde kombin oluşturulduğu ve kazandığın ödüller hesabında tutulur. Seni davet eden kişi adını, e-postanı ya da duygularını görmez; yalnızca davetinin sayılıp sayılmadığını ve neyi beklediğini görür. Puan kullanıyorsan kazandığın, satın aldığın, harcadığın ve iade edilen puanların tarihi ve nedeni, haftalık görevindeki gün sayısı ve son 30 günde oluşturduğun görsellerin kayıt numarası hesabında tutulur. Hoş geldin ve davet hediyelerinin aynı kişiye bir kez verilmesi için e-posta adresinin ve Google/Apple kimliğinin gizli anahtarla üretilen özetleri hesabın açık olduğu sürece ve sildikten sonra 90 gün tutulur; yalnızca aynı hediyenin yeniden verilmesini önler, yeni hesap açmanı engellemez.'],
      ['(Premium Plus’ta seçili gardırop fotoğrafları da)', '(seçili gardırop fotoğrafları da)'],
      ['beyaz fonda ürün fotoğrafına dönüştürmek (ya da arka planını temizlemek) için fal.ai’ye gönderilir', 'arka planını temizlemek ya da stüdyo fotoğrafı istersen beyaz fonda yeniden oluşturmak için fal.ai’ye gönderilir'],
    ],
    close: 'Kapat',
    contact: 'İletişim',
    dataContact: 'Kişisel veri başvuruları: ',
    support: 'Genel destek: ',
    blocks: [
      ['Hesabın', 'Sensea’yı kullanmak için hesap oluşturursun. Hesabında e-posta adresin, adın, (e-postayla kaydolduysan) şifrenin bir özeti ve Google ya da Apple ile girdiysen o hesabın kimlik numarası tutulur; şifrenin kendisi hiçbir zaman saklanmaz. Google veya Apple ile girişte bu şirketler yalnızca adını ve e-postanı paylaşır. Hesabında uygulamayı en son kullandığın gün ve abonelik planın tutulur. Kabul ettiğin metinlerin ve yapay zeka izninin sürümü ile zamanı hesabında tutulur. Sensea 15 yaş altı çocuklara yönelik değildir. Hesap açmak için en az 15 yaşında olmalısın; 18 yaşından küçüksen velinin izni gerekir.'],
      ['Senkron ve yedek', 'Duygu günlüğün (yazdıkların ve önerilen kombinler dahil), gardırop parçaların ve tercihlerin, tüm cihazlarında görünsün ve kaybolmasın diye hesabınla birlikte Cloudflare D1 veritabanında saklanır. Gardırop parçalarının küçük fotoğrafları, yalnızca senin açabildiğin gizli bir alanda (Cloudflare R2) durur. Gerçekçi görsellerin hesabınla birlikte, yalnızca senin açabildiğin gizli bir alanda (Cloudflare R2) saklanır. Favori olmayanlar yaklaşık bir hafta sonra silinir. Hatırlatma ayarları yalnızca telefonunda kalır.'],
      ['Keşfet', 'Keşfet herkese açık bir akıştır. Yalnızca “Keşfet’te paylaş” deyip onayladığın kombin yayınlanır: model fotoğrafı ve parça görselleri, parça adları ve renkleri, kombinin adı, duygu etiketi ve oranları, stil, etkinlik, hava özeti (ör. “8°C, yağmurlu”), giyim bölümü ve tarih. Adın yalnızca “Adımla paylaş”ı seçersen görünür. Yazdığın duygu metni, “neden bu kombin” açıklaması, konumun, orijinal gardırop fotoğrafların ve kendi fotoğraflarından üretilen model görselleri asla paylaşılmaz. Görseller yayından önce Claude ile kontrol edilir ve Cloudflare R2’de saklanır. Keşfet’te paylaşırken kombinin ve parçalarının adı, adınla paylaşıyorsan adın da yayından önce kontrol edilmek üzere Anthropic’e gönderilir. Profil > Paylaşımlarım’dan istediğin an kaldırabilirsin; hesabını silersen hepsi silinir. Başkalarının daha önce kaydettiği kopyalar onlarda kalabilir, adın bu kopyalarda yer almaz.'],
      ['Arkadaşlarına sor', 'Bir kombini arkadaşlarına oylatmak için paylaştığında kombinin adı, parçaları, varsa model fotoğrafı, duygu etiketi ve adınla paylaşmayı seçtiysen ilk adın, bağlantıya sahip herkesin görebileceği bir sayfada 30 gün tutulur. Oy verenlerden hesap istenmez.'],
      ['Yazdıkların', 'Kombin oluşturmak için yazdığın metin, stil tercihin ve (açıksa) hava durumu sunucumuza gönderilir. Bunun için yapay zeka iznin gerekir; metin Anthropic’in Claude modeliyle işlenir. Metin işlenirken kayıtlara (log) yazılmaz; yalnızca günlüğünün bir parçası olarak hesabında saklanır.'],
      ['Stil tercihlerin', 'Kombin önerilerini sana göre kişiselleştirmek için stil tercihlerin (stil testinin sonucu ve seçtiğin stiller), giyim bölümü seçimin, kalıp ile dekolte ve etek boyu tercihin ve önerilmesini istemediğin renk ve parçalar hesabında saklanır. Doğum tarihin, cinsiyetin, bedenin ya da vücut ölçülerin sorulmaz ve saklanmaz. Profil > Stil bölümünden istediğin zaman değiştirebilirsin.'],
      ['Yapay zeka izni', 'Yazdıkların, tercihlerin ve kıyafet fotoğrafların yalnızca izin verirsen yapay zeka servislerine (Anthropic ve fal.ai, ABD) gönderilir. Yapay zeka için açık rıza vermeden de hesap açabilirsin. Rıza vermezsen yalnızca gardırobundan, duygu yazmadan kombin oluşturabilirsin (Premium Plus). Rızanı Profil > Gizlilik’ten, hesabını silmeden geri alabilirsin. Anthropic, gönderilen metin ve fotoğrafları en fazla 30 gün içinde siler. Kullanım kurallarının ihlali olarak işaretlenen içeriği 2 yıla, buna ait güvenlik puanlarını 7 yıla kadar saklayabilir; yasal zorunluluklar bu süreleri değiştirebilir. Verilerini modellerini eğitmek için kullanamaz. fal.ai’ye gönderdiğimiz istekleri geçmişinde saklamamasını, yüklenen fotoğrafları da bir saat sonra silmesini isteriz.'],
      ['Premium özellikler', 'Gerçekçi görsel oluşturduğunda kombin açıklaması (Premium Plus’ta seçili gardırop fotoğrafları da) görseli üretmek için fal.ai’ye, sonucu kontrol etmek için Claude API’ye gönderilir. Gardıroba fotoğraf eklediğinde fotoğraf, tür ve rengini bulmak için Claude API’ye; beyaz fonda ürün fotoğrafına dönüştürmek (ya da arka planını temizlemek) için fal.ai’ye gönderilir. Fotoğraftaki kişi (yüz, eller) sonuçtan çıkarılır. Hesabında senkron için fotoğrafın küçültülmüş bir kopyası ile ürün fotoğrafı tutulur.'],
      ['Bildirimler', 'Bir kombini ya da görselini “Bildir” ile bildirdiğinde seçtiğin sebep, notun ve kombinin kısa özeti (başlık, parça adları, açıklama) incelenmek üzere hesabınla birlikte 90 gün saklanır. Görselin kendisi gönderilmez.'],
      ['Hatırlatmalar', 'Sabah hatırlatması ve haftalık özet bildirimleri yalnızca telefonunda planlanır; hiçbir sunucu üzerinden geçmez. Profilden istediğin an kapatabilirsin.'],
      ['Abonelik', 'Ödemeler App Store veya Google Play üzerinden yapılır; kart bilgilerin bize ulaşmaz. Abonelik durumunu ve paket satın alımlarını RevenueCat doğrular; ona yalnızca hesabının (hesap açmadıysan uygulama kurulumunun) rastgele kimlik numarası ile satın alma bilgisi iletilir. Böylece aboneliğin tüm cihazlarında geçerli olur.'],
      ['Kullanım istatistikleri ve hata raporları', 'Uygulamayı geliştirmek için yalnızca olay adları (ör. “kombin oluşturuldu”) ve abonelik seviyesi günlük toplam sayı olarak kaydedilir; kimlik, metin ya da içerik kaydedilmez. Yaş aralığını profilinde belirtirsen (isteğe bağlı) hesabında saklanır, yalnızca toplam sayılar için kullanılır; önerilerini değiştirmez, yapay zekaya gönderilmez ve başkalarına gösterilmez. İstediğin zaman “Belirtilmedi” yapabilirsin. Giyim bölümü seçimlerine istatistik için yalnızca toplam sayı olarak bakarız. Uygulama çökerse teknik bir hata raporu (cihaz modeli, işletim sistemi, hata ayrıntısı) Sentry’e gönderilir; yazdıkların ve fotoğrafların bu rapora eklenmez.'],
      ['Konum', 'Hava durumunu açarsan yaklaşık konumun (yaklaşık 10 km) hava bilgisini almak için sunucumuz üzerinden Apple Weather’a (Apple, ABD) gönderilir. Hesabınla birlikte saklanmaz, Apple’a kim olduğun iletilmez.'],
      ['Davetler', 'Davet kodun, seni kimin davet ettiği, davetinle katılanların sayısı, bir davetin sayılması için kaç ayrı günde kombin oluşturulduğu ve kazandığın ödüller hesabında tutulur. Seni davet eden kişi adını, e-postanı ya da duygularını görmez; yalnızca davetinin sayılıp sayılmadığını ve neyi beklediğini görür.'],
      ['Kötüye kullanımı önleme', 'Kullanım sınırlarını uygulamak ve kötüye kullanımı engellemek için hesap ya da uygulama kimliğinle birlikte günlük ve aylık sayaçlar tutulur. IP adresinin kendisi saklanmaz; tuzlanmış özeti kullanım sayaçlarıyla en geç iki ay, güvenlik kayıtlarıyla 30 gün tutulur. Giriş ve şifre sıfırlama denemelerini sınırlamak için yazılan e-posta adresinin yalnızca tuzlanmış özeti, en fazla iki gün tutulur. Aboneliğin varsa aylık kullanım sayaçların mağaza aboneliğinin tuzlanmış özetine bağlanır; hesabını silsen de en geç iki ay içinde silinir. Engelleme tarihi ve sebebi hesabında tutulur.', 'blocked'],
      ['İndirme ve silme', 'Hesabını Profil > Hesap > Hesabı sil ile silebilirsin. Hesabını sildiğinde hesap verilerin uygulamanın veritabanından ve görsel deposundan silinir. Veritabanı sağlayıcımızın otomatik yedeklerinde en fazla 30 gün daha bulunabilir. Satın alma yaptıysan ek paketlerin mağaza işlem kaydı ile RevenueCat ve mağazadaki satın alma kayıtların hesabını sildikten sonra da kalır. Verilerini Profil > Gizlilik’ten tek bir ZIP dosyası olarak indirebilirsin. Profil > Geçmişi temizle günlüğünü, Gardırop da parçalarını tüm cihazlarından siler. Çıkış yaptığında verilerin bu cihazdan kaldırılır, hesabında kalır.'],
      ['Sağlık uyarısı', 'Sensea bir stil asistanıdır; tıbbi ya da psikolojik destek yerine geçmez.'],
      ['Değişiklikler', 'Önemli bir değişikliği uygulamada duyururuz.'],
    ],
  },
  en: {
    title: 'Privacy',
    blocked: [
      'When you sign up, sign in, try without an account or open the invite screen, the app sends an ID for your device (a random one on iPhone, ANDROID_ID on Android). The ID itself is not stored; a hash made with a secret key is kept in security records for 30 days. It is used only to prevent abuse, never for ads or tracking. The website doesn’t collect such an ID. If your account is blocked, hashes of your email address, Google/Apple ID and device ID are kept for 1 year from the day it was blocked, to prevent a new account from being opened; they remain until then even if your account is deleted. When you join with an invite, hashes of your network, device, email address and Google/Apple ID are kept for 90 days so the same person isn’t counted twice; they remain until then even if you delete your account. The invite code of a deleted account is kept without any account details and is never given to anyone else.',
      'If your account is blocked, hashes of your email address and Google/Apple ID are kept for 1 year from the day it was blocked, to prevent a new account from being opened; they remain until then even if your account is deleted. When you join with an invite, hashes of your network, email address and Google/Apple ID are kept for 90 days so the same person isn’t counted twice; they remain until then even if you delete your account. The invite code of a deleted account is kept without any account details and is never given to anyone else.',
    ],
    // while points are on: what takes the place of a sentence below (POINTS_SAID and WITH_POINTS in legal.py)
    points: [
      ['You can create an account without giving explicit consent for AI. Without it you can only make outfits from your own wardrobe, without writing how you feel (Premium Plus). You can withdraw your consent in Profile > Privacy, without deleting your account.', 'You can create an account without giving explicit consent for AI. Without it you can only make outfits from your own wardrobe, without writing how you feel. You can withdraw your consent in Profile > Privacy, without deleting your account.'],
      ['If you made purchases, the store transaction record of extra packs and your purchase records at RevenueCat and the store remain after you delete your account.', 'Your remaining points, including those you bought, are deleted with your account and don’t come back. If you made purchases, the store transaction record of point packs and your purchase records at RevenueCat and the store remain after you delete your account.'],
      ['Your invite code, who invited you, how many people joined with your invite, on how many days outfits were made for an invite to count, and the rewards you earned are kept with your account. The person who invited you doesn’t see your name, email or feelings, only whether the invite counted and what it is waiting for.', 'Your invite code, who invited you, how many people joined with your invite, on how many days outfits were made for an invite to count, and the rewards you earned are kept with your account. The person who invited you doesn’t see your name, email or feelings, only whether the invite counted and what it is waiting for. If you use points, the date and reason of points you earn, buy, spend or have refunded, the number of days in your weekly task, and the record numbers of images you made in the last 30 days are kept with your account. So that welcome and invite gifts are given once per person, hashes of your email address and Google/Apple ID made with a secret key are kept while your account is open and for 90 days after you delete it; they only prevent the same gift from being given again and never stop you from opening a new account.'],
      ['(and, on Premium Plus, the selected wardrobe photos)', '(and the selected wardrobe photos)'],
      ['to turn it into a product shot on a white background (or to remove the background)', 'to remove the background or, if you ask for a studio photo, to remake it on a white background'],
    ],
    close: 'Close',
    contact: 'Contact',
    dataContact: 'Personal data requests: ',
    support: 'General support: ',
    blocks: [
      ['Your account', 'You create an account to use Sensea. It holds your email address, your name, (if you signed up with email) a hash of your password, and, if you signed in with Google or Apple, that account’s ID; your password itself is never stored. With Google or Apple sign-in, those companies share only your name and email. Your account holds the last day you used the app and your subscription plan. The version and time of the texts you accepted and of your AI permission are kept in your account. Sensea is not directed at children under 15. You must be at least 15 to create an account; if you are under 18 you need your parent’s or guardian’s permission.'],
      ['Sync and backup', 'Your mood journal (including what you wrote and the suggested outfits), your wardrobe pieces and your preferences are stored with your account in a Cloudflare D1 database, so they appear on all your devices and aren’t lost. Small copies of your wardrobe photos are kept in a private area only you can open (Cloudflare R2). Your realistic images are kept with your account in a private area only you can open (Cloudflare R2). Those that aren’t favourites are deleted after about a week. Reminder settings stay on your phone only.'],
      ['Discover', 'Discover is a public feed. Only an outfit you confirm with “Share in Discover” is published: the model photo and piece pictures, piece names and colours, the outfit’s name, the feeling label and its shares, style, occasion, a weather summary (e.g. “8°C, rain”), clothing section and date. Your name appears only if you choose “Share with my name”. What you write about how you feel, the “why this outfit” explanation, your location, your original wardrobe photos and model images made from your own photos are never shared. Pictures are checked with Claude before they are published and stored in Cloudflare R2. When you share in Discover, the names of the outfit and its pieces, and your name if you share with it, are sent to Anthropic to be checked before publishing. Remove a share any time in Profile > My shares; deleting your account deletes them all. Copies other people saved earlier may stay with them, without your name.'],
      ['Ask friends', 'When you share an outfit with friends for a vote, its name, its pieces, its model photo if it has one, its feeling label, and your first name if you choose to share with it are kept for 30 days on a page anyone with the link can see. Voters don’t need an account.'],
      ['What you write', 'To create an outfit, your text, your style preference and (if enabled) the weather are sent to our server. This needs your AI permission; the text is processed with Anthropic’s Claude model. Your text is not logged while it is processed; it is stored only as part of your journal in your account.'],
      ['Your style preferences', 'To personalise outfit suggestions, your style preferences (the result of the style quiz and the styles you pick), your clothing section, your preferred cut, neckline and skirt length, and the colours and pieces you never want suggested are stored in your account. We never ask for or store your date of birth, gender, clothing size or body measurements. You can change these any time under Profile > Style.'],
      ['AI permission', 'What you write, your preferences and your clothing photos are sent to AI services (Anthropic and fal.ai, USA) only if you allow it. You can create an account without giving explicit consent for AI. Without it you can only make outfits from your own wardrobe, without writing how you feel (Premium Plus). You can withdraw your consent in Profile > Privacy, without deleting your account. Anthropic deletes the text and photos it receives within 30 days. It may keep content flagged as breaking its usage rules for up to 2 years, and the related safety scores for up to 7 years; legal obligations can change these periods. It may not use your data to train its models. We ask fal.ai not to keep our requests in its history, and to delete uploaded photos after one hour.'],
      ['Premium features', 'When you create a realistic image, the outfit description (and, on Premium Plus, the selected wardrobe photos) is sent to fal.ai to make it and to the Claude API to check the result. When you add a wardrobe photo, it is sent to the Claude API to detect its type and colour and to fal.ai to turn it into a product shot on a white background (or to remove the background). Any person in the photo (face, hands) is removed from the result. Your account keeps a small copy of the photo and the product shot for sync.'],
      ['Reports', 'When you report an outfit or its image, the reason, your note and a short summary of the outfit (title, piece names, description) are stored with your account for review for 90 days. The image itself is never sent.'],
      ['Reminders', 'Morning reminders and weekly summary notifications are scheduled on your phone only and never go through a server. Turn them off any time in Profile.'],
      ['Subscriptions', 'Payments go through the App Store or Google Play; we never see your card details. RevenueCat verifies your subscription status and pack purchases; it receives only the random ID of your account (or of the app installation, if you have no account) and purchase information. This way your subscription works on all your devices.'],
      ['Usage statistics and crash reports', 'To improve the app, only event names (e.g. “outfit created”) and subscription tier are stored as daily totals; no identifiers, text or content are recorded. If you give your age range in your profile (optional), it is kept in your account and used only for overall totals; it doesn’t change your suggestions, is not sent to AI and is not shown to others. You can set it back to “Not specified” any time. For statistics we look at clothing section choices only as totals. If the app crashes, a technical report (device model, OS, error details) is sent to Sentry; your text and photos are never included.'],
      ['Location', 'If you turn on weather, your approximate location (about 10 km) is sent through our server to Apple Weather (Apple, USA) to get the weather. It is not stored with your account, and Apple isn’t told who you are.'],
      ['Invites', 'Your invite code, who invited you, how many people joined with your invite, on how many days outfits were made for an invite to count, and the rewards you earned are kept with your account. The person who invited you doesn’t see your name, email or feelings, only whether the invite counted and what it is waiting for.'],
      ['Preventing abuse', 'To enforce usage limits and prevent abuse, daily and monthly counters are kept with your account or app identifier. Your IP address itself is not stored; a salted hash of it is kept with usage counters for at most two months, and with security records for 30 days. To limit sign-in and password reset attempts, only a salted hash of the email address that was typed is kept, for at most two days. If you have a subscription, your monthly usage counters are tied to a salted hash of the store subscription; they are deleted within two months at the latest, even if you delete your account. The date and reason of a block are kept with your account.', 'blocked'],
      ['Downloading and deleting', 'You can delete your account in Profile > Account > Delete account. When you delete your account, your account data is deleted from the app’s database and image storage. It may remain in our database provider’s automatic backups for up to 30 more days. If you made purchases, the store transaction record of extra packs and your purchase records at RevenueCat and the store remain after you delete your account. You can download your data as a single ZIP file in Profile > Privacy. Profile > Clear history removes your journal, and the Wardrobe tab removes pieces, on all your devices. Signing out removes your data from this device; it stays in your account.'],
      ['Health notice', 'Sensea is a style assistant and is not a substitute for medical or psychological support.'],
      ['Changes', 'We announce important changes in the app.'],
    ],
  },
};

function MailLine({ label, address }: { label: string; address: string }) {
  const C = useColors();
  return (
    <Txt v="body" color={C.textDim} style={{ marginTop: 6 }}>
      {label}
      <Txt
        v="body"
        color={C.brandSoft}
        accessibilityRole="link"
        onPress={() => Linking.openURL(`mailto:${address}`)}
        style={{ textDecorationLine: 'underline' }}>
        {address}
      </Txt>
    </Txt>
  );
}

/** `children`: what can be done about it, over the text. */
export function PrivacyContent({ onClose, children }: { onClose: () => void; children?: React.ReactNode }) {
  const C = useColors();
  const c = CONTENT[useLocale()];
  const pointsOn = useStore((x) => x.pointsOn);
  const told = (text: string) => (pointsOn ? c.points.reduce((all, [off, on]) => all.replace(off, on), text) : text);
  const [devices, setDevices] = useState(false);
  useEffect(() => {
    deviceWanted().then(setDevices);
  }, []);
  return (
    <Screen edges={['top', 'bottom']}>
      <View style={{ flexDirection: 'row', justifyContent: 'flex-end', marginTop: S.sm }}>
        <IconButton icon="x" label={c.close} onPress={onClose} />
      </View>
      <Txt v="h1" accessibilityRole="header">
        {c.title}
      </Txt>
      {children}
      {c.blocks.map(([h, b, more]) => (
        <View key={h} style={{ marginTop: S.xl }}>
          <Txt v="h3">{h}</Txt>
          <Txt v="body" color={C.textDim} style={{ marginTop: 6 }}>
            {more ? `${told(b)} ${c.blocked[devices ? 0 : 1]}` : ownStore(told(b))}
          </Txt>
        </View>
      ))}
      <View style={{ marginTop: S.xl }}>
        <Txt v="h3">{c.contact}</Txt>
        <MailLine label={c.dataContact} address={DATA_CONTACT} />
        <MailLine label={c.support} address={CONTACT} />
      </View>
    </Screen>
  );
}
