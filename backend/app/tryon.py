"""Dress a model in the user's own wardrobe pieces, one tap at a time (Premium Plus).

Every look is drawn from scratch: our own model photo (assets/tryon/<fit>.jpg: an adult in a plain tank top and shorts)
plus the user's photo of every piece worn. Drawing the next piece over the look so far was tried (Dec 2026) and spoiled what
was already on: with no photo of them, a half-zip became an open jacket and its logo another brand's. The person stays the
same because the model photo does.

Pieces have layers: a sweater goes over a T-shirt, a jacket over both. The edit models take four reference photos, the model
being one of them, so with more than three pieces two of them share a photo, side by side.

Claude describes the pieces first (details for the prompt), then compares the drawing with the user's photos. The cheap,
fast model goes first; a serious fault (missing or different garment, wrong colour, another brand's logo,
broken body) is redrawn once by the
stronger one. A pullover drawn as an open jacket is one too: with a T-shirt under it the model liked to open it up to show
the shirt (Dec 2026), so the front of every top is read from its photo, and a T-shirt that a closed top hides is only
described, not shown to the model. The same goes for a jacket with four sleeves (each arm in one, an empty one beside it).
A shirt with nothing under it is worn buttoned: the model left it open over
its own tank top. Colours follow the wardrobe's measured colour, not the photo's light: a brown jacket came out olive.
A shirt can also go over a T-shirt, open or
buttoned as the user says (`worn_open`); buttoned, it hides the T-shirt like a pullover does. With a sweater, cardigan or
waistcoat on it is always buttoned, so no more than three tops ever need a photo.
The top seen at the waist is tucked in or left out as the user says (`TryOnPiece.tuck`); left out, it covers a belt.
A black piece that came out charcoal, a white one that came out cream and a label the photo doesn't have are small ones.
Smaller differences are told to the user piece by piece instead. Image data is never logged.

The realistic photo of an outfit (`outfit_photo`) is drawn and checked the same way, from the pictures in its pieces view. It has no
model photo to keep: the prompt describes the person, so all four reference photos are for the pieces. Until Dec 2026 it was
drawn from words ("charcoal" for a black sweater, "no logos" for shoes with one) and nobody compared it with the pieces.
"""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import os
import re
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path

import httpx
from PIL import Image, ImageOps

from . import images, pictures
from .catalog import family
from .garment_color import black_or_white, colour_name, oklch
from .garment_looks import look, sleeves
from .patterns import described
from .retint import retint
from .schemas import SHIRTS, UNDER_SHIRT, TryOnPiece, TryOnRequest, TryOnVerdict, tryon_layer

log = logging.getLogger("sensea.tryon")

MODELS = [m.strip() for m in os.getenv("SENSEA_TRYON_MODELS", "fal-ai/flux-2/flash/edit,fal-ai/flux-2/edit").split(",")
          if m.strip()]
# the same for the photo of an outfit
LOOK_MODELS = [m.strip() for m in os.getenv("SENSEA_LOOK_MODELS", "fal-ai/flux-2/flash/edit,fal-ai/flux-2/edit").split(",")
               if m.strip()]
MAX_TRIES = 2  # the first drawing and one more after a serious fault
PHOTOS = 3  # reference photos for the pieces; the fourth is the model
SERIOUS = {"missing", "other_garment", "colour", "wrong_logo", "closure", "sleeves", "unworn", "shape"}
HIDEABLE = family({"tshirt", "longsleeve", "tank"})  # no collar: a closed top leaves only the neckline to see
CLOSED = family({"knit", "hoodie"}) - {"half_zip", "zip_hoodie"}  # pulled over the head
UPPER = ["base", "shirt", "one_piece", "mid", "outer"]  # inner to outer
INNER_FIRST = [*UPPER, "bottom", "shoes", "accessory"]
_AT_WAIST = re.compile(r"\b(belts?|buckles?|waist\w*|high-rise|mid-rise|low-rise|drawstrings?|fly|buttons?)\b", re.I)
_EXACT = {"black": ", deep black, not charcoal or grey", "white": ", clean white, not cream or off-white"}
# Where an accessory goes on the person: without it a watch was drawn giant, lying on the floor (Dec 31 2026)
_WORN_AT = [({"ring"}, "on one finger"), ({"earrings"}, "on the ears"), ({"gloves"}, "on both hands"), ({"tie"}, "around the shirt collar"),
            ({"tights"}, "on the legs"), (family({"watch"}), "strapped around one wrist"), (family({"sunglasses"}), "on the face"),
            (family({"cap", "beanie"}), "on the head"), (family({"scarf", "necklace"}), "around the neck"),
            (family({"belt"}), "around the waist"), (family({"bag"}), "carried in one hand or on the shoulder")]
