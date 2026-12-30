"""Which names others may see: swear words, addresses and official-looking names never, real names always."""
import pytest

from app import names

REAL = """
Alimert|Ayşe|Fatma Nur|Işıl|IŞIL|İnci|Çağrı|Gökçe Şahin|Ümit Öztürk|Yağmur|Sıla|Sıddık|SIDDIK|Sıtkı|Şıh Ahmet|Emine|Amine|Amina|AMİNA|AMINA|Amin|Yasemin
Özgür Kunt|Kadir Götürk|Dilara Piçak|Ali Peker|Sibel Can|Orçun|Oruç|Kahraman|Kancı|Yarkın|Yaren Ak|Taşkın|Resmiye|Resmi|Satılmış|Dursun|İbrahim Halil
Mehmet Ali Birand|A. S. Kaya|M. K. Atatürk|Ş. Nur|O. Pamuk|J.R.R. Tolkien|Ali-Can|Mehmet.Can|Ebubekir|Cumali|Cuma|Cumhur|Sefa|Seda|Nazi|Nazlı|Anıl|Penbe
Destan|Desteği|Müdür|Sistine|Öykü Karayel|Ahmet 1905|Can99|Elif2004|Zeynep K.|Göktuğ|Gothe|Göte Borg
Assad|Cassandra|Cassie|Dick Van Dyke|Dickson|Hancock|Alcock|Cockburn|Sussex|Essex|Lipschitz|Mario Götze|Sikandar|Hyun-sik|Yong Sik Kim|Jung Sik
Matsushita|Takeshita|Fuchs|Phuc Nguyen|Shital|Titus|Analia|Peniston|Joe Root|Sean|Sensi|Sena|Adam|Adamin|Admir|Supphi|Moderna|María José|François|Björk
Владимир|Сергей|Σοφία|محمد|明美|지민|Nguyễn Thị|O'Connor|D'Angelo|Jean-Luc|St. John|Ann-Marie|Kiki|Bitzer|Whorley|Rapee|Ashit|Dikshit|Shitij
""".replace("\n", "|").split("|")

BAD = """
orospu|Orospu Çocuğu|OROSPU|siktir|Siktir Git|SİKTİR|sıktır|sik|Sik Kafalı|amcık|Amına Koyayım|amına koyim|AMK|yarrak|yarak|göt|götveren|göt veren|piç|Piç Kurusu
ibne|pezevenk|kahpe|şerefsiz|Şerefsiz Ali|yavşak|gerizekalı|geri zekalı|salak|fahişe|hassiktir|ananı sikeyim
fuck|Fuck You|motherfucker|shit|bitch|cunt|whore|asshole|nigger|faggot|pussy|porn|sexy|hitler
s1ktir|s!ktir|0r0spu|or0spu|f*ck|f**k|sh1t|b!tch|a$$hole|@mk|4mk|p1ç|or.ospu|o.r.o.s.p.u|o r o s p u|s i k|s.i.k|si ktir|s-i-k-t-i-r|siiiktir|orospuuu
fuuuck|f u c k|fu ck you|ｆｕｃｋ|fu\u200bck|оrоspu|sіktir|s_i_k_t_i_r|f.u.c.k
Sensea|Sensea Destek|sensea official|S e n s e a|S3nsea|SenseaTR|TeamSensea|admin|Admin|ADMİN|adm1n|a d m i n|Administrator|moderatör|Destek|Destek Ekibi|canlı destek|Müşteri Hizmetleri|support|Yönetici|Sistem
https://x.y|www.kazan|kazan.com|kazan . com|kazan nokta com|bit.ly|t.me|ali@ornek.com|@ali.can|0532 123 45 67|+90 (532) 123-45-67|05321234567|ig @ali
""".replace("\n", "|").split("|")


@pytest.mark.parametrize("name", [n for n in REAL if n])
def test_a_real_name_is_never_refused(name):
    assert names.ok(name)


@pytest.mark.parametrize("name", [n for n in BAD if n])
def test_an_unsuitable_name_is_refused(name):
    assert not names.ok(name)


def test_what_others_see():
    assert names.shown({"name": "  Ece   Nur "}) == "Ece Nur"
    assert names.shown({"name": "Ece", "name_hidden": 1}) == ""
    assert names.shown({"name": "orospu"}) == "" and names.shown({"name": None}) == ""
    assert names.refusal({"name": "Ece"}) is None
    assert names.refusal({"name": " "}) == (422, "NAME_MISSING")
    assert names.refusal({"name": "admin"}) == (422, "NAME_NOT_ALLOWED")
    assert names.refusal({"name": "Ece", "name_hidden": 1}) == (403, "NAME_HIDDEN")
