"""Realistic outfit renders (Premium) + local helpers for wardrobe photos.

Provider: fal.ai (FLUX.2 [pro] by default). Swap models with env vars; any fal text-to-image
endpoint that accepts `prompt` + `image_size` works. When the request carries wardrobe photos
(Premium Plus) the edit endpoint is used so the render follows the user's real clothes.
Without FAL_KEY a clearly-labelled demo image is returned so the app flow can be tested.
"""

from __future__ import annotations

import base64
import io
import logging
import os

import httpx
from PIL import Image, ImageDraw, ImageFilter

from .color_science import name_for
from .schemas import Outfit, RenderRef, TagResponse

FAL_KEY = os.getenv("FAL_KEY", "")
# Google Gemini image models (Nano Banana). When GEMINI_API_KEY is set they are used for renders;
# fal.ai stays available as the other option (and for wardrobe background removal).
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("SENSEA_GEMINI_MODEL", "gemini-nano-banana-2.1")
GEMINI_PIECE_MODEL = os.getenv("SENSEA_GEMINI_PIECE_MODEL", "gemini-3.1-flash-lite-image")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
FAL_MODEL = os.getenv("SENSEA_IMAGE_MODEL", "fal-ai/flux-2-pro")
FAL_EDIT_MODEL = os.getenv("SENSEA_IMAGE_EDIT_MODEL", "fal-ai/flux-2-pro/edit")
# FeyNobg costs about $0.001 per image (Dec 2026); BiRefNet can be chosen with SENSEA_BG_MODEL.
FAL_BG_MODEL = os.getenv("SENSEA_BG_MODEL", "fal-ai/feynobg")
# product shots of single pieces: FLUX.2 [turbo] follows prompts far better than schnell for about
# $0.008 a shot; schnell is the fallback
FAL_PIECE_MODEL = os.getenv("SENSEA_PIECE_MODEL", "fal-ai/flux-2/turbo")
FAL_PIECE_FALLBACK = "fal-ai/flux/schnell"
# last attempt when the fast shots don't pass the check: the stronger model (~3 cents)
FAL_PIECE_STRONG = os.getenv("SENSEA_PIECE_STRONG_MODEL", "fal-ai/flux-2-pro")
log = logging.getLogger("sensea.images")

# Settings carried over from the original Sensea image prompts, softened where needed.
SCENES = {
    "happy": "a sunny botanical garden with blooming flowers and bright greenery, warm natural light",
    "excited": "a colourful evening street festival with soft bokeh lights",
    "calm": "a minimalist beige living room with soft morning sunlight and wooden furniture",
    "confident": "a modern glass-walled office lobby with clean architectural lines",
    "tired": "a cosy bedroom corner with a warm reading lamp and soft blankets, early evening",
    "sad": "a quiet room by a large window on a rainy grey day, soft diffused light",
    "anxious": "a calm, quiet park path in soft overcast light",
    "angry": "a city street at dusk with cool blue light and gentle motion blur in the background",
}

PERSON = {
    "menswear": "a young adult man",
    "womenswear": "a young adult woman",
    "unisex": "a young adult with an androgynous style",
}


def render_enabled() -> bool:
    return bool(GEMINI_KEY or FAL_KEY)


def provider() -> str:
    return "gemini" if GEMINI_KEY else "fal" if FAL_KEY else "demo"


async def gemini_image(client: httpx.AsyncClient, model: str, prompt: str, aspect: str,
                       refs: list[str] | None = None) -> bytes:
    """One image from a Gemini (Nano Banana) model; refs are data URIs of reference photos."""
    parts: list[dict] = [{"text": prompt}]
    for uri in refs or []:
        head, data = uri.split(",", 1) if uri.startswith("data:") else ("data:image/jpeg;base64", uri)
        parts.append({"inline_data": {"mime_type": head[5:].split(";")[0] or "image/jpeg", "data": data}})
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspect}}}
    r = await client.post(GEMINI_URL.format(model=model), json=body,
                          headers={"x-goog-api-key": GEMINI_KEY, "Content-Type": "application/json"})
    r.raise_for_status()
    for cand in r.json().get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            blob = part.get("inline_data") or part.get("inlineData")
            if blob and blob.get("data"):
                return base64.b64decode(blob["data"])
    raise RuntimeError("no image in Gemini response")


