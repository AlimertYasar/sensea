"""Rule-based engine used when no API key is configured or the LLM call fails.

It is intentionally simple but still: understands Turkish + English (with
suffixes), returns proportional emotion scores and builds two varied outfits.
"""

from __future__ import annotations

import hashlib
import random
import re
import uuid

from .catalog import BAGS, EMOTIONS, GARMENTS, MENSWEAR_BLOCK
from .color_science import color_distance, in_tune_palette, lift_palette, lower_first
from . import closet, coverage, outfit_pairs, patterns, recents, style_colors, taste
from .color_validation.validator import accents, carries_emotion
from .style_pieces import LATER_PIECES, MORE_PIECES, STYLE_WORDS_MORE, WIDER_PIECES, WORN_PIECES
from .postprocess import filter_palette, finalize, own_recommendation, style_palettes, swap_candidates
from .wardrobe_first import recency_penalty, type_ok
from .schemas import Outfit, OutfitItem, Recommendation, RecommendRequest, Swatch, WardrobeItem

# --------------------------------------------------------------------------- lexicon
# Stems are matched as word prefixes so Turkish suffixes work ("yorgun" -> "yorgunum").
LEXICON: dict[str, list[str]] = {
    "happy": [
        "mutlu", "sevin", "neşe", "keyif", "harika", "süper", "iyiyim", "iyi hissed", "memnun", "şükür",
        "güzel", "gülümse", "happy", "glad", "joy", "great", "good", "cheerful", "delighted", "grateful",
        "thankful", "lovely", "wonderful", "amazing", "good mood", "neşeli", "gülmekten", "😊", "😄", "😁", "🙂", "🥰", "❤", "😂",
    ],
    "excited": [
        "heyecan", "sabırsız", "coşku", "enerjik", "hevesl", "can atıyor", "bayılıyorum", "çılgın", "parti",
        "kıpır", "konser", "enerjim yüksek", "enerjim yerinde", "excited", "thrilled", "pumped", "hyped", "can't wait",
        "cant wait", "eager", "energetic", "🤩", "🎉", "🔥", "🥳",
    ],
    "calm": [
        "sakin", "huzur", "rahat", "dingin", "sessiz", "normal", "idare", "fena değil", "dengeli",
        "calm", "relaxed", "peaceful", "chill", "fine", "okay", "serene", "balanced", "😌",
    ],
    "confident": [
        "özgüven", "güçlü", "kendimden emin", "eminim", "hazırım", "başar", "gurur", "iddialı", "kararlı", "güveniyorum",
        "kendime güven", "yapabilirim",
        "confident", "strong", "proud", "ready", "powerful", "determined", "bold", "unstoppable", "💪", "😎",
    ],
    "tired": [
        "yorgun", "yoruldu", "yorul", "bitkin", "uykusuz", "uyku", "tükendi", "tükenmiş", "halsiz", "enerjim yok",
        "bıkkın", "pilim bitti", "bitik", "uyumadım", "uykum", "tired", "exhausted", "sleepy", "drained", "burnt out", "burned out", "worn out", "fatigued",
        "😴", "🥱",
    ],
    "sad": [
        "üzgün", "üzül", "mutsuz", "kötü", "hüzün", "ağla", "kırgın", "yalnız", "boşluk", "moralim", "keder",
        "özledim", "canım sıkkın", "canım sıkıl", "sıkıldım", "içim daraldı", "anlamsız", "sad", "down", "unhappy", "lonely", "cry", "depressed", "blue", "heartbroken", "miss",
        "😢", "😭", "😔",
    ],
    "anxious": [
        "kaygı", "endişe", "gergin", "stres", "panik", "korku", "korkuyorum", "tedirgin", "huzursuz", "sınav",
        "kafam karışık", "içim içimi", "anxious", "nervous", "worried", "stressed", "panic", "scared", "afraid",
        "overwhelmed", "tense", "overthinking",
        "😰", "😟",
    ],
    "angry": [
        "sinir", "kızgın", "kızdım", "kızıyorum", "öfke", "deliriyorum", "bıktım", "nefret", "gıcık",
        "tepemde", "kafayı yi", "ters gid", "angry", "mad", "furious", "annoyed", "pissed", "irritated", "hate", "frustrated", "😡", "😠", "🤬",
    ],
}

# single-word inputs the user may tap as chips
DIRECT = {
    **{e: e for e in EMOTIONS},
    "mutlu": "happy", "heyecanlı": "excited", "sakin": "calm", "özgüvenli": "confident",
    "yorgun": "tired", "üzgün": "sad", "kaygılı": "anxious", "sinirli": "angry",
}

BOOSTERS = {"çok", "aşırı", "acayip", "cidden", "fazla", "so", "very", "really", "extremely", "super", "too"}
NEGATORS_AFTER = {"değil", "değilim", "degil"}
NEGATORS_BEFORE = {"not", "never", "isn't", "dont", "don't", "hiç"}
POSITIVE = {"happy", "excited", "calm", "confident"}
# "Harika, yine yağmur 🙄" / "Oh great, another Monday": praise words used sarcastically
SARCASM = re.compile(r"🙄|\b(harika|süper|ne güzel|great|perfect|wonderful)\b[^.!?]{0,25}\b(yine|again|another|just what)")

