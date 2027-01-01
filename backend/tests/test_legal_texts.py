"""The public texts, the app's privacy page and the store text say the same things, and what they say matches the code."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import accounts, blocks, consent, images, invites, legal, look_photos, retention

ROOT = Path(__file__).resolve().parents[2]
MOBILE = ROOT / "mobile"
client = TestClient(app)
PATHS = ("/kvkk", "/privacy", "/terms", "/consent", "/account-deletion")  # /support is only an address and answers

# Which sentence must stand in which text. Terms and the deletion page only repeat what belongs to them.
EVERYTHING = set(legal.SAID["tr"])
DEVICE = {"DEVICE", "TRACE", "INVITE"}  # on the pages only while the server takes device IDs, then instead of the _PLAIN ones
RULES = {"RULES"}  # of the invites: they belong to the terms
CARRIES = {
    "/kvkk": EVERYTHING - {"CHANGE"} - DEVICE - RULES,
    "/privacy": EVERYTHING - DEVICE - RULES,
    "/terms": {"CONSENT", "AGE", "CHANGE"} | RULES,
    "/consent": {"ANTHROPIC", "FAL"},
    "/account-deletion": {"DELETE", "LEFT", "IP", "COUNTERS", "TRACE_PLAIN", "INVITE_PLAIN"},
    "app": EVERYTHING - RULES,
    "store": EVERYTHING - {"CHANGE"} - RULES,
}


def plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html).replace("&gt;", ">").replace("&amp;", "&"))


def texts() -> dict[tuple[str, str], str]:
    out = {}
    for path in PATHS:
        html = client.get(path).text
        assert html.count("<hr>") == 1, path
        out[path, "tr"], out[path, "en"] = map(plain, html.split("<hr>"))
    screen = (MOBILE / "src/components/PrivacyContent.tsx").read_text()
    out["app", "tr"], out["app", "en"] = screen.split("  en: {\n", 1)
    out["store", "tr"] = (MOBILE / "store/listing.md").read_text()
    return out


@pytest.mark.parametrize("where,lang", [(w, la) for w in CARRIES for la in ("tr", "en") if (w, la) != ("store", "en")])
def test_every_text_says_the_same(where, lang):
    text = texts()[where, lang]
    missing = [k for k in sorted(CARRIES[where]) if legal.SAID[lang][k] not in text]
    assert not missing, f"{where} ({lang}) lacks {missing}"


def test_both_languages_have_the_same_sentences():
    assert set(legal.SAID["tr"]) == set(legal.SAID["en"])
    for path in PATHS:
        html = client.get(path).text
        assert "[[" not in html and 'id="en"' in html, path


def test_the_english_notice_has_every_section_of_the_turkish_one():
    for path in ("/kvkk", "/terms"):
        tr, en = client.get(path).text.split("<hr>")
        assert re.findall(r"<h2>(\d+)\.", tr) == re.findall(r"<h2>(\d+)\.", en), path


# Said before and not true (or not provable): must not come back anywhere.
WRONG = [
    r"gemini", r"servislerde saklanmaz", r"not stored by those services", r"rıza vermeden hesap oluşturulamaz",
    r"hesabını silerek geri", r"geri çevrilemez", r"geri döndürülemez", r"irreversibl",
    r"görsel doğrudan telefonuna gelir", r"yalnızca telefonunda kalır\. ?gerçekçi", r"straight to your phone",
    r"\b13 ya", r"(least|under) 13", r"verdiysen? yaş aralığı", r"age range if", r"yaşına uygun", r"kendin seçersin", r"kendim seçerek", r"feeling (yourself|myself)", r"suit your age",
    r"anında ve kalıcı", r"immediately and permanently", r"kullanmaya devam etmen", r"open-meteo", r"yapay zekâ", r"sınırsız", r"unlimited",
]


@pytest.mark.parametrize("phrase", WRONG)
def test_wrong_claims_are_gone(phrase):
    for where, text in texts().items():
        assert not re.search(phrase, text, re.I), where


@pytest.mark.parametrize("lang", ["tr", "en"])
def test_the_numbers_are_the_ones_in_the_code(lang):
    said = legal.SAID[lang]
    assert str(consent.MIN_AGE) in said["AGE"] and str(consent.MIN_AGE) in said["KIDS"] and consent.MIN_AGE == 15
    assert images.FAL_UPLOAD_KEEP_S == 3600 and ("bir saat" if lang == "tr" else "one hour") in said["FAL"]
    assert images.FAL_PRIVATE["X-Fal-Store-IO"] == "0"
    assert look_photos.KEEP_S == 7 * 86400 and ("bir hafta" if lang == "tr" else "about a week") in said["IMAGES"]
    log, trace = (retention.said(d, lang) for d in (retention.SECURITY_LOG_DAYS, retention.BLOCK_TRACE_DAYS))
    assert log in said["IP"] and log in said["DEVICE"] and trace in said["TRACE"] and trace in said["TRACE_PLAIN"]
    invited = retention.said(retention.INVITE_TRACE_DAYS, lang)
    assert retention.INVITE_TRACE_DAYS == 90 and invited in said["INVITE"] and invited in said["INVITE_PLAIN"]
    for n in (invites.IMAGE_INVITES, invites.IMAGES, *invites.GOALS.values()):
        assert re.search(rf"\b{n}\b", said["RULES"]), n
    assert (invites.IMAGES, invites.IMAGE_INVITES, invites.MONTH_DAYS, invites.GOALS) == (2, 10, 30, {"premium": 3, "plus": 10})
    assert accounts.REPORT_DAYS == 90 and accounts.SHARE_DAYS == 30
    for path in ("/kvkk", "/privacy"):
        assert "90" in texts()[path, lang] and "30" in texts()[path, lang], path


def test_the_device_is_mentioned_exactly_while_it_is_taken(monkeypatch):
    for on in (False, True):
        monkeypatch.setattr(blocks, "KEY", "k")
        monkeypatch.setattr(blocks, "DEVICE", on)
        for path in ("/kvkk", "/privacy", "/account-deletion"):
            for lang in ("tr", "en"):
                said, text = legal.SAID[lang], plain(client.get(path).text)
                assert [said[k] in text for k in ("DEVICE", "TRACE", "INVITE", "TRACE_PLAIN", "INVITE_PLAIN")] == [on, on, on, not on, not on], (path, lang, on)


def test_periods_are_said_the_way_people_say_them():
    assert [retention.said(d, "tr") for d in (30, 90, 365, 730)] == ["30 gün", "90 gün", "1 yıl", "2 yıl"]
    assert [retention.said(d, "en") for d in (30, 365, 730)] == ["30 days", "1 year", "2 years"]


def test_app_and_server_ask_for_the_same_versions():
    ts = (MOBILE / "src/lib/consent.ts").read_text()
    assert f"TEXTS_VERSION = '{consent.TEXTS_VERSION}'" in ts and f"AI_VERSION = '{consent.AI_VERSION}'" in ts


def test_the_app_names_the_same_companies_and_the_same_address():
    screen = (MOBILE / "src/components/PrivacyContent.tsx").read_text()
    assert f"DATA_CONTACT = '{legal.DATA_EMAIL}'" in screen
    for (where, lang), text in texts().items():
        if where in ("/kvkk", "/privacy", "app", "store", "/consent"):
            assert "Anthropic" in text and "fal.ai" in text, (where, lang)
        if where in ("/kvkk", "/privacy", "app", "store"):
            for company in ("Cloudflare", "RevenueCat", "Sentry", "Apple Weather"):
                assert company in text, (where, lang, company)


def test_the_consent_page_is_what_was_approved():
    text = texts()
    assert "Yazdığım his metni fal.ai’ye gönderilmez." in text["/consent", "tr"]
    for lang, words in (("tr", ("kombinin ve parçaların adı", "adımla paylaşıyorsam adım")), ("en", ("the names of the outfit and its pieces", "my name if I share with it"))):
        assert all(w in text["/consent", lang] for w in words) and "yaş" not in text["/consent", lang].replace("yaşı", "")
    assert "The text about how I feel is not sent to fal.ai." in text["/consent", "en"]


def test_the_vote_page_asks_no_other_company_for_anything():
    from app import admin
    page = admin.share_page(None, "https://sensea.style")
    assert "googleapis" not in page and "gstatic" not in page
    for name in ("geist-latin", "geist-latin-ext"):
        assert f"/fonts/{name}.woff2" in page
        r = client.get(f"/fonts/{name}.woff2")
        assert r.status_code == 200 and r.content[:4] == b"wOF2" and r.headers["content-type"] == "font/woff2"
    assert client.get("/fonts/main.woff2").status_code == 422


def test_legal_pages_show_updated_date_and_subscription_terms_match():
    for path in PATHS:
        tr, en = client.get(path).text.split("<hr>")
        assert f"Son güncelleme: {legal.UPDATED['tr']}" in tr, path
        assert f"Last updated: {legal.UPDATED['en']}" in en, path
    tr_terms, en_terms = client.get("/terms").text.split("<hr>")
    tr_sec3 = tr_terms.split("<h2>3.")[1].split("<h2>4.")[0]
    en_sec3 = en_terms.split("<h2>3.")[1].split("<h2>4.")[0]
    assert tr_sec3.count("<li>") == en_sec3.count("<li>") == 9
    assert "Ücretsiz deneme" in tr_sec3 and "free trial" in en_sec3.lower()
    assert "yıllık abonelik her yıl" in tr_sec3 and "a yearly one every year" in en_sec3
    assert "Fiyat değişiklikleri" in tr_sec3 and "Price changes" in en_sec3

