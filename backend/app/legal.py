"""The public legal pages: KVKK notice, privacy policy, terms, account deletion, and the explicit consent to AI.

What several texts say is written once, in `SAID`, and put in where `[[NAME]]` stands, so the pages can't disagree. The app's
own privacy page and the store's data safety table repeat the same sentences; tests/test_legal_texts.py compares them, and
checks the numbers in them against the code. Changing what a text means also needs a new version in consent.py.
"""
import os

from . import blocks, invites, points, retention
from . import points_rules as rules

LOG = {lang: retention.said(retention.SECURITY_LOG_DAYS, lang) for lang in ("tr", "en")}
TRACE = {lang: retention.said(retention.BLOCK_TRACE_DAYS, lang) for lang in ("tr", "en")}
INVITED = {lang: retention.said(retention.INVITE_TRACE_DAYS, lang) for lang in ("tr", "en")}
MONTH = {"tr": "1 ay", "en": "1 month"} if invites.MONTH_DAYS == 30 else {lang: retention.said(invites.MONTH_DAYS, lang) for lang in ("tr", "en")}

# Personal data requests (KVKK) have their own address; everything else goes to SENSEA_CONTACT_EMAIL.
DATA_EMAIL = "kvkk@sensea.style"  # same as in the app's PrivacyContent.tsx

SAID = {
    "tr": {
        "ANTHROPIC": "Anthropic, gönderilen metin ve fotoğrafları en fazla 30 gün içinde siler. Kullanım kurallarının ihlali olarak işaretlenen içeriği 2 yıla, "
                     "buna ait güvenlik puanlarını 7 yıla kadar saklayabilir; yasal zorunluluklar bu süreleri değiştirebilir. Verilerini modellerini eğitmek için kullanamaz.",
        "FAL": "fal.ai’ye gönderdiğimiz istekleri geçmişinde saklamamasını, yüklenen fotoğrafları da bir saat sonra silmesini isteriz.",
        "CONSENT": "Yapay zeka için açık rıza vermeden de hesap açabilirsin. Rıza vermezsen yalnızca gardırobundan, duygu yazmadan kombin oluşturabilirsin (Premium Plus). Rızanı Profil > Gizlilik’ten, hesabını silmeden geri alabilirsin.",
        "IMAGES": "Gerçekçi görsellerin hesabınla birlikte, yalnızca senin açabildiğin gizli bir alanda (Cloudflare R2) saklanır. Favori olmayanlar yaklaşık bir hafta sonra silinir.",
        "DELETE": "Hesabını sildiğinde hesap verilerin uygulamanın veritabanından ve görsel deposundan silinir. Veritabanı sağlayıcımızın otomatik yedeklerinde en fazla 30 gün daha bulunabilir.",
        "LEFT": "Satın alma yaptıysan ek paketlerin mağaza işlem kaydı ile RevenueCat ve mağazadaki satın alma kayıtların hesabını sildikten sonra da kalır.",
        "WEATHER": "Hava durumunu açarsan yaklaşık konumun (yaklaşık 10 km) hava bilgisini almak için sunucumuz üzerinden Apple Weather’a (Apple, ABD) gönderilir. Hesabınla birlikte saklanmaz, Apple’a kim olduğun iletilmez.",
        "SEEN": "Hesabında uygulamayı en son kullandığın gün ve abonelik planın tutulur.",
        "RECORD": "Kabul ettiğin metinlerin ve yapay zeka izninin sürümü ile zamanı hesabında tutulur.",
        "IP": f"IP adresinin kendisi saklanmaz; tuzlanmış özeti kullanım sayaçlarıyla en geç iki ay, güvenlik kayıtlarıyla {LOG['tr']} tutulur.",
        "DEVICE": "Hesap açarken, giriş yaparken, hesapsız denemede ve davet ekranında uygulama cihazına ait bir kimlik gönderir (iPhone’da rastgele üretilen kimlik, Android’de ANDROID_ID). "
                  f"Kimliğin kendisi saklanmaz; gizli anahtarla üretilen özeti güvenlik kayıtlarında {LOG['tr']} tutulur. Yalnızca kötüye kullanımı önlemek için kullanılır, "
                  "reklam ya da takip için kullanılmaz. Web sitesinde böyle bir kimlik alınmaz.",
        "TRACE": "Hesabın engellenirse yeniden hesap açılmasını önlemek için e-posta adresinin, Google/Apple kimliğinin ve cihaz kimliğinin özetleri engelleme gününden "
                 f"itibaren {TRACE['tr']} tutulur; hesabın silinse de bu süre dolana kadar kalır.",
        "TRACE_PLAIN": "Hesabın engellenirse yeniden hesap açılmasını önlemek için e-posta adresinin ve Google/Apple kimliğinin özetleri engelleme gününden "
                       f"itibaren {TRACE['tr']} tutulur; hesabın silinse de bu süre dolana kadar kalır.",
        "INVITES": "Davet kodun, seni kimin davet ettiği, davetinle katılanların sayısı, bir davetin sayılması için kaç ayrı günde kombin oluşturulduğu ve kazandığın ödüller hesabında tutulur. "
                   "Seni davet eden kişi adını, e-postanı ya da duygularını görmez; yalnızca davetinin sayılıp sayılmadığını ve neyi beklediğini görür.",
        "INVITE": f"Davetle katıldığında, aynı kişinin birden çok kez sayılmasını önlemek için ağının, cihazının, e-posta adresinin ve Google/Apple kimliğinin özetleri {INVITED['tr']} tutulur; "
                  "hesabını silsen de bu süre dolana kadar kalır. Silinen hesabın davet kodu, hesap bilgisi olmadan saklanır ve başkasına verilmez.",
        "INVITE_PLAIN": f"Davetle katıldığında, aynı kişinin birden çok kez sayılmasını önlemek için ağının, e-posta adresinin ve Google/Apple kimliğinin özetleri {INVITED['tr']} tutulur; "
                        "hesabını silsen de bu süre dolana kadar kalır. Silinen hesabın davet kodu, hesap bilgisi olmadan saklanır ve başkasına verilmez.",
        "REASON": "Engelleme tarihi ve sebebi hesabında tutulur.",
        "RULES": f"Davet edilen kişi iki farklı günde kombin oluşturduğunda davet sayılır. İlk {invites.IMAGE_INVITES} geçerli davette iki taraf da {invites.IMAGES} ek görsel, "
                 f"{invites.GOALS['premium']} davette {MONTH['tr']} Premium, {invites.GOALS['plus']} davette {MONTH['tr']} Premium Plus kazanılır. Aynı cihazdan açılan hesaplar ve "
                 "karşılıklı davetler sayılmaz; aynı ağdan günde bir davet sayılır. Ödüller paraya çevrilemez, yeni ödüller duraklatılabilir, kazanılmış olanlar korunur.",
        "EXPORT": "Verilerini Profil > Gizlilik’ten tek bir ZIP dosyası olarak indirebilirsin.",
        "AGE": "Hesap açmak için en az 15 yaşında olmalısın; 18 yaşından küçüksen velinin izni gerekir.",
        "KIDS": "Sensea 15 yaş altı çocuklara yönelik değildir.",
        "STATS": "Yaş aralığını profilinde belirtirsen (isteğe bağlı) hesabında saklanır, yalnızca toplam sayılar için kullanılır; önerilerini değiştirmez, yapay zekaya gönderilmez ve başkalarına gösterilmez. İstediğin zaman “Belirtilmedi” yapabilirsin. Giyim bölümü seçimlerine istatistik için yalnızca toplam sayı olarak bakarız.",
        "CHECK": "Keşfet’te paylaşırken kombinin ve parçalarının adı, adınla paylaşıyorsan adın da yayından önce kontrol edilmek üzere Anthropic’e gönderilir.",
        "VOTES": "Bir kombini arkadaşlarına oylatmak için paylaştığında kombinin adı, parçaları, varsa model fotoğrafı, duygu etiketi ve adınla paylaşmayı seçtiysen ilk adın, bağlantıya sahip herkesin görebileceği bir sayfada 30 gün tutulur.",
        "TRIES": "Giriş ve şifre sıfırlama denemelerini sınırlamak için yazılan e-posta adresinin yalnızca tuzlanmış özeti, en fazla iki gün tutulur.",
        "COUNTERS": "Aboneliğin varsa aylık kullanım sayaçların mağaza aboneliğinin tuzlanmış özetine bağlanır; hesabını silsen de en geç iki ay içinde silinir.",
        "STORE": "Abonelik durumunu ve paket satın alımlarını RevenueCat doğrular; ona yalnızca hesabının (hesap açmadıysan uygulama kurulumunun) rastgele kimlik numarası ile satın alma bilgisi iletilir.",
        "CHANGE": "Önemli bir değişikliği uygulamada duyururuz.",
    },
    "en": {
        "ANTHROPIC": "Anthropic deletes the text and photos it receives within 30 days. It may keep content flagged as breaking its usage rules for up to 2 years, and the related "
                     "safety scores for up to 7 years; legal obligations can change these periods. It may not use your data to train its models.",
        "FAL": "We ask fal.ai not to keep our requests in its history, and to delete uploaded photos after one hour.",
        "CONSENT": "You can create an account without giving explicit consent for AI. Without it you can only make outfits from your own wardrobe, without writing how you feel (Premium Plus). You can withdraw your consent in Profile > Privacy, without deleting your account.",
        "IMAGES": "Your realistic images are kept with your account in a private area only you can open (Cloudflare R2). Those that aren’t favourites are deleted after about a week.",
        "DELETE": "When you delete your account, your account data is deleted from the app’s database and image storage. It may remain in our database provider’s automatic backups for up to 30 more days.",
        "LEFT": "If you made purchases, the store transaction record of extra packs and your purchase records at RevenueCat and the store remain after you delete your account.",
        "WEATHER": "If you turn on weather, your approximate location (about 10 km) is sent through our server to Apple Weather (Apple, USA) to get the weather. It is not stored with your account, and Apple isn’t told who you are.",
        "SEEN": "Your account holds the last day you used the app and your subscription plan.",
        "RECORD": "The version and time of the texts you accepted and of your AI permission are kept in your account.",
        "IP": f"Your IP address itself is not stored; a salted hash of it is kept with usage counters for at most two months, and with security records for {LOG['en']}.",
        "DEVICE": "When you sign up, sign in, try without an account or open the invite screen, the app sends an ID for your device (a random one on iPhone, ANDROID_ID on Android). "
                  f"The ID itself is not stored; a hash made with a secret key is kept in security records for {LOG['en']}. It is used only to prevent abuse, never for ads or tracking. "
                  "The website doesn’t collect such an ID.",
        "TRACE": f"If your account is blocked, hashes of your email address, Google/Apple ID and device ID are kept for {TRACE['en']} from the day it was blocked, "
                 "to prevent a new account from being opened; they remain until then even if your account is deleted.",
        "TRACE_PLAIN": f"If your account is blocked, hashes of your email address and Google/Apple ID are kept for {TRACE['en']} from the day it was blocked, "
                       "to prevent a new account from being opened; they remain until then even if your account is deleted.",
        "INVITES": "Your invite code, who invited you, how many people joined with your invite, on how many days outfits were made for an invite to count, and the rewards you earned are kept with your account. "
                   "The person who invited you doesn’t see your name, email or feelings, only whether the invite counted and what it is waiting for.",
        "INVITE": f"When you join with an invite, hashes of your network, device, email address and Google/Apple ID are kept for {INVITED['en']} so the same person isn’t counted twice; "
                  "they remain until then even if you delete your account. The invite code of a deleted account is kept without any account details and is never given to anyone else.",
        "INVITE_PLAIN": f"When you join with an invite, hashes of your network, email address and Google/Apple ID are kept for {INVITED['en']} so the same person isn’t counted twice; "
                        "they remain until then even if you delete your account. The invite code of a deleted account is kept without any account details and is never given to anyone else.",
        "REASON": "The date and reason of a block are kept with your account.",
        "RULES": f"An invite counts when the invited person makes outfits on two different days. For the first {invites.IMAGE_INVITES} valid invites both sides get {invites.IMAGES} extra images; "
                 f"{invites.GOALS['premium']} invites earn {MONTH['en']} of Premium, {invites.GOALS['plus']} invites {MONTH['en']} of Premium Plus. Accounts opened on the same device and mutual "
                 "invites don’t count; one invite a day counts from the same network. Rewards can’t be exchanged for money; new rewards may be paused, and those already earned are kept.",
        "EXPORT": "You can download your data as a single ZIP file in Profile > Privacy.",
        "AGE": "You must be at least 15 to create an account; if you are under 18 you need your parent’s or guardian’s permission.",
        "KIDS": "Sensea is not directed at children under 15.",
        "STATS": "If you give your age range in your profile (optional), it is kept in your account and used only for overall totals; it doesn’t change your suggestions, is not sent to AI and is not shown to others. You can set it back to “Not specified” any time. For statistics we look at clothing section choices only as totals.",
        "CHECK": "When you share in Discover, the names of the outfit and its pieces, and your name if you share with it, are sent to Anthropic to be checked before publishing.",
        "VOTES": "When you share an outfit with friends for a vote, its name, its pieces, its model photo if it has one, its feeling label, and your first name if you choose to share with it are kept for 30 days on a page anyone with the link can see.",
        "TRIES": "To limit sign-in and password reset attempts, only a salted hash of the email address that was typed is kept, for at most two days.",
        "COUNTERS": "If you have a subscription, your monthly usage counters are tied to a salted hash of the store subscription; they are deleted within two months at the latest, even if you delete your account.",
        "STORE": "RevenueCat verifies your subscription status and pack purchases; it receives only the random ID of your account (or of the app installation, if you have no account) and purchase information.",
        "CHANGE": "We announce important changes in the app.",
    },
}


