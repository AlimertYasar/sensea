"""The detailed garment types added to the 32 basic ones (catalog.BASIC).

Each one belongs to a basic type: the weather, occasion, section and try-on rules written for that basic type hold for
it too (`family`), and an app that has no photo of it yet gets the basic type instead (`basic`).
Twin of MORE_TYPES in the app (mobile/src/lib/garmentTypes.ts); its photo is described in evals/garment_photos.py.
"""

from __future__ import annotations

# type: (basic type, place in the outfit, Turkish name, English name)
MORE: dict[str, tuple[str, str, str, str]] = {
    # ---- tops
    "oversize_tee": ("tshirt", "top", "Oversize tişört", "Oversized tee"),
    "crop_tee": ("tshirt", "top", "Kısa tişört", "Cropped tee"),
    "turtleneck": ("knit", "top", "Balıkçı yaka", "Turtleneck"),
    "vneck_knit": ("knit", "top", "V yaka triko", "V-neck knit"),
    "sweater_vest": ("knit", "top", "Süveter", "Sweater vest"),
    "cable_knit": ("knit", "top", "Saç örgülü kazak", "Cable-knit sweater"),
    "sweatshirt": ("hoodie", "top", "Sweatshirt", "Sweatshirt"),
    "half_zip": ("knit", "top", "Yarım fermuarlı kazak", "Half-zip sweater"),
    "zip_hoodie": ("hoodie", "top", "Fermuarlı kapüşonlu", "Zip hoodie"),
    "camp_shirt": ("shirt", "top", "Kısa kollu gömlek", "Camp-collar shirt"),
    "denim_shirt": ("shirt", "top", "Kot gömlek", "Denim shirt"),
    "linen_shirt": ("shirt", "top", "Keten gömlek", "Linen shirt"),
    "henley": ("longsleeve", "top", "Düğmeli yaka tişört", "Henley"),
    "waistcoat": ("shirt", "top", "Yelek", "Waistcoat"),
    "jersey": ("tshirt", "top", "Forma", "Jersey"),
    "camisole": ("blouse", "top", "Askılı üst", "Camisole"),
    "lace_cami": ("blouse", "top", "Dantelli askılı üst", "Lace camisole"),
    "bodysuit": ("blouse", "top", "Bodysuit", "Bodysuit"),
    "off_shoulder": ("blouse", "top", "Omuzları açık üst", "Off-shoulder top"),
    "ruffle_blouse": ("blouse", "top", "Fırfırlı bluz", "Ruffled blouse"),
    "peplum_top": ("blouse", "top", "Peplum bluz", "Peplum top"),
    "knit_polo": ("knit", "top", "Triko polo", "Knit polo"),
    "high_neck_tank": ("blouse", "top", "Kolsuz dik yaka üst", "Sleeveless high-neck top"),
    "zip_training_top": ("longsleeve", "top", "Fermuarlı spor üst", "Zip training top"),
    "layered_tee": ("longsleeve", "top", "Çift katlı tişört", "Layered tee"),
    "rugby_shirt": ("longsleeve", "top", "Rugby tişörtü", "Rugby shirt"),
    "flannel_shirt": ("shirt", "top", "Oduncu gömleği", "Flannel shirt"),
    "striped_polo": ("polo", "top", "Çizgili örgü polo", "Striped knit polo"),
    # ---- outer layers
    "trench": ("coat", "outer", "Trençkot", "Trench coat"),
    "peacoat": ("coat", "outer", "Denizci kabanı", "Peacoat"),
    "fur_coat": ("coat", "outer", "Suni kürk", "Faux-fur coat"),
    "denim_jacket": ("jacket", "outer", "Kot ceket", "Denim jacket"),
    "leather_jacket": ("jacket", "outer", "Deri ceket", "Leather jacket"),
    "bomber": ("jacket", "outer", "Bomber ceket", "Bomber jacket"),
    "raincoat": ("jacket", "outer", "Yağmurluk", "Raincoat"),
    "gilet": ("jacket", "outer", "Şişme yelek", "Padded gilet"),
    "suede_fringe": ("jacket", "outer", "Püsküllü süet ceket", "Fringed suede jacket"),
    "varsity": ("jacket", "outer", "Kolej ceketi", "Varsity jacket"),
    "track_jacket": ("jacket", "outer", "Eşofman üstü", "Track jacket"),
    "work_jacket": ("jacket", "outer", "İşçi ceketi", "Work jacket"),
    "db_blazer": ("blazer", "outer", "Kruvaze blazer", "Double-breasted blazer"),
    "tweed_jacket": ("blazer", "outer", "Tüvit ceket", "Tweed jacket"),
    "parka": ("puffer", "outer", "Parka", "Parka"),
    "long_puffer": ("puffer", "outer", "Uzun şişme mont", "Long puffer coat"),
    "suede_jacket": ("jacket", "outer", "Süet ceket", "Suede jacket"),
    "windbreaker": ("jacket", "outer", "Rüzgârlık", "Windbreaker"),
    "overshirt": ("jacket", "outer", "Gömlek ceket", "Overshirt"),
    "kimono": ("cardigan", "outer", "Kimono", "Kimono"),
    "shawl_cardigan": ("cardigan", "outer", "Yakasız hırka", "Collarless cardigan"),
    # ---- bottoms
    "wide_trousers": ("trousers", "bottom", "Bol paça pantolon", "Wide-leg trousers"),
    "pleated_trousers": ("trousers", "bottom", "Pileli pantolon", "Pleated trousers"),
    "chinos": ("trousers", "bottom", "Chino pantolon", "Chinos"),
    "linen_pants": ("trousers", "bottom", "Keten pantolon", "Linen trousers"),
    "cargo": ("joggers", "bottom", "Kargo pantolon", "Cargo trousers"),
    "wide_joggers": ("joggers", "bottom", "Bol eşofman altı", "Wide-leg joggers"),
    "leggings": ("joggers", "bottom", "Tayt", "Leggings"),
    "slim_jeans": ("jeans", "bottom", "Dar kesim jean", "Slim jeans"),
    "baggy_jeans": ("jeans", "bottom", "Baggy jean", "Baggy jeans"),
    "flared_jeans": ("jeans", "bottom", "İspanyol paça jean", "Flared jeans"),
    "denim_shorts": ("shorts", "bottom", "Kot şort", "Denim shorts"),
    "tailored_shorts": ("shorts", "bottom", "Kumaş şort", "Tailored shorts"),
    "long_denim_shorts": ("shorts", "bottom", "Uzun kot şort", "Long denim shorts"),
    "mini_skirt": ("skirt", "bottom", "Mini etek", "Mini skirt"),
    "pleated_skirt": ("skirt", "bottom", "Pileli etek", "Pleated skirt"),
    "pencil_skirt": ("skirt", "bottom", "Kalem etek", "Pencil skirt"),
    "denim_skirt": ("skirt", "bottom", "Kot etek", "Denim skirt"),
    "maxi_skirt": ("skirt", "bottom", "Uzun etek", "Maxi skirt"),
    "ruffle_skirt": ("skirt", "bottom", "Fırfırlı etek", "Ruffled skirt"),
    "athletic_shorts": ("shorts", "bottom", "Atletik şort", "Athletic shorts"),
    "jersey_shorts": ("shorts", "bottom", "Eşofman şort", "Sweat shorts"),
    "ruffle_mini": ("skirt", "bottom", "Fırfırlı mini etek", "Ruffled mini skirt"),
    "wrap_skort": ("skirt", "bottom", "Şort etek", "Wrap skort"),
    "denim_mini": ("skirt", "bottom", "Kot mini etek", "Denim mini skirt"),
    "wide_pleated": ("trousers", "bottom", "Bol pileli pantolon", "Wide pleated trousers"),
    # ---- one piece
    "mini_dress": ("dress", "one_piece", "Mini elbise", "Mini dress"),
    "maxi_dress": ("dress", "one_piece", "Uzun elbise", "Maxi dress"),
    "shirt_dress": ("dress", "one_piece", "Gömlek elbise", "Shirt dress"),
    "knit_dress": ("dress", "one_piece", "Triko elbise", "Knit dress"),
    "slip_dress": ("dress", "one_piece", "Saten askılı elbise", "Slip dress"),
    "ruffle_dress": ("dress", "one_piece", "Fırfırlı elbise", "Ruffled dress"),
    "jumpsuit": ("dress", "one_piece", "Tulum", "Jumpsuit"),
    "overalls": ("dress", "one_piece", "Kot salopet", "Denim overalls"),
    # ---- shoes
    "high_tops": ("sneakers", "shoes", "Bilekli sneaker", "High-top sneakers"),
    "chunky_sneakers": ("sneakers", "shoes", "Kalın tabanlı sneaker", "Chunky sneakers"),
    "runners": ("sneakers", "shoes", "Koşu ayakkabısı", "Running shoes"),
    "chelsea": ("boots", "shoes", "Chelsea bot", "Chelsea boots"),
    "work_boots": ("boots", "shoes", "Postal", "Work boots"),
    "knee_boots": ("boots", "shoes", "Diz altı çizme", "Knee-high boots"),
    "slouch_boots": ("boots", "shoes", "Körüklü çizme", "Slouchy boots"),
    "oxfords": ("loafers", "shoes", "Oxford ayakkabı", "Oxford shoes"),
    "ballet_flats": ("loafers", "shoes", "Babet", "Ballet flats"),
    "block_heels": ("heels", "shoes", "Kalın topuklu", "Block heels"),
    "kitten_heels": ("heels", "shoes", "Alçak topuklu", "Kitten heels"),
    "platforms": ("heels", "shoes", "Platform ayakkabı", "Platform shoes"),
    "mules": ("sandals", "shoes", "Arkası açık ayakkabı", "Mules"),
    "espadrilles": ("sandals", "shoes", "Espadril", "Espadrilles"),
    "slides": ("sandals", "shoes", "Terlik", "Slides"),
    "thong_sandals": ("sandals", "shoes", "Parmak arası sandalet", "Thong sandals"),
    "court_sneakers": ("sneakers", "shoes", "Retro sneaker", "Retro court sneakers"),
    "clogs": ("loafers", "shoes", "Süet sabo", "Suede clogs"),
    "heeled_boots": ("boots", "shoes", "Topuklu bot", "Heeled ankle boots"),
    "lined_boots": ("boots", "shoes", "Kürklü kısa bot", "Fur-lined short boots"),
    "shearling_boots": ("boots", "shoes", "Kürk astarlı bot", "Shearling-lined boots"),
    "platform_shearling": ("boots", "shoes", "Platform kürklü bot", "Platform shearling boots"),
    "shearling_slippers": ("loafers", "shoes", "Kürklü terlik", "Shearling slippers"),
    "skate_shoes": ("sneakers", "shoes", "Kaykay ayakkabısı", "Skate shoes"),
    "suede_loafers": ("loafers", "shoes", "Süet loafer", "Suede loafers"),
    "bit_loafers": ("loafers", "shoes", "Tokalı loafer", "Bit loafers"),
    "moccasins": ("loafers", "shoes", "Süet mokasen", "Suede moccasins"),
    # ---- accessories
    "tote": ("bag", "accessory", "Büyük çanta", "Tote bag"),
    "crossbody": ("bag", "accessory", "Çapraz çanta", "Crossbody bag"),
    "shoulder_bag": ("bag", "accessory", "Omuz çantası", "Shoulder bag"),
    "messenger_bag": ("bag", "accessory", "Postacı çantası", "Messenger bag"),
    "backpack": ("bag", "accessory", "Sırt çantası", "Backpack"),
    "clutch": ("bag", "accessory", "El çantası", "Clutch"),
    "bucket_hat": ("cap", "accessory", "Balıkçı şapkası", "Bucket hat"),
    "headband": ("cap", "accessory", "Saç bandı", "Headband"),
    "beret": ("beanie", "accessory", "Fransız beresi", "Beret"),
    "silk_scarf": ("scarf", "accessory", "Fular", "Silk scarf"),
    "gloves": ("scarf", "accessory", "Eldiven", "Gloves"),
    "tie": ("belt", "accessory", "Kravat", "Tie"),
    "wide_belt": ("belt", "accessory", "Kalın kemer", "Wide belt"),
    "tights": ("belt", "accessory", "Külotlu çorap", "Tights"),
    "bracelet": ("watch", "accessory", "Bileklik", "Bracelet"),
    "ring": ("watch", "accessory", "Yüzük", "Ring"),
    "earrings": ("necklace", "accessory", "Küpe", "Earrings"),
    "eyeglasses": ("sunglasses", "accessory", "Gözlük", "Eyeglasses"),
    "duffel": ("bag", "accessory", "Spor çantası", "Gym duffel"),
    "straw_bag": ("bag", "accessory", "Hasır çanta", "Straw bag"),
    "steel_watch": ("watch", "accessory", "Çelik saat", "Steel watch"),
    "tinted_glasses": ("sunglasses", "accessory", "Açık camlı gözlük", "Light-lens glasses"),
}