ASSETS = Path(__file__).parent / "assets" / "tryon"

STOCK_WEAR = "a plain opaque light-grey crew-neck tank top and plain opaque light-grey mid-thigh shorts, barefoot"


def stock_prompt(fit: str) -> str:
    """How our own model photos were made (evals/tryon_models.py)."""
    who = "woman" if fit == "womenswear" else "man"
    return (
        f"Full-body e-commerce catalogue photograph of an adult {who} in their late twenties, a professional fashion "
        f"model, wearing only basic layers: {STOCK_WEAR}. No other clothing, no jewellery, no logos, no text. Neutral "
        "friendly expression, relaxed upright pose facing the camera, arms slightly away from the body, legs slightly "
        "apart. Head-to-toe framing with space above the head and below the feet. Plain seamless light warm-grey studio "
        "backdrop, soft even lighting, sharp focus, realistic skin and fabric. No watermark."
    )


@lru_cache(maxsize=4)
def stock_photo(fit: str) -> bytes | None:
    """An account without a clothing section ("unisex") gets the man."""
    path = ASSETS / f"{'womenswear' if fit == 'womenswear' else 'menswear'}.jpg"
    return path.read_bytes() if path.exists() else None


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=90)


def _uri(image_b64: str) -> str:
    return image_b64 if image_b64.startswith("data:") else f"data:image/jpeg;base64,{image_b64}"


def _order(p: TryOnPiece) -> int:
    return INNER_FIRST.index(tryon_layer(p.slot, p.type))


def _name(p: TryOnPiece) -> str:
    return f"{colour_name(p.color_hex)} {images._garment(p.type)}"


def worn_at(type_: str) -> str:
    return next((where for types, where in _WORN_AT if type_ in types), "on the body")


def _hue_words(hx: str) -> str:
    """A yellowish brown kept coming out as reddish chocolate, whatever its hex code said."""
    lightness, chroma, hue = oklch(hx)
    return ", a yellowish olive-toned brown, not reddish and not chocolate" if 67 <= hue <= 100 and chroma >= 0.03 and lightness < 0.6 else ""


def _light_wash(p: TryOnPiece) -> str:
    """Light jeans came out a shade or two darker in every drawing of the trials (Dec 31 2026)."""
    return ", a pale light wash, not mid blue and not dark" if p.type in family({"jeans"}) and oklch(p.color_hex)[0] >= 0.65 else ""


def _covered(p: TryOnPiece, pieces: list[TryOnPiece]) -> bool:
    layer = tryon_layer(p.slot, p.type)
    return layer in UPPER and any(tryon_layer(q.slot, q.type) in UPPER[UPPER.index(layer) + 1:] for q in pieces)


def _front(p: TryOnPiece, n: int, fronts: list[str] | None) -> str:
    """"closed", "half_zip", "full_opening" or "" (not an upper-body piece, or unknown)."""
    if tryon_layer(p.slot, p.type) not in UPPER:
        return ""
    return (fronts[n] if fronts else "") or ("closed" if p.type in CLOSED else "")


def _hidden(pieces: list[TryOnPiece], fronts: list[str] | None) -> set[int]:
    """Pieces (by index) that can't be seen: a T-shirt that a pullover, a half-zip or a buttoned shirt covers, and a belt
    under a top that is left out."""
    untucked = any(p.tuck == "out" for p in pieces)
    buttoned = any(tryon_layer(p.slot, p.type) == "shirt" and not p.worn_open for p in pieces)
    closed = any(tryon_layer(p.slot, p.type) == "mid" and _front(p, n, fronts) in ("closed", "half_zip")
                 for n, p in enumerate(pieces))
    return {n for n, p in enumerate(pieces) if (closed and p.type in HIDEABLE) or (buttoned and p.type in UNDER_SHIRT)
            or (untucked and p.type == "belt")}