# What changes in the texts while points are switched on (points.Config.on). The sentences take the place of those above;
# WITH_POINTS are the words of single pages. The app does the same (PrivacyContent.tsx).
POINTS_MARK = "+puan"  # follows the version an account accepted, when the pages it was shown told about points
GIFTED = {lang: retention.said(retention.GIFT_TRACE_DAYS, lang) for lang in ("tr", "en")}
POINTS_SAID = {
    "tr": {
        "CONSENT": SAID["tr"]["CONSENT"].replace(" (Premium Plus)", ""),
        "LEFT": "Kalan puanların, satın aldıkların dahil, hesabınla birlikte silinir ve geri gelmez. Satın alma yaptıysan puan paketlerinin mağaza işlem kaydı ile RevenueCat ve "
                "mağazadaki satın alma kayıtların hesabını sildikten sonra da kalır.",
        "RULES": f"Davet edilen kişi iki farklı günde kombin oluşturduğunda davet sayılır. İlk {invites.IMAGE_INVITES} geçerli davette iki taraf da {rules.INVITE} puan kazanır; "
                 f"{invites.NEW_GOALS['premium10'][1]} davette {MONTH['tr']} Premium kazanılır. Aynı cihazdan açılan hesaplar ve karşılıklı davetler sayılmaz; aynı ağdan günde bir davet sayılır. "
                 "Ödüller paraya çevrilemez, yeni ödüller duraklatılabilir, kazanılmış olanlar korunur.",
        "POINTS": "Puan kullanıyorsan kazandığın, satın aldığın, harcadığın ve iade edilen puanların tarihi ve nedeni, haftalık görevindeki gün sayısı ve son 30 günde oluşturduğun görsellerin "
                  "kayıt numarası hesabında tutulur.",
        "GIFTS": "Hoş geldin ve davet hediyelerinin aynı kişiye bir kez verilmesi için e-posta adresinin ve Google/Apple kimliğinin gizli anahtarla üretilen özetleri hesabın açık olduğu sürece ve "
                 f"sildikten sonra {GIFTED['tr']} tutulur; yalnızca aynı hediyenin yeniden verilmesini önler, yeni hesap açmanı engellemez.",
    },
    "en": {
        "CONSENT": SAID["en"]["CONSENT"].replace(" (Premium Plus)", ""),
        "LEFT": "Your remaining points, including those you bought, are deleted with your account and don’t come back. If you made purchases, the store transaction record of point packs and your "
                "purchase records at RevenueCat and the store remain after you delete your account.",
        "RULES": f"An invite counts when the invited person makes outfits on two different days. For the first {invites.IMAGE_INVITES} valid invites both sides get {rules.INVITE} point; "
                 f"{invites.NEW_GOALS['premium10'][1]} invites earn {MONTH['en']} of Premium. Accounts opened on the same device and mutual invites don’t count; one invite a day counts from the "
                 "same network. Rewards can’t be exchanged for money; new rewards may be paused, and those already earned are kept.",
        "POINTS": "If you use points, the date and reason of points you earn, buy, spend or have refunded, the number of days in your weekly task, and the record numbers of images you made in the "
                  "last 30 days are kept with your account.",
        "GIFTS": "So that welcome and invite gifts are given once per person, hashes of your email address and Google/Apple ID made with a secret key are kept while your account is open and for "
                 f"{GIFTED['en']} after you delete it; they only prevent the same gift from being given again and never stop you from opening a new account.",
    },
}
_TERMS_POINTS = {
    "tr": f"""<h3>Puanlar</h3><ul>
<li>1 puanla 1 gerçekçi görsel ya da {rules.STUDIO} stüdyo fotoğrafı oluşturabilirsin. Puan paraya çevrilemez, başka hesaba aktarılamaz.</li>
<li>Satın aldığın puanların süresi dolmaz; aboneliğin bitse de hesabında kalır. Puan paketi tek seferlik bir satın almadır, yenilenmez. Fiyatı satın almadan önce uygulamada ve mağaza ekranında gösterilir.</li>
<li>Görev, davet ve hoş geldin puanları hediyedir ve satın alınanlardan önce harcanır. Aynı anda en fazla {rules.GIFT_CAP} hediye puanın olabilir; fazlası yer açılınca eklenir. Yeni görev ve hediyeler değiştirilebilir ya da durdurulabilir; kazandığın ve o hafta için sana gösterilen ödül korunur.</li>
<li>Görsel oluşturulamazsa harcanan puan geri verilir. Bozuk çıkan bir görseli “Bildir” ile bildirirsen aynı görsel bir kez ücretsiz yeniden çizilir, ayda en fazla {points.REDRAWS_MONTH} kez.</li>
<li>Mağaza bir puan paketinin ücretini iade ederse o paketten harcanmamış puanlar geri alınır.</li>
<li>Hesabını silersen kalan puanların, satın aldıkların dahil, silinir ve geri verilmez.</li>
</ul>
""",
    "en": f"""<h3>Points</h3><ul>
<li>1 point makes 1 realistic image or {rules.STUDIO} studio photos. Points can't be exchanged for money or moved to another account.</li>
<li>Points you buy don't expire; they stay in your account even when your subscription ends. A point pack is a one-time purchase and doesn't renew. Its price is shown in the app and on the store sheet before you buy.</li>
<li>Points from tasks, invites and the welcome are gifts and are used before bought ones. You can hold at most {rules.GIFT_CAP} gift points at once; more are added when there is room. New tasks and gifts may change or be stopped; what you earned, and the reward shown to you for that week, is kept.</li>
<li>If an image can't be made, the point comes back. If you report a broken image with “Report”, the same image is drawn once more for free, at most {points.REDRAWS_MONTH} times a month.</li>
<li>If the store refunds a point pack, the points of that pack you haven't used are taken back.</li>
<li>If you delete your account, your remaining points, including those you bought, are deleted and not returned.</li>
</ul>
""",
}
WITH_POINTS = [
    ("<li>Aboneliğini ve davet ödüllerini yönetmek,</li>", "<li>Aboneliğini, puanlarını ve davet ödüllerini yönetmek,</li>"),
    ("<li>To manage your subscription and invite rewards,</li>", "<li>To manage your subscription, points and invite rewards,</li>"),
    ("haftada sınırlı sayıda gerçekçi görsel hakkın vardır.", "ayda sınırlı sayıda kombin önerisi hakkın vardır; gerçekçi görseller puanla oluşturulur."),
    ("outfit suggestions per day and realistic images per week.", "outfit suggestions per day and per month; realistic images are made with points."),
    ("<h2>5. Yapay zeka içeriği</h2>", _TERMS_POINTS["tr"] + "<h2>5. Yapay zeka içeriği</h2>"),
    ("<h2>5. AI-generated content</h2>", _TERMS_POINTS["en"] + "<h2>5. AI-generated content</h2>"),
    ("(ve Premium Plus'ta seçtiğin gardırop fotoğrafları)", "(ve seçtiğin gardırop fotoğrafları)"),
    ("(and, on Premium Plus, the wardrobe photos you choose)", "(and the wardrobe photos you choose)"),
    ("Premium Plus'ta fotoğraf, beyaz fonda bir ürün fotoğrafına", "Stüdyo fotoğrafı istersen fotoğraf, beyaz fonda bir ürün fotoğrafına"),
    ("On Premium Plus the photo is sent to fal.ai to turn it into a product shot", "If you ask for a studio photo, the photo is sent to fal.ai to turn it into a product shot"),
    ("Abonelikler ve ek paketler</h2>", "Abonelikler ve puan paketleri</h2>"), ("Subscriptions and extra packs</h2>", "Subscriptions and point packs</h2>"),
    ("(abonelikler ve Premium Plus'taki tek seferlik ek ürün fotoğrafı paketleri)", "(abonelikler ve tek seferlik puan paketleri)"),
    ("(subscriptions and the one-time extra product photo packs on Premium Plus)", "(subscriptions and one-time point packs)"),
    ("duygu yazmadan kombin oluşturabilirim (Premium Plus)", "duygu yazmadan kombin oluşturabilirim"),
    ("without writing how I feel (Premium Plus)", "without writing how I feel"),
    ("Premium Plus'ta gardırop parçalarının adı, türü ve rengi de gönderilir.", "Gardırobundan kombin istersen parçalarının adı, türü ve rengi de gönderilir."),
    ("On Premium Plus the names, types and colours of your wardrobe pieces are sent too.", "If you ask for an outfit from your wardrobe, the names, types and colours of its pieces are sent too."),
]


