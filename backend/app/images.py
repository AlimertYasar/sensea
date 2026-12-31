"""Realistic outfit renders (Premium) + local helpers for wardrobe photos.

Provider: fal.ai. The model photo is drawn from pictures of the pieces, never from words alone (tryon.outfit_photo): the
user's own wardrobe pictures and, for suggested pieces, the app's fabric photos (fabric_photos.py).
Without FAL_KEY a clearly-labelled demo image is returned so the app flow can be tested.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
import os
import random
import re
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
from PIL import Image, ImageDraw, ImageFilter

from .color_science import name_for
from .garment_color import match_shot
from . import consent, pictures, stripes
from .schemas import Outfit, TagResponse

FAL_KEY = os.getenv("FAL_KEY", "")
log = logging.getLogger("sensea.images")

PERSON = {
    "menswear": "a young adult man",
    "womenswear": "a young adult woman",
    "unisex": "a young adult with an androgynous style",
}


def render_enabled() -> bool:
    return bool(FAL_KEY)


def provider() -> str:
    return "fal" if FAL_KEY else "demo"


# Picture work takes seconds of a small server's CPU: it runs beside the event loop, so other people's requests go on,
# and two at a time, so memory stays low.
_PICTURES = ThreadPoolExecutor(max_workers=2, thread_name_prefix="pictures")


async def off_loop(fn, *args):
    return await asyncio.get_running_loop().run_in_executor(_PICTURES, fn, *args)


FAL_BUSY_WAIT_S = 30.0   # how long one call waits for a free place before it gives up


# fal keeps requests and answers for 90 days unless told not to, and files it makes until their lifecycle ends
FAL_UPLOAD_KEEP_S = 3600
FAL_UPLOAD_LIFECYCLE = json.dumps({"expiration_duration_seconds": FAL_UPLOAD_KEEP_S})
FAL_PRIVATE = {"X-Fal-Store-IO": "0", "X-Fal-Object-Lifecycle-Preference": FAL_UPLOAD_LIFECYCLE}


async def fal_post(client: httpx.AsyncClient, model: str, body: dict) -> httpx.Response:
    """One fal.run call. fal refuses calls over the account's concurrency limit (2 on a new account) with a 429 at once,
    so a few photos at a time, or two users, would be enough to fail: wait and ask again, like fal's own client does."""
    consent.check()  # nothing leaves without the person's permission
    deadline, delay = time.monotonic() + FAL_BUSY_WAIT_S, 0.5
    while True:
        r = await client.post(f"https://fal.run/{model}", json=body, headers={"Authorization": f"Key {FAL_KEY}", **FAL_PRIVATE})
        pause = delay * random.uniform(0.75, 1.25)
        if r.status_code != 429 or time.monotonic() + pause > deadline:
            return r
        log.info("fal busy, waiting: model=%s", model)
        await asyncio.sleep(pause)
        delay = min(delay * 1.6, 5.0)


FRAMING = "head-to-toe framing with space above the head and below the feet"
# an outfit of own clothes may have no shoes: none are made up, the picture ends above them
FRAMING_NO_SHOES = ("three-quarter framing with space above the head, cropped just above the ankles so that the feet are outside the picture and no "
                    "shoes are visible")


CUT_WORDS = {
    "bottom": {"slim": "slim-fit, close to the leg", "regular": "regular straight-leg", "relaxed": "baggy, wide loose-leg"},
    "top": {"slim": "slim-fit, close to the body", "regular": "regular-fit", "relaxed": "oversized, loose with dropped shoulders"},
}


def cut_words(slot: str, cut: str | None) -> str:
    """The cut in words an image model follows; empty when it isn't known."""
    return CUT_WORDS.get(slot, {}).get(cut or "", "")


def _garment(type_: str) -> str:
    """Catalogue slug -> plain English garment name (image models follow English best)."""
    return type_.replace("_", " ").strip() or "garment"


# Shared look of every white-background product shot (outfit piece shots and wardrobe product photos), so they
# sit side by side in the gallery, the wardrobe and on the outfit board.
PACKSHOT_FRAME = "It is the only object in the image, centered with generous margins."
PACKSHOT_STYLE = ("Seamless pure white #FFFFFF background filling the whole frame, soft even studio light, faint soft "
                  "shadow, premium fashion e-shop packshot, realistic material texture.")