def _groups(pieces: list[TryOnPiece], hidden: set[int] = frozenset(), lost: set[int] = frozenset(),
            photos: int = PHOTOS, look: bool = False) -> list[list[int]]:
    """Which pieces (by index) share a reference photo: one each up to `photos`, then pairs. A covered top shares with shoes or
    trousers, never with another top: a shirt and a sweater side by side swapped logos (Dec 2026). The sweater under a jacket
    keeps a photo of its own if it can: sharing one with the trousers it was left out twice (Dec 30 2026). So does a piece
    that the first drawing `lost`. In an outfit's photo (`look`) the shoes come last to share: a watch in the same picture as
    the shoes was drawn on the floor beside them."""
    left = set(range(len(pieces))) - hidden
    if len(left) <= photos:
        return [[n] for n in sorted(left)]
    layers = [tryon_layer(p.slot, p.type) for p in pieces]
    seen = {n for n in left if layers[n] == "mid" and "outer" in layers}  # through the jacket's open front
    tops = sorted((n for n in left if layers[n] in UPPER), key=lambda n: (n in lost, n in seen, -n))
    covered = [n for n in sorted(left - seen - lost) if _covered(pieces[n], pieces)]
    lower = sorted((n for n in left if layers[n] not in UPPER),
                   key=lambda n: (n in lost, (("accessory", "bottom", "shoes") if look else ("shoes", "accessory", "bottom")).index(layers[n])))
    pairs = []
    for more in reversed(range(len(left) - photos)):  # pairs still to make after this one: each starts with one of `lower`
        if not lower or not (covered or len(lower) > 1 or tops):
            break
        first = lower.pop(0)
        second = covered[0] if covered else lower[0] if len(lower) > more else tops[0]
        for pool in (covered, lower, tops):
            if second in pool:
                pool.remove(second)
        left -= {first, second}
        pairs.append(sorted([first, second]))
    return sorted(pairs + [[n] for n in left])