def build_prompt(outfit: Outfit, fit: str, dominant: str, with_refs: bool, descs: list[str] | None = None) -> str:
    descs = descs or [_garment(i.type) for i in outfit.items]
    pieces = "; ".join(f"{d} in {name_for(i.color_hex, 'en').lower()} ({i.color_hex})"
                       for d, i in zip(descs, outfit.items))
    ref = (" The garments must match the reference photos exactly in cut, colour and details." if with_refs else "")
    # shop-style lookbook: a seamless studio backdrop keeps the clothes the hero (like a fashion e-shop)
    return (
        f"Full-body e-commerce fashion lookbook photograph of {PERSON.get(fit, PERSON['unisex'])} model wearing: "
        f"{pieces}.{ref} Plain seamless light warm-grey studio backdrop, soft even studio lighting, "
        "natural relaxed standing pose, head-to-toe framing with space above the head and below the feet, "
        "sharp focus, realistic fabric texture and skin, premium fashion brand catalogue style. "
        "No text, no logos, no watermark."
    )


def _garment(type_: str) -> str:
    """Catalogue slug -> plain English garment name (image models follow English best)."""
    return type_.replace("_", " ").strip() or "garment"


SHOE_WORDS = ("shoe", "sneaker", "loafer", "boot", "sandal", "heel", "flat", "mule", "oxford", "derby", "trainer",
              "slipper", "espadrille", "brogue", "pump")


def piece_prompt(type_: str, color_hex: str, fit: str, slot: str = "", desc: str | None = None) -> str:
    who = {"menswear": "men's ", "womenswear": "women's "}.get(fit, "")
    thing = (desc or _garment(type_)).lower()
    shoe = slot == "shoes" or any(w in thing for w in SHOE_WORDS)
    colour = f"colour {name_for(color_hex, 'en').lower()} ({color_hex})"
    if shoe:
        subject = (f"a single {who}{thing} (just ONE shoe, not a pair), {colour}, shown in clean side profile, "
                   "toe pointing left, the whole shoe in frame")
        exclude = "No second shoe, no clothing"
    else:
        subject = (f"one {who}{thing}, {colour}, laid perfectly flat and symmetrical, seen straight from above, "
                   "fully in frame, no brand label")
        exclude = "No shoes, no accessories, no other garments"
    return (
        f"E-commerce product photo of {subject}. It is the only object in the image, centered with generous margins. "
        "Seamless pure white #FFFFFF background filling the whole frame, soft even studio light, faint soft shadow, "
        f"premium fashion e-shop packshot, realistic material texture. {exclude}, no person, no mannequin, "
        "no hanger, no text, no logos, no watermark."
    )


def _whiten(im: Image.Image) -> Image.Image:
    """Push the near-white backdrop to pure white so it blends into the white gallery page."""
    mask = im.convert("L").point(lambda v: 255 if v >= 232 else 0)
    return Image.composite(Image.new("RGB", im.size, "#FFFFFF"), im, mask)


def _jpeg(data: bytes, size: int) -> str:
    """Re-encode as a reasonably small JPEG data URI (renders are stored on the phone)."""
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((size, size))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _shrink(data: bytes, size: int = 640) -> str:
    """A product shot is shown as one gallery page, so it can be smaller (and gets a pure white backdrop)."""
    buf = io.BytesIO()
    _whiten(Image.open(io.BytesIO(data)).convert("RGB")).save(buf, "PNG")
    return _jpeg(buf.getvalue(), size)


async def _fal_piece(client: httpx.AsyncClient, prompt: str, seed: int, strong: bool = False) -> str:
    body = {"prompt": prompt, "image_size": "square_hd", "num_images": 1, "seed": seed,
            "output_format": "jpeg", "sync_mode": True, "enable_safety_checker": True}
    last: Exception | None = None
    models = [FAL_PIECE_STRONG, FAL_PIECE_MODEL] if strong else [FAL_PIECE_MODEL, FAL_PIECE_FALLBACK]
    for model in dict.fromkeys(models):
        try:
            r = await client.post(f"https://fal.run/{model}", json=body, headers={"Authorization": f"Key {FAL_KEY}"})
            r.raise_for_status()
            url = r.json()["images"][0]["url"]
            if url.startswith("data:"):
                return _shrink(base64.b64decode(url.split(",", 1)[1]))
            img = await client.get(url)
            img.raise_for_status()
            return _shrink(img.content)
        except Exception as exc:
            last = exc
            log.warning("piece shot failed on %s: %s", model, type(exc).__name__)
    raise last or RuntimeError("no piece model")