CRISIS = [
    "intihar", "kendimi öldür", "ölmek istiyorum", "yaşamak istemiyorum", "kendime zarar", "canıma kıy",
    "suicide", "kill myself", "want to die", "end my life", "self harm", "self-harm", "hurt myself",
    "don't want to be here anymore", "dont want to be here anymore", "want it all to stop", "her şeye son ver",
    "yaşamanın anlamı yok",
]

LIFT = {
    "sad": "happy", "tired": "excited", "anxious": "calm", "angry": "calm",
    "happy": "excited", "excited": "confident", "calm": "happy", "confident": "excited",
}


def tr_lower(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def read_emotions(text: str) -> tuple[dict[str, float], float]:
    t = tr_lower(text)
    if t.strip() in DIRECT:
        scores = {e: 0.0 for e in EMOTIONS}
        scores[DIRECT[t.strip()]] = 1.0
        return scores, 0.6

    tokens = re.findall(r"[\w']+|[^\w\s]", t)
    scores = {e: 0.0 for e in EMOTIONS}
    hits = 0
    for emo, stems in LEXICON.items():
        for stem in stems:
            for m in re.finditer(re.escape(stem), t):
                start = m.start()
                # must start at a word boundary (emoji are fine anywhere)
                if stem[0].isalnum() and start > 0 and t[start - 1].isalnum():
                    continue
                before = t[:start].split()[-2:]
                after = t[m.end():].split()[:2]
                if any(w in NEGATORS_AFTER for w in after) or any(w in NEGATORS_BEFORE for w in before):
                    if emo in POSITIVE:  # "hiç mutlu değilim" / "not happy" reads as sad
                        scores["sad"] += 1.0
                        hits += 1
                    continue
                weight = 1.6 if any(w in BOOSTERS for w in before) else 1.0
                scores[emo] += weight
                hits += 1

    if any(c in t for c in CRISIS):  # crisis wording without the usual sad words is still sadness
        scores["sad"] += 2.0
        hits += 1
    if hits == 0:
        scores["calm"] = 1.0
        return scores, 0.25
    if SARCASM.search(t) and scores["happy"] > 0:
        scores["angry"] += scores["happy"]
        scores["happy"] = 0.0

    for e in scores:
        scores[e] += 0.05  # a little background so mixes stay proportional
    exclaim = min(t.count("!"), 3) * 0.08
    intensity = min(1.0, 0.35 + 0.12 * hits + exclaim + 0.1 * sum(w in BOOSTERS for w in tokens))
    return scores, intensity


# --------------------------------------------------------------------------- wardrobe
# (type, english, turkish, tags)  tags: f = womenswear only, hot / cold = temperature gates
P = tuple[str, str, str, str]
WARDROBE: dict[str, dict[str, list[P]]] = {
    "casual": {
        "top": [("tshirt", "Relaxed cotton tee", "Rahat pamuklu tişört", ""), ("knit", "Soft crewneck knit", "Yumuşak bisiklet yaka triko", "cold"),
                ("longsleeve", "Waffle long sleeve", "Waffle dokulu uzun kollu", ""), ("shirt", "Oxford shirt", "Oxford gömlek", ""),
                ("blouse", "Flowy cotton blouse", "Dökümlü pamuk bluz", "f")],
        "bottom": [("jeans", "Straight-leg jeans", "Düz kesim jean", ""), ("trousers", "Chino trousers", "Chino pantolon", ""),
                   ("shorts", "Linen shorts", "Keten şort", "hot"), ("skirt", "Denim midi skirt", "Kot midi etek", "f")],
        "one_piece": [("dress", "Cotton midi dress", "Pamuklu midi elbise", "f")],
        "outer": [("jacket", "Trucker jacket", "Kısa ceket", ""), ("cardigan", "Chunky cardigan", "Kalın örgü hırka", ""),
                  ("coat", "Wool coat", "Yün kaban", "cold")],
        "shoes": [("sneakers", "Canvas sneakers", "Kanvas sneaker", ""), ("boots", "Suede ankle boots", "Süet bot", "cold"),
                  ("sandals", "Leather sandals", "Deri sandalet", "hot")],
        "accessory": [("bag", "Canvas tote", "Kanvas çanta", ""), ("cap", "Washed cap", "Yıkanmış şapka", ""), ("watch", "Simple watch", "Sade saat", "")],
    },
    "sporty": {
        "top": [("tshirt", "Dry-fit tee", "Dry-fit tişört", ""), ("hoodie", "Zip hoodie", "Fermuarlı kapüşonlu", ""), ("tank", "Training tank", "Antrenman atleti", "hot")],
        "bottom": [("joggers", "Tapered joggers", "Dar paça eşofman altı", ""), ("shorts", "Running shorts", "Koşu şortu", "hot")],
        "one_piece": [],
        "outer": [("jacket", "Light windbreaker", "Hafif rüzgarlık", ""), ("puffer", "Packable puffer", "Katlanabilir şişme mont", "cold")],
        "shoes": [("sneakers", "Cushioned runners", "Yastıklı koşu ayakkabısı", "")],
        "accessory": [("cap", "Sport cap", "Spor şapka", ""), ("watch", "Sport watch", "Spor saat", ""), ("bag", "Gym bag", "Spor çantası", "")],
    },
    "old_money": {
        "top": [("polo", "Knitted polo", "Örgü polo", ""), ("knit", "Cashmere crewneck", "Kaşmir triko", "cold"), ("shirt", "Linen shirt", "Keten gömlek", ""),
                ("blouse", "Silk blouse", "İpek bluz", "f")],
        "bottom": [("trousers", "Pleated trousers", "Pileli pantolon", ""), ("shorts", "Tailored shorts", "Kumaş şort", "hot"),
                   ("skirt", "Pleated midi skirt", "Pileli midi etek", "f")],
        "one_piece": [("dress", "Knit polo dress", "Triko polo elbise", "f")],
        "outer": [("blazer", "Structured blazer", "Yapılı blazer", ""), ("coat", "Wool overcoat", "Yün palto", "cold"),
                  ("cardigan", "Cable-knit cardigan", "Saç örgülü hırka", "")],
        "shoes": [("suede_loafers", "Suede loafers", "Süet loafer", ""), ("loafers", "Penny loafers", "Deri loafer", "")],
        "accessory": [("watch", "Leather-strap watch", "Deri kordon saat", ""), ("belt", "Leather belt", "Deri kemer", ""),
                      ("sunglasses", "Dark acetate sunglasses", "Koyu kemik güneş gözlüğü", ""), ("necklace", "Pearl necklace", "İnci kolye", "f")],
    },
    "classic": {
        "top": [("shirt", "Crisp poplin shirt", "Poplin gömlek", ""), ("knit", "Merino crew-neck jumper", "Merino bisiklet yaka kazak", ""), ("blouse", "Tie-neck blouse", "Fular yaka bluz", "f")],
        "bottom": [("trousers", "Tailored trousers", "Kumaş pantolon", ""), ("jeans", "Slim straight jeans", "Düz kesim ince jean", "")],
        "one_piece": [("dress", "Wrap dress", "Kruvaze elbise", "f")],
        "outer": [("blazer", "Tailored blazer", "Kesimli blazer", ""), ("coat", "Trench coat", "Trençkot", "")],
        "shoes": [("loafers", "Leather loafers", "Deri loafer", ""), ("boots", "Chelsea boots", "Chelsea bot", "cold"), ("heels", "Block heels", "Kalın topuklu", "f")],
        "accessory": [("steel_watch", "Steel watch", "Çelik saat", ""), ("watch", "Leather-strap watch", "Deri kordonlu saat", ""), ("belt", "Leather belt", "Deri kemer", ""), ("bag", "Structured leather bag", "Deri çanta", "")],
    },
    "minimal": {
        "top": [("tshirt", "Heavyweight boxy tee", "Kalın kumaş boxy tişört", ""), ("knit", "Fine-gauge knit", "İnce örgü triko", ""), ("shirt", "Collarless shirt", "Hakim yaka gömlek", "")],
        "bottom": [("trousers", "Straight wool trousers", "Düz paça pantolon", ""), ("wide_trousers", "Wide-leg trousers", "Bol paça pantolon", ""), ("jeans", "Raw denim", "Ham denim", ""), ("skirt", "Column skirt", "Düz kesim etek", "f")],
        "one_piece": [("dress", "Slip dress", "Saten askılı elbise", "f")],
        "outer": [("coat", "Clean-line coat", "Sade kesim kaban", "cold"), ("jacket", "Minimal overshirt", "Minimal gömlek ceket", "")],
        "shoes": [("sneakers", "Minimal leather sneakers", "Minimal deri sneaker", ""), ("boots", "Sleek boots", "Sade bot", "cold")],
        "accessory": [("watch", "Slim watch", "İnce saat", ""), ("bag", "Simple crossbody", "Sade çapraz çanta", "")],
    },
    "streetwear": {
        "top": [("hoodie", "Oversized hoodie", "Oversize kapüşonlu", ""), ("tshirt", "Graphic oversized tee", "Baskılı oversize tişört", ""),
                ("longsleeve", "Layered long sleeve", "Katmanlı uzun kollu", "")],
        "bottom": [("joggers", "Cargo pants", "Kargo pantolon", ""), ("jeans", "Baggy jeans", "Baggy jean", ""), ("shorts", "Mesh shorts", "File şort", "hot")],
        "one_piece": [],
        "outer": [("jacket", "Varsity jacket", "Kolej ceketi", ""), ("puffer", "Cropped puffer", "Kısa şişme mont", "cold")],
        "shoes": [("sneakers", "Chunky sneakers", "Kalın tabanlı sneaker", ""), ("boots", "Combat boots", "Postal", "cold")],
        "accessory": [("cap", "Six-panel cap", "Altı panel şapka", ""), ("beanie", "Ribbed beanie", "Fitilli bere", "cold"),
                      ("bag", "Crossbody sling", "Çapraz bel çantası", ""), ("sunglasses", "Shield sunglasses", "Kalkan gözlük", "")],
    },
}

WARDROBE.update(MORE_PIECES)
for _style, _slots in [*WIDER_PIECES.items(), *LATER_PIECES.items(), *WORN_PIECES.items()]:
    for _slot, _pieces in _slots.items():
        WARDROBE[_style][_slot] += _pieces
for _slots in WARDROBE.values():  # bags are only suggested in the women's section
    _slots["accessory"] = [(*p[:3], p[3] if "f" in p[3] or p[0] not in BAGS else f"f {p[3]}".strip()) for p in _slots["accessory"]]

TEXT = {
    "tr": {
        "summary": {
            "happy": "İçinde güneşli bir hava var; bunu dışarıya da taşıyalım.",
            "excited": "Enerjin yüksek, bir şeyler olacakmış gibi hissediyorsun.",
            "calm": "Dengeli ve sakin bir yerdesin; sade bir uyum yakışır.",
            "confident": "Kendinden eminsin; bugün dikkat çekmekten çekinme.",
            "tired": "Biraz yorgun hissediyorsun; bugün rahatlık öncelik.",
            "sad": "Biraz ağır bir gün gibi; yumuşak dokular iyi gelebilir.",
            "anxious": "Zihnin biraz kalabalık; tanıdık ve rahat parçalar seç.",
            "angry": "İçinde biraz gerginlik var; net çizgiler ve serin tonlar dengeler.",
        },
        "titles": ["Uyumlu Ton", "Ruh Hali Yükselt"],
        "vibes": ["Hissettiğinle aynı frekansta", "Hafif bir enerji dokunuşu"],
        "why_colors": [
            ["{accent}, {emo_l} hissinin paletinden: insanlar bu duyguyu ortalamada bu tonla eşleştiriyor. {rest} ona sakin bir "
             "zemin oluyor.",
             "{emo_c} denince insanların aklına çoğunlukla bu ton geliyor: {accent_l}. {rest} yanında sade kalıyor.",
             "Kombinde duygunu taşıyan renk {accent_l}; {emo_l} ortalamada bu tonla anılıyor. {rest} onu dengeliyor."],
            ["Bu kombin duyguyu yansıtmak yerine {accent_l} ile daha hoş bulunan bir tona yöneliyor. {rest} ona sakin bir zemin "
             "oluyor.",
             "Burada renk hissinin aynısı değil: {accent_l}, ortalamada daha hoş bulunan tonlardan. {rest} yanında sade kalıyor.",
             "Moral için öne çıkan renk {accent_l}; insanlar bu tonu genelde daha hoş buluyor. {rest} onu dengeliyor."],
        ],
        "why_swap": ["Öne çıkan renk {accent_l}. {rest} ona sakin bir zemin oluyor.",
                     "Duygunun rengini {accent_l} taşıyor. {rest} yanında sade kalıyor."],
        "why_quiet": ["{rest} yan yana sakin ve uyumlu duruyor.", "Bugün renkler geri planda: {rest_l} birbirini tamamlıyor."],
        "plain_titles": ["Gününe uygun", "Başka bir seçenek"],
        "own_vibe": "Kendi parçalarından",
        "plain_vibe": "Gardırobunla kurulan bir kombin",
        "why_one": ["Kombin tek renkte kalıyor: {rest_l}. Bu, görünümü sade tutuyor."],
        "why_bright": ["{rest} birbirini tamamlıyor; kombinde az renk var.", "Renk az sayıda parçada duruyor: {rest_l} yan yana uyumlu."],
        "plain_pieces": "Parçalar {day}{sky} göre seçildi.",
        "own_anyway": "Parçalar stiline göre kendi gardırobundan seçildi.",
        "days": {"everyday": "gününe", "work": "iş gününe", "date": "buluşmaya", "sport": "spora", "night_out": "geceye", "travel": "yolculuğa"},
        "skies": {"weather": " ve {temp}°C havaya", "winter": " ve kışa", "spring": " ve ilkbahara", "summer": " ve yaza", "autumn": " ve sonbahara"},
        "tip_plain": "Aksesuarları sade tut; bütün görünüm toparlanır.",
        "why_pieces": "Parçalar {style} çizgisinde ve gününe uygun seçildi; kombin en fazla üç renkte tutuldu.",
        "weather": " {temp}°C olduğu için katmanlar ve ayakkabı havaya göre seçildi.",
        "season": {"winter": " Katmanlar ve ayakkabı kışa göre seçildi.", "spring": " Katmanlar ve ayakkabı ilkbahara göre seçildi.",
                   "summer": " Parçalar yaza göre hafif seçildi.", "autumn": " Katmanlar ve ayakkabı sonbahara göre seçildi."},
        "tips": [
            "Tek bir renkli parçayı yüzüne yakın taşı; ilk o fark edilir.",
            "Kolları bir kez kıvır; kombine rahat bir hava katar.",
            "Aksesuarları tek renkte tut; bütün görünüm toparlanır.",
            "Katmanlarda farklı dokular kullan; aynı renkte bile derinlik verir.",
        ],
        "emo": {"happy": "Mutluluk", "excited": "Heyecan", "calm": "Sakinlik", "confident": "Özgüven",
                "tired": "Yorgunluk", "sad": "Hüzün", "anxious": "Kaygı", "angry": "Öfke"},
    },
    "en": {
        "summary": {
            "happy": "There's sunshine in how you feel; let's wear it on the outside too.",
            "excited": "Your energy is up, like something good is about to happen.",
            "calm": "You're in a steady, quiet place; easy harmony suits you today.",
            "confident": "You feel sure of yourself; today is a day to be seen.",
            "tired": "You're running a little low; comfort comes first today.",
            "sad": "It feels like a heavy day; soft textures can help.",
            "anxious": "Your mind feels busy; reach for familiar, easy pieces.",
            "angry": "There's some tension in you; clean lines and cool tones balance it.",
        },
        "titles": ["In Tune", "Gentle Lift"],
        "vibes": ["Matching how you feel", "A small spark of energy"],
        "why_colors": [
            ["{accent} comes from the {emo_l} palette: on average, people link this feeling with this tone. {rest} gives it a "
             "quiet base.",
             "The colour that carries your feeling is {accent_l}: on average, people link the two. {rest} keeps it calm."],
            ["Rather than mirroring the feeling, this outfit leans to {accent_l}, a tone people tend to rate as more "
             "pleasant. {rest} gives it a quiet base.",
             "The colour here is not your feeling's own: {accent_l} is a tone people usually find more pleasant. {rest} keeps it calm."],
        ],
        "why_swap": ["The colour that stands out is {accent_l}. {rest} gives it a quiet base."],
        "why_quiet": ["There is a quiet harmony in {rest_l}.", "The colours stay in the background today: {rest_l} go well together."],
        "plain_titles": ["Suits your day", "Another option"],
        "own_vibe": "From your own pieces",
        "plain_vibe": "Built around your wardrobe",
        "why_one": ["The outfit stays in one colour, {rest_l}, which keeps it simple."],
        "why_bright": ["{rest} go well together, and there is little colour in the outfit.", "The colour stays on few pieces: {rest_l} go well together."],
        "plain_pieces": "The pieces were chosen for {day}{sky}.",
        "own_anyway": "The pieces were chosen from your own wardrobe to match your style.",
        "days": {"everyday": "your day", "work": "work", "date": "your date", "sport": "sport", "night_out": "your night out", "travel": "your trip"},
        "skies": {"weather": " and {temp}°C", "winter": " and winter", "spring": " and spring", "summer": " and summer", "autumn": " and autumn"},
        "tip_plain": "Keep the accessories simple so the look holds together.",
        "why_pieces": "The pieces follow a {style} line and suit your day, and the outfit stays within three colours.",
        "weather": " At {temp}°C the layers and shoes follow the weather.",
        "season": {"winter": " The layers and shoes are chosen for winter.", "spring": " The layers and shoes are chosen for spring.",
                   "summer": " The pieces are light, for summer.", "autumn": " The layers and shoes are chosen for autumn."},
        "tips": [
            "Keep the one coloured piece close to your face; it's what people notice first.",
            "Roll the sleeves once for an easier, lived-in feel.",
            "Keep accessories in one tone so the look holds together.",
            "Mix textures in your layers to add depth, even in one colour.",
        ],
        "emo": {"happy": "happy", "excited": "excited", "calm": "calm", "confident": "confident",
                "tired": "tired", "sad": "low", "anxious": "anxious", "angry": "tense"},
    },
}

STYLE_WORDS = {
    "tr": {"casual": "rahat", "sporty": "sportif", "old_money": "old money", "classic": "klasik", "minimal": "minimal", "streetwear": "sokak stili"},
    "en": {"casual": "casual", "sporty": "sporty", "old_money": "old money", "classic": "classic", "minimal": "minimal", "streetwear": "streetwear"},
}


for _lang, _words in STYLE_WORDS_MORE.items():
    STYLE_WORDS[_lang].update(_words)

MIN_LEAD_SHARE = 0.25  # with a style mix from the quiz, a style leads the second outfit only from this share up


def _allowed(piece: P, req: RecommendRequest) -> bool:
    tags = piece[3]
    if "f" in tags and req.fit != "womenswear":
        return False
    temp = req.weather.temp_c if req.weather else None
    if "hot" in tags and (temp is None or temp < 24):
        return False
    if "cold" in tags and (temp is None or temp > 14):
        return False
    return True


def _wearable(piece: P, req, banned: set[str]) -> bool:
    """Can this piece be suggested today: section, weather, occasion, and not a type the user never wants."""
    return _allowed(piece, req) and _suits(piece, req, banned)


def _suits(piece: P, req, banned: set[str]) -> bool:
    return piece[0] not in banned and type_ok(piece[0], req) and not (req.fit == "menswear" and piece[0] in MENSWEAR_BLOCK)


def _pick(rng: random.Random, slot: str, pieces: list[P], req: RecommendRequest, avoid: set[str],
          want: list[str] = (), worn: list[str] = ()) -> P | None:
    """A piece for this place: the one of the worn outfit it starts from (`want`), else one that goes with `worn`."""
    prefs = req.prefs
    banned = set(prefs.avoid_types) if prefs else set()
    # what suits the day comes first: from these styles, then from any style (no loafers for sport, no heels on a trip)
    everywhere = [p for st in WARDROBE for p in WARDROBE[st].get(slot, [])]
    ok = next((pool for pool in ([p for p in pieces if _wearable(p, req, banned)], [p for p in everywhere if _wearable(p, req, banned)],
                                 [p for p in pieces if _allowed(p, req) and p[0] not in banned]) if pool), [])
    ok = taste.prefer_cut(ok, slot, req)
    if start := [p for p in ok if p[0] in want]:
        return rng.choice(start)
    fresh = [p for p in ok if p[0] not in avoid] or ok
    if worn and fresh:
        goes = {p[0]: outfit_pairs.together(p[0], list(worn), req.style_mix, "womenswear" if req.fit == "womenswear" else "menswear") for p in fresh}
        fresh = [p for p in fresh if goes[p[0]] >= max(goes.values()) - 0.1]
    if prefs:  # soft taste from feedback: skip disliked pieces, favour liked ones
        fresh = [p for p in fresh if p[0] not in prefs.disliked_types] or fresh
        liked = [p for p in fresh if p[0] in prefs.liked_types]
        if liked and rng.random() < 0.6:
            fresh = liked
    return rng.choice(fresh) if fresh else None


def _closest_owned(slot: str, target: str, owned: list[WardrobeItem], used: set[str], req: RecommendRequest) -> WardrobeItem | None:
    temp = req.weather.temp_c if req.weather else None
    cands = [w for w in owned if w.slot == slot and w.id not in used]
    if temp is not None:  # skip obviously wrong warmth
        cands = [w for w in cands if not (temp >= 24 and w.warmth == "warm") and not (temp <= 8 and w.warmth == "light")] or cands
    return min(cands, key=lambda w: color_distance(w.color_hex, target) + recency_penalty(w), default=None)


def _build_outfit(rng: random.Random, req: RecommendRequest, emo: str, idx: int, avoid: set[str],
                  pal: list, owned: list[WardrobeItem], used: set[str], dominant: str) -> dict:
    lang = req.locale
    mix_styles = req.style_mix
    # each outfit leans on one style of the blend so two outfits show the range
    lead = mix_styles[idx % len(mix_styles)]
    shares = {s: n / 100 for s, n in taste.style_shares(req)}
    if shares and shares.get(lead, 0) < MIN_LEAD_SHARE:
        lead = mix_styles[0]  # a small taste of a style colours an outfit, it doesn't lead one
    wardrobe = {slot: list(WARDROBE[lead][slot]) + [p for st in mix_styles if st != lead for p in WARDROBE[st][slot]
                                                     if rng.random() < (shares.get(st, 0) if shares else 0.35)]
                for slot in WARDROBE[lead]}
    name_i = 2 if lang == "tr" else 1
    temp = req.weather.temp_c if req.weather else None
    items: list[dict] = []

    suggestions = 0
    anchors = {w.slot: w for w in owned if req.anchor_ids and w.id in req.anchor_ids}
    # begin from an outfit people wear in this style, one that repeats the other outfit least
    looks = [] if owned else outfit_pairs.starts(req, lead)
    rng.shuffle(looks)
    lately = recents.worn(req)

    def seen_before(by: dict[str, list[str]]) -> int:
        types = [t for ts in by.values() for t in ts]
        shows = len(coverage.excess([OutfitItem(slot=GARMENTS[t], type=t, name=t, color_hex="#FFFFFF", color_name="") for t in types], req, dominant))
        return 10 * recents.is_repeat(types, lately) + 5 * shows + sum(t in avoid for t in types)

    look = min(looks, key=seen_before, default={})

    def add(slot: str, sw, optional: bool = False) -> bool:
        nonlocal suggestions
        w = anchors.get(slot) or (_closest_owned(slot, sw.hex, owned, used, req) if owned else None)
        if owned and not w and optional and suggestions >= 1:
            return False  # wardrobe mode: at most one piece the user doesn't own
        if owned and not w:
            suggestions += 1
        if w:
            if w.id not in (req.anchor_ids or []):
                used.add(w.id)  # anchors may appear in both outfits
            items.append({"slot": slot, "type": w.type, "name": w.name, "color_hex": w.color_hex,
                          "color_name": w.color_name or w.name, "wardrobe_id": w.id})
            return True
        p = _pick(rng, slot, wardrobe[slot], req, avoid, look.get(slot, ()), [i["type"] for i in items])
        if p:
            avoid.add(p[0])
            items.append({"slot": slot, "type": p[0], "name": p[name_i], "color_hex": sw.hex, "color_name": sw.name})
            return True
        return False

    owns_dress = any(w.slot == "one_piece" and w.id not in used for w in owned)
    owns_separates = any(w.slot == "top" for w in owned) and any(w.slot == "bottom" for w in owned)
    if "one_piece" in anchors:
        use_dress = True
    elif "top" in anchors or "bottom" in anchors:
        use_dress = False
    elif owned:
        use_dress = owns_dress and (not owns_separates or rng.random() < 0.35)
    elif look:
        use_dress = "one_piece" in look
    else:
        use_dress = req.fit == "womenswear" and bool(wardrobe["one_piece"]) and rng.random() < 0.35
    if not (use_dress and add("one_piece", pal[0])):  # (every kind of dress may be ruled out)
        add("top", pal[0])
        add("bottom", pal[4] if idx == 0 else pal[3])
    no_outer = (req.prefs is not None and req.prefs.outerwear is False) or (temp is not None and temp >= 26)
    cold = temp is not None and temp <= 14 and not no_outer
    if "outer" in anchors or (not no_outer and (cold or "outer" in look or (temp is None and not look and rng.random() < 0.5) or (
            req.weather and req.weather.condition in {"rain", "wind", "storm"}))):
        add("outer", pal[1], optional=not cold and "outer" not in anchors)
    add("shoes", pal[3] if idx == 0 else pal[4])
    add("accessory", pal[2], optional="accessory" not in anchors)

    can = [(i, p) for i in items if not i.get("wardrobe_id") for p in patterns.TYPES if patterns.allowed(p, i["type"], req)]
    if can and not any(i["type"] in patterns.BUILT_IN for i in items) and rng.random() < 0.3:  # now and then a patterned piece
        piece, pattern = rng.choice(can)
        piece["pattern"] = pattern

    t = TEXT[lang]
    return {
        "title": t["titles"][idx],
        "vibe": t["vibes"][idx],
        "items": items,
        "why_pieces": pieces_text(req),
        "tip": rng.choice(t["tips"]),
    }


def explain(o: Outfit, idx: int | None, emo: str, palette: list[str], locale: str) -> str:
    """Why these colours, from the final pieces. `idx`: 0 in tune, 1 the lift, None when it isn't known which (a swap)."""
    t = TEXT[locale]
    star = min((i for i in o.items if carries_emotion(i.color_hex, palette)),
               key=lambda i: min(color_distance(i.color_hex, a) for a in accents(palette)), default=None)
    names = list(dict.fromkeys(i.color_name for i in o.items if i.slot != "accessory" and (not star or i.color_name != star.color_name)))[:2]
    names = names or [o.items[0].color_name]
    first = lambda s: (s[:1].replace("i", "İ") if locale == "tr" else s[:1]).upper() + s[1:]  # noqa: E731
    rest = first(names[0]) + (f" {'ve' if locale == 'tr' else 'and'} {lower_first(names[1], locale)}" if len(names) > 1 else "")
    alone = not palette and len({i.color_name for i in o.items if i.slot != "accessory"}) == 1 and len(o.items) > 1
    bright = not palette and any(style_colors.is_hue(i.color_hex) for i in o.items)
    ways = t["why_one"] if alone else t["why_bright"] if bright and len(names) > 1 else t["why_quiet"] if not star else t["why_swap"] if idx is None else t["why_colors"][idx]
    way = ways[sum(map(ord, o.title + "".join(i.color_hex for i in o.items))) % len(ways)]  # the same outfit, the same words
    accent = star.color_name if star else ""
    return way.format(accent=first(accent), accent_l=lower_first(accent, locale), rest=rest, rest_l=lower_first(rest, locale),
                      emo_l=t["emo"][emo].lower(), emo_c=t["emo"][emo])


def _explain(o: Outfit, idx: int | None, emo: str, palette: list[str], req: RecommendRequest) -> Outfit:
    """The colour texts, written once the final colours are known."""
    colors = explain(o, idx, emo, palette, req.locale)
    return o.model_copy(update={"why_colors": colors, "why": f"{colors} {o.why_pieces or ''}".strip()})


def pieces_text(req, items: list | None = None) -> str:
    """Why these pieces, without naming one. `items`: the outfit, when it may go without shoes."""
    t = TEXT[req.locale]
    season = getattr(req, "season", None)
    if getattr(req, "anyway", False):
        return t["own_anyway"]
    if getattr(req, "plain", False) or items and not any(i.slot == "shoes" for i in items):
        sky = t["skies"][season or "weather"].format(temp=round(req.weather.temp_c)) if req.weather else ""
        return t["plain_pieces"].format(day=t["days"][req.occasion], sky=sky)
    return t["why_pieces"].format(style=" / ".join(STYLE_WORDS[req.locale][st] for st in req.style_mix)) \
        + (t["season"][season] if season else t["weather"].format(temp=round(req.weather.temp_c)) if req.weather else "")


def _palette(pal: list, req: RecommendRequest) -> list:
    """Palette with avoided colour families swapped out, always 5 swatches long."""
    out = filter_palette([Swatch(hex=p.hex, name=p.name) for p in pal], req)
    while len(out) < 5:
        out.append(out[len(out) % len(out)])
    return out


def own_texts(o: Outfit | None, items: list, n: int, req) -> dict:
    """The texts of an outfit without a feeling: colours, weather and occasion only."""
    t = TEXT[req.locale]
    look = o or Outfit(title=t["plain_titles"][n], vibe="", items=items, why="", tip="")
    return {"title": t["plain_titles"][n], "vibe": t["own_vibe"], "why_colors": explain(look, None, "calm", [], req.locale),
            "why_pieces": pieces_text(req, items), "tip": t["tip_plain"]}


def recommend_own(req: RecommendRequest, tier: str = "plus") -> Recommendation:
    """No feeling, only their own clothes, and nothing sent anywhere: the best combination and one that differs from it."""
    found = closet.looks(req)
    if not found:
        raise ValueError("no outfit from the wardrobe alone")
    return own_recommendation(req, [(x, own_texts(None, x.items, n, req)) for n, x in enumerate(found[:2])],
                              source="fallback", rec_id=uuid.uuid4().hex[:12], tier=tier)


def recommend_fallback(req: RecommendRequest, tier: str = "free", diagnostics: dict | None = None) -> Recommendation:
    if req.plain and req.own_only:
        return recommend_own(req, tier)
    scores, intensity = read_emotions(req.text)
    total = sum(scores.values()) or 1
    mix = sorted(((k, v / total) for k, v in scores.items()), key=lambda kv: kv[1], reverse=True)
    dominant = mix[0][0]
    lately = "|".join(sorted("+".join(m) for m in recents.worn(req)))  # the same words another day start from another outfit
    seed = int(hashlib.sha256(f"{req.text}|{'+'.join(req.style_mix)}|{req.fit}{lately}".encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    owned = list(req.wardrobe or [])

    avoid: set[str] = set()
    used: set[str] = set()
    tune, lift = style_palettes(req) if req.plain else (in_tune_palette(mix, req.locale), lift_palette(mix, req.locale))
    outfits = [
        _build_outfit(rng, req, dominant, 0, avoid, _palette(tune, req), owned, used, dominant),
        _build_outfit(rng, req, LIFT[dominant], 1, avoid, _palette(lift, req), owned, used, dominant),
    ]
    if req.plain:
        for n, o in enumerate(outfits):
            o.update(title=TEXT[req.locale]["plain_titles"][n], vibe=TEXT[req.locale]["plain_vibe"])
    raw = {
        "emotions": scores,
        "intensity": intensity,
        "mood_summary": TEXT[req.locale]["summary"][dominant],
        "outfits": outfits,
        "wellbeing_concern": any(c in tr_lower(req.text) for c in CRISIS),
    }
    rec = finalize(raw, req, source="fallback", rec_id=uuid.uuid4().hex[:12], tier=tier, wardrobe=owned, diagnostics=diagnostics)
    if req.plain or req.own_only:
        rec = rec.model_copy(update={"outfits": [o.model_copy(update={"why_pieces": pieces_text(req, o.items)}) for o in rec.outfits]})
    if req.plain:
        return rec.model_copy(update={"outfits": [_explain(o, None, "calm", [], req) for o in rec.outfits]})
    told = [(dominant, rec.palette), (LIFT[dominant], rec.lift_palette)]
    return rec.model_copy(update={"outfits": [_explain(o, n, told[n][0], [p.hex for p in told[n][1]], req)
                                              for n, o in enumerate(rec.outfits)]})


# --------------------------------------------------------------------------- swap one piece
def swap_fallback(req) -> dict:
    """Replace outfit.items[index] with a different piece for the same slot."""
    rng = random.Random(req.seed * 7919 + req.index)
    target = req.outfit.items[req.index]
    slot = target.slot
    name_i = 2 if req.locale == "tr" else 1

    # wardrobe first: an owned piece that fits today (weather, occasion, colours) before any suggestion
    owned = swap_candidates(req)
    if owned:
        w = rng.choice(owned[:2])
        return {"slot": slot, "type": w.type, "name": w.name, "color_hex": w.color_hex,
                "color_name": w.color_name or w.name, "wardrobe_id": w.id}

    banned = set(req.prefs.avoid_types) if req.prefs else set()
    banned |= coverage.barred([i.type for n, i in enumerate(req.outfit.items) if n != req.index], req, req.dominant)
    pool = [p for st in req.style_mix for p in WARDROBE[st].get(slot, [])]
    pool = [p for p in pool if _wearable(p, req, banned) and p[name_i] != target.name] or \
           [p for st in WARDROBE for p in WARDROBE[st].get(slot, []) if _suits(p, req, banned) and p[name_i] != target.name]
    if not pool:  # nothing else for this place today
        return target.model_dump()
    pool = taste.prefer_cut(pool, slot, req)
    others = [i.type for n, i in enumerate(req.outfit.items) if n != req.index]
    goes = {p[0]: outfit_pairs.together(p[0], others, req.style_mix, outfit_pairs.section_of(req)) for p in pool}
    pool = [p for p in pool if goes[p[0]] >= max(goes.values()) - 0.25]
    different_type = [p for p in pool if p[0] != target.type]
    piece = rng.choice(different_type or pool)
    colours = [c for c in style_colors.swap_colours(req) if c.upper() != target.color_hex.upper()] or [target.color_hex]
    hx = rng.choice(colours)
    from .color_science import name_for
    return {"slot": slot, "type": piece[0], "name": piece[name_i], "color_hex": hx, "color_name": name_for(hx, req.locale)}
