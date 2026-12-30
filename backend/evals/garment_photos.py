"""Shoot the neutral garment photos the app recolours instead of drawings (one per garment type).

    python -m evals.garment_photos --only tshirt,jacket --out ../garment-shots [--env .env] [--take 2]

Every piece is shot once in one plain colour: grey cloth, or green where some parts must keep their own colour
(white soles, metal, lenses), so evals/build_garments.py can tell those parts from the cloth.
Needs FAL_KEY. Costs real money: --ledger (shared with evals/look_photos.py) adds up every shot and stops at the budget.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import os
import sys
from pathlib import Path

import httpx

from evals.product_compare import load_env
from evals.shot_models import BUDGET_USD, CUT_USD, MODELS, Ledger, draw

GREY = "plain solid mid-light grey (#A8A8A8)"
GREEN = "plain solid bright green (#3FAE5A)"
FLAT = "laid flat, perfectly symmetrical, seen straight from above"
TOP = FLAT + ", both sleeves straight and spread slightly away from the body"
LEGS = FLAT + ", both legs straight and slightly apart, no belt"
SHOE = "a single shoe (just ONE, not a pair) in clean side profile, toe pointing left"

# type: (what it is, pose, cloth colour)
SHOTS: dict[str, tuple[str, str, str]] = {
    "tshirt": ("heavyweight cotton crew-neck t-shirt, relaxed boxy fit", TOP, GREY),
    "longsleeve": ("long-sleeve cotton crew-neck top, regular fit, ribbed cuffs", TOP, GREY),
    "knit": ("fine merino wool crew-neck sweater, ribbed collar, cuffs and hem, visible knit texture", TOP, GREY),
    "shirt": ("long-sleeve cotton poplin button-up shirt, classic collar, tone-on-tone buttons, fully buttoned", TOP, GREY),
    "polo": ("short-sleeve cotton pique polo shirt, two tone-on-tone buttons", TOP, GREY),
    "blouse": ("women's silk crepe blouse with a V neckline, soft gathers and long sleeves with narrow cuffs", TOP, GREY),
    "tank": ("ribbed cotton tank top, sleeveless", FLAT, GREY),
    "hoodie": ("heavyweight cotton pullover hoodie, tonal drawstrings, kangaroo pocket", TOP, GREY),
    "cardigan": ("fine wool V-neck cardigan, tone-on-tone buttons, fully buttoned, two patch pockets", TOP, GREY),
    "jacket": ("short Harrington jacket with a collar, closed zip, side pockets, ribbed hem and cuffs", TOP, GREY),
    "blazer": ("single-breasted wool blazer, notch lapels, two tone-on-tone buttons, buttoned", TOP, GREY),
    "coat": ("long wool overcoat reaching the knee, notch lapels, single-breasted, buttoned", TOP, GREY),
    "puffer": ("short quilted down puffer jacket, stand collar, closed zip", TOP, GREY),
    "jeans": ("straight-leg raw denim jeans, five pockets, unwashed, the same even tone from waist to hem, no fading, no whiskers, no rips", LEGS, GREY),
    "trousers": ("tailored wool trousers with a pressed crease, straight leg", LEGS, GREY),
    "joggers": ("cotton jersey joggers, elastic waist with drawstring, ribbed ankle cuffs", LEGS, GREY),
    "shorts": ("cotton chino shorts, above the knee", LEGS, GREY),
    "skirt": ("A-line midi skirt with a narrow waistband and soft folds", FLAT, GREY),
    "dress": ("simple sleeveless midi dress, round neckline, defined waist", FLAT, GREY),
    "sneakers": ("low-top matte leather sneaker, green upper and green laces, white rubber sole", SHOE, GREEN),
    "boots": ("matte leather lace-up ankle boot, green leather upper, dark brown rubber sole", SHOE, GREEN),
    "loafers": ("matte leather penny loafer, green leather upper, thin dark brown sole", SHOE, GREEN),
    "heels": ("pointed-toe pump with a mid stiletto heel, all matte green leather", SHOE, GREEN),
    "sandals": ("flat leather sandal with two straps, green straps, tan leather sole", SHOE, GREEN),
    "bag": ("structured matte green leather top-handle handbag, front view, standing upright, small gold metal clasp", "front view", GREEN),
    "cap": ("cotton baseball cap, curved brim, three-quarter front view", "front view", GREY),
    "beanie": ("ribbed wool beanie with a folded cuff", "front view", GREY),
    "scarf": ("wool scarf with short fringes, neatly folded once lengthwise and draped in a loop", FLAT, GREY),
    "watch": ("small wristwatch with a green matte leather strap, round gold metal case, white dial with thin hands; both ends of "
              "the strap are visible, with the gold buckle at the top end and the pointed tip at the bottom end",
              "strap laid straight and vertical, seen straight from above, wide empty margin above and below the strap", GREEN),
    "sunglasses": ("sunglasses with a thick green acetate frame and black lenses", "front view, arms folded open behind", GREEN),
    "belt": ("green leather belt with a gold metal buckle", "rolled into one neat coil, buckle in front, three-quarter view", GREEN),
    "necklace": ("fine gold chain necklace with one small round green stone pendant", "laid in a neat U shape, seen from above", GREEN),
    # ---- the detailed types of December 2026 (app/garment_types.py)
    "oversize_tee": ("oversized heavyweight cotton crew-neck t-shirt, dropped shoulders, very wide boxy body, elbow-length sleeves", TOP, GREY),
    "crop_tee": ("women's very short cropped cotton t-shirt, clearly wider than it is long, straight hem ending right under the chest, short sleeves", TOP, GREY),
    "turtleneck": ("fine merino wool turtleneck sweater, folded high collar, long sleeves", TOP, GREY),
    "vneck_knit": ("fine wool V-neck sweater, ribbed V neckline, cuffs and hem", TOP, GREY),
    "sweater_vest": ("sleeveless knitted V-neck sweater vest, ribbed armholes and hem", FLAT, GREY),
    "cable_knit": ("chunky crew-neck wool sweater with thick cable-knit braids on the front and sleeves", TOP, GREY),
    "sweatshirt": ("heavyweight cotton crew-neck sweatshirt without a hood, ribbed collar, cuffs and hem", TOP, GREY),
    "half_zip": ("fine-knit half-zip sweater with a stand collar, the zip runs from the collar to mid-chest only and is half open", TOP, GREY),
    "zip_hoodie": ("cotton hoodie with a full-length closed metal zip, hood, two front pockets, tonal drawstrings", TOP, GREY),
    "camp_shirt": ("short-sleeve camp-collar shirt with an open flat notched collar, boxy fit, tone-on-tone buttons", TOP, GREY),
    "denim_shirt": ("long-sleeve denim shirt with two flap chest pockets and pointed yoke, unwashed, even tone", TOP, GREY),
    "linen_shirt": ("loose long-sleeve linen button-up shirt, visible slubby linen texture, relaxed collar", TOP, GREY),
    "henley": ("long-sleeve waffle-knit henley top, collarless with a three-button placket", TOP, GREY),
    "waistcoat": ("tailored wool waistcoat, sleeveless, V neckline, five tone-on-tone buttons, two welt pockets, pointed hem", FLAT, GREY),
    "jersey": ("short-sleeve mesh football jersey, V-neck collar, loose fit, completely blank with no number and no badge", TOP, GREY),
    "camisole": ("women's satin camisole top with thin straps and a soft cowl neckline", FLAT, GREY),
    "lace_cami": ("women's opaque satin camisole top with thin straps and wide lace trim along the neckline and hem", FLAT, GREY),
    "bodysuit": ("women's opaque sleeveless square-neck jersey top bodysuit, smooth and fitted, e-shop ghost packshot", FLAT, GREY),
    "off_shoulder": ("women's off-shoulder long-sleeve knitted top with a wide folded neckline", TOP, GREY),
    "ruffle_blouse": ("women's cotton blouse with a ruffled collar, a ruffled button front and long puffed sleeves", TOP, GREY),
    "peplum_top": ("women's short-sleeve top fitted to the waist with a flared peplum hem", TOP, GREY),
    "trench": ("double-breasted knee-length cotton trench coat, storm flap, shoulder tabs, tied fabric belt", TOP, GREY),
    "peacoat": ("hip-length double-breasted wool peacoat, wide lapels, large tone-on-tone buttons, buttoned", TOP, GREY),
    "fur_coat": ("long faux-fur coat, thick plush fluffy pile, wide collar, closed front", TOP, GREY),
    "denim_jacket": ("denim trucker jacket, two chest flap pockets, metal buttons, buttoned, unwashed, even tone", TOP, GREY),
    "leather_jacket": ("leather biker jacket, asymmetric closed metal zip, notched lapels, belt loops at the hem, matte green leather, silver zips", TOP, GREEN),
    "bomber": ("nylon bomber jacket, ribbed stand collar, cuffs and hem, closed zip, sleeve pocket", TOP, GREY),
    "raincoat": ("hooded waterproof shell jacket, taped closed zip, two pockets, adjustable cuffs, matte technical fabric", TOP, GREY),
    "gilet": ("sleeveless quilted down gilet, stand collar, closed zip, two pockets", FLAT, GREY),
    "suede_fringe": ("western suede jacket with long fringes across the chest and along both sleeves, closed front", TOP, GREY),
    "varsity": ("wool varsity jacket, green body, cream-white leather sleeves, striped ribbed collar and hem, snap buttons, no letters and no patches", TOP, GREEN),
    "track_jacket": ("retro zip-up track jacket, stand collar, closed zip, exactly one single wide white band down each sleeve from collar to cuff, green fabric", TOP, GREEN),
    "work_jacket": ("cotton canvas chore jacket, three large patch pockets, flat collar, tone-on-tone buttons", TOP, GREY),
    "db_blazer": ("double-breasted wool blazer, wide peak lapels, six tone-on-tone buttons, buttoned", TOP, GREY),
    "tweed_jacket": ("women's short collarless boucle tweed jacket, four patch pockets, frayed trim, chunky woven texture", TOP, GREY),
    "parka": ("thigh-length hooded parka with a drawstring waist, storm flap and four large pockets, closed", TOP, GREY),
    "long_puffer": ("ankle-length quilted down puffer coat, very long and narrow like a sleeping bag coat, twice as long as its sleeves, stand collar, closed zip", TOP, GREY),
    "wide_trousers": ("high-waist wide-leg fluid wool trousers, very wide straight legs", LEGS, GREY),
    "pleated_trousers": ("wool trousers with double front pleats at the waistband, tapered straight leg, pressed crease", LEGS, GREY),
    "chinos": ("cotton twill chinos, slanted side pockets, straight leg, no crease", LEGS, GREY),
    "linen_pants": ("loose linen trousers with a drawstring waist, visible slubby linen texture", LEGS, GREY),
    "cargo": ("loose cotton cargo trousers with large flap pockets on both thighs", LEGS, GREY),
    "wide_joggers": ("wide-leg cotton jersey sweatpants with open hems, drawstring waist", LEGS, GREY),
    "leggings": ("women's high-waist full-length sports leggings, smooth matte stretch fabric", LEGS, GREY),
    "slim_jeans": ("slim-fit denim jeans, narrow legs, five pockets, even tone, no fading, no rips", LEGS, GREY),
    "baggy_jeans": ("very baggy wide denim jeans, low crotch, long stacked hems, five pockets, even tone, no fading, no rips", LEGS, GREY),
    "flared_jeans": ("high-waist flared denim jeans, tight thighs, wide bell bottoms, five pockets, even tone, no fading", LEGS, GREY),
    "denim_shorts": ("denim shorts, five pockets, raw hem, mid-thigh, even tone, no fading, no rips", LEGS, GREY),
    "tailored_shorts": ("tailored wool shorts with front pleats and a pressed crease, just above the knee", LEGS, GREY),
    "long_denim_shorts": ("baggy denim shorts reaching below the knee, very wide legs, five pockets, even tone, no fading", LEGS, GREY),
    "mini_skirt": ("short A-line mini skirt with a narrow waistband", FLAT, GREY),
    "pleated_skirt": ("knee-length skirt with sharp narrow knife pleats all around, plain waistband", FLAT, GREY),
    "pencil_skirt": ("knee-length straight fitted pencil skirt, narrow waistband", FLAT, GREY),
    "denim_skirt": ("knee-length straight denim skirt, front button placket, five pockets, even tone, no fading", FLAT, GREY),
    "maxi_skirt": ("ankle-length flowing satin skirt, elastic waist, soft vertical folds", FLAT, GREY),
    "ruffle_skirt": ("tiered midi skirt with three rows of ruffles", FLAT, GREY),
    "mini_dress": ("short long-sleeve fitted mini dress, round neckline, ending mid-thigh", TOP, GREY),
    "maxi_dress": ("ankle-length sleeveless cotton maxi dress, loose straight skirt", FLAT, GREY),
    "shirt_dress": ("knee-length long-sleeve shirt dress, collar, full button front, tied fabric belt", TOP, GREY),
    "knit_dress": ("long-sleeve ribbed knit midi dress, fitted, crew neck", TOP, GREY),
    "slip_dress": ("satin midi slip dress with thin straps and a soft V neckline, bias cut, opaque", FLAT, GREY),
    "ruffle_dress": ("midi dress with short ruffled sleeves and a tiered ruffled skirt, defined waist", FLAT, GREY),
    "jumpsuit": ("sleeveless tailored one-piece jumpsuit, V neckline, fabric belt, wide full-length legs", FLAT, GREY),
    "overalls": ("denim bib overalls, chest pocket, shoulder straps with metal buckles, straight full-length legs, even tone", LEGS, GREY),
    "high_tops": ("high-top canvas sneaker covering the ankle, green canvas, white laces, white rubber sole and toe cap, no ankle patch", SHOE, GREEN),
    "chunky_sneakers": ("chunky low-top sneaker with a thick layered white sole, green leather upper with padded panels", SHOE, GREEN),
    "runners": ("sleek running shoe, green mesh upper, green laces, thick white foam sole", SHOE, GREEN),
    "chelsea": ("Chelsea ankle boot, smooth matte green leather, black elastic side panel, pull tab, low dark sole", SHOE, GREEN),
    "work_boots": ("rugged lace-up combat boot reaching above the ankle, green leather, metal eyelets, chunky black lug sole", SHOE, GREEN),
    "knee_boots": ("tall knee-high boot with a straight smooth shaft and a low block heel, matte green leather, dark sole", SHOE, GREEN),
    "slouch_boots": ("tall slouchy suede boot with a softly wrinkled shaft and a low heel, green suede, dark sole", SHOE, GREEN),
    "oxfords": ("lace-up leather oxford dress shoe with a cap toe, matte green leather, thin dark brown sole", SHOE, GREEN),
    "ballet_flats": ("women's ballet flat with a rounded toe and a tiny bow, matte green leather, thin tan sole", SHOE, GREEN),
    "block_heels": ("closed-toe pump with a sturdy mid block heel, matte green leather", SHOE, GREEN),
    "kitten_heels": ("pointed-toe slingback shoe with a very low thin kitten heel, matte green leather", SHOE, GREEN),
    "platforms": ("platform Mary Jane shoe with a strap, a thick black platform sole and a high block heel, green leather", SHOE, GREEN),
    "mules": ("backless closed-toe mule with a low block heel, matte green leather", SHOE, GREEN),
    "espadrilles": ("flat canvas espadrille slip-on, green canvas upper, natural braided jute rope sole", SHOE, GREEN),
    "slides": ("flat slide sandal with one wide strap over the foot, green strap, dark cork-coloured footbed", SHOE, GREEN),
    "thong_sandals": ("flat leather thong sandal with thin green straps between the toes, tan leather sole", SHOE, GREEN),
    "tote": ("large open leather tote bag with two long shoulder handles, green leather", "front view, standing upright", GREEN),
    "crossbody": ("small rectangular leather crossbody bag with a flap and a long thin strap, green leather, gold buckle", "front view, strap arranged in a neat arc above", GREEN),
    "shoulder_bag": ("slim curved leather shoulder bag with one short strap, green leather, small gold metal hardware", "front view, strap standing up", GREEN),
    "messenger_bag": ("canvas and leather messenger bag with a wide flap, two buckles and a long shoulder strap, green", "front view, strap arranged in a neat arc above", GREEN),
    "backpack": ("minimal canvas backpack with a front zip pocket and a top handle, green, dark metal zips", "front view, standing upright", GREEN),
    "clutch": ("small flat satin envelope clutch bag, green, gold metal clasp", "front view", GREEN),
    "bucket_hat": ("cotton bucket hat with a stitched downward brim", "front view", GREY),
    "headband": ("wide padded velvet headband for hair", "front view, standing upright in an arch", GREY),
    "beret": ("soft wool felt beret with a tiny stem on top, slightly tilted", "three-quarter front view", GREY),
    "silk_scarf": ("small silk neckerchief rolled into a narrow band and tied in one loose knot, forming a round neck loop at the top with two short pointed ends fanning out below the knot", "front view, laid flat, symmetrical", GREY),
    "gloves": ("pair of soft leather gloves, green leather, laid side by side with the fingers up", FLAT, GREEN),
    "tie": ("silk necktie with a neat knot, hanging straight down, full length visible", "front view", GREY),
    "wide_belt": ("wide leather waist belt with a large round gold metal buckle, green leather", "closed in a loop, buckle in front, front view", GREEN),
    "tights": ("pair of sheer-matt hosiery tights with feet, full length, two long slim legs ending in closed toes, narrow waistband", FLAT + ", both legs straight, side by side and full length", GREY),
    "bracelet": ("shiny yellow-gold metal chain bracelet with one large round green cabochon stone set in gold in the middle; every chain link is yellow gold", "laid in a neat circle, seen from above, the stone at the bottom", GREEN),
    "ring": ("gold signet ring with an oval green stone", "standing upright, three-quarter front view, large in frame", GREEN),
    "earrings": ("pair of medium gold hoop earrings, each with one small round green stone drop", "side by side, front view", GREEN),
    "eyeglasses": ("round eyeglasses with a thin green acetate frame and fully clear lenses", "front view, arms folded open behind", GREEN),
    # ---- the pieces seen most on people but missing here (Pinterest look, 27 December 2026)
    "knit_polo": ("long-sleeve fine-knit polo sweater, short buttoned placket, green knit body and sleeves, cream-white knitted collar and cuffs", TOP, GREEN),
    "high_neck_tank": ("women's sleeveless high-neck ribbed knit top, high round collar, cut-in shoulders, opaque, e-shop ghost packshot", FLAT, GREY),
    "zip_training_top": ("women's fitted full-zip sports jacket, slim waist, stand collar, thumbhole cuffs, smooth matte stretch fabric, closed zip", TOP, GREY),
    "suede_jacket": ("short waist-length suede jacket, soft matte napped suede, pointed shirt collar, closed zip, two welt pockets, no fringes", TOP, GREY),
    "windbreaker": ("light crinkled nylon windbreaker jacket, stand collar with a rolled hood, closed zip, elastic cuffs and hem, loose fit", TOP, GREY),
    "overshirt": ("thick wool flannel overshirt, shirt collar, full button front with tone-on-tone buttons, two flap chest pockets, straight hem", TOP, GREY),
    "athletic_shorts": ("woven nylon running shorts, elastic drawstring waist, short side slits, light crinkled fabric, mid-thigh length", LEGS, GREY),
    "jersey_shorts": ("heavyweight cotton jersey sweat shorts, elastic drawstring waist, wide legs ending just above the knee, soft sweatshirt fabric", LEGS, GREY),
    "ruffle_mini": ("very short mini skirt made of three wide gathered ruffle tiers, elastic waist, light cotton, clearly wider than it is long", FLAT, GREY),
    "wrap_skort": ("very short tailored skort, a flat asymmetric wrap panel across the front over shorts, clean waistband, clearly wider than it is long", FLAT, GREY),
    "denim_mini": ("very short straight denim mini skirt, zip fly with one button, five pockets, even tone, no fading, clearly wider than it is long", FLAT, GREY),
    "court_sneakers": ("slim low-profile retro indoor court sneaker, green suede upper with a T-shaped toe overlay, green laces, thin flat caramel gum rubber sole, plain sides without any stripes", SHOE, GREEN),
    "clogs": ("backless suede clog with a closed rounded toe and one buckled strap, green suede, thick natural cork sole", SHOE, GREEN),
    "heeled_boots": ("women's pointed-toe ankle boot with a slim mid-height heel, matte green leather, thin dark sole", SHOE, GREEN),
    "duffel": ("horizontal barrel-shaped gym duffel bag, about twice as wide as it is tall, green nylon, round end panels, long dark metal zip along the top, two short carry handles",
               "side view, lying lengthwise on its long side, handles up", GREEN),
    "straw_bag": ("woven straw basket tote bag, clearly visible raffia weave, two short rounded handles", "front view, standing upright", GREY),
    # ---- picked from the look at the sixteen newer styles (27 December 2026)
    "lined_boots": ("women's short pull-on suede ankle boot, green suede upper, thick cream-white shearling lining folded out as a fluffy cuff at the top, flat thick beige rubber sole", SHOE, GREEN),
    "kimono": ("women's long open-front kimono robe jacket reaching the knee, fluid matte viscose crepe, wide straight sleeves, hanging open without buttons or belt, narrow band along the front edges",
               TOP, GREY),
    "layered_tee": ("green short-sleeve crew-neck t-shirt worn over a plain cream-white long-sleeve t-shirt, laid out together as one layered top: the long cream-white sleeves come out of the short green sleeves, a thin cream-white edge shows at the neck and hem",
                    TOP, GREEN),
    "skate_shoes": ("low-top skate shoe with a wide puffy padded tongue and collar, rounded toe cap, green suede upper, thick flat cream-white laces, flat thick cream-white rubber cupsole, plain sides without any stripes", SHOE, GREEN),
    "rugby_shirt": ("long-sleeve heavy cotton rugby shirt, broad horizontal stripes alternating green and cream-white across the body and sleeves, plain cream-white woven collar and short placket, ribbed cream-white cuffs", TOP, GREEN),
    "flannel_shirt": ("thick brushed-cotton lumberjack flannel shirt, shirt collar, full button front with tone-on-tone buttons, two button-flap chest pockets, large buffalo check of light grey and dark charcoal grey squares", TOP,
                      "light grey and dark charcoal grey check"),
    "striped_polo": ("short-sleeve fine-knit polo sweater, open knit collar without buttons, thin horizontal stripes alternating green and cream-white across the body and sleeves, plain green collar, ribbed green hem and cuffs", TOP, GREEN),
    # ---- sheepskin shoes (27 December 2026)
    "shearling_boots": ("classic pull-on sheepskin boot reaching mid-calf, straight wide shaft standing upright, green suede outside, no folded cuff, only a narrow edge of cream-white shearling visible around the top opening, rounded toe, visible seams, thin flat light beige rubber sole", SHOE, GREEN),
    "platform_shearling": ("women's very low ankle-height sheepskin boot on a thick chunky flat platform sole about 5 cm high, green suede upper, no folded cuff, a narrow edge of cream-white shearling at the ankle opening, rounded toe, light beige foam platform", SHOE, GREEN),
    "shearling_slippers": ("backless slip-on slipper with a closed rounded toe and an open heel, green suede upper, thick fluffy cream-white shearling lining showing around the opening and on the footbed, flat light beige rubber sole", SHOE, GREEN),
    # ---- old money menswear (31 December 2026)
    "steel_watch": ("men's sports wristwatch with a brushed stainless-steel integrated link bracelet and an octagonal steel case, matte green dial with slim steel hour markers and hands, no text on the dial; the bracelet is closed and seen from the front, only its upper and lower links showing",
                    "standing upright, exactly front view, large in frame", GREEN),
    "suede_loafers": ("men's soft suede slip-on summer loafer, plain apron toe without any strap or metal, green suede upper, thin flat cream-white rubber sole", SHOE, GREEN),
    "bit_loafers": ("polished leather loafer with a slim silver metal snaffle bar across the front, green leather upper, low dark brown stacked heel and thin dark sole", SHOE, GREEN),
    "wide_pleated": ("men's tailored wool trousers, two deep front pleats on each side, high waist with belt loops, wide straight legs of the same width from thigh to hem, pressed crease", LEGS, GREY),
    "tinted_glasses": ("vintage panto-shaped glasses with a thick acetate frame in a mottled tortoiseshell of light and dark green, two tiny silver rivets at each hinge, pale beige lightly tinted lenses", "front view, arms folded open behind", GREEN),
    "shawl_cardigan": ("men's collarless open-front cardigan jacket in dense smooth milled wool, wide plain band running around the neck and down both front edges, two tone-on-tone buttons low on the front, hanging slightly open and showing nothing underneath", TOP, GREY),
    "moccasins": ("men's lace-up suede moccasin shoe with a raised hand-stitched seam around a square-ish toe, two pairs of eyelets, green suede upper and green laces, flat thick natural beige crepe rubber sole", SHOE, GREEN),
}
PATTERNED = {"rugby_shirt", "flannel_shirt", "striped_polo"}  # stripes and checks that belong to the piece itself


def prompt_for(kind: str) -> str:
    what, pose, colour = SHOTS[kind]
    # one sentence for all made the gold chain of a bracelet green too
    paint = (f"Colour of the material: {colour}, one single even colour." if colour == GREY
             else f"Colours of the material: {colour}." if colour != GREEN
             else f"The parts described as green are {colour}, one single even colour; every other part keeps its own described colour.")
    return (
        f"E-commerce product photo of one {what}. {paint} {pose}. "
        "The whole item is in frame and fills about 85% of it; it is the only object in the image. "
        "Seamless pure white #FFFFFF background, flat shadowless studio light, no cast shadow, "
        "realistic material texture with natural folds, freshly pressed, premium fashion e-shop packshot, sharp focus. "
        "No person, no mannequin, no hanger, no brand label, no text, no logo, no print, no watermark"
        + (", no other colours or patterns than described." if kind in PATTERNED else ", no pattern.")
    )


def png_uri(im) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


async def shoot(client: httpx.AsyncClient, kind: str, take: int, out: Path, model: str) -> None:
    from PIL import Image

    from app import images

    data = await draw(client, model, prompt_for(kind), False, 4100 + take)
    raw = Image.open(io.BytesIO(data)).convert("RGB")
    raw.save(out / f"{kind}-{take}.webp", quality=95)
    cut = await images.remove_background(png_uri(raw))
    if not cut:
        print(f"{kind}: shot ok, background not removed")
        return
    im = Image.open(io.BytesIO(base64.b64decode(cut.split(",", 1)[1])))
    im.save(out / f"{kind}-{take}-cut.webp", quality=95, exact=True)
    print(f"{kind}: ok {im.size}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", required=True, help="comma separated garment types")
    ap.add_argument("--out", required=True)
    ap.add_argument("--take", type=int, default=1, help="another number gives another photo")
    ap.add_argument("--model", choices=sorted(MODELS), default="flux2pro")
    ap.add_argument("--ledger", type=Path, help="the shared money ledger (default: ledger.json in --out)")
    ap.add_argument("--budget", type=float, default=BUDGET_USD, help="USD this ledger may reach, when less was agreed")
    ap.add_argument("--env", default=".env")
    args = ap.parse_args()
    load_env(args.env)
    if not os.getenv("FAL_KEY"):
        sys.exit("FAL_KEY is needed")
    kinds = [k.strip() for k in args.only.split(",") if k.strip()]
    if unknown := [k for k in kinds if k not in SHOTS]:
        sys.exit(f"unknown types: {unknown}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(args.ledger or out / "ledger.json", args.budget)
    limit = asyncio.Semaphore(3)

    async with httpx.AsyncClient(timeout=300) as client:
        async def one(k: str) -> None:
            async with limit:
                if (out / f"{k}-{args.take}.webp").exists():
                    return print(f"{k}: already shot")
                if not ledger.book(f"{k}-{args.take}", args.model, MODELS[args.model][1] + CUT_USD):
                    return print(f"{k}: not shot, the budget is used up")
                try:
                    await shoot(client, k, args.take, out, args.model)
                except Exception as exc:
                    print(f"{k}: failed {type(exc).__name__} {str(exc)[:220]}")

        await asyncio.gather(*(one(k) for k in kinds))
    print(f"spent so far: ${ledger.spent():.2f} of ${ledger.budget:.2f}")


if __name__ == "__main__":
    asyncio.run(main())