UPDATED = {"tr": "1 Ocak 2027", "en": "1 January 2027"}


def _fill(html: str) -> str:
    """Turkish sentences up to the line between the two languages, English ones after it."""
    parts = html.split("<hr>")
    for n, lang in enumerate(("tr", "en")):
        parts[n] = (parts[n].replace("[[BLOCKED]]", f"[[BLOCKED:{lang}]]")
                    .replace("[[LOG]]", LOG[lang]).replace("[[UPDATED]]", UPDATED[lang]))
        for key, sentence in SAID[lang].items():
            parts[n] = parts[n].replace(f"[[{key}]]", sentence.replace(">", "&gt;"))
    return "<hr>".join(parts)


def page(html: str, with_points: bool = False) -> str:
    """The page as it is sent, with today's contact addresses, and with what is kept about devices only while it is kept."""
    if with_points:
        for lang, said in POINTS_SAID.items():
            for key in ("CONSENT", "LEFT", "RULES"):
                html = html.replace(SAID[lang][key].replace(">", "&gt;"), said[key].replace(">", "&gt;"))
            html = html.replace(SAID[lang]["INVITES"], " ".join((SAID[lang]["INVITES"], said["POINTS"], said["GIFTS"])))
        for off, on in WITH_POINTS:
            html = html.replace(off, on)
    for lang, said in SAID.items():
        html = html.replace(f"[[BLOCKED:{lang}]]", " ".join(said[k] for k in (("DEVICE", "TRACE", "INVITE") if blocks.device_on() else ("TRACE_PLAIN", "INVITE_PLAIN"))))
    return html.replace("DATA_EMAIL", DATA_EMAIL).replace("CONTACT_EMAIL", contact())


def contact() -> str:
    return os.getenv("SENSEA_CONTACT_EMAIL") or "destek@sensea.style"  # same as in the app's contact.ts


def support() -> str:
    return page(SUPPORT)


