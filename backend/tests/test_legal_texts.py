"""The public texts, the app's privacy page and the store text say the same things, and what they say matches the code."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import accounts, blocks, consent, entitlements, images, invites, legal, look_photos, points, points_rules, retention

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
    said = legal.SAID[lang]
    if where == "store":  # the store texts are written for the launch, with points on
        said = {**said, **legal.POINTS_SAID[lang]}
        assert said["POINTS"] in text and said["GIFTS"] in text
    missing = [k for k in sorted(CARRIES[where]) if said[k] not in text]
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



# ---------------------------------------------------------------- with points switched on
def with_points(monkeypatch) -> dict[tuple[str, str], str]:
    async def on(q, fresh=False):
        return points.Config(on=True)
    monkeypatch.setattr(points, "config", on)
    return texts()


def test_the_pages_tell_about_points_only_while_they_are_on(monkeypatch):
    off, on = texts(), with_points(monkeypatch)
    for lang, word in (("tr", r"\bpuan(?!lar.nı 7)"), ("en", r"\bpoints?\b")):
        for path in PATHS:
            assert not re.search(word, off[path, lang], re.I), (path, lang)
        for path in ("/kvkk", "/privacy", "/terms", "/account-deletion"):
            assert re.search(word, on[path, lang], re.I), (path, lang)
        said, new = legal.SAID[lang], legal.POINTS_SAID[lang]
        for path in ("/kvkk", "/privacy"):
            assert new["POINTS"] in on[path, lang] and new["GIFTS"] in on[path, lang] and new["LEFT"] in on[path, lang], (path, lang)
        for path in PATHS:
            for key in ("CONSENT", "LEFT", "RULES"):
                assert (said[key] in off[path, lang]) == (new[key] in on[path, lang]), (path, lang, key)
                assert said[key] not in on[path, lang], (path, lang, key)
            # nothing is for Plus alone any more, except in the list of plans and prices
            left = re.sub(r"\(Premium (ve|and) Premium Plus\)", "", on[path, lang])
            assert "Premium Plus" not in left, (path, lang, left[max(0, left.find("Premium Plus") - 80):][:160])
            assert not any(re.search(w, on[path, lang], re.I) for w in WRONG), (path, lang)


def test_every_replacement_finds_its_sentence():
    pages = "".join((legal.KVKK, legal.PRIVACY, legal.TERMS, legal.CONSENT, legal.DELETION))
    assert not [old for old, _ in legal.WITH_POINTS if old not in pages]


def test_the_rules_of_points_are_the_ones_in_the_code(monkeypatch):
    on = with_points(monkeypatch)
    for lang, (section, end) in (("tr", ("Puanlar 1 puanla", "5. Yapay")), ("en", ("Points 1 point", "5. AI"))):
        words = on["/terms", lang].split(section, 1)[1].split(end)[0]
        for n in (points_rules.STUDIO, points_rules.GIFT_CAP, points.REDRAWS_MONTH):
            assert re.search(rf"\b{n}\b", words), (lang, n)
        assert str(retention.GIFT_TRACE_DAYS) in legal.POINTS_SAID[lang]["GIFTS"]
        for n in (points_rules.INVITE, invites.IMAGE_INVITES, invites.NEW_GOALS["premium10"][1]):
            assert re.search(rf"\b{n}\b", legal.POINTS_SAID[lang]["RULES"]), (lang, n)
    assert (points_rules.STUDIO, points_rules.GIFT_CAP, points.REDRAWS_MONTH, retention.GIFT_TRACE_DAYS) == (3, 10, 3, 90)


@pytest.mark.parametrize("lang", ["tr", "en"])
def test_the_app_replaces_the_same_sentences(lang):
    tr, en = (MOBILE / "src/components/PrivacyContent.tsx").read_text().split("  en: {\n", 1)
    text = {"tr": tr, "en": en}[lang]
    pairs = re.findall(r"^      \['(.+?)', '(.+)'\],$", text.split("    points: [")[1].split("\n    ],")[0], re.M)
    assert len(pairs) == 5
    blocks_ = text.split("    blocks: [")[1]
    assert all(blocks_.count(old) == 1 for old, _ in pairs)
    for old, new in pairs:
        blocks_ = blocks_.replace(old, new)
    assert all(legal.POINTS_SAID[lang][k] in blocks_ for k in ("CONSENT", "LEFT", "POINTS", "GIFTS")) and "Premium Plus" not in blocks_


def test_what_the_plans_promise_with_points_is_what_the_server_gives():
    words = (MOBILE / "src/lib/i18n.ts").read_text()
    store = (MOBILE / "store/listing.md").read_text()
    free = entitlements.NEW_LIMITS["free"]
    for plan in ("premium", "plus"):
        mine = entitlements.NEW_LIMITS[plan]
        lists = re.findall(rf"  {plan}Points: \[(.*?)\n  \],", words, re.S)
        assert len(lists) == 2
        name = "Sensea Premium Plus (" if plan == "plus" else "Sensea Premium ("
        lists += [part.split("\n\n")[0] for part in store.split(name)[1:]]
        assert len(lists) == 4
        for text in lists:
            for key in ("recommend_day", "render_month", "pieces", "product_month"):
                assert re.search(rf"\b{mine[key]}\b", text), (plan, key, text)
    for line in (x for x in store.splitlines() if "Ücretsiz planda" in x or "The free plan includes" in x):
        assert all(re.search(rf"\b{free[k]}\b", line) for k in ("recommend_month", "recommend_day", "pieces")), line
