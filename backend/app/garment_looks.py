"""What the app's own photo of each garment type shows, in the words an image model follows.

The pieces view draws a suggested piece from its type (mobile/assets/garments), the realistic photo is drawn from words. Both
have to be the same garment: "Örme polo" is long-sleeved with a cream collar in the app, so it is in the photo too. The words
come from the recipes the app's photos were shot with (evals/garment_photos.py) without their colour; a new type needs a line here.
"""

from __future__ import annotations

import re

from .catalog import GARMENTS
from .garment_types import MORE

LOOKS: dict[str, str] = {
    "tshirt": "heavyweight cotton crew-neck t-shirt, relaxed boxy fit",
    "longsleeve": "long-sleeve cotton crew-neck top, regular fit, ribbed cuffs",
    "shirt": "long-sleeve cotton poplin button-up shirt, classic collar, tone-on-tone buttons, fully buttoned",
    "polo": "short-sleeve cotton pique polo shirt, two tone-on-tone buttons",
    "blouse": "silk crepe blouse with a V neckline, soft gathers and long sleeves with narrow cuffs",
    "tank": "ribbed cotton tank top, sleeveless",
    "knit": "fine merino wool crew-neck sweater, ribbed collar, cuffs and hem, visible knit texture",
    "hoodie": "heavyweight cotton pullover hoodie, tonal drawstrings, kangaroo pocket",
    "cardigan": "fine wool V-neck cardigan, tone-on-tone buttons, fully buttoned, two patch pockets",
    "jacket": "short Harrington jacket with a collar, closed zip, side pockets, ribbed hem and cuffs",
    "blazer": "single-breasted wool blazer, notch lapels, two tone-on-tone buttons, buttoned",
    "coat": "long wool overcoat reaching the knee, notch lapels, single-breasted, buttoned",
    "puffer": "short quilted down puffer jacket, stand collar, closed zip",
    "jeans": "straight-leg raw denim jeans, five pockets, unwashed, the same even tone from waist to hem, no fading, no whiskers, no rips",
    "trousers": "tailored wool trousers with a pressed crease, straight leg",
    "shorts": "cotton chino shorts, above the knee",
    "skirt": "A-line midi skirt with a narrow waistband and soft folds",
    "joggers": "cotton jersey joggers, elastic waist with drawstring, ribbed ankle cuffs",
    "dress": "simple sleeveless midi dress, round neckline, defined waist",
    "sneakers": "low-top matte leather sneaker with laces and a white rubber sole",
    "boots": "matte leather lace-up ankle boot, leather upper, dark brown rubber sole",
    "shawl_cardigan": "collarless open-front cardigan jacket in dense smooth wool, wide plain band around the neck and down both front edges, two low buttons",
    "wide_pleated": "tailored wool trousers with two deep front pleats on each side, high waist, wide straight legs from thigh to hem, pressed crease",
    "suede_loafers": "soft suede slip-on loafer with a plain apron toe, no strap or metal, thin flat cream-white rubber sole",
    "bit_loafers": "polished leather loafer with a slim silver metal bar across the front, low dark brown heel and thin dark sole",
    "moccasins": "lace-up suede moccasin shoe with a raised hand-stitched seam around the toe, flat thick natural beige crepe sole",
    "steel_watch": "sports wristwatch with a brushed stainless-steel link bracelet, octagonal steel case and slim steel hour markers",
    "tinted_glasses": "vintage panto-shaped glasses with a thick tortoiseshell acetate frame and pale beige lightly tinted lenses",
    "loafers": "matte leather penny loafer, leather upper, thin dark brown sole",
    "heels": "pointed-toe pump with a mid stiletto heel, all matte leather",
    "sandals": "flat leather sandal with two straps and a tan leather sole",
    "bag": "structured matte leather top-handle handbag, small gold metal clasp",
    "cap": "cotton baseball cap with a curved brim",
    "beanie": "ribbed wool beanie with a folded cuff",
    "scarf": "wool scarf with short fringes",
    "watch": "small wristwatch with a matte leather strap, round gold metal case and white dial with thin hands",
    "sunglasses": "sunglasses with a thick acetate frame and black lenses",
    "belt": "leather belt with a gold metal buckle",
    "necklace": "fine gold chain necklace with one small round stone pendant",
    "oversize_tee": "oversized heavyweight cotton crew-neck t-shirt, dropped shoulders, very wide boxy body, elbow-length sleeves",
    "crop_tee": "very short cropped cotton t-shirt, straight hem ending right under the chest, short sleeves",
    "turtleneck": "fine merino wool turtleneck sweater, folded high collar, long sleeves",
    "vneck_knit": "fine wool V-neck sweater, ribbed V neckline, cuffs and hem",
    "sweater_vest": "sleeveless knitted V-neck sweater vest, ribbed armholes and hem",
    "cable_knit": "chunky crew-neck wool sweater with thick cable-knit braids on the front and sleeves",
    "sweatshirt": "heavyweight cotton crew-neck sweatshirt without a hood, ribbed collar, cuffs and hem",
    "half_zip": "fine-knit half-zip sweater with a stand collar, the zip runs from the collar to mid-chest only and is half open",
    "zip_hoodie": "cotton hoodie with a full-length closed metal zip, hood, two front pockets, tonal drawstrings",
    "camp_shirt": "short-sleeve camp-collar shirt with an open flat notched collar, boxy fit, tone-on-tone buttons",
    "denim_shirt": "long-sleeve denim shirt with two flap chest pockets and pointed yoke, even tone",
    "linen_shirt": "loose long-sleeve linen button-up shirt, visible slubby linen texture, relaxed collar",
    "henley": "long-sleeve waffle-knit henley top, collarless with a three-button placket",
    "waistcoat": "tailored wool waistcoat, sleeveless, V neckline, five tone-on-tone buttons, two welt pockets, pointed hem",
    "jersey": "short-sleeve mesh football jersey, V-neck collar, loose fit, completely blank with no number and no badge",
    "camisole": "satin camisole top with thin straps and a soft cowl neckline",
    "lace_cami": "opaque satin camisole top with thin straps and wide lace trim along the neckline and hem",
    "bodysuit": "opaque sleeveless square-neck jersey top bodysuit, smooth and fitted",
    "off_shoulder": "off-shoulder long-sleeve knitted top with a wide folded neckline",
    "ruffle_blouse": "cotton blouse with a ruffled collar, a ruffled button front and long puffed sleeves",
    "peplum_top": "short-sleeve top fitted to the waist with a flared peplum hem",
    "knit_polo": "long-sleeve fine-knit polo sweater, short buttoned placket, contrasting cream-white knitted collar and cuffs",
    "high_neck_tank": "sleeveless high-neck ribbed knit top, high round collar, cut-in shoulders, opaque",
    "zip_training_top": "fitted full-zip sports jacket, slim waist, stand collar, thumbhole cuffs, smooth matte stretch fabric, closed zip",
    "layered_tee": "short-sleeve crew-neck t-shirt worn over a plain cream-white long-sleeve t-shirt as one layered top, the long cream-white sleeves coming out of the short sleeves",
    "rugby_shirt": "long-sleeve heavy cotton rugby shirt, broad horizontal stripes alternating with cream-white across the body and sleeves, plain cream-white woven collar and short placket, ribbed cream-white cuffs",
    "flannel_shirt": "thick brushed-cotton long-sleeve lumberjack flannel shirt, shirt collar, full button front, two button-flap chest pockets, large two-tone buffalo check",
    "striped_polo": "short-sleeve fine-knit polo sweater, open knit collar without buttons, thin horizontal stripes alternating with cream-white across the body and sleeves, ribbed hem and cuffs",
    "trench": "double-breasted knee-length cotton trench coat, storm flap, shoulder tabs, tied fabric belt",
    "peacoat": "hip-length double-breasted wool peacoat, wide lapels, large tone-on-tone buttons, buttoned",
    "fur_coat": "long faux-fur coat, thick plush fluffy pile, wide collar, closed front",
    "denim_jacket": "denim trucker jacket, two chest flap pockets, metal buttons, buttoned, unwashed, even tone",
    "leather_jacket": "leather biker jacket, asymmetric closed metal zip, notched lapels, belt loops at the hem, silver zips",
    "bomber": "nylon bomber jacket, ribbed stand collar, cuffs and hem, closed zip, sleeve pocket",
    "raincoat": "hooded waterproof shell jacket, taped closed zip, two pockets, adjustable cuffs, matte technical fabric",
    "gilet": "sleeveless quilted down gilet, stand collar, closed zip, two pockets",
    "suede_fringe": "western suede jacket with long fringes across the chest and along both sleeves, closed front",
    "varsity": "wool varsity jacket with cream-white leather sleeves, striped ribbed collar and hem, snap buttons, no letters and no patches",
    "track_jacket": "retro zip-up track jacket, stand collar, closed zip, exactly one single wide white band down each sleeve from collar to cuff",
    "work_jacket": "cotton canvas chore jacket, three large patch pockets, flat collar, tone-on-tone buttons",
    "db_blazer": "double-breasted wool blazer, wide peak lapels, six tone-on-tone buttons, buttoned",
    "tweed_jacket": "short collarless boucle tweed jacket, four patch pockets, frayed trim, chunky woven texture",
    "parka": "thigh-length hooded parka with a drawstring waist, storm flap and four large pockets, closed",
    "long_puffer": "ankle-length quilted down puffer coat, very long and narrow like a sleeping bag coat, twice as long as its sleeves, stand collar, closed zip",
    "suede_jacket": "short waist-length suede jacket, soft matte napped suede, pointed shirt collar, closed zip, two welt pockets, no fringes",
    "windbreaker": "light crinkled nylon windbreaker jacket, stand collar with a rolled hood, closed zip, elastic cuffs and hem, loose fit",
    "overshirt": "thick wool flannel overshirt, shirt collar, full button front with tone-on-tone buttons, two flap chest pockets, straight hem",
    "kimono": "long open-front kimono robe jacket reaching the knee, fluid matte viscose crepe, wide straight sleeves, hanging open without buttons or belt, narrow band along the front edges",
    "wide_trousers": "high-waist wide-leg fluid wool trousers, very wide straight legs",
    "pleated_trousers": "wool trousers with double front pleats at the waistband, tapered straight leg, pressed crease",
    "chinos": "cotton twill chinos, slanted side pockets, straight leg, no crease",
    "linen_pants": "loose linen trousers with a drawstring waist, visible slubby linen texture",
    "cargo": "loose cotton cargo trousers with large flap pockets on both thighs",
    "wide_joggers": "wide-leg cotton jersey sweatpants with open hems, drawstring waist",
    "leggings": "high-waist full-length sports leggings, smooth matte stretch fabric",
    "slim_jeans": "slim-fit denim jeans, narrow legs, five pockets, even tone, no fading, no rips",
    "baggy_jeans": "very baggy wide denim jeans, low crotch, long stacked hems, five pockets, even tone, no fading, no rips",
    "flared_jeans": "high-waist flared denim jeans, tight thighs, wide bell bottoms, five pockets, even tone, no fading",
    "denim_shorts": "denim shorts, five pockets, raw hem, mid-thigh, even tone, no fading, no rips",
    "tailored_shorts": "tailored wool shorts with front pleats and a pressed crease, just above the knee",
    "long_denim_shorts": "baggy denim shorts reaching below the knee, very wide legs, five pockets, even tone, no fading",
    "mini_skirt": "short A-line mini skirt with a narrow waistband",
    "pleated_skirt": "knee-length skirt with sharp narrow knife pleats all around, plain waistband",
    "pencil_skirt": "knee-length straight fitted pencil skirt, narrow waistband",
    "denim_skirt": "knee-length straight denim skirt, front button placket, five pockets, even tone, no fading",
    "maxi_skirt": "ankle-length flowing satin skirt, elastic waist, soft vertical folds",
    "ruffle_skirt": "tiered midi skirt with three rows of ruffles",
    "athletic_shorts": "woven nylon running shorts, elastic drawstring waist, short side slits, light crinkled fabric, mid-thigh length",
    "jersey_shorts": "heavyweight cotton jersey sweat shorts, elastic drawstring waist, wide legs ending just above the knee, soft sweatshirt fabric",
    "ruffle_mini": "very short mini skirt made of three wide gathered ruffle tiers, elastic waist, light cotton",
    "wrap_skort": "very short tailored skort, a flat asymmetric wrap panel across the front over shorts, clean waistband",
    "denim_mini": "very short straight denim mini skirt, zip fly with one button, five pockets, even tone, no fading",
    "mini_dress": "short long-sleeve fitted mini dress, round neckline, ending mid-thigh",
    "maxi_dress": "ankle-length sleeveless cotton maxi dress, loose straight skirt",
    "shirt_dress": "knee-length long-sleeve shirt dress, collar, full button front, tied fabric belt",
    "knit_dress": "long-sleeve ribbed knit midi dress, fitted, crew neck",
    "slip_dress": "satin midi slip dress with thin straps and a soft V neckline, bias cut, opaque",
    "ruffle_dress": "midi dress with short ruffled sleeves and a tiered ruffled skirt, defined waist",
    "jumpsuit": "sleeveless tailored one-piece jumpsuit, V neckline, fabric belt, wide full-length legs",
    "overalls": "denim bib overalls, chest pocket, shoulder straps with metal buckles, straight full-length legs, even tone",
    "high_tops": "high-top canvas sneaker covering the ankle, white laces, white rubber sole and toe cap, no ankle patch",
    "chunky_sneakers": "chunky low-top sneaker with a thick layered white sole, leather upper with padded panels",
    "runners": "sleek running shoe, mesh upper, laces, thick white foam sole",
    "chelsea": "Chelsea ankle boot, smooth matte leather, black elastic side panel, pull tab, low dark sole",
    "work_boots": "rugged lace-up combat boot reaching above the ankle, leather, metal eyelets, chunky black lug sole",
    "knee_boots": "tall knee-high boot with a straight smooth shaft and a low block heel, leather, dark sole",
    "slouch_boots": "tall slouchy suede boot with a softly wrinkled shaft and a low heel, suede, dark sole",
    "oxfords": "lace-up leather oxford dress shoe with a cap toe, thin dark brown sole",
    "ballet_flats": "ballet flat with a rounded toe and a tiny bow, leather, thin tan sole",
    "block_heels": "closed-toe pump with a sturdy mid block heel, leather",
    "kitten_heels": "pointed-toe slingback shoe with a very low thin kitten heel, leather",
    "platforms": "leather platform Mary Jane shoe with a strap, a thick black platform sole and a high block heel",
    "mules": "backless closed-toe mule with a low block heel, leather",
    "espadrilles": "flat canvas espadrille slip-on, canvas upper, natural braided jute rope sole",
    "slides": "flat slide sandal with one wide strap over the foot and a dark cork-coloured footbed",
    "thong_sandals": "flat leather thong sandal with thin straps between the toes, tan leather sole",
    "court_sneakers": "slim low-profile retro indoor court sneaker, suede upper with a T-shaped toe overlay, laces, thin flat caramel gum rubber sole, plain sides without any stripes",
    "clogs": "backless suede clog with a closed rounded toe and one buckled strap, suede, thick natural cork sole",
    "heeled_boots": "pointed-toe ankle boot with a slim mid-height heel, leather, thin dark sole",
    "lined_boots": "short pull-on suede ankle boot, suede upper, thick cream-white shearling lining folded out as a fluffy cuff at the top, flat thick beige rubber sole",
    "shearling_boots": "classic pull-on sheepskin boot reaching mid-calf, straight wide shaft standing upright, suede outside, no folded cuff, only a narrow edge of cream-white shearling visible around the top opening, rounded toe, visible seams, thin flat light beige rubber sole",
    "platform_shearling": "very low ankle-height sheepskin boot on a thick chunky flat platform sole about 5 cm high, suede upper, no folded cuff, a narrow edge of cream-white shearling at the ankle opening, rounded toe, light beige foam platform",
    "shearling_slippers": "backless slip-on slipper with a closed rounded toe and an open heel, suede upper, thick fluffy cream-white shearling lining showing around the opening and on the footbed, flat light beige rubber sole",
    "skate_shoes": "low-top skate shoe with a wide puffy padded tongue and collar, rounded toe cap, suede upper, thick flat cream-white laces, flat thick cream-white rubber cupsole, plain sides without any stripes",
    "tote": "large open leather tote bag with two long shoulder handles",
    "crossbody": "small rectangular leather crossbody bag with a flap and a long thin strap, gold buckle",
    "shoulder_bag": "slim curved leather shoulder bag with one short strap, small gold metal hardware",
    "messenger_bag": "canvas and leather messenger bag with a wide flap, two buckles and a long shoulder strap",
    "backpack": "minimal canvas backpack with a front zip pocket and a top handle, dark metal zips",
    "clutch": "small flat satin envelope clutch bag with a gold metal clasp",
    "bucket_hat": "cotton bucket hat with a stitched downward brim",
    "headband": "wide padded velvet headband for hair",
    "beret": "soft wool felt beret with a tiny stem on top, slightly tilted",
    "silk_scarf": "small silk neckerchief tied in one loose knot with two short pointed ends",
    "gloves": "pair of soft leather gloves",
    "tie": "silk necktie",
    "wide_belt": "wide leather waist belt with a large round gold metal buckle",
    "tights": "pair of sheer-matt hosiery tights with feet, full length, two long slim legs ending in closed toes, narrow waistband",
    "bracelet": "yellow-gold metal chain bracelet with one large round stone set in gold in the middle",
    "ring": "gold signet ring with an oval stone",
    "earrings": "pair of medium gold hoop earrings, each with one small round stone drop",
    "eyeglasses": "round eyeglasses with a thin acetate frame and fully clear lenses",
    "duffel": "horizontal barrel-shaped gym duffel bag, about twice as wide as it is tall, nylon, round end panels, long dark metal zip along the top, two short carry handles",
    "straw_bag": "woven straw basket tote bag, clearly visible raffia weave, two short rounded handles",
}