KVKK = _fill("""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea KVKK Aydınlatma Metni / Privacy Notice (KVKK)</title>
<style>body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 20px;line-height:1.6;color:#141414;background:#F5F2ED}h1{font-size:28px}h2{font-size:18px;margin-top:28px}li{margin:4px 0}</style></head><body><main>
<h1>KVKK Aydınlatma Metni</h1>
<p style="color:#5E5A53;font-size:14px">Son güncelleme: [[UPDATED]]</p>
<p>Bu metin, 6698 sayılı Kişisel Verilerin Korunması Kanunu ("KVKK") madde 10 uyarınca, Sensea uygulamasını kullanırken kişisel verilerinin nasıl işlendiğini anlatır.</p>
<h2>1. Veri sorumlusu</h2><p>Sensea, Alimert Yaşar tarafından geliştirilen bir uygulamadır. Veri sorumlusu Alimert Yaşar'dır. Kişisel veri başvuruları: DATA_EMAIL. Genel destek: CONTACT_EMAIL.</p>
<h2>2. İşlenen veriler</h2><ul>
<li><b>Kimlik ve iletişim:</b> adın, e-posta adresin, Google/Apple ile girdiysen o hesabın kimlik numarası. [[STATS]]</li>
<li><b>Hesap güvenliği:</b> şifrenin özeti (scrypt; şifrenin kendisi saklanmaz), oturum anahtarının özeti, şifre sıfırlama ve e-posta doğrulama kodları. [[RECORD]]</li>
<li><b>Uygulama içeriği:</b> nasıl hissettiğine dair yazdığın metinler, bu metinlerden çıkarılan duygu dağılımı, önerilen kombinler, beğeni/giydim işaretlerin, stil tercihlerin (stil testinin sonucu, giyim bölümü, kalıp ile dekolte ve etek boyu tercihin, önerilmesini istemediğin renkler ve parçalar), gardırop parçaların ve fotoğrafları, kombinlerin için oluşturulan gerçekçi görseller. Cinsiyetin, bedenin ya da vücut ölçülerin sorulmaz ve saklanmaz.</li>
<li><b>Hava durumu:</b> izin verirsen sıcaklık ve hava tipi. [[WEATHER]]</li>
<li><b>Abonelik ve kullanım:</b> abonelik seviyen ve satın alma bilgisi (kart bilgilerin bize ulaşmaz). [[STORE]] [[SEEN]]</li>
<li><b>Teknik kayıtlar:</b> kullanım sayaçları, kişiye bağlı olmayan olay sayıları, çökme raporları. [[IP]] [[TRIES]] [[COUNTERS]]</li>
<li><b>Güvenlik kayıtları:</b> hangi işlemi (kombin, parça değiştirme, görsel, giriş, kayıt) ne zaman yaptığın ve IP adresinin tuzlanmış özeti. [[BLOCKED]] [[REASON]]</li>
<li><b>Davetler:</b> [[INVITES]]</li>
<li><b>Bildirimler:</b> yapay zeka içeriğini bildirdiğinde seçtiğin sebep, notun ve kombinin kısa özeti (başlık, parça adları, açıklama); görselin kendisi saklanmaz, 90 gün sonra silinir.</li>
<li><b>Paylaşılan kombinler:</b> [[VOTES]]</li>
<li><b>Keşfet paylaşımları:</b> yalnızca sen “Keşfet'te paylaş” dersen, seçtiğin kombinin şu bilgileri uygulamayı kullanan herkese açık olur: model fotoğrafı ve parça görselleri, parça adları ve renkleri, kombinin adı, duygu etiketi ve oranları, stil, etkinlik, hava özeti (ör. “8°C, yağmurlu”), giyim bölümü ve tarih. Adın yalnızca “Adımla paylaş”ı seçersen görünür. Yazdığın duygu metni, “neden bu kombin” açıklaması, konumun ve orijinal gardırop fotoğrafların paylaşılmaz. Ayrıca Keşfet'te beğendiğin, kaydettiğin, “bunu giyeceğim” dediğin, daha az görmek istediğin, bildirdiğin ve engellediğin paylaşımlar ve kişiler hesabınla birlikte tutulur; diğer kullanıcılar yalnızca toplam sayıları görür.</li>
</ul>
<p>Yazdığın metinler ruh haline dair bilgi içerebilir. Sensea bir sağlık uygulaması değildir; bu bilgiler teşhis için değil, yalnızca kıyafet önerisi için kullanılır. Lütfen metinlerine sağlık bilgisi yazmamaya özen göster.</p>
<p>[[KIDS]] [[AGE]]</p>
<h2>3. İşleme amaçları</h2><ul>
<li>Hesabını oluşturmak, girişini ve hesap güvenliğini sağlamak,</li>
<li>Hislerine ve tercihlerine uygun kombin önerisi ve görsel üretmek,</li>
<li>Günlüğünü, gardırobunu ve tercihlerini cihazların arasında senkronlamak ve yedeklemek,</li>
<li>Aboneliğini ve davet ödüllerini yönetmek,</li>
<li>Senin isteğinle, seçtiğin kombinleri Keşfet'te yayınlamak ve kurallara aykırı paylaşımları incelemek,</li>
<li>Kötüye kullanımı önlemek, kullanım sınırlarını uygulamak, hataları gidermek ve uygulamayı geliştirmek.</li>
<li>Bot ve otomatik saldırıları tespit etmek, hizmetin ve diğer kullanıcıların güvenliğini korumak; gerekirse kötüye kullanılan hesapları engellemek.</li>
</ul>
<h2>4. Toplama yöntemi ve hukuki sebepler</h2><p>Veriler, uygulamaya ve web sitesine girdiğin bilgilerle elektronik ortamda toplanır. Hukuki sebepler: bir sözleşmenin kurulması ve ifası için gerekli olması (KVKK m.5/2-c), hukuki yükümlülüklerin yerine getirilmesi (m.5/2-ç), temel hak ve özgürlüklerine zarar vermemek kaydıyla meşru menfaat (m.5/2-f) ve yurt dışına aktarım ile duygu analizi için açık rızan (m.5/1, m.9).</p>
<h2>5. Aktarım (yurt içi ve yurt dışı)</h2><p>Hizmeti sunabilmek için verilerin, yalnızca gereken kadarıyla, aşağıdaki hizmet sağlayıcılarla paylaşılır. Bu sağlayıcıların sunucuları Türkiye dışındadır (ağırlıklı olarak ABD ve AB):</p><ul>
<li><b>Render</b> (uygulama sunucusu) ve <b>Cloudflare</b> (veritabanı D1 ve görsel deposu R2): hesap ve senkron verileri, gardırop parçalarının fotoğrafları, kombinlerinin gerçekçi görselleri, Keşfet'te paylaştığın görseller,</li>
<li><b>Anthropic</b> (Claude API), yalnızca yapay zekaya izin verdiysen: kombin önerisi için yazdığın metin ve tercihler, gardırop fotoğrafının tanınması, Keşfet'te paylaşmak istediğin görsellerin yayından önce uygunluk kontrolü,</li>
<li><b>fal.ai</b>, yalnızca yapay zekaya izin verdiysen: görsel üretimi, gardırop fotoğrafının ürün fotoğrafına dönüştürülmesi ve arka planının temizlenmesi,</li>
<li><b>Resend</b>: şifre sıfırlama ve e-posta doğrulama kodları,</li>
<li><b>RevenueCat</b>, <b>Apple</b>, <b>Google</b>: abonelik ve giriş işlemleri (Apple ayrıca hava durumu, açtıysan),</li>
<li><b>Sentry</b>: çökme raporları (metinlerin ve fotoğrafların eklenmez).</li>
</ul><p>[[CHECK]] [[ANTHROPIC]] [[FAL]]</p><p>Yurt dışına aktarım KVKK m.9 kapsamında açık rızana dayanır. [[CONSENT]] Açık rıza metni: <a href="/consent">Yapay zeka için açık rıza metni</a>.</p>
<h2>6. Saklama süresi</h2><p>Hesap verilerin hesabın açık olduğu sürece saklanır. [[DELETE]] [[LEFT]] [[IMAGES]] Güvenlik kayıtları [[LOG]], arkadaşlarına oy için paylaştığın kombinler 30 gün sonra kendiliğinden silinir. Yapay zeka içeriği bildirimleri 90 gün sonra silinir. Keşfet'te paylaştığın kombin, sen kaldırana ya da hesabını silene kadar yayında kalır; kaldırdığında kayıt ve görselleri sunucularımızdan silinir. Kurallara aykırı bulunup kaldırılan paylaşımın görselleri silinir, kısa kaydı aynı içeriğin yeniden paylaşılmaması için hesabın açık olduğu sürece tutulur. Başka kullanıcıların kendi hesabına daha önce kaydettiği kopyalar onlarda kalabilir; bu kopyalarda adın yer almaz.</p>
<h2>7. Hakların (KVKK m.11)</h2><p>Verilerinin işlenip işlenmediğini öğrenme, işlenmişse bilgi isteme, amacına uygun kullanılıp kullanılmadığını öğrenme, aktarıldığı üçüncü kişileri bilme, eksik veya yanlış işlenmişse düzeltilmesini, silinmesini ya da yok edilmesini isteme, bu işlemlerin aktarıldığı kişilere bildirilmesini isteme, otomatik analiz sonucu aleyhine bir sonuca itiraz etme ve kanuna aykırı işleme nedeniyle zarara uğradıysan zararın giderilmesini talep etme hakların vardır.</p>
<p>Başvurularını hesabına kayıtlı e-posta adresinden DATA_EMAIL adresine gönderebilirsin. Başvurun en geç 30 gün içinde ücretsiz olarak sonuçlandırılır. [[EXPORT]] Hesabını uygulamada Profil &gt; Hesap &gt; Hesabı sil ile hemen silebilirsin.</p>
<p>Ayrıntılar için <a href="/privacy">Gizlilik Politikası</a>.</p>
<hr><div lang="en"><h1 id="en">Privacy Notice (KVKK)</h1>
<p style="color:#5E5A53;font-size:14px">Last updated: [[UPDATED]]</p>
<p>This notice explains, as required by article 10 of the Turkish Personal Data Protection Law no. 6698 (“KVKK”), how your personal data is processed when you use the Sensea app. The Turkish text above is the original.</p>
<h2>1. Data controller</h2><p>Sensea is an app developed by Alimert Yaşar. The data controller is Alimert Yaşar. Personal data requests: DATA_EMAIL. General support: CONTACT_EMAIL.</p>
<h2>2. Data we process</h2><ul>
<li><b>Identity and contact:</b> your name, your email address, and, if you signed in with Google or Apple, that account's ID. [[STATS]]</li>
<li><b>Account security:</b> a hash of your password (scrypt; the password itself is never stored), a hash of your session key, password reset and email confirmation codes. [[RECORD]]</li>
<li><b>App content:</b> the text you write about how you feel, the mix of feelings read from it, suggested outfits, your likes and “I wore this” marks, your style preferences (the result of the style quiz, clothing section, preferred cut, neckline and skirt length, colours and pieces you don't want suggested), your wardrobe pieces and their photos, realistic images made for your outfits. We never ask for or store your gender, clothing size or body measurements.</li>
<li><b>Weather:</b> temperature and weather conditions, if you allow it. [[WEATHER]]</li>
<li><b>Subscription and use:</b> your plan and purchase information (we never see your card details). [[STORE]] [[SEEN]]</li>
<li><b>Technical records:</b> usage counters, event counts not linked to a person, crash reports. [[IP]] [[TRIES]] [[COUNTERS]]</li>
<li><b>Security records:</b> which action (outfit, piece swap, image, sign-in, sign-up) you took and when, and a salted hash of your IP address. [[BLOCKED]] [[REASON]]</li>
<li><b>Invites:</b> [[INVITES]]</li>
<li><b>Reports:</b> when you report AI content, the reason you chose, your note and a short summary of the outfit (title, piece names, description); the image itself is not stored, and the report is deleted after 90 days.</li>
<li><b>Outfits shared for votes:</b> [[VOTES]]</li>
<li><b>Discover shares:</b> only if you choose “Share in Discover”, this information about the outfit becomes public to everyone using the app: the model photo and piece pictures, piece names and colours, the outfit's name, the feeling label and its shares, style, occasion, a weather summary (e.g. “8°C, rain”), clothing section and date. Your name appears only if you choose “Share with my name”. What you write about how you feel, the “why this outfit” explanation, your location and your original wardrobe photos are not shared. The shares and people you like, save, mark “I'll wear this”, want to see less of, report or block are kept with your account; other users see only totals.</li>
</ul>
<p>What you write may include information about your mood. Sensea is not a health app; this information is used only to suggest clothes, not for diagnosis. Please avoid writing health information in your texts.</p>
<p>[[KIDS]] [[AGE]]</p>
<h2>3. Why we process it</h2><ul>
<li>To create your account, sign you in and keep the account secure,</li>
<li>To make outfit suggestions and images that suit your feelings and preferences,</li>
<li>To sync and back up your journal, wardrobe and preferences between your devices,</li>
<li>To manage your subscription and invite rewards,</li>
<li>To publish the outfits you choose in Discover at your request, and to review shares that break the rules,</li>
<li>To prevent abuse, apply usage limits, fix errors and improve the app,</li>
<li>To detect bots and automated attacks, protect the service and other users, and block abused accounts if needed.</li>
</ul>
<h2>4. How it is collected, and legal grounds</h2><p>Data is collected electronically, from what you enter in the app and on the website. Legal grounds: it is necessary to enter into and perform a contract (KVKK art. 5/2-c), to fulfil legal obligations (art. 5/2-ç), for legitimate interests provided your fundamental rights and freedoms are not harmed (art. 5/2-f), and, for transfer abroad and mood analysis, your explicit consent (art. 5/1, art. 9).</p>
<h2>5. Transfers (in Türkiye and abroad)</h2><p>To provide the service, your data is shared with the providers below, only as far as needed. Their servers are outside Türkiye (mainly in the USA and the EU):</p><ul>
<li><b>Render</b> (app server) and <b>Cloudflare</b> (D1 database and R2 image storage): account and sync data, photos of your wardrobe pieces, realistic images of your outfits, pictures you share in Discover,</li>
<li><b>Anthropic</b> (Claude API), only if you allowed AI: the text you write and your preferences for outfit suggestions, recognising wardrobe photos, checking pictures you want to share in Discover before they are published,</li>
<li><b>fal.ai</b>, only if you allowed AI: making images, turning a wardrobe photo into a product shot and cleaning its background,</li>
<li><b>Resend</b>: password reset and email confirmation codes,</li>
<li><b>RevenueCat</b>, <b>Apple</b>, <b>Google</b>: subscriptions and sign-in (Apple also the weather, if you turn it on),</li>
<li><b>Sentry</b>: crash reports (your text and photos are not included).</li>
</ul><p>[[CHECK]] [[ANTHROPIC]] [[FAL]]</p><p>Transfer abroad is based on your explicit consent under KVKK art. 9. [[CONSENT]] The consent text: <a href="/consent#en">Explicit consent for AI</a>.</p>
<h2>6. How long we keep it</h2><p>Your account data is kept as long as your account is open. [[DELETE]] [[LEFT]] [[IMAGES]] Security records are deleted automatically after [[LOG]], and outfits shared with friends for a vote after 30 days. Reports of AI content are deleted after 90 days. An outfit you share in Discover stays there until you remove it or delete your account; when you remove it, the record and its pictures are deleted from our servers. The pictures of a share taken down for breaking the rules are deleted, and a short record is kept while your account is open so the same content can't be shared again. Copies other users saved to their own account earlier may stay with them, without your name.</p>
<h2>7. Your rights (KVKK art. 11)</h2><p>You have the right to learn whether your data is processed, to ask for information if it is, to learn whether it is used for its purpose, to know the third parties it is transferred to, to ask for it to be corrected, deleted or destroyed if it is incomplete or wrongly processed, to ask that those it was transferred to are told, to object to a result against you that comes from automated analysis, and to claim compensation if you suffer damage from unlawful processing.</p>
<p>You can send requests from the email address on your account to DATA_EMAIL. They are answered free of charge within 30 days at the latest. [[EXPORT]] You can delete your account right away in the app: Profile &gt; Account &gt; Delete account.</p>
<p>For details see the <a href="/privacy#en">Privacy Policy</a>.</p>
</div></main></body></html>""")