async def render_piece(client: httpx.AsyncClient, item, fit: str, check=None, tries: int = 3,
                       desc: str | None = None) -> str | None:
    """One piece shot. With `check` (a vision model), wrong or broken shots are redrawn (the last try with the
    stronger model); only if every try is wrong is the piece left out instead of showing a wrong picture."""
    if not (GEMINI_KEY or FAL_KEY):
        return demo_piece(item.name, item.color_hex)
    prompt = piece_prompt(item.type, item.color_hex, fit, item.slot, desc)
    for attempt in range(tries):
        try:
            if GEMINI_KEY:
                shot = _shrink(await gemini_image(client, GEMINI_PIECE_MODEL, prompt, "1:1"))
            else:
                last = check is not None and attempt == tries - 1
                shot = await _fal_piece(client, prompt, seed=1000 + attempt * 7919, strong=last)
        except Exception:
            return None
        if check is None:
            return shot
        try:
            if await check(shot, _garment(item.type), name_for(item.color_hex, "en").lower()):
                return shot
            log.info("piece shot rejected by check (%s, attempt %d)", item.type, attempt + 1)
        except Exception as exc:  # the check itself failed: don't block the photo on it
            log.warning("piece check failed: %s", type(exc).__name__)
            return shot
    return None


async def render_pieces(outfit: Outfit, fit: str, skip: set[str], check=None,
                        descs: list[str] | None = None, only: set[int] | None = None) -> list[str | None]:
    """A product shot for every piece except the ones shown from the user's own wardrobe photos."""
    import asyncio

    async with httpx.AsyncClient(timeout=90) as client:
        descs = descs or [None] * len(outfit.items)
        jobs = [render_piece(client, i, fit, check, desc=d)
                if not (i.wardrobe_id and i.wardrobe_id in skip) and (only is None or n in only)
                else asyncio.sleep(0, result=None) for n, (i, d) in enumerate(zip(outfit.items, descs))]
        return list(await asyncio.gather(*jobs))


def demo_piece(name: str, color_hex: str) -> str:
    im = Image.new("RGB", (512, 512), "#FFFFFF")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([96, 96, 416, 416], radius=40, fill=color_hex)
    d.text((24, 470), f"DEMO - {name}"[:60], fill="#555555")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


async def render(outfit: Outfit, fit: str, dominant: str, refs: list[RenderRef] | None,
                 descs: list[str] | None = None) -> tuple[str, str]:
    """Returns (data URI, provider name)."""
    prompt = build_prompt(outfit, fit, dominant, bool(refs), descs)
    if GEMINI_KEY:
        uris = [x.image_b64 if x.image_b64.startswith("data:") else f"data:image/jpeg;base64,{x.image_b64}"
                for x in refs or []]
        async with httpx.AsyncClient(timeout=120) as client:
            data = await gemini_image(client, GEMINI_MODEL, prompt, "3:4", uris)
        return _jpeg(data, 1024), "gemini"
    if not FAL_KEY:
        return demo_image(outfit, dominant), "demo"
    body: dict = {
        "prompt": prompt,
        "image_size": {"width": 768, "height": 1024},
        "output_format": "jpeg",
        "sync_mode": True,  # image comes back inline; nothing is stored on fal's side
        "safety_tolerance": "2",
    }
    model = FAL_MODEL
    if refs:
        model = FAL_EDIT_MODEL
        body["image_urls"] = [r.image_b64 if r.image_b64.startswith("data:") else f"data:image/jpeg;base64,{r.image_b64}" for r in refs]
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(f"https://fal.run/{model}", json=body, headers={"Authorization": f"Key {FAL_KEY}"})
        r.raise_for_status()
        url = r.json()["images"][0]["url"]
        if url.startswith("data:"):
            return url, "fal"
        img = await client.get(url)
        img.raise_for_status()
        return "data:image/jpeg;base64," + base64.b64encode(img.content).decode(), "fal"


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
    im = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")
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


async def remove_background(image_b64: str) -> str | None:
    """Cut the garment out of its background (Premium Plus wardrobe). Returns a PNG data URI or None."""
    if not FAL_KEY:
        return None
    uri = image_b64 if image_b64.startswith("data:") else f"data:image/jpeg;base64,{image_b64}"
    body: dict = {"image_url": uri, "sync_mode": True}  # sync_mode: inline result, nothing kept on fal
    if "birefnet" in FAL_BG_MODEL:  # BiRefNet-only options
        body.update(output_format="png", refine_foreground=True)
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                f"https://fal.run/{FAL_BG_MODEL}", json=body, headers={"Authorization": f"Key {FAL_KEY}"},
            )
            r.raise_for_status()
            url = r.json()["image"]["url"]
            if url.startswith("data:"):
                return url
            img = await client.get(url)
            img.raise_for_status()
            return "data:image/png;base64," + base64.b64encode(img.content).decode()
    except Exception:
        return None
