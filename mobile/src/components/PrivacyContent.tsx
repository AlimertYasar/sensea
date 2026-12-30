import { Linking, View } from 'react-native';

import { IconButton, Screen, Txt } from './ui';
import { useLocale } from '@/lib/i18n';
import { S, useColors } from '@/lib/theme';

const CONTACT = process.env.EXPO_PUBLIC_CONTACT_EMAIL;
const DATA_CONTACT = 'kvkk@sensea.style'; // personal data requests; same as DATA_EMAIL in the API's main.py

const CONTENT = {
  tr: {
    title: 'Gizlilik',
    close: 'Kapat',
    contact: 'İletişim',
    dataContact: 'Kişisel veri başvuruları: ',
    support: 'Genel destek: ',
    blocks: [
      ['Hesabın', 'Sensea’yı kullanmak için hesap oluşturursun. Hesabında e-posta adresin, adın, (e-postayla kaydolduysan) şifrenin geri çevrilemez bir özeti ve Google ya da Apple ile girdiysen o hesabın kimlik numarası tutulur; şifrenin kendisi hiçbir zaman saklanmaz. Google veya Apple ile girişte bu şirketler yalnızca adını ve e-postanı paylaşır.'],
      ['Senkron ve yedek', 'Duygu günlüğün (yazdıkların ve önerilen kombinler dahil), gardırop parçaların ve bu parçaların küçük fotoğrafları ile tercihlerin, tüm cihazlarında görünsün ve kaybolmasın diye hesabınla birlikte Cloudflare D1 veritabanında saklanır. Oluşturulan gerçekçi görseller (Keşfet’te kendin paylaşmadıkça) ve hatırlatma ayarları yalnızca telefonunda kalır.'],
      ['Keşfet', 'Keşfet herkese açık bir akıştır. Yalnızca “Keşfet’te paylaş” deyip onayladığın kombin yayınlanır: model fotoğrafı ve parça görselleri, parça adları ve renkleri, kombinin adı, duygu etiketi ve oranları, stil, etkinlik, hava özeti (ör. “8°C, yağmurlu”), giyim bölümü ve tarih. Adın yalnızca “Adımla paylaş”ı seçersen görünür. Yazdığın duygu metni, “neden bu kombin” açıklaması, konumun, orijinal gardırop fotoğrafların ve kendi fotoğraflarından üretilen model görselleri asla paylaşılmaz. Görseller yayından önce Claude ile kontrol edilir ve Cloudflare R2’de saklanır. Profil > Paylaşımlarım’dan istediğin an kaldırabilirsin; hesabını silersen hepsi silinir. Başkalarının daha önce kaydettiği kopyalar onlarda kalabilir, adın bu kopyalarda yer almaz.'],
      ['Yazdıkların', 'Kombin oluşturmak için yazdığın metin, stil tercihin ve (açıksa) hava durumu sunucumuza gönderilir ve yapay zekâ ile işlenir. Metin işlenirken kayıtlara (log) yazılmaz; yalnızca günlüğünün bir parçası olarak hesabında saklanır.'],
      ['Stil tercihlerin', 'Kombin önerilerini sana göre kişiselleştirmek için stil tercihlerin (stil testinin sonucu ve seçtiğin stiller), giyim bölümü seçimin, kalıp tercihin ve önerilmesini istemediğin renk ve parçalar hesabında saklanır. Yaş aralığın isteğe bağlıdır; verirsen hesabında saklanır ve kombinlerini yaşına uygun kurmak için öneri isteğiyle gönderilir. Doğum tarihin sorulmaz. Cinsiyetin, bedenin ya da vücut ölçülerin sorulmaz ve saklanmaz. Profil > Stil bölümünden istediğin zaman değiştirebilirsin.'],
      ['Yapay zekâ sağlayıcısı', 'Analiz, Anthropic’in Claude modeliyle yapılır. Anthropic, API üzerinden gelen verileri modellerini eğitmek için kullanmaz.'],
      ['Premium özellikler', 'Gerçekçi görsel oluşturduğunda kombin açıklaması (Premium Plus’ta seçili gardırop fotoğrafları da) görseli üretmek için fal.ai’ye gönderilir; görsel doğrudan telefonuna gelir ve sen Keşfet’te paylaşmadıkça bizde saklanmaz. Gardıroba fotoğraf eklediğinde fotoğraf, tür ve rengini bulmak için Claude API’ye; Premium Plus’ta beyaz fonda ürün fotoğrafına dönüştürmek (ya da arka planını temizlemek) için fal.ai’ye gönderilir. Fotoğraftaki kişi (yüz, eller) sonuçtan çıkarılır. Fotoğraf bu servislerde saklanmaz (fal.ai’ye geçici yükleme bir saat içinde silinir); senkron için yalnızca küçültülmüş bir kopyası ve ürün fotoğrafı hesabında tutulur.'],
      ['Bildirimler', 'Bir kombini ya da görselini “Bildir” ile bildirdiğinde seçtiğin sebep, notun ve kombinin kısa özeti (başlık, parça adları, açıklama) incelenmek üzere hesabınla birlikte 90 gün saklanır. Görselin kendisi gönderilmez.'],
      ['Hatırlatmalar', 'Sabah hatırlatması ve haftalık özet bildirimleri yalnızca telefonunda planlanır; hiçbir sunucu üzerinden geçmez. Profilden istediğin an kapatabilirsin.'],
      ['Abonelik', 'Ödemeler App Store veya Google Play üzerinden yapılır; kart bilgilerin bize ulaşmaz. Abonelik durumu RevenueCat ile, yalnızca hesabının rastgele kimlik numarası kullanılarak doğrulanır; böylece aboneliğin tüm cihazlarında geçerli olur.'],
      ['Kullanım istatistikleri ve hata raporları', 'Uygulamayı geliştirmek için yalnızca olay adları (ör. “kombin oluşturuldu”) ve abonelik seviyesi günlük toplam sayı olarak kaydedilir; kimlik, metin ya da içerik kaydedilmez. Uygulama çökerse teknik bir hata raporu (cihaz modeli, işletim sistemi, hata ayrıntısı) Sentry’e gönderilir; yazdıkların ve fotoğrafların bu rapora eklenmez.'],
      ['Konum', 'Hava durumu özelliği açıksa yaklaşık konumun (yaklaşık 10 km hassasiyetle) yalnızca Open-Meteo’dan hava durumu almak için kullanılır. Konumun bizim sunucumuza gönderilmez.'],
      ['Kötüye kullanımı önleme', 'Günlük ücretsiz hakları uygulamak ve kötüye kullanımı engellemek için hesap ya da uygulama kimliğin ve IP adresinin geri döndürülemez, tuzlanmış bir özeti yalnızca günlük/aylık sayaçlarla birlikte Cloudflare D1 veritabanında tutulur ve en geç iki ay sonra silinir. IP adresinin kendisi saklanmaz.'],
      ['Silme', 'Profil > Hesabı sil ile hesabını ve hesabında saklanan her şeyi anında ve kalıcı olarak silebilirsin. Profil > Geçmişi temizle günlüğünü, Gardırop da parçalarını tüm cihazlarından siler. Çıkış yaptığında verilerin bu cihazdan kaldırılır, hesabında kalır.'],
      ['Sağlık uyarısı', 'Sensea bir stil asistanıdır; tıbbi ya da psikolojik destek yerine geçmez.'],
    ],
  },
  en: {
    title: 'Privacy',
    close: 'Close',
    contact: 'Contact',
    dataContact: 'Personal data requests: ',
    support: 'General support: ',
    blocks: [
      ['Your account', 'You create an account to use Sensea. It holds your email address, your name, (if you signed up with email) an irreversible hash of your password, and, if you signed in with Google or Apple, that account’s ID; your password itself is never stored. With Google or Apple sign-in, those companies share only your name and email.'],
      ['Sync and backup', 'Your mood journal (including what you wrote and the suggested outfits), your wardrobe pieces with small copies of their photos, and your preferences are stored with your account in a Cloudflare D1 database, so they appear on all your devices and aren’t lost. Generated realistic images (unless you share one in Discover yourself) and reminder settings stay on your phone only.'],
      ['Discover', 'Discover is a public feed. Only an outfit you confirm with “Share in Discover” is published: the model photo and piece pictures, piece names and colours, the outfit’s name, the feeling label and its shares, style, occasion, a weather summary (e.g. “8°C, rain”), clothing section and date. Your name appears only if you choose “Share with my name”. What you write about how you feel, the “why this outfit” explanation, your location, your original wardrobe photos and model images made from your own photos are never shared. Pictures are checked with Claude before they are published and stored in Cloudflare R2. Remove a share any time in Profile > My shares; deleting your account deletes them all. Copies other people saved earlier may stay with them, without your name.'],
      ['What you write', 'To create an outfit, your text, your style preference and (if enabled) the weather are sent to our server and processed by AI. Your text is not logged while it is processed; it is stored only as part of your journal in your account.'],
      ['Your style preferences', 'To personalise outfit suggestions, your style preferences (the result of the style quiz and the styles you pick), your clothing section, your preferred cut, and the colours and pieces you never want suggested are stored in your account. Your age range is optional; if you give it, it is stored in your account and sent with outfit requests so outfits suit your age. We never ask for your date of birth. We never ask for or store your gender, clothing size or body measurements. You can change these any time under Profile > Style.'],
      ['AI provider', 'Analysis is done with Anthropic’s Claude model. Anthropic does not use data sent through its API to train its models.'],
      ['Premium features', 'When you create a realistic image, the outfit description (and, on Premium Plus, the selected wardrobe photos) is sent to fal.ai to generate it; the image comes straight to your phone and is not stored by us unless you share it in Discover. When you add a wardrobe photo, it is sent to the Claude API to detect its type and colour and, on Premium Plus, to fal.ai to turn it into a product shot on a white background (or to remove the background). Any person in the photo (face, hands) is removed from the result. The photo is not stored by those services (the temporary upload to fal.ai is deleted within an hour); only a small copy and the product shot are kept in your account for sync.'],
      ['Reports', 'When you report an outfit or its image, the reason, your note and a short summary of the outfit (title, piece names, description) are stored with your account for review for 90 days. The image itself is never sent.'],
      ['Reminders', 'Morning reminders and weekly summary notifications are scheduled on your phone only and never go through a server. Turn them off any time in Profile.'],
      ['Subscriptions', 'Payments go through the App Store or Google Play; we never see your card details. Subscription status is verified with RevenueCat using only your account’s random ID, so your subscription works on all your devices.'],
      ['Usage statistics and crash reports', 'To improve the app, only event names (e.g. “outfit created”) and subscription tier are stored as daily totals; no identifiers, text or content are recorded. If the app crashes, a technical report (device model, OS, error details) is sent to Sentry; your text and photos are never included.'],
      ['Location', 'If weather is on, your approximate location (about 10 km precision) is used only to get the weather from Open-Meteo. It is never sent to our server.'],
      ['Preventing abuse', 'To enforce daily free limits and prevent abuse, your account or app identifier and a salted, irreversible hash of your IP address are kept with daily/monthly counters only, in a Cloudflare D1 database, and deleted after at most two months. Your IP address itself is not stored.'],
      ['Deleting', 'Profile > Delete account deletes your account and everything stored in it, immediately and permanently. Profile > Clear history removes your journal, and the Wardrobe tab removes pieces, on all your devices. Signing out removes your data from this device; it stays in your account.'],
      ['Health notice', 'Sensea is a style assistant and is not a substitute for medical or psychological support.'],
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

export function PrivacyContent({ onClose }: { onClose: () => void }) {
  const C = useColors();
  const c = CONTENT[useLocale()];
  return (
    <Screen edges={['top', 'bottom']}>
      <View style={{ flexDirection: 'row', justifyContent: 'flex-end', marginTop: S.sm }}>
        <IconButton icon="x" label={c.close} onPress={onClose} />
      </View>
      <Txt v="h1" accessibilityRole="header">
        {c.title}
      </Txt>
      {c.blocks.map(([h, b]) => (
        <View key={h} style={{ marginTop: S.xl }}>
          <Txt v="h3">{h}</Txt>
          <Txt v="body" color={C.textDim} style={{ marginTop: 6 }}>
            {b}
          </Txt>
        </View>
      ))}
      <View style={{ marginTop: S.xl }}>
        <Txt v="h3">{c.contact}</Txt>
        <MailLine label={c.dataContact} address={DATA_CONTACT} />
        {!!CONTACT && <MailLine label={c.support} address={CONTACT} />}
      </View>
    </Screen>
  );
}