PRIVACY = _fill("""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea Gizlilik Politikası / Privacy Policy</title>
<style>body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 20px;line-height:1.6;color:#221a2b}h1{font-size:28px}h2{font-size:18px;margin-top:28px}</style></head><body><main>
<h1>Sensea Gizlilik Politikası</h1>
<p style="color:#5E5A53;font-size:14px">Son güncelleme: [[UPDATED]]</p>
<p>Sensea'yı kullanmak için bir hesap oluşturursun. KVKK kapsamındaki bilgilendirme için <a href="/kvkk">KVKK Aydınlatma Metni</a>'ne bak.</p>
<h2>Arkadaşına sor</h2><p>[[VOTES]] Oy verenlerden hesap istenmez; aynı kişinin tekrar oy vermesini önlemek için IP adresinin tuzlanmış özeti günlük sayaçla tutulur.</p>
<h2>Hesap</h2><p>Hesabında e-posta adresin, adın, (e-postayla kaydolduysan) şifrenin scrypt ile üretilmiş özeti ve Google ya da Apple ile girdiysen o hesabın kimlik numarası tutulur. Şifrenin kendisi saklanmaz. Google veya Apple ile girişte bu şirketler bize yalnızca adını ve e-posta adresini iletir. Oturumun, cihazında saklanan rastgele bir anahtarla sürer; sunucuda bu anahtarın yalnızca özeti tutulur. Şifre sıfırlama ve e-posta doğrulama kodları Resend aracılığıyla e-postana gönderilir. [[RECORD]] [[SEEN]]</p>
<h2>Yapay zeka izni</h2><p>Yazdıkların, tercihlerin ve kıyafet fotoğrafların yalnızca izin verirsen yapay zeka servislerine (Anthropic ve fal.ai, ABD) gönderilir. [[CONSENT]] Metnin tamamı: <a href="/consent">Yapay zeka için açık rıza metni</a>.</p>
<p>[[ANTHROPIC]] [[FAL]]</p>
<h2>Senkron ve yedek</h2><p>Duygu günlüğün (yazdığın metinler ve önerilen kombinler dahil), gardırop parçaların ve tercihlerin, tüm cihazlarında görünsün ve kaybolmasın diye hesabınla birlikte Cloudflare D1 veritabanında saklanır. Gardırop parçalarının küçültülmüş fotoğrafları, yalnızca senin açabildiğin gizli bir alanda (Cloudflare R2) durur. Hatırlatma ayarları yalnızca cihazında kalır.</p>
<p><b>Gerçekçi görseller:</b> [[IMAGES]] “Model üzerinde dene” ile kaydettiklerin de böyledir. Silinen yalnızca görsellerdir, kombinin kendisi kalır. Favorilerindekiler, sen favoriden çıkarana, kombini ya da hesabını silene kadar saklanır.</p>
<h2>Keşfet</h2><p>Keşfet, kullanıcıların kombinlerini paylaştığı <b>herkese açık</b> bir akıştır. Hiçbir kombin kendiliğinden paylaşılmaz; yalnızca “Keşfet'te paylaş”a basıp onayladığın kombin yayınlanır. Yayınlanan bilgiler şunlardır: model fotoğrafı ve parça görselleri, parça adları ve renkleri, kombinin adı, duygu etiketi ve oranları, stil, etkinlik, hava özeti (ör. “8°C, yağmurlu”), giyim bölümü ve tarih. Paylaşım varsayılan olarak anonimdir; adın yalnızca “Adımla paylaş”ı seçersen görünür.</p>
<p><b>Asla paylaşılmayanlar:</b> yazdığın duygu metni, “neden bu kombin” açıklaması, konumun, orijinal gardırop fotoğrafların ve kendi fotoğraflarından üretilen model görselleri (“Model üzerinde dene” dahil). Gardırop parçası içeren bir kombinde yalnızca parçanın temizlenmiş görseli yayınlanır.</p>
<p>Görseller yayınlanmadan önce uygunsuz ya da bozuk içerik için Anthropic'in Claude API'siyle kontrol edilir, fotoğraf bilgileri (EXIF) silinir ve Cloudflare R2'de saklanır. [[CHECK]] Beğenin, kaydetmen ve “bunu giyeceğim” demen paylaşan kişiye yalnızca toplam sayı olarak görünür. “Daha az göster”, bildirme ve engelleme tercihlerin kimseye gösterilmez.</p>
<p>Paylaşımını Profil &gt; Paylaşımlarım'dan istediğin an kaldırabilirsin; hesabını silersen bütün paylaşımların ve görselleri de silinir. Başkalarının kendi hesabına daha önce kaydettiği kopyalar onlarda kalabilir; bu kopyalarda adın yer almaz. Kurallara aykırı olduğu için kaldırdığımız paylaşımın görselleri silinir, kısa kaydı yeniden paylaşılmaması için hesabın açık olduğu sürece tutulur.</p>
<h2>Stil tercihlerin</h2><p>Kombin önerilerini sana göre kişiselleştirmek için stil tercihlerin (stil testinin sonucu ve seçtiğin stiller), giyim bölümü seçimin, kalıp ile dekolte ve etek boyu tercihin ve önerilmesini istemediğin renk ve parçalar hesabında saklanır ve öneri isterken sunucumuza gönderilir. Doğum tarihin, cinsiyetin, bedenin ya da vücut ölçülerin sorulmaz ve saklanmaz. Bu tercihleri Profil &gt; Stil bölümünden istediğin zaman değiştirebilirsin.</p>
<h2>İşlenen veriler</h2><p>Kombin önerisi için yazdığın metin, stil/kesim/etkinlik tercihlerin, tekrar önermemek için son 10 kombininin parça türleri, renkleri, hangi gardırop parçaları olduğu ve kaç gün önce giydiğin ve (izin verdiysen) sıcaklık ile hava tipi sunucumuza gönderilir. Premium Plus'ta gardırop parçalarının adı, türü ve rengi de gönderilir. Metin, yapay zekaya izin verdiysen öneriyi üretmek için Anthropic'in Claude API'si ile işlenir. İşlenirken kayıtlara (log) yazılmaz; yalnızca günlüğünün bir parçası olarak hesabında saklanır. Kötüye kullanımı önlemek ve kullanım sınırlarını uygulamak için hesap kimliğinle birlikte günlük ve aylık sayaçlar tutulur. [[IP]] [[TRIES]] [[COUNTERS]] [[BLOCKED]] [[REASON]]</p>
<h2>Davetler</h2><p>[[INVITES]]</p>
<h2>Bildirimler</h2><p>Bir kombini ya da görselini “Bildir” ile bildirdiğinde seçtiğin sebep, yazdığın not ve kombinin kısa özeti (başlık, duygu, parça adları, açıklama metni) hesabınla birlikte incelenmek üzere saklanır. Görselin kendisi saklanmaz. Bildirimler 90 gün sonra silinir.</p>
<h2>Hatırlatmalar</h2><p>Sabah hatırlatması ve haftalık özet bildirimleri yalnızca telefonunda planlanır; sunucumuz üzerinden geçmez.</p>
<h2>Premium özellikler</h2><p>Gerçekçi görsel oluşturduğunda kombin açıklaması (ve Premium Plus'ta seçtiğin gardırop fotoğrafları) görseli üretmek için fal.ai'ye gönderilir; görsel cihazına gelir ve yukarıda anlatıldığı gibi hesabında saklanır; sen Keşfet'te paylaşmadıkça başkası göremez. Gardıroba fotoğraf eklediğinde fotoğraf, türünü ve rengini belirlemek için Anthropic'in Claude API'siyle işlenir. Premium Plus'ta fotoğraf, beyaz fonda bir ürün fotoğrafına dönüştürülmek (ya da arka planı temizlenmek) için fal.ai'ye gönderilir; fotoğraftaki kişi (yüz, eller) sonuçtan çıkarılır ve Claude sonucu orijinal fotoğrafla karşılaştırarak kontrol eder. "Model üzerinde dene"de seçtiğin gardırop fotoğrafları, yapay zekayla üretilen bir mankenin üzerinde çizilmek üzere aynı servislere (fal.ai ve Claude) gönderilir; çıkan görsel, denemeyi kaydedersen hesabında saklanır. Bu servislerin fotoğrafı ne kadar tuttuğu yukarıda, “Yapay zeka izni” bölümünde yazar. Hesabında senkron için fotoğrafın küçültülmüş bir kopyası ile ürün fotoğrafı tutulur.</p>
<h2>Abonelikler ve ek paketler</h2><p>Ödemeler (abonelikler ve Premium Plus'taki tek seferlik ek ürün fotoğrafı paketleri) Apple App Store veya Google Play üzerinden yapılır; kart bilgilerin bize ulaşmaz. [[STORE]]</p>
<h2>Kullanım istatistikleri ve hata raporları</h2><p>Uygulamanın nasıl kullanıldığını anlamak için yalnızca olay adları (ör. “kombin oluşturuldu”) ve abonelik seviyesi günlük toplam sayılar olarak kaydedilir; kimlik, metin veya içerik kaydedilmez. Uygulama çökerse, teknik hata raporu (cihaz modeli, işletim sistemi, hata ayrıntısı) Sentry'e gönderilir; yazdığın metinler ve fotoğraflar bu rapora eklenmez. [[STATS]]</p>
<h2>Konum</h2><p>[[WEATHER]]</p>
<h2>Verilerini indirme</h2><p>[[EXPORT]] Şifrenin özeti ve oturum anahtarların güvenlik nedeniyle dosyaya konmaz.</p>
<h2>Silme</h2><p>Hesabını uygulamada Profil &gt; Hesap &gt; Hesabı sil ile silebilirsin. [[DELETE]] [[LEFT]] Ayrıca DATA_EMAIL adresine yazarak da silme talep edebilirsin.</p>
<h2>Çocuklar</h2><p>[[KIDS]] [[AGE]]</p>
<h2>Değişiklikler</h2><p>[[CHANGE]]</p>
<h2>İletişim</h2><p>Kişisel veri başvuruları: DATA_EMAIL<br>Genel destek: CONTACT_EMAIL</p>
<hr><div lang="en"><h1 id="en">Privacy Policy (English)</h1>
<p style="color:#5E5A53;font-size:14px">Last updated: [[UPDATED]]</p>
<p>You create an account to use Sensea. For the information required by Turkish law see the <a href="/kvkk#en">Privacy Notice (KVKK)</a>.</p>
<h2>Ask a friend</h2><p>[[VOTES]] Voters don't need an account; to stop repeated votes, a salted hash of the IP address is kept with a daily counter.</p>
<h2>Account</h2><p>Your account holds your email address, your name, (if you signed up with email) a scrypt hash of your password, and, if you signed in with Google or Apple, that account's ID. Your password itself is never stored. With Google or Apple sign-in, those companies share only your name and email address with us. Your session uses a random key stored on your device; the server keeps only a hash of it. Password reset codes are emailed to you through Resend. [[RECORD]] [[SEEN]]</p>
<h2>AI permission</h2><p>What you write, your preferences and your clothing photos are sent to AI services (Anthropic and fal.ai, USA) only if you allow it. [[CONSENT]] The full text: <a href="/consent#en">Explicit consent for AI</a>.</p>
<p>[[ANTHROPIC]] [[FAL]]</p>
<h2>Sync and backup</h2><p>Your mood journal (including the text you wrote and the suggested outfits), your wardrobe pieces and your preferences are stored with your account in a Cloudflare D1 database so they appear on all your devices and aren't lost. Small copies of your wardrobe photos are kept in a private area only you can open (Cloudflare R2). Reminder settings stay on your device only.</p>
<p><b>Realistic images:</b> [[IMAGES]] Saved “Try on a model” looks are kept the same way. Only the images are deleted; the outfit itself stays. Those of your favourites are kept until you take the outfit out of your favourites, or delete the outfit or your account.</p>
<h2>Discover</h2><p>Discover is a <b>public</b> feed where people share their outfits. Nothing is shared by itself; only an outfit you confirm with “Share in Discover” is published. What is published: the model photo and piece pictures, piece names and colours, the outfit's name, the feeling label and its shares, style, occasion, a weather summary (e.g. “8°C, rain”), clothing section and date. Sharing is anonymous by default; your name appears only if you choose “Share with my name”.</p>
<p><b>Never shared:</b> the text you write about how you feel, the “why this outfit” explanation, your location, your original wardrobe photos, and model images made from your own photos (including “Try on a model”). For an outfit with wardrobe pieces, only the cleaned picture of the piece is published.</p>
<p>Before publishing, pictures are checked for inappropriate or broken content with Anthropic's Claude API, photo metadata (EXIF) is removed, and they are stored in Cloudflare R2. [[CHECK]] Your likes, saves and “I'll wear this” are shown to the person who shared only as totals. “Show me less”, reports and blocks are never shown to anyone.</p>
<p>You can remove a share any time in Profile &gt; My shares; deleting your account deletes all your shares and their pictures. Copies other people saved to their own account earlier may stay with them; those copies don't carry your name. When we take down a share that breaks the rules its pictures are deleted, and a short record is kept while your account exists so it can't be shared again.</p>
<h2>Your style preferences</h2><p>To personalise outfit suggestions, your style preferences (the result of the style quiz and the styles you pick), the clothing section you choose, your preferred cut, neckline and skirt length, and the colours and pieces you never want suggested are stored in your account and sent to our server when you ask for an outfit. We never ask for or store your date of birth, gender, clothing size or body measurements. You can change these preferences any time under Profile &gt; Style.</p>
<h2>Data we process</h2><p>To create a recommendation, the text you write, your style/fit/occasion choices, the piece types and colours of your last 10 outfits, which wardrobe pieces they were and how many days ago you wore them (so they are not repeated) and (if you allow it) temperature and weather conditions are sent to our server. On Premium Plus the names, types and colours of your wardrobe pieces are sent too. If you allowed AI, the text is processed with Anthropic's Claude API to make the suggestion. Your text is not logged while it is processed; it is stored only as part of your journal in your account. To prevent abuse and enforce usage limits, daily and monthly counters are kept with your account identifier. [[IP]] [[TRIES]] [[COUNTERS]] [[BLOCKED]] [[REASON]]</p>
<h2>Invites</h2><p>[[INVITES]]</p>
<h2>Reports</h2><p>When you report an outfit or its photo, the reason you chose, your note and a short summary of the outfit (title, mood, piece names, description) are stored with your account for review. The image itself is not stored. Reports are deleted after 90 days.</p>
<h2>Reminders</h2><p>Morning reminders and weekly summary notifications are scheduled on your phone only and never pass through our server.</p>
<h2>Premium features</h2><p>When you create a realistic image, the outfit description (and, on Premium Plus, the wardrobe photos you choose) is sent to fal.ai to generate it; the image comes to your device and is kept with your account as described above; nobody else can see it unless you share it in Discover. When you add a wardrobe photo, it is processed with Anthropic's Claude API to detect its type and colour. On Premium Plus the photo is sent to fal.ai to turn it into a product shot on a white background (or to remove the background); any person in the photo (face, hands) is removed from the result, and Claude checks the result against your photo. With "Try on a model", the wardrobe photos you choose are sent to the same services (fal.ai and Claude) to draw them on an AI-generated model; the resulting image is kept with your account if you save the look. How long those services keep the photo is written above under “AI permission”. Your account keeps a small copy of the photo and the product shot for sync.</p>
<h2>Subscriptions and extra packs</h2><p>Payments (subscriptions and the one-time extra product photo packs on Premium Plus) are handled by the Apple App Store or Google Play; we never see your card details. [[STORE]]</p>
<h2>Usage statistics and crash reports</h2><p>To understand how the app is used, only event names (e.g. “outfit created”) and subscription tier are stored as daily totals; no identifiers, text or content are recorded. If the app crashes, a technical report (device model, OS, error details) is sent to Sentry; your text and photos are never included. [[STATS]]</p>
<h2>Location</h2><p>[[WEATHER]]</p>
<h2>Downloading your data</h2><p>[[EXPORT]] For security, the hash of your password and your session keys are not in the file.</p>
<h2>Deletion</h2><p>You can delete your account in the app: Profile &gt; Account &gt; Delete account. [[DELETE]] [[LEFT]] You can also request deletion by writing to DATA_EMAIL.</p>
<h2>Children</h2><p>[[KIDS]] [[AGE]]</p>
<h2>Changes</h2><p>[[CHANGE]]</p>
<h2>Contact</h2><p>Personal data requests: DATA_EMAIL<br>General support: CONTACT_EMAIL</p>
</div></main></body></html>""")