def _side_by_side(uris: list[str]) -> str:
    sheet = Image.new("RGB", (768 * len(uris), 1024), "white")
    for i, uri in enumerate(uris):
        im = ImageOps.exif_transpose(pictures.load(base64.b64decode(uri.split(",", 1)[1]))).convert("RGB")
        im = ImageOps.contain(im, (748, 1004))
        sheet.paste(im, (768 * i + (768 - im.width) // 2, (1024 - im.height) // 2))
    buf = io.BytesIO()
    sheet.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _arms(top: TryOnPiece) -> str:
    """The sleeves of the outermost garment. A short or sleeveless one follows its photo: "ending at the wrist" was said of
    every piece, T-shirts too, until Dec 2026."""
    arms = sleeves(top.type)
    if arms == "none":
        return (f"The {_name(top)} gets no sleeves its photo doesn't show: the arms are bare or in the sleeves of the garment "
                "underneath. No empty or hanging sleeve, and nothing draped over the shoulders.")
    end = ("each ending at the wrist with the hand coming out of it" if arms != "short" else
           "each exactly as long as in its own photo: a short sleeve ends above the elbow, and below it comes the bare forearm "
           "or the longer sleeve of the garment underneath")
    return ("Both arms are inside the sleeves. Exactly two sleeves of the outermost garment are visible, one on each arm, "
            f"{end}. No second, empty or hanging sleeve, and nothing draped over the shoulders.")


def _waist(pieces: list[TryOnPiece]) -> str:
    """Whether the top is inside or outside the trousers or skirt; nothing when the user wasn't asked."""
    top = next((p for p in pieces if p.tuck), None)
    if not top:
        return ""
    bottom = next(p for p in pieces if tryon_layer(p.slot, p.type) == "bottom")
    if top.tuck == "in":
        out = (f"The {_name(top)} is tucked in: its hem is inside the waistband of the {_name(bottom)} all the way round, with a "
               "clean line at the waist. The whole waistband is visible and no part of the hem hangs over it.")
        if any(p.type in ("belt", "wide_belt") for p in pieces):
            out += " The belt is worn at that waistband, in full view."
    else:
        out = (f"The {_name(top)} is worn untucked: its whole hem hangs loose outside the {_name(bottom)} at hip level, the way the "
               "grey tank top hangs over the shorts in image 1, and covers the waistband, the button and any belt. The "
               f"{_name(bottom)} can be seen only from below that hem. No part of the {_name(top)} is tucked in.")
    over = next((p for p in pieces if p.worn_open), None)
    return out + (f" The open {_name(over)} always hangs loose outside, never tucked in." if over else "")


def _layering(pieces: list[TryOnPiece], fronts: list[str] | None = None, coat_open: bool = False) -> str:
    """Which upper-body piece goes over which, and how each one closes in its photo. `coat_open`: a jacket or coat is worn
    open over the rest, though the app's photo of it is closed."""
    upper = [(n, p) for n, p in enumerate(pieces) if tryon_layer(p.slot, p.type) in UPPER]
    hidden, out = _hidden(pieces, fronts), []
    pulled = next((p for n, p in upper if tryon_layer(p.slot, p.type) == "mid" and _front(p, n, fronts) in ("closed", "half_zip")), None)
    for n, p in upper:
        front = _front(p, n, fronts)
        if tryon_layer(p.slot, p.type) in ("mid", "outer") and front in ("closed", "half_zip"):
            out.append(f"The {_name(p)} is a pullover: its front is one closed, unbroken piece of fabric from chest to hem"
                       + (", with only a short zip at the neck" if front == "half_zip" else ", with no zip or buttons")
                       + ". Never draw it as an open or zip-up jacket.")
    for _, p in upper:
        # left open, a shirt with nothing under it shows the model's own tank top. Shirts only: a wrap dress, a V-neck or an
        # off-shoulder top is open by design and must not be closed up
        if p.type not in SHIRTS or p.worn_open:
            continue
        if pulled:  # told at length how its front is buttoned, the model drew that front and left the sweater out
            continue
        out.append(f"The {_name(p)} is worn done up: every button, zip or snap it has is fastened from the chest "
                   f"down to the {'waistband' if p.tuck == 'in' else 'hem'}, even if it is open in its photo; at most the top button is undone. Its two front edges "
                   "meet, and no grey tank top or bare chest shows between them.")
    for (a, under), (b, over) in zip(upper, upper[1:]):
        if a in hidden and tryon_layer(over.slot, over.type) == "shirt":
            continue  # not a word about it: told of a T-shirt underneath, the model opened the buttoned shirt to show it
        if a in hidden:
            out.append(f"The {_name(under)} is under the {_name(over)}: at most a thin edge of its neckline shows, no print.")
        elif over.worn_open:
            out.append(f"The {_name(over)} is worn open over the {_name(under)}, like a light jacket: every button is undone and "
                       "its two front edges hang apart from collar to hem. Between them the "
                       f"{_name(under)} is visible from neckline to {'waistband' if under.tuck == 'in' else 'hem'}, with its own colour and print.")
        elif over is pulled and under.type in SHIRTS:
            out.append(f"The {_name(over)} is worn over the {_name(under)} and covers its whole front: only the collar comes out at "
                       f"the neckline, with at most a thin edge at the cuffs and hem. No button or front of the {_name(under)} "
                       "shows on the chest or belly.")
        elif (under is pulled or (coat_open and over.slot == "outer")) and _front(over, b, fronts) not in ("closed", "half_zip"):
            out.append(f"The {_name(over)} is worn open over the {_name(under)}: between its front edges the {_name(under)} covers "
                       "the chest and belly, from neckline to hem.")
        elif _front(over, b, fronts) in ("closed", "half_zip"):
            out.append(f"The {_name(over)} is worn over the {_name(under)}, of which only the collar, cuffs or hem show.")
        else:
            out.append(f"The {_name(over)} is worn over the {_name(under)}, which shows only where it naturally would "
                       f"(collar, open front{'' if under.tuck == 'in' else ', hem'}).")
        if tryon_layer(over.slot, over.type) == "shirt":
            out.append(f"The sleeves of the {_name(under)} are inside the sleeves of the {_name(over)}, never on top of them.")
    if upper:
        out.append(_arms(upper[-1][1]))
    if waist := _waist(pieces):
        out.append(waist)
    return " ".join(out)


def _below_waist(details: str) -> str:
    """Notes on trousers or a skirt without what the top hanging over them covers."""
    return ", ".join(p for x in re.split(r"[,;.]", details) if (p := x.strip()) and not _AT_WAIST.search(p))


def build_prompt(pieces: list[TryOnPiece], groups: list[list[int]], details: list[str] | None = None, fix: str = "",
                 fronts: list[str] | None = None, lost: set[int] = frozenset(), person: str = "") -> str:
    """The model is image 1; `groups` says which pieces are in image 2, 3 and 4. `lost`: left out of the first drawing.
    With a `person` in words there is no model photo, and the pieces start at image 1."""
    lines = []
    loose = next((p for p in pieces if p.tuck == "out"), None)  # said first too: at the end alone it was drawn tucked in
    for image, group in enumerate(groups, 1 if person else 2):
        for side, n in zip(("Left half of image", "Right half of image") if len(group) > 1 else ("Image",), group):
            d = (details[n] if details else "").strip().rstrip(".")
            if loose and tryon_layer(pieces[n].slot, pieces[n].type) == "bottom":  # a belt or waistband named here gets drawn
                d = _below_waist(d)
            cut = images.cut_words(pieces[n].slot, pieces[n].cut)
            lines.append(f"{side} {image}: the {_name(pieces[n])}, main colour {pieces[n].color_hex}{_EXACT.get(black_or_white(pieces[n].color_hex), '')}"
                         + ((_hue_words(pieces[n].color_hex) or _light_wash(pieces[n])) if person else "")
                         + (f" ({d})" if d else "") + "."
                         + (f" Worn {worn_at(pieces[n].type)} at its real, natural size, never lying on the floor or standing apart."
                            if person and pieces[n].slot == "accessory" else "")
                         + (f" Its owner says how it fits when worn, whatever the photo suggests: {cut}." if cut else ""))
    layering, hidden = _layering(pieces, fronts, bool(person)), _hidden(pieces, fronts)
    tops = [_name(p) for n, p in enumerate(pieces) if tryon_layer(p.slot, p.type) in UPPER and n not in hidden]
    shod = any(p.slot == "shoes" for p in pieces)
    prompt = (
        (f"Fashion catalogue photograph of {person} wearing the garments shown in the images, all of them at once. " if person else
         "Dress the person in image 1 in the garments shown in the other images, all of them at once. ")
        + (f"The upper body wears {len(tops)} layers, from the inside out: {', then '.join(tops)}. None is left out. "
           if len(tops) > 2 else "")
        + "".join(f"The {_name(pieces[n])} was left out of an earlier attempt: this time it must be plainly visible. " for n in sorted(lost))
        + (f"The {_name(loose)} hangs loose over the hips, untucked. " if loose else "") + " ".join(lines)
        + (f" Standing, relaxed natural pose, facing the camera, {images.FRAMING if shod else images.FRAMING_NO_SHOES}. Plain seamless "
           "light warm-grey studio backdrop, soft even light." if person else
           " Keep the same person: same face, hair, body, skin, pose, framing, light and studio background as image 1.")
        + (f" {layering.replace('no grey tank top or bare chest shows', 'no bare chest shows') if person else layering}" if layering else "")
        + ("" if person else " The plain grey tank top and shorts are only a base layer: they stay where nothing else is worn and never show "
        "under or below a garment that covers them.")
        + " Reproduce each garment faithfully: the main colour given by its hex code (the light in "
        "the photo may tint it), "
        "same cut, closure, looseness, leg width, length, fabric, pattern, and "
        "the same logos and lettering in the same place and size, each only on its own garment. Do not add any label, "
        "tag, logo or lettering that its photo does not show: a plain hem, pocket or chest stays plain. Do not add any "
        "zip, lining, belt, garment or accessory that is not listed. Take only the garments "
        f"from the {'' if person else 'other '}images; ignore the beds, blankets, hangers, hands and people in them. The garments are clean, ironed and worn naturally. "
        + ("Each garment is the very item in its image, not a similar one of the same colour: same collar, shoulders, fastening, pockets, "
           "cuffs, hem and length. " if person else "The whole body stays in frame, head to toe. ") + "Photorealistic fabric and skin. No watermark."
        + (f" An earlier attempt was rejected: {fix.rstrip('.')}. Avoid exactly this." if fix else "")
    )
    for p in pieces if person else []:  # "dark brown" in words won over the hex code
        if _hue_words(p.color_hex):
            prompt = prompt.replace(_name(p), f"olive brown {images._garment(p.type)}")
    return prompt


async def _draw(client: httpx.AsyncClient, model: str, prompt: str, uris: list[str]) -> str:
    r = await images.fal_post(client, model, {
        "prompt": prompt, "image_urls": uris, "image_size": {"width": 768, "height": 1024}, "num_images": 1,
        "output_format": "jpeg", "enable_safety_checker": True,
        "sync_mode": True})  # the image comes back inline
    if r.status_code >= 300:
        log.warning("try-on failed: model=%s status=%s body=%s", model, r.status_code, images._snippet(r.text))
        r.raise_for_status()
    js = r.json()
    if any(js.get("has_nsfw_concepts") or []):  # the checker blacks the image out
        raise RuntimeError("blocked by the safety checker")
    url = js["images"][0]["url"]
    if url.startswith("data:"):
        return url
    img = await client.get(url)
    img.raise_for_status()
    return "data:image/jpeg;base64," + base64.b64encode(img.content).decode()


# How each drawing of this request came about, for what an image really costs: "draw" the first, "redraw" after a fault was
# found in it, "fallback" when the first model gave nothing. A request that wants to know puts a list here.
made: ContextVar[list[str] | None] = ContextVar("made", default=None)


def _faults(report: dict) -> list[str]:
    out = [f"{p['type']}: {p['problem'] or p['broken']}" for p in report["pieces"] if p["broken"] in SERIOUS]
    return out + [x for x in (report.get("tuck"), report["body"]) if x]


async def try_on(pieces: list[TryOnPiece], fit: str, locale: str, describe=None,
                 check=None, early=None, person: str = "", models: list[str] | None = None) -> tuple[str | None, list[TryOnVerdict], int]:
    """(JPEG data URI, one verdict per piece in the order asked, drawings made). The image is None when every try had a
    broken body; raises when no image could be made at all.

    `describe(photos, pieces)` gives English details per piece; `check(photos, image, pieces, locale)` the comparison.
    Without a check (or when it fails) the verdicts are None: the app says the piece wasn't compared.
    `person`: the model in words, instead of our own model photo.
    `early(image, verdicts)` gets the first drawing when it is about to be drawn again, so the user can look at it
    meanwhile; not one with a broken body.
    """
    stock = None if person else stock_photo(fit)
    models, places = models or MODELS, PHOTOS + bool(person)
    if not stock and not person:
        raise RuntimeError(f"model photo missing: {fit}")
    asked, pieces = pieces, sorted(pieces, key=_order)
    photos = [_uri(p.image_b64) for p in pieces]
    unknown = [TryOnVerdict(id=p.id) for p in asked]
    details = fronts = None
    if describe:
        try:
            details, fronts = await describe(photos, pieces) or (None, None)
        except Exception as exc:
            log.warning("try-on describe failed: %s", type(exc).__name__)
    hidden = _hidden(pieces, fronts)

    async def references(groups: list[list[int]]) -> list[str]:
        return [*(["data:image/jpeg;base64," + base64.b64encode(stock).decode()] if stock else []),
                *[photos[g[0]] if len(g) == 1 else await images.off_loop(_side_by_side, [photos[n] for n in g]) for g in groups]]

    groups, lost = _groups(pieces, hidden, photos=places, look=bool(person)), set()
    refs = await references(groups)

    def told(report: dict) -> list[TryOnVerdict]:
        by_id = {p.id: TryOnVerdict(id=p.id, verdict=r["verdict"], note=r["note"] or None)
                 for p, r in zip(pieces, report["pieces"])}
        return [by_id[p.id] for p in asked]

    best: tuple[int, str, dict] | None = None
    fix, drawn, error = "", 0, None
    async with _client() as client:
        for attempt in range(MAX_TRIES):
            model = models[min(attempt, len(models) - 1)]
            try:
                shot = await _draw(client, model, build_prompt(pieces, groups, details, fix, fronts, lost, person), refs)
            except Exception as exc:
                error = exc
                continue
            drawn += 1
            if (tally := made.get()) is not None:
                tally.append("draw" if not attempt else "redraw" if drawn > 1 else "fallback")
            if check is None:
                return shot, unknown, drawn
            try:
                report = await check(photos, shot, pieces, locale)
            except Exception as exc:
                log.warning("try-on check failed: %s", type(exc).__name__)
                if best and not best[2]["body"]:
                    break
                return shot, unknown, drawn
            # a hidden T-shirt has nothing to compare: the app says so
            report = {**report, "pieces": [{**r, "verdict": None, "broken": "none", "note": ""} if n in hidden else r
                                           for n, r in enumerate(report["pieces"])]}
            faults = _faults(report)
            score = len(faults) + (10 if report["body"] else 0) + 5 * any(p["broken"] == "sleeves" for p in report["pieces"])
            score += 3 * sum(p["broken"] in ("missing", "other_garment", "unworn", "shape") for p in report["pieces"])  # worse than a wrong shade
            score += 2 * any(p["broken"] == "closure" for p in report["pieces"])  # open or buttoned is the user's own choice
            score += 2 * bool(report.get("tuck"))  # so is inside or outside; wrong both times, the first drawing stays
            if attempt and report.get("tuck"):
                log.warning("try-on still has the top %s after a redraw", "outside" if any(p.tuck == "in" for p in pieces) else "inside")
            if best is None or score < best[0]:
                best = (score, shot, report)
            if not faults:
                break
            fix = "; ".join(faults)[:300]
            lost = {n for n, p in enumerate(report["pieces"]) if p["broken"] == "missing"}
            if lost and (again := _groups(pieces, hidden, lost, places, bool(person))) != groups:
                groups, refs = again, await references(again)
            log.info("try-on fault: model=%s %s", model, fix)
            if early and attempt + 1 < MAX_TRIES and not report["body"]:
                early(shot, told(report))
    if best is None:
        raise error or RuntimeError("no drawing")
    _, shot, report = best
    if report["body"]:
        return None, [], drawn
    return shot, told(report), drawn


# Worn over other clothes: a bare arm here belongs to what is underneath
_VESTS = {"gilet", "waistcoat", "sweater_vest", "overalls"}
_SLEEVE_FIX = {"long": "it must have full-length sleeves that end at the wrists, no bare forearms",
               "short": "its sleeves must end above the elbow, bare forearms", "none": "it must be sleeveless, bare arms and shoulders"}


def arms_seen(items) -> tuple[int, str] | None:
    """The piece that covers the arms on the model, and the sleeves it must have; None when that isn't known for sure
    (the user's own clothes, or a vest or two-in-one top)."""
    worn = [n for slot in ("outer", "top", "one_piece") for n, i in enumerate(items) if i.slot == slot and i.type not in _VESTS]
    if not worn or items[worn[0]].wardrobe_id or items[worn[0]].type == "layered_tee":
        return None
    want = sleeves(items[worn[0]].type)
    return (worn[0], want) if want else None


async def outfit_photo(items, photos: list[str], fit: str, locale: str, describe=None, check=None, sleeves_ok=None,
                       worn_ok=None, build_off=None) -> tuple[str, int]:
    """(JPEG data URI, drawings made): the outfit on a model, drawn from `photos`, the picture of each piece in the pieces view.
    Compared with them like a try-on, and drawn once more after a serious fault. `describe` is only asked about the user's own
    pieces: what the app's own photos show is known (garment_looks). `sleeves_ok(image, garment, "long")` reads the sleeves of a
    suggested piece on their own, because the comparison let a cardigan with short sleeves through (Dec 2026); `worn_ok(image, accessory, where)` does the same for
    each accessory, because it called a watch lying on the floor right. `build_off(photo, image, garment)` says what makes the
    outermost garment another model than the one in its photo (collar, hem, fastening, length), or ""."""
    pieces = [TryOnPiece(id=str(n), slot=i.slot, type=i.type, color_hex=i.color_hex, image_b64=p, cut=i.cut)
              for n, (i, p) in enumerate(zip(items, photos))]
    mine = [n for n, i in enumerate(items) if i.wardrobe_id]

    async def details(_, ordered):
        said, fronts = described(items, [look(i.type, worn=True) for i in items]), [""] * len(items)
        if mine and describe:
            try:
                told = await describe([photos[n] for n in mine], [pieces[n] for n in mine])
            except Exception as exc:
                log.warning("outfit describe failed: %s", type(exc).__name__)
                told = None
            for k, n in enumerate(mine):
                said[n], fronts[n] = (told[0][k], told[1][k]) if told else ("", "")
        at = [int(p.id) for p in ordered]
        return [said[n] for n in at], [fronts[n] for n in at]

    seen, spots = arms_seen(items), {}
    outside = next((n for slot in ("outer", "one_piece", "top") for n, i in enumerate(items) if i.slot == slot), None)

    async def other_model(image) -> str:
        if outside is None or not build_off:
            return ""
        try:
            return await build_off(photos[outside], image, images._garment(items[outside].type))
        except Exception as exc:
            log.warning("build check failed: %s", type(exc).__name__)
            return ""

    async def compare(uris, image, ordered, lang):
        async def right(ask, *what) -> bool:
            try:
                return await ask(image, *what)
            except Exception as exc:
                log.warning("sleeve or accessory check failed: %s", type(exc).__name__)
                return True

        asked = [(str(seen[0]), "sleeves", _SLEEVE_FIX[seen[1]], right(sleeves_ok, images._garment(items[seen[0]].type), seen[1]))
                 ] if seen and sleeves_ok else []
        for p in ordered if worn_ok else []:
            if p.slot == "accessory":
                asked.append((p.id, "unworn", f"it must be worn {worn_at(p.type)} at its natural size, not placed on the floor or beside the person",
                              right(worn_ok, images._garment(p.type), worn_at(p.type))))
        report, must_have, *answers = await asyncio.gather(check(uris, image, ordered, lang), other_model(image), *(a[3] for a in asked))
        for p, row in zip(ordered, report["pieces"]):
            # a "wrong" cut or detail means that a person wouldn't call it the same garment
            if row["verdict"] == "wrong" and row["broken"] in ("cut", "detail"):
                row["broken"] = "shape"
            if must_have and p.id == str(outside) and row["broken"] not in SERIOUS - {"colour", "shape"}:
                row.update(verdict="wrong", broken="shape",
                           problem=f"it was drawn as another model; exactly as in its photo it must have {must_have}")
        for (at, broken, problem, _), fine in zip(asked, answers):
            row = report["pieces"][[p.id for p in ordered].index(at)]
            if not fine and row["broken"] not in SERIOUS:
                row.update(verdict="wrong", broken=broken, problem=problem)
        spots[image] = {int(p.id): row.get("points") for p, row in zip(ordered, report["pieces"])}
        return report

    image, _, drawn = await try_on(pieces, fit, locale, details, compare if check else None,
                                   person=f"{images.PERSON.get(fit, images.PERSON['unisex'])}, a professional fashion model,", models=LOOK_MODELS)
    if image is None:
        raise RuntimeError("every drawing had a broken body")
    if image in spots:
        try:  # the shade is settled by code: asking for it in words left light jeans mid blue
            image = await images.off_loop(retint, image, [("" if i.pattern else i.slot, i.color_hex, photos[n], spots[image].get(n))
                                                          for n, i in enumerate(items)])
        except Exception as exc:
            log.warning("shade not settled: %s", type(exc).__name__)
    return image, drawn