_SHUT = re.compile(r", (?:fully buttoned|buttoned|closed zip|closed front|closed)(?=,|$)")


def look(gtype: str, worn: bool = False) -> str:
    """The piece in words; `worn` on a model, where a coat or jacket is open over the rest instead of buttoned up flat."""
    words = LOOKS.get(gtype) or gtype.replace("_", " ").strip() or "garment"
    arms = sleeves(gtype)
    if arms and not _ARMS.search(words):
        words += f", {_ARM_WORDS[arms]}"
    if worn and GARMENTS.get(gtype) == "outer":
        return _SHUT.sub("", words) + ", worn open"
    return words


# What a piece's name may promise, and the types whose photo shows it. A name that says otherwise is replaced.
_SHORT_SLEEVE = {"tshirt", "polo", "oversize_tee", "crop_tee", "camp_shirt", "jersey", "peplum_top", "striped_polo", "layered_tee", "ruffle_dress"}
_SLEEVELESS = {"tank", "sweater_vest", "waistcoat", "camisole", "lace_cami", "bodysuit", "high_neck_tank", "dress", "maxi_dress", "slip_dress",
               "jumpsuit", "overalls", "gilet"}
_TOPS = {"longsleeve", "knit", "shirt", "blouse", "hoodie", "cardigan", "turtleneck", "vneck_knit", "cable_knit", "sweatshirt", "half_zip", "zip_hoodie",
         "denim_shirt", "linen_shirt", "henley", "off_shoulder", "ruffle_blouse", "knit_polo", "zip_training_top", "rugby_shirt", "flannel_shirt",
         "mini_dress", "shirt_dress", "knit_dress", "layered_tee"}