CONSENT = _fill("""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea açık rıza metni / Explicit consent</title>
<style>body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 20px;line-height:1.6;color:#141414;background:#F5F2ED}h1{font-size:28px}li{margin:8px 0}</style></head><body><main>
<h1>Yapay zeka için açık rıza metni</h1>
<p style="color:#5E5A53;font-size:14px">Son güncelleme: [[UPDATED]]</p>
<p>Sensea’nın kombin önerebilmesi ve görsel hazırlayabilmesi için aşağıdaki verilerimin yapay zekayla işlenmesine ve yurt dışındaki bu şirketlere aktarılmasına açık rıza veriyorum:</p><ul>
<li><b>Anthropic (Claude), ABD:</b> nasıl hissettiğime dair yazdığım metin, stil ve giyim tercihlerim, hava bilgisi, son kombinlerim, gardırobumdaki parçalar ve eklediğim kıyafet fotoğrafları, Keşfet’te paylaşmak istediğim görseller ile kombinin ve parçaların adı; adımla paylaşıyorsam adım.</li>
<li><b>fal.ai, ABD:</b> görseli hazırlanacak kombinin tarifi ve seçtiğim kıyafet fotoğrafları. Yazdığım his metni fal.ai’ye gönderilmez.</li>
</ul><p><b>Ne kadar saklanır:</b> [[ANTHROPIC]] [[FAL]]</p><p>Yazdıklarım ruh halime dair bilgi içerebilir. Rıza vermek zorunda değilim: vermezsem hesabımı açabilir, gardırobumu elle ekleyebilir ve yalnızca gardırobumdan, duygu yazmadan kombin oluşturabilirim (Premium Plus). Rızamı Profil &gt; Gizlilik’ten istediğim zaman geri alabilirim. Geri aldığımda yeni veri gönderilmez.</p>
<hr><div lang="en"><h1 id="en">Explicit consent for AI</h1>
<p style="color:#5E5A53;font-size:14px">Last updated: [[UPDATED]]</p>
<p>So that Sensea can suggest outfits and make images, I give my explicit consent to the data below being processed by AI and transferred to these companies abroad:</p><ul>
<li><b>Anthropic (Claude), USA:</b> the text I write about how I feel, my style and clothing preferences, the weather, my recent outfits, the pieces in my wardrobe and the clothing photos I add, the pictures I want to share in Discover with the names of the outfit and its pieces, and my name if I share with it.</li>
<li><b>fal.ai, USA:</b> the description of the outfit to be pictured and the clothing photos I choose. The text about how I feel is not sent to fal.ai.</li>
</ul><p><b>How long it is kept:</b> [[ANTHROPIC]] [[FAL]]</p><p>What I write may include information about my mood. I don’t have to consent: without it I can still create an account, add my wardrobe by hand and make outfits only from my own wardrobe, without writing how I feel (Premium Plus). I can withdraw my consent any time in Profile &gt; Privacy. After that, no new data is sent.</p>
</div></main></body></html>""")