SHOE_WORDS = ("shoe", "sneaker", "loafer", "boot", "sandal", "heel", "flat", "mule", "oxford", "derby", "trainer",
              "slipper", "espadrille", "brogue", "pump")


def _whiten(im: Image.Image) -> Image.Image:
    """Push the near-white backdrop to pure white so it blends into the white gallery page."""
    mask = im.convert("L").point(lambda v: 255 if v >= 232 else 0)
    return Image.composite(Image.new("RGB", im.size, "#FFFFFF"), im, mask)


def _jpeg(data: bytes, size: int) -> str:
    """Re-encode as a reasonably small JPEG data URI (renders are stored on the phone)."""
    im = pictures.load(data).convert("RGB")
    im.thumbnail((size, size))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _shrink(data: bytes, size: int = 640, colour: str = "", whiten: bool = True) -> str:
    """A product shot is shown as one gallery page, so it can be smaller (and gets a pure white backdrop).
    `colour`: the wanted fabric colour, when the shot must match a real piece. `whiten=False` leaves the backdrop as
    drawn: on a white garment the whitening also bleaches the fabric, and its edge is lost for the cutout."""
    buf = io.BytesIO()
    im = pictures.load(data).convert("RGB")
    if whiten:
        im = _whiten(im)
    if colour:
        im = match_shot(im, colour)
    im.save(buf, "PNG")
    return _jpeg(buf.getvalue(), size)


def demo_piece(name: str, color_hex: str) -> str:
    im = Image.new("RGB", (512, 512), "#FFFFFF")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([96, 96, 416, 416], radius=40, fill=color_hex)
    d.text((24, 470), f"DEMO - {name}"[:60], fill="#555555")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


async def render(outfit: Outfit, fit: str, dominant: str, locale: str, pictures_: list[str], describe=None, check=None, sleeves_ok=None,
                 worn_ok=None, build_off=None) -> tuple[str, str, int]:
    """The outfit on a model, drawn from the same picture of every piece that the pieces view shows (`pictures_`, in the outfit's
    order): (data URI, provider, drawings made). Raises when nothing usable came out."""
    if not FAL_KEY:
        return demo_image(outfit, dominant), "demo", 0
    from . import tryon  # it imports this module

    image, drawn = await tryon.outfit_photo(outfit.items, pictures_, fit, locale, describe, check, sleeves_ok, worn_ok, build_off)
    return image, "fal", drawn