# Photographed after the first version that knew the detailed types, by the version of the app that brought them: an app
# says which it has (schemas `types_version`). A new batch gets the next number, here and in the app's TYPES_VERSION.
BATCHES: dict[int, set[str]] = {
    2: {"knit_polo", "high_neck_tank", "zip_training_top", "suede_jacket", "windbreaker", "overshirt", "athletic_shorts", "jersey_shorts",
        "ruffle_mini", "wrap_skort", "denim_mini", "court_sneakers", "clogs", "heeled_boots", "duffel", "straw_bag",
        "layered_tee", "rugby_shirt", "flannel_shirt", "striped_polo", "kimono", "lined_boots", "skate_shoes"},
    3: {"shearling_boots", "platform_shearling", "shearling_slippers"},
    4: {"shawl_cardigan", "wide_pleated", "suede_loafers", "bit_loafers", "moccasins", "steel_watch", "tinted_glasses"},
}
SINCE = {t: version for version, types in BATCHES.items() for t in types}

# Women's section only, although their basic type is worn by everyone. (Kinds of dress, skirt, heels, blouse and necklace
# are in that section through their basic type.)
WOMENSWEAR_EXTRA = {
    "crop_tee", "fur_coat", "tweed_jacket", "leggings", "knee_boots", "slouch_boots", "ballet_flats", "mules", "clutch",
    "headband", "beret", "wide_belt", "tights", "zip_training_top", "heeled_boots", "straw_bag", "kimono", "lined_boots", "platform_shearling",
}


def basic(gtype: str) -> str:
    """The basic type a detailed one belongs to; anything else stays as it is."""
    return MORE[gtype][0] if gtype in MORE else gtype


def family(types: set[str]) -> set[str]:
    """These basic types with all their detailed ones."""
    return types | {t for t, spec in MORE.items() if spec[0] in types}