DELETION = _fill("""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea hesap silme / Account deletion</title>
<style>body{font-family:system-ui,sans-serif;max-width:640px;margin:40px auto;padding:0 20px;line-height:1.6;color:#221a2b}h1{font-size:26px}</style></head><body><main>
<h1>Sensea hesabını silme</h1>
<p style="color:#5E5A53;font-size:14px">Son güncelleme: [[UPDATED]]</p>
<p><b>Uygulamadan:</b> Profil &gt; Hesap &gt; <b>Hesabı sil</b>. Hesabın ve hesabında saklanan her şey (duygu günlüğü, gardırop parçaları ve fotoğrafları, kombin görselleri, Keşfet paylaşımların ve görselleri, tercihler, oturumlar) silinir. [[DELETE]]</p>
<p><b>Uygulamaya giremiyorsan:</b> hesabına kayıtlı e-posta adresinden DATA_EMAIL adresine “Hesabımı sil” konulu bir e-posta gönder; hesabın 7 gün içinde silinir ve sana bilgi verilir.</p>
<p>[[LEFT]] [[IP]] [[COUNTERS]] [[BLOCKED]] Aktif bir aboneliğin varsa onu App Store ya da Google Play üzerinden ayrıca iptal etmelisin.</p>
<p>Apple ile giriş yaptıysan silerken Apple’ın onay penceresi bir kez daha açılır ve Sensea bağlantısı da kaldırılır. Bu yapılamazsa bağlantıyı iPhone’unda Ayarlar &gt; adın &gt; Apple ile Giriş Yap bölümünden Sensea’yı seçip kendin kaldırabilirsin.</p>
<hr><div lang="en"><h1 id="en">Deleting your Sensea account</h1>
<p style="color:#5E5A53;font-size:14px">Last updated: [[UPDATED]]</p>
<p><b>In the app:</b> Profile &gt; Account &gt; <b>Delete account</b>. Your account and everything stored in it (mood journal, wardrobe pieces and photos, outfit images, your Discover shares and their pictures, preferences, sessions) are deleted. [[DELETE]]</p>
<p><b>If you can't open the app:</b> email DATA_EMAIL from the address on your account with the subject “Delete my account”; it is deleted within 7 days and you are notified.</p>
<p>[[LEFT]] [[IP]] [[COUNTERS]] [[BLOCKED]] If you have an active subscription, cancel it separately in the App Store or Google Play.</p>
<p>If you signed in with Apple, Apple’s window opens once more while deleting, and the link to Sensea is removed too. If that can’t be done, remove it yourself on your iPhone in Settings &gt; your name &gt; Sign in with Apple by choosing Sensea.</p>
</div></main></body></html>""")