_LONG_COATS = {"coat", "trench", "fur_coat", "parka", "long_puffer", "kimono"}
# Sleeves have to be said for every piece: left out, the model photo gave a cardigan the short sleeves of the polo under it.
_ARMS = re.compile(r"\b(?:long|short)[- ]sleeve|sleeveless|\blong (?:\w+ )?sleeves|elbow-length sleeves|short ruffled sleeves|thin straps", re.I)
_ARM_WORDS = {"long": "long sleeves down to the wrists", "short": "short sleeves ending above the elbow", "none": "sleeveless"}


def sleeves(gtype: str) -> str:
    """"long", "short" or "none" as the app's photo of the type shows it; empty for what has no sleeves to speak of."""
    if GARMENTS.get(gtype) not in ("top", "outer", "one_piece"):
        return ""
    return "short" if gtype in _SHORT_SLEEVE else "none" if gtype in _SLEEVELESS else "long"


_PROMISES: list[tuple[str, set[str], set[str]]] = [  # (words, types that show it, types the words are checked on)
    (r"kısa kollu|short[- ]sleeved?", _SHORT_SLEEVE, _SHORT_SLEEVE | _SLEEVELESS | _TOPS),
    (r"uzun kollu|long[- ]sleeved?", _TOPS, _SHORT_SLEEVE | _SLEEVELESS | _TOPS),
    (r"kolsuz|sleeveless", _SLEEVELESS, _SHORT_SLEEVE | _SLEEVELESS | _TOPS),
    (r"balıkçı yaka|boğazlı|turtleneck|roll[- ]neck", {"turtleneck"}, {"knit", "turtleneck", "cable_knit", "vneck_knit", "longsleeve", "sweatshirt", "half_zip"}),
    (r"v yaka|v[- ]neck", {"vneck_knit", "sweater_vest", "cardigan", "waistcoat", "jersey", "blouse", "slip_dress", "jumpsuit"},
     {"knit", "tshirt", "longsleeve", "cable_knit", "sweatshirt", "oversize_tee", "vneck_knit"}),
    (r"yarım fermuarlı|half[- ]zip", {"half_zip"}, {"knit", "sweatshirt", "longsleeve", "half_zip", "turtleneck", "hoodie"}),
    (r"kapüşonlu|hooded", {"hoodie", "zip_hoodie", "raincoat", "parka", "windbreaker"}, {"sweatshirt", "knit", "longsleeve", "jacket", "puffer", "coat", "long_puffer", "bomber"}),
    (r"kısa|cropped|short", set(), _LONG_COATS),
    (r"uzun|long", _LONG_COATS, {"peacoat", "puffer", "jacket", "bomber", "denim_jacket", "leather_jacket", "suede_jacket"}),
    (r"mini", {"mini_skirt", "ruffle_mini", "wrap_skort", "denim_mini", "mini_dress"},
     {"skirt", "pleated_skirt", "pencil_skirt", "denim_skirt", "maxi_skirt", "ruffle_skirt", "dress", "maxi_dress", "shirt_dress", "knit_dress", "slip_dress"}),
    (r"maksi|maxi", {"maxi_skirt", "maxi_dress"}, {"skirt", "mini_skirt", "pleated_skirt", "pencil_skirt", "dress", "mini_dress", "shirt_dress", "knit_dress", "slip_dress"}),
    (r"bol paça|geniş paça|wide[- ]leg", {"wide_trousers", "wide_pleated", "wide_joggers", "baggy_jeans", "jumpsuit", "linen_pants"}, {"trousers", "jeans", "joggers", "pleated_trousers", "chinos", "slim_jeans"}),
]


def promises_kept(gtype: str, name: str) -> bool:
    """False when a piece's name says something its photo in the app doesn't show ("Kısa kollu örme polo")."""
    low = name.replace("I", "ı").replace("İ", "i").lower()
    return not any(gtype in checked and gtype not in shows and re.search(rf"(?<!\w)(?:{words})(?!\w)", low) for words, shows, checked in _PROMISES)


def true_name(gtype: str, name: str, locale: str) -> str:
    """The name, or the type's own one when it promises what the app's photo doesn't show."""
    if promises_kept(gtype, name):
        return name
    if gtype in MORE:
        return MORE[gtype][2 if locale == "tr" else 3]
    from .fallback import WARDROBE  # imported late: it imports the code that imports us

    k = 2 if locale == "tr" else 1
    known = (p[k] for places in WARDROBE.values() for pieces in places.values() for p in pieces if p[0] == gtype)
    return next((n for n in known if promises_kept(gtype, n)), name)