def as_reference(image_b64: str) -> str:
    """A wardrobe picture as the image models get it: a cutout goes on white, and nothing is larger than it needs to be."""
    im = pictures.load(_split_uri(image_b64)[1])
    im.thumbnail((1024, 1024))
    im = im.convert("RGBA")
    page = Image.new("RGB", im.size, "#FFFFFF")
    page.paste(im, (0, 0), im)
    buf = io.BytesIO()
    page.save(buf, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def demo_image(outfit: Outfit, dominant: str) -> str:
    """Placeholder used in development: vertical card with the outfit colours."""
    w, h = 768, 1024
    im = Image.new("RGB", (w, h), "#EFE8F6")
    d = ImageDraw.Draw(im)
    band = h // max(1, len(outfit.items))
    for i, it in enumerate(outfit.items):
        d.rectangle([0, i * band, w, (i + 1) * band], fill=it.color_hex)
    im = im.filter(ImageFilter.GaussianBlur(40))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([40, h - 150, w - 40, h - 40], radius=28, fill="#191022")
    d.text((70, h - 120), "DEMO - set FAL_KEY for real AI renders", fill="#F4EFFA")
    d.text((70, h - 90), f"{outfit.title} / {dominant}", fill="#B3A2CB")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def tag_locally(image_b64: str, locale: str) -> TagResponse:
    """Fallback tagger without AI: dominant colour of the centre of the photo; type must be reviewed."""
    data = image_b64.split(",", 1)[1] if image_b64.startswith("data:") else image_b64
    im = pictures.load(base64.b64decode(data)).convert("RGB")
    cw, ch = im.size
    im = im.crop((cw // 4, ch // 4, cw * 3 // 4, ch * 3 // 4)).resize((64, 64))
    q = im.quantize(colors=4)
    palette = q.getpalette()
    counts = sorted(q.getcolors(), reverse=True)
    idx = counts[0][1]
    r, g, b = palette[idx * 3: idx * 3 + 3]
    hx = "#{:02X}{:02X}{:02X}".format(r, g, b)
    cname = name_for(hx, locale)
    return TagResponse(slot="top", type="tshirt", name=cname, color_hex=hx, color_name=cname, needs_review=True)


FAL_REST = "https://rest.fal.ai"
FAL_CDN = "https://v3.fal.media"
# Uploaded wardrobe photos expire on fal after an hour: they are only needed for the cutout call.
# Background removal models, tried in order until one returns a real cutout (comma separated).
# FeyNobg ~$0.001, BiRefNet ~$0.003 (Light), Bria ~$0.018 per image (Dec 2026).
FAL_BG_MODELS = [m.strip() for m in os.getenv(
    "SENSEA_BG_MODELS", "fal-ai/birefnet,fal-ai/bria/background/remove").split(",") if m.strip()]
MIN_TRANSPARENT = 0.05   # at least 5% of the pixels must be see-through, or nothing was removed
MAX_SOFT = 0.15          # white garment: clean cuts have 2-8% half see-through pixels, one eaten into has ~25%
MIN_VISIBLE = 0.01       # and at least 1% must remain, or the garment was erased too
CUTOUT_PAD = 0.04        # margin around the garment after trimming, as a share of its longer side
_DATA_URI = re.compile(r"data:[^\s\"']*")


def cutout_enabled() -> bool:
    return bool(FAL_KEY)


def _bg_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=60)


def _snippet(text: str) -> str:
    """First 300 characters of a response for the logs, with any inline image data removed."""
    return _DATA_URI.sub("data:<removed>", text or "")[:300].replace("\n", " ")


def _bg_body(model: str, url: str) -> dict:
    body: dict = {"image_url": url, "sync_mode": True}  # sync_mode: inline result, nothing kept on fal
    if "birefnet" in model:
        body.update(model="General Use (Light)", output_format="png", refine_foreground=True)
    return body


class _FalError(Exception):
    def __init__(self, what: str, status: int | None = None, text: str = "") -> None:
        super().__init__(what)
        self.what, self.status, self.text = what, status, text


async def _fal_upload(client: httpx.AsyncClient, data: bytes, content_type: str) -> str:
    """Put the photo on fal storage and return its URL (fal's REST upload, same flow as fal-client)."""
    consent.check()
    auth = {"Authorization": f"Key {FAL_KEY}", "Accept": "application/json", **FAL_PRIVATE}
    r = await client.post(f"{FAL_REST}/storage/auth/token?storage_type=fal-cdn-v3", json={}, headers=auth)
    if r.status_code == 200:
        tok = r.json()
        up = await client.post(f"{FAL_CDN}/files/upload", content=data, headers={
            "Content-Type": content_type, "X-Fal-File-Name": "garment" + _ext(content_type),
            "Authorization": f"{tok['token_type']} {tok['token']}", "X-Fal-Object-Lifecycle": FAL_UPLOAD_LIFECYCLE,
        })
        if up.status_code < 300 and up.json().get("access_url"):
            return up.json()["access_url"]
        log.warning("fal upload (cdn) failed: status=%s body=%s", up.status_code, _snippet(up.text))
    else:
        log.warning("fal upload token failed: status=%s body=%s", r.status_code, _snippet(r.text))
    # fallback: signed upload URL
    r = await client.post(
        f"{FAL_REST}/storage/upload/initiate?storage_type=gcs",
        json={"file_name": "garment" + _ext(content_type), "content_type": content_type},
        headers=auth,
    )
    if r.status_code >= 300:
        raise _FalError("upload initiate", r.status_code, r.text)
    init = r.json()
    put = await client.put(init["upload_url"], content=data, headers={"Content-Type": content_type})
    if put.status_code >= 300:
        raise _FalError("upload put", put.status_code, put.text)
    return init["file_url"]


def _ext(content_type: str) -> str:
    return ".png" if content_type.endswith("png") else ".webp" if content_type.endswith("webp") else ".jpg"


def is_light(hx: str) -> bool:
    """White, ecru and the like: hard to tell from the white backdrop of a product shot."""
    r, g, b = (int(hx[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 200


def _eaten(alpha: Image.Image) -> bool:
    """The backdrop removal went into the garment: much of what is left is half see-through."""
    hist = alpha.resize((256, 256)).histogram()
    return sum(hist[32:224]) > MAX_SOFT * max(1, sum(hist[16:]))


def see_through(data: bytes) -> bool:
    """The picture already has a transparent background."""
    im = pictures.load(data)
    if im.mode not in ("RGBA", "LA", "PA") and "transparency" not in im.info:
        return False
    hist = im.convert("RGBA").getchannel("A").histogram()
    return sum(hist[:16]) >= MIN_TRANSPARENT * im.width * im.height


def clean_cutout(png: bytes, light: bool = False) -> bytes | None:
    """Accept a cutout only if it is really transparent and not blank; trim it to the garment.

    Returns PNG bytes, or None when the model gave back the photo unchanged, an empty or an all-black image.
    `light`: a white garment on white, where a cut that ate into the fabric is refused too.
    """
    im = pictures.load(png)
    im.load()
    has_alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
    if not has_alpha:
        return None
    im = im.convert("RGBA")
    alpha = im.getchannel("A")
    hist = alpha.histogram()
    total = im.width * im.height
    if sum(hist[:16]) < MIN_TRANSPARENT * total:   # background still there
        return None
    if sum(hist[128:]) < MIN_VISIBLE * total:      # nothing left
        return None
    if light and _eaten(alpha):
        return None
    solid = alpha.point(lambda a: 255 if a >= 128 else 0)
    lum = im.convert("RGB").convert("L")
    hi = max((v for v, c in enumerate(lum.histogram(mask=solid)) if c), default=0)
    if hi <= 12:                                   # an all-black shape is a failed matte, not a garment
        return None
    box = alpha.point(lambda a: 255 if a >= 16 else 0).getbbox()
    if box:
        pad = int(max(box[2] - box[0], box[3] - box[1]) * CUTOUT_PAD) + 2
        box = (max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad))
        im = im.crop(box)
    out = io.BytesIO()
    im.save(out, format="PNG")
    return out.getvalue()


async def _one_cutout(client: httpx.AsyncClient, model: str, url: str) -> bytes:
    r = await fal_post(client, model, _bg_body(model, url))
    if r.status_code >= 300:
        raise _FalError("request", r.status_code, r.text)
    try:
        out = r.json()["image"]["url"]
    except Exception as exc:
        raise _FalError("no image in response", r.status_code, r.text) from exc
    if out.startswith("data:"):
        return base64.b64decode(out.split(",", 1)[1])
    img = await client.get(out)
    if img.status_code >= 300:
        raise _FalError("download", img.status_code, "")
    return img.content


async def remove_background(image_b64: str, light: bool = False) -> str | None:
    """Cut the garment out of its background (Premium Plus wardrobe). Returns a PNG data URI or None.

    The photo is uploaded to fal storage (the models need a URL they can fetch), then each model in
    FAL_BG_MODELS is tried until one returns a transparent, non-empty PNG. Every failure is logged with
    the model, HTTP status and the start of the response; image data is never logged.
    """
    if not FAL_KEY:
        return None
    head, _, data = image_b64.partition(",") if image_b64.startswith("data:") else ("", "", image_b64)
    content_type = head[5:].split(";")[0] if head else "image/jpeg"
    try:
        raw = base64.b64decode(data)
    except Exception:
        log.warning("cutout: photo is not valid base64")
        return None
    try:
        async with _bg_client() as client:
            try:
                url = await _fal_upload(client, raw, content_type or "image/jpeg")
            except _FalError as exc:
                log.warning("cutout upload failed: %s status=%s body=%s", exc.what, exc.status, _snippet(exc.text))
                return None
            except Exception as exc:
                log.warning("cutout upload failed: %s", type(exc).__name__)
                return None
            for model in FAL_BG_MODELS:
                try:
                    png = await _one_cutout(client, model, url)
                    clean = await off_loop(clean_cutout, png, light)
                except _FalError as exc:
                    log.warning("cutout failed: model=%s %s status=%s body=%s",
                                model, exc.what, exc.status, _snippet(exc.text))
                    continue
                except Exception as exc:
                    log.warning("cutout failed: model=%s error=%s", model, type(exc).__name__)
                    continue
                if clean is None:
                    log.warning("cutout rejected: model=%s result has no transparent background, is blank or lost fabric", model)
                    continue
                return "data:image/png;base64," + base64.b64encode(clean).decode()
    except Exception as exc:
        log.warning("cutout failed: %s", type(exc).__name__)
    return None


# ---------------------------------------------------------------- wardrobe photo -> shop product shot
# Image-edit models tried in order, cheapest first (comma separated). At most PRODUCT_MAX_MODELS are tried for one
# photo: a "wrong" shot moves straight on to the next (stronger) model instead of retrying the same one.
# Prices (fal, Dec 2026, 1 MP in + 1 MP out): FLUX.2 [flash] edit ~$0.010, [turbo] edit ~$0.016,
# FLUX.2 [dev] edit ~$0.024, Nano Banana edit $0.039. Dec 2026 comparison on 9 real wardrobe photos (Claude check
# pass rate): flash 9/9, turbo 8/9, dev 9/9, Nano Banana 9/9 -> flash first, FLUX.2 [dev] edit as the fallback
# (as faithful as Nano Banana at ~60% of the price; a bit slower).
FAL_PRODUCT_MODELS = [m.strip() for m in os.getenv(
    "SENSEA_PRODUCT_MODELS", "fal-ai/flux-2/flash/edit,fal-ai/flux-2/edit").split(",") if m.strip()]
PRODUCT_MAX_MODELS = 2
PRODUCT_MAX_TRIES = 3   # after a rejected shot the last model gets one more try, told what was wrong
PRODUCT_NEW_TRY_S = 60  # no new try after this long: the app stops waiting after 2.5 minutes
PRODUCT_SIZE = 1024   # square shot asked from the model
PRODUCT_KEEP = 768    # size kept on the phone


def product_enabled() -> bool:
    return bool(FAL_KEY)


def _product_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=90)


_WORN_BELT = re.compile(r"\bbelts?\b(?!\s+loops?)|\bbuckles?\b|\bkemer\w*(?!\s+(köprü|halka))", re.I)
_BACK_SIDE = re.compile(r"\b(rear|back)\b|\bpatch", re.I)


def _bottom_notes(text: str | None) -> str:
    """Notes on trousers, jeans or skirts without the worn belt (it is taken off) and the back (the shot shows the front).

    With "keep the belt" next to "remove any belt" models left it on, and the check rejected shots for the missing belt.
    """
    parts = [p.strip() for p in re.split(r"[,;.]", text or "")]
    return ", ".join(p for p in parts if p and not _WORN_BELT.search(p) and not _BACK_SIDE.search(p))


# How the lines of a stripe or check run on the garment itself, as opposed to in the photo, where folds and the body bend
# them. Written at the end of the tag's `details`, so every app version sends it back with the product shot request.
LINE_NOTES = {"straight": "lines straight", "curved": "lines curved by design"}
LINE_PROMPT = {
    "straight": ("The lines of its pattern are straight on the real garment and only look bent in the photo because the "
                 "fabric is folded and worn: do not copy those bends. Draw every line straight, parallel and evenly spaced, "
                 "running unbroken from seam to seam, with the same direction, number, widths, colours and placement."),
    "curved": ("The curves of its pattern are the design itself, not creases: keep their shape and rhythm exactly and do not "
               "straighten them."),
}
_LINE_NOTE = re.compile(r"[\s,;.]*\blines (straight|curved by design)\b\.?", re.I)
_BENT_WORDS = re.compile(r"\b(wavy|curved|curvy|bent|distorted|warped)\s+(?=(?:[\w-]+\s+){0,3}(?:stripes?|lines?|bands?|checks?|pattern)\b)", re.I)


def with_lines(details: str | None, lines: str | None) -> str | None:
    """The tag's notes with the line note added; notes that call straight stripes wavy are put right."""
    text = _LINE_NOTE.sub("", details or "").strip()
    if lines == "straight":
        text = _BENT_WORDS.sub("", text)
    return "; ".join(p for p in (text.rstrip("."), LINE_NOTES.get(lines or "", "")) if p) or None


def split_lines(details: str | None) -> tuple[str, str]:
    """The notes without the line note, and "straight", "curved" or "" (no lines, or it couldn't be told)."""
    found = _LINE_NOTE.search(details or "")
    kind = "" if not found else "straight" if found[1].lower() == "straight" else "curved"
    return _LINE_NOTE.sub("", details or "").strip(" ,;"), kind


def product_prompt(type_: str, color_hex: str, color_name: str = "", details: str | None = None,
                   slot: str = "") -> str:
    """English edit instruction built from the wardrobe tag (type, colour, pattern/logo details)."""
    thing = _garment(type_).lower()
    shoe = slot == "shoes" or any(w in thing for w in SHOE_WORDS)
    colour = (color_name or name_for(color_hex, "en")).lower()
    details, lines = split_lines(details)
    details = _bottom_notes(details) if slot == "bottom" else details
    extra = f" Details to keep: {details.rstrip('.')}." if details else ""
    if lines:
        extra += " " + LINE_PROMPT[lines]
    keep = "collar, cuffs and length"
    if shoe:
        pose = ("Show a single shoe in clean side profile, toe pointing left, the whole shoe in frame, "
                "laces neat")
        keep = "sole, laces and shape"
    elif slot == "accessory":
        pose = "Show it upright and neatly shaped, straps tidy, fully in frame"
        keep = "shape, hardware and size"
    elif slot == "bottom":
        # no word about sleeves here: FLUX takes "sleeves spread" literally and grows arms on trousers
        pose = ("Lay it flat and symmetrical, front side up, seen straight from above, waistband at the top, "
                "legs (or hem) straight and neatly aligned, fully in frame, wrinkles smoothed as if freshly "
                "ironed. It is a bottom garment only: do not add a top, sleeves or any other garment. Remove any "
                "belt (or other separate accessory) worn with it, leaving the belt loops empty. "
                "Do not invent pleats, creases, pockets, labels or patches that are not in the photo")
        keep = "waistband, belt loops, pockets, buttons, hems and length"
    elif slot == "one_piece":
        pose = ("Lay it flat and symmetrical, seen straight from above (or as an invisible ghost mannequin), "
                "keeping its own sleeves or straps exactly as they are, fully in frame, wrinkles smoothed as if "
                "freshly ironed")
    else:
        pose = ("Lay it flat and symmetrical, seen straight from above (or as an invisible ghost mannequin), "
                "sleeves (if it has any) spread out to the sides, fully in frame, wrinkles smoothed as if "
                "freshly ironed")
    return (
        f"Turn this photo into a clean e-commerce product shot of the exact same {thing}: same colour {colour} "
        f"({color_hex}), same fabric, texture, pattern, prints, logos, stitching, {keep}.{extra} "
        f"Remove any person, face, hands, hanger and background. {pose}. {PACKSHOT_FRAME} {PACKSHOT_STYLE} "
        "Do not add or remove details, text or logos. No person, no mannequin visible, no hanger, no watermark."
    )


def _product_body(model: str, url: str, prompt: str) -> dict:
    body: dict = {"prompt": prompt, "image_urls": [url], "num_images": 1, "output_format": "jpeg",
                  "sync_mode": True}  # sync_mode: the result comes back inline
    if "nano-banana" in model:
        body["aspect_ratio"] = "1:1"
    else:
        body.update(image_size={"width": PRODUCT_SIZE, "height": PRODUCT_SIZE}, enable_safety_checker=True)
    return body


async def _one_product(client: httpx.AsyncClient, model: str, url: str, prompt: str) -> bytes:
    r = await fal_post(client, model, _product_body(model, url, prompt))
    if r.status_code >= 300:
        raise _FalError("request", r.status_code, r.text)
    try:
        js = r.json()
        out = js["images"][0]["url"]
    except Exception as exc:
        raise _FalError("no image in response", r.status_code, r.text) from exc
    if any(js.get("has_nsfw_concepts") or []):
        raise _FalError("safety filter", r.status_code, "")
    if out.startswith("data:"):
        return base64.b64decode(out.split(",", 1)[1])
    img = await client.get(out)
    if img.status_code >= 300:
        raise _FalError("download", img.status_code, "")
    return img.content


def _split_uri(image_b64: str) -> tuple[str, bytes]:
    head, _, data = image_b64.partition(",") if image_b64.startswith("data:") else ("", "", image_b64)
    content_type = (head[5:].split(";")[0] if head else "") or "image/jpeg"
    return content_type, base64.b64decode(data)


def _bend(shot: str) -> float | None:
    try:
        return stripes.worst_bend(shot)
    except Exception:
        return None


async def product_photo(image_b64: str, type_: str, color_hex: str, color_name: str = "",
                        details: str | None = None, slot: str = "", check=None,
                        again: bool = False) -> tuple[str | None, int | None]:
    """Turn a wardrobe photo into a white-background shop shot of the same piece.

    Returns (JPEG data URI, index of the model that made it: 0 = first/cheap, 1 = fallback) or (None, None).
    `check(original_uri, result_uri, garment, colour, details)` is the fidelity check (Claude vision): it returns
    "ok", "minor", "untidy", "lines" or "wrong" and the reason. A "wrong" shot (or a failed request) moves on to the next model,
    which is told the reason; if the last model's shot is also "wrong" it gets one more try. An "untidy" shot (still
    creased, or the backdrop isn't clean) also goes to the next model, but is kept in case that one does worse. So is a
    shot whose stripes came out bent or broken ("lines"), and that one is worth the last model's extra try too.
    `again`: the user wasn't happy with the last shot, so the stronger model starts. Image data is never logged.
    """
    if not FAL_KEY or not FAL_PRODUCT_MODELS:
        return None, None
    try:
        content_type, raw = _split_uri(image_b64)
    except Exception:
        log.warning("product photo: photo is not valid base64")
        return None, None
    original = f"data:{content_type};base64," + base64.b64encode(raw).decode()
    if slot == "bottom":  # the prompt and the check must agree about the belt
        details = _bottom_notes(details) or None
    prompt = product_prompt(type_, color_hex, color_name, details, slot)
    try:
        async with _product_client() as client:
            try:
                url = await _fal_upload(client, raw, content_type)
            except _FalError as exc:
                log.warning("product upload failed: %s status=%s body=%s", exc.what, exc.status, _snippet(exc.text))
                return None, None
            models = list(enumerate(FAL_PRODUCT_MODELS[:PRODUCT_MAX_MODELS]))
            max_tries = PRODUCT_MAX_TRIES
            if again and len(models) > 1:  # the cheap model's try is left out, not replaced by a dearer one
                models, max_tries = models[1:], max_tries - 1
            problem, tries, started = "", 0, time.monotonic()
            backup: tuple[str | None, int | None] = (None, None)
            least: float | None = None  # how crooked the backup's stripes are
            tidy = False  # the backup only has creases: better than one with bent stripes
            while models and tries < max_tries:
                if tries and time.monotonic() - started > PRODUCT_NEW_TRY_S:
                    log.warning("product photo: out of time after %s tries", tries)
                    break
                idx, model = models.pop(0)
                tries += 1
                fix = f" An earlier attempt was rejected: {problem.rstrip('.')}. Avoid exactly this." if problem else ""
                try:
                    drawn = await _one_product(client, model, url, prompt + fix)
                    shot = await off_loop(_shrink, drawn, PRODUCT_KEEP, color_hex, not is_light(color_hex))
                except _FalError as exc:
                    log.warning("product photo failed: model=%s %s status=%s body=%s",
                                model, exc.what, exc.status, _snippet(exc.text))
                    continue
                except Exception as exc:
                    log.warning("product photo failed: model=%s error=%s", model, type(exc).__name__)
                    continue
                if check is None:
                    return shot, idx
                try:
                    verdict, problem = await check(original, shot, _garment(type_), color_name or name_for(color_hex, "en"),
                                                   details)
                except Exception as exc:  # no check, no photo: it may still show the person
                    log.warning("product check failed: model=%s error=%s", model, type(exc).__name__)
                    return backup
                if verdict == "untidy" and models:
                    backup, tidy = (shot, idx), True
                elif verdict == "lines":
                    bend = await off_loop(_bend, shot)
                    if not tidy and (least is None or bend is None or bend <= least):  # keep the straightest one
                        backup, least = (shot, idx), bend
                elif verdict != "wrong":
                    return shot, idx
                if slot == "bottom":
                    problem = _bottom_notes(problem)
                log.info("product photo rejected by check: model=%s try=%s verdict=%s", model, tries, verdict)
                if not models and not tidy:
                    models.append((idx, model))
            return backup
    except Exception as exc:
        log.warning("product photo failed: %s", type(exc).__name__)
    return None, None


async def product_cutout(product_uri: str, light: bool = False) -> str:
    """The product shot with its white backdrop made transparent (so it lies on the outfit tray like the
    drawings); the white JPEG itself when background removal gives nothing clean."""
    try:
        cut = await remove_background(product_uri, light)
    except Exception as exc:
        log.warning("product cutout failed: %s", type(exc).__name__)
        cut = None
    if cut or not light:
        return cut or product_uri
    return await off_loop(_shrink, _split_uri(product_uri)[1], PRODUCT_KEEP)  # stays on white: now the backdrop must be pure white