SUPPORT = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea destek / Support</title>
<style>body{font-family:system-ui,sans-serif;max-width:640px;margin:40px auto;padding:0 20px;line-height:1.6;color:#141414;background:#F5F2ED}h1{font-size:26px}h2{font-size:18px;margin-top:28px}a{color:#035F5C}</style></head><body><main>
<h1>Sensea destek</h1>
<p>Soru, sorun ve önerilerin için bize yaz: <a href="mailto:CONTACT_EMAIL">CONTACT_EMAIL</a>. Telefonunun modelini ve uygulamanın sürümünü eklersen daha hızlı yardımcı oluruz.</p>
<h2>Sık sorulanlar</h2>
<p><b>Aboneliğimi nasıl iptal ederim?</b> iPhone’da Ayarlar &gt; adın &gt; Abonelikler, Android’de Google Play &gt; Ödemeler ve abonelikler. Dönem sonuna kadar kullanmaya devam edersin.</p>
<p><b>Aboneliğim görünmüyor.</b> Satın aldığın hesapla giriş yap, ödeme ekranında “Satın alımları geri yükle”ye dokun.</p>
<p><b>Hesabımı nasıl silerim?</b> Profil &gt; Hesap &gt; Hesabı sil. Uygulamaya giremiyorsan: <a href="/account-deletion">hesap silme</a>.</p>
<p><b>Uygunsuz bir paylaşım gördüm.</b> Paylaşımın sağ üstündeki üç noktadan “Bildir” ya da “Kullanıcıyı engelle”yi seç.</p>
<p><a href="/terms">Kullanım Koşulları</a> · <a href="/privacy">Gizlilik Politikası</a></p>
<hr><div lang="en"><h1 id="en">Sensea support</h1>
<p>Write to us with questions, problems and ideas: <a href="mailto:CONTACT_EMAIL">CONTACT_EMAIL</a>. Your phone’s model and the app version help us answer faster.</p>
<h2>Common questions</h2>
<p><b>How do I cancel my subscription?</b> On iPhone: Settings &gt; your name &gt; Subscriptions. On Android: Google Play &gt; Payments and subscriptions. You keep your plan until the period ends.</p>
<p><b>I can’t see my subscription.</b> Sign in with the account you bought it with and tap “Restore purchases” on the subscription screen.</p>
<p><b>How do I delete my account?</b> Profile &gt; Account &gt; Delete account. If you can’t open the app: <a href="/account-deletion">account deletion</a>.</p>
<p><b>I saw something inappropriate.</b> Open the share, tap the three dots at the top right and choose “Report” or “Block this person”.</p>
<p><a href="/terms#en">Terms of Use</a> · <a href="/privacy#en">Privacy Policy</a></p>
</div></main></body></html>"""


TERMS = _fill("""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensea Kullanım Koşulları / Terms of Use</title>
<style>body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 20px;line-height:1.6;color:#221a2b}h1{font-size:28px}h2{font-size:18px;margin-top:28px}</style></head><body><main>
<h1>Sensea Kullanım Koşulları</h1>
<p style="color:#5E5A53;font-size:14px">Son güncelleme: [[UPDATED]]</p>
<p>Bu koşullar Sensea mobil uygulamasını ve web sürümünü (“Sensea”, “hizmet”) kullanımını düzenler. Hesap açarken “Kullanım Koşulları’nı kabul ediyorum” kutusunu işaretleyerek bu koşulları kabul edersin.</p>
<h2>1. Hizmetin tanımı</h2><p>Sensea, nasıl hissettiğini yazdığında bu hisse uygun bir renk paleti ve kombin önerileri sunan bir stil uygulamasıdır. İsteğe bağlı olarak kombinlerin yapay zekayla üretilmiş gerçekçi görsellerini oluşturabilir, bir duygu günlüğü ve dijital gardırop tutabilirsin.</p>
<p><b>Sensea bir sağlık uygulaması değildir.</b> Tıbbi, psikolojik ya da terapötik destek, teşhis veya tedavi sunmaz ve bunların yerine geçmez. Kendini kötü hissediyorsan ya da desteğe ihtiyacın varsa bir sağlık profesyoneline başvur; acil bir durumda 112'yi ara.</p>
<h2>2. Hesap</h2><p>Hizmeti kullanmak için bir hesap oluşturman gerekir. [[AGE]] Verdiğin bilgilerin doğru olmasından ve şifrenin güvenliğinden sen sorumlusun. Hesabını istediğin zaman uygulamada Profil &gt; Hesap &gt; Hesabı sil ile silebilirsin. Verilerinin nasıl işlendiği <a href="/privacy">Gizlilik Politikası</a> ve <a href="/kvkk">KVKK Aydınlatma Metni</a>'nde anlatılır.</p>
<h2>3. Abonelik ve otomatik yenileme</h2><ul>
<li>Sensea'nın ücretli planları (Premium ve Premium Plus) aylık ya da yıllık aboneliklerdir. Yıllık abonelikte bir yılın ücreti baştan alınır; aylık haklar yine her ay yenilenir, kullanılmayanlar sonraki aya geçmez. Güncel fiyat, satın almadan önce uygulamada ve mağaza ekranında gösterilir.</li>
<li>Ödeme, satın alma onayıyla birlikte Google Play veya Apple App Store hesabından alınır. Kart bilgilerin bize ulaşmaz.</li>
<li>Ücretsiz deneme sunuluyorsa süresi ve sonraki fiyat, başlatmadan önce ekranda yazar. Mağaza başlarken bir ödeme yöntemi ister; deneme boyunca ücret alınmaz. Deneme bitmeden en az 24 saat önce iptal etmezsen abonelik kendiliğinden ücretli olarak başlar ve ilk ayın ücreti alınır.</li>
<li>Mevcut dönem bitmeden en az 24 saat önce iptal etmezsen aylık abonelik her ay, yıllık abonelik her yıl aynı fiyattan <b>otomatik olarak yenilenir</b>.</li>
<li>Dönem bitmeden plan değiştirirsen mağaza kullanmadığın günlerin ücretini hesaba katar. O günlerin haklarından önceden kullandıkların, yeni planın ilk ayından düşülür.</li>
<li>Aboneliğini istediğin zaman <b>mağaza hesabının abonelik ayarlarından</b> yönetebilir veya iptal edebilirsin (Google Play: Profil &gt; Ödemeler ve abonelikler; iPhone: Ayarlar &gt; adın &gt; Abonelikler). İptal, içinde bulunulan dönemin sonunda geçerli olur; o döneme kadar ücretli özellikleri kullanmaya devam edersin.</li>
<li>Uygulamayı silmek veya Sensea hesabını kapatmak aboneliği iptal etmez; aboneliği mağazadan ayrıca iptal etmelisin.</li>
<li>İade talepleri ilgili mağazanın (Google Play, Apple) iade kurallarına göre mağaza üzerinden değerlendirilir.</li>
<li>Fiyat değişiklikleri mağazanın kurallarına uygun şekilde önceden bildirilir.</li>
</ul>
<h2>4. Ücretsiz plan ve kullanım sınırları</h2><p>Ücretsiz planda günde sınırlı sayıda kombin önerisi ve haftada sınırlı sayıda gerçekçi görsel hakkın vardır. Ücretli planlarda da makul kullanım için günlük ve aylık sınırlar bulunur; güncel sınırlar uygulamada gösterilir. Hizmeti korumak için ağ başına hesap açma ve görsel sınırları uygulanabilir; yoğunluk durumunda ücretsiz görsel üretimi geçici olarak durdurulabilir. [[RULES]]</p>
<h2>5. Yapay zeka içeriği</h2><p>Kombin önerileri, açıklamalar ve görseller yapay zeka (Anthropic Claude ve görsel üretim modelleri) tarafından otomatik olarak üretilir. Bu içerikler <b>hatalı, eksik veya beklediğinden farklı olabilir</b>; örneğin bir görselde parça yanlış çizilebilir. Öneriler yalnızca <b>tavsiye niteliğindedir</b>; ne giyeceğine sen karar verirsin. Uygunsuz ya da hatalı bir içerik görürsen kombin ekranındaki “Bildir” seçeneğiyle bize iletebilirsin. [[CONSENT]] Gerçekçi görsel gibi yapay zeka isteyen diğer özellikler de bu izin olmadan çalışmaz. Üretilen görselleri kişisel amaçla kullanabilir ve paylaşabilirsin; görsellerde yer alan modeller gerçek kişiler değildir.</p>
<h2>6. Kabul edilemez kullanım</h2><p>Sensea'yı kullanırken şunları yapmamayı kabul edersin:</p><ul>
<li>Yasalara aykırı, nefret söylemi, taciz, şiddet veya cinsel içerik üretmeye çalışmak,</li>
<li>Başkalarına ait fotoğrafları izinsiz yüklemek ya da başkalarının haklarını ihlal etmek,</li>
<li>Botlar, betikler veya çok sayıda hesapla hizmeti otomatik kullanmak, sınırları aşmaya çalışmak,</li>
<li>Hizmetin güvenliğini test etmek, aşmaya veya bozmaya çalışmak, tersine mühendislik yapmak,</li>
<li>Hizmeti ya da ürettiği içeriği, izin almadan ticari amaçla yeniden satmak.</li>
</ul>
<h2>7. Keşfet kuralları</h2><p>Keşfet'te paylaştığın kombinler Sensea kullanan herkese açıktır. Uygunsuz içeriğe ve başkalarını rahatsız eden davranışlara hoşgörümüz yoktur. Paylaşırken şunları kabul edersin:</p><ul>
<li>Çıplaklık, cinsel içerik, şiddet, nefret söylemi, taciz, yasa dışı içerik ve spam paylaşılamaz.</li>
<li>Gerçek kişilerin fotoğrafları ve kendi fotoğrafından üretilen model görselleri paylaşılamaz.</li>
<li>Adında ya da paylaşımında reklam, bağlantı veya iletişim bilgisi yer alamaz; başkasının adını kullanamazsın. Uygunsuz bir ad başkalarına gösterilmez; paylaşımların anonim görünür.</li>
<li>Görseller yayınlanmadan önce otomatik olarak kontrol edilir; uygun olmayan paylaşım reddedilebilir.</li>
<li>Her paylaşımı “Bildir” ile bize iletebilir, paylaşan kullanıcıyı engelleyebilirsin; anonim paylaşan birini engellediğinde yalnızca anonim paylaşımları gizlenir, böylece kim olduğu belli olmaz. Birden çok kişinin bildirdiği paylaşım, biz inceleyene kadar gizlenir. Bildirimleri 24 saat içinde incelemeye çalışırız.</li>
<li>Kurallara aykırı paylaşımları önceden haber vermeden kaldırabilir, paylaşan kişinin Keşfet'te paylaşımını ya da hesabını kapatabiliriz.</li>
<li>Kendi paylaşımını istediğin an Profil &gt; Paylaşımlarım'dan kaldırabilirsin. Paylaştığın kombinin Keşfet'te gösterilmesine ve diğer kullanıcıların onu kendi kombinlerine kaydetmesine izin vermiş olursun; bu izin paylaşımı kaldırdığında sona erer, daha önce kaydedilmiş kopyalar kaydeden kişide kalabilir.</li>
</ul>
<h2>8. Hesap engelleme ve sonlandırma</h2><p>Bu koşulların ihlali, kötüye kullanım, otomatik (bot) kullanım veya hizmetin ve diğer kullanıcıların güvenliğini tehdit eden durumlarda hesabını geçici ya da kalıcı olarak engelleyebilir veya kapatabiliriz. Engellenen bir hesabın mağaza aboneliği varsa iptal ve iade işlemleri ilgili mağaza üzerinden yapılır.</p>
<p>Hesabın engellenirse giriş yapamazsın, paylaşımların görünmez ve yeni hesap açamazsın. Yalnızca başkasıyla aynı internet ağını kullandığın için hesabın engellenmez. İtirazını CONTACT_EMAIL adresine, verilerinin silinmesi isteğini DATA_EMAIL adresine yazabilirsin.</p>
<h2>9. Sorumluluğun sınırı</h2><p>Hizmet “olduğu gibi” sunulur. Hizmetin kesintisiz veya hatasız çalışacağını, önerilerin ya da görsellerin her zaman doğru veya beğenine uygun olacağını garanti etmeyiz. Yürürlükteki mevzuatın izin verdiği ölçüde, Sensea'nın kullanımından doğan dolaylı zararlardan sorumlu değiliz; doğrudan zararlardaki sorumluluğumuz, son 12 ayda bize ödediğin abonelik bedeliyle sınırlıdır. Tüketici olarak kanundan doğan hakların saklıdır.</p>
<h2>10. Değişiklikler</h2><p>Bu koşulları zaman zaman güncelleyebiliriz. [[CHANGE]]</p>
<h2>11. Uygulanacak hukuk</h2><p>Bu koşullar Türkiye Cumhuriyeti hukukuna tabidir.</p>
<h2>12. İletişim</h2><p>Soruların ve talepler için: CONTACT_EMAIL</p>
<hr><div lang="en"><h1 id="en">Sensea Terms of Use (English)</h1>
<p style="color:#5E5A53;font-size:14px">Last updated: [[UPDATED]]</p>
<p>These terms govern your use of the Sensea app and website. You accept them by ticking “I accept the Terms of Use” when you create an account.</p>
<h2>1. The service</h2><p>Sensea is a style app: you write how you feel and it suggests a colour palette and outfits that match the mood. You can optionally create AI-generated realistic images of outfits and keep a mood journal and a digital wardrobe.</p>
<p><b>Sensea is not a health app.</b> It does not provide medical, psychological or therapeutic support, diagnosis or treatment, and it is no substitute for them. If you are struggling, please talk to a health professional; in an emergency call your local emergency number.</p>
<h2>2. Account</h2><p>You need an account to use the service. [[AGE]] You are responsible for the accuracy of your details and for keeping your password safe. You can delete your account at any time in Profile &gt; Account &gt; Delete account. See the <a href="/privacy#en">Privacy Policy</a> and the <a href="/kvkk#en">Privacy Notice (KVKK)</a> for how your data is handled.</p>
<h2>3. Subscriptions and auto-renewal</h2><ul>
<li>Sensea's paid plans (Premium and Premium Plus) are monthly or yearly subscriptions. A yearly one is charged for the whole year at the start; its monthly limits still start anew each month, and what is left unused doesn't carry over. The current price is shown in the app and on the store sheet before you buy.</li>
<li>Payment is charged to your Google Play or Apple App Store account when you confirm the purchase. We never see your card details.</li>
<li>If a free trial is offered, its length and the price after it are shown before you start. The store asks for a payment method at the start; nothing is charged during the trial. Unless you cancel at least 24 hours before the trial ends, the paid subscription starts automatically and the first month is charged.</li>
<li>Subscriptions <b>renew automatically</b> at the same price, a monthly one every month and a yearly one every year, unless cancelled at least 24 hours before the end of the current period.</li>
<li>If you change plans before the period ends, the store takes your unused days into account. Limits of those days that you had already used are taken off the first month of the new plan.</li>
<li>You can manage or cancel your subscription at any time <b>in your store account's subscription settings</b>. Cancellation takes effect at the end of the current period; you keep paid features until then.</li>
<li>Deleting the app or your Sensea account does not cancel the subscription; cancel it in the store as well.</li>
<li>Refunds are handled by the store (Google Play, Apple) under its own refund rules.</li>
<li>Price changes are announced in advance under the store's rules.</li>
</ul>
<h2>4. Free plan and usage limits</h2><p>The free plan includes a limited number of outfit suggestions per day and realistic images per week. Paid plans also have daily and monthly fair-use limits, shown in the app. To protect the service, sign-up and image limits per network may apply, and free image generation may be paused temporarily under heavy load. [[RULES]]</p>
<h2>5. AI-generated content</h2><p>Suggestions, descriptions and images are generated automatically by AI (Anthropic Claude and image models). They <b>may be wrong, incomplete or not what you expected</b>. Suggestions are <b>for guidance only</b>; you decide what to wear. If you see inappropriate or broken content, use “Report” on the outfit screen. [[CONSENT]] Other features that need AI, such as realistic images, don't work without it either. You may use and share generated images for personal purposes; the models in them are not real people.</p>
<h2>6. Unacceptable use</h2><p>You agree not to: try to generate unlawful, hateful, harassing, violent or sexual content; upload other people's photos without permission or infringe others' rights; use bots, scripts or many accounts to use the service automatically or get around limits; probe, bypass or disrupt the service's security or reverse-engineer it; resell the service or its output commercially without permission.</p>
<h2>7. Discover rules</h2><p>Outfits you share in Discover are public to everyone using Sensea. There is no tolerance for objectionable content or abusive behaviour. By sharing you agree that:</p><ul>
<li>Nudity, sexual content, violence, hate speech, harassment, illegal content and spam are not allowed.</li>
<li>Photos of real people, and model images made from your own photos, can't be shared.</li>
<li>Your name and share may not contain advertising, links or contact details, and you may not use someone else's name. An unsuitable name isn't shown to others; your shares appear without it.</li>
<li>Pictures are checked automatically before they are published, and an unsuitable share may be refused.</li>
<li>You can report any share with “Report” and block the person who shared it. Blocking someone who shares anonymously hides only their anonymous shares, so it does not reveal who they are. A share reported by several people is hidden until we have looked at it. We aim to review reports within 24 hours.</li>
<li>We may remove shares that break these rules without notice, and turn off sharing for the person or close their account.</li>
<li>You can remove your own share any time in Profile &gt; My shares. By sharing you allow the outfit to be shown in Discover and saved by other users to their own outfits; this ends when you remove the share, though copies saved earlier may stay with the people who saved them.</li>
</ul>
<h2>8. Blocking and termination</h2><p>We may suspend or close accounts that break these terms, abuse the service, use it automatically, or threaten the safety of the service or other users.</p>
<p>If your account is blocked, you can't sign in, your shares are not shown and you can't open a new account. Your account is never blocked only because you use the same network as someone else. You can appeal at CONTACT_EMAIL and ask for your data to be deleted at DATA_EMAIL.</p>
<h2>9. Limitation of liability</h2><p>The service is provided “as is”. We do not guarantee that it will be uninterrupted or error-free, or that suggestions and images will always be accurate or to your taste. To the extent permitted by law, we are not liable for indirect damages, and our liability for direct damages is limited to the subscription fees you paid us in the last 12 months. Your statutory consumer rights are not affected.</p>
<h2>10. Changes</h2><p>We may update these terms from time to time. [[CHANGE]]</p>
<h2>11. Governing law</h2><p>These terms are governed by the laws of the Republic of Türkiye.</p>
<h2>12. Contact</h2><p>CONTACT_EMAIL</p>
</div></main></body></html>""")
