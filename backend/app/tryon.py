"""Try pieces from the user's wardrobe on a model (Premium Plus).

The model photo is drawn from the user's own photos: one reference image per piece, each named in the prompt, logos and
patterns kept. Claude describes the pieces first (details for the prompt), then compares the result with the photos.
A result with a serious fault (missing or different garment, wrong colour, broken body) is redrawn once; smaller
differences are told to the user piece by piece instead, because a second drawing costs as much as the first.
Image data is never logged.
"""

from __future__ import annotations

import base64
import logging
import os

import httpx

from . import images
from .color_science import name_for
from .schemas import TryOnPiece, TryOnVerdict

log = logging.getLogger("sensea.tryon")

MODEL = os.getenv("SENSEA_TRYON_MODEL", "fal-ai/flux-2/edit")
MAX_TRIES = 2  # the first drawing and one more after a serious fault
SERIOUS = {"missing", "other_garment", "colour"}


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=90)


def _uri(image_b64: str) -> str:
    return image_b64 if image_b64.startswith("data:") else f"data:image/jpeg;base64,{image_b64}"


def build_prompt(pieces: list[TryOnPiece], fit: str, details: list[str] | None = None, fix: str = "") -> str:
    lines = []
    for n, p in enumerate(pieces, 1):
        d = (details[n - 1] if details else "").strip().rstrip(".")
        lines.append(f"Image {n}: the {name_for(p.color_hex, 'en').lower()} {images._garment(p.type)}"
                     + (f" ({d})" if d else "") + ".")
    shoes = "both shoes" if any(p.slot == "shoes" for p in pieces) else "both feet"
    slots = {p.slot for p in pieces}
    fill = []  # what the user didn't choose stays plain, so nobody is drawn half dressed
    if not slots & {"top", "one_piece"}:
        fill.append("a plain white t-shirt")
    if not slots & {"bottom", "one_piece"}:
        fill.append("plain dark straight trousers")
    if "shoes" not in slots:
        fill.append("plain white sneakers")
    plain = f" Complete the outfit only with {', '.join(fill)}, without any logo." if fill else ""
    return (
        f"Full-body e-commerce lookbook photograph of {images.PERSON.get(fit, images.PERSON['unisex'])}, a professional "
        "fashion model, wearing exactly the garments shown in the reference images, all of them together. "
        + " ".join(lines) + plain +
        " Reproduce each garment faithfully: same colour, cut, looseness, length, fabric, pattern, and the same logos and "
        "lettering in the same place and size. Do not add any logo, text, belt or accessory that is not listed. Take only "
        "the garments from the reference images; ignore the beds, blankets, hangers, hands and people in them. The "
        "garments are clean, ironed and worn naturally. Plain seamless light warm-grey studio backdrop, soft even "
        f"lighting, relaxed standing pose facing the camera, head-to-toe framing with {shoes} fully visible, sharp focus, "
        "realistic fabric and skin. No watermark."
        + (f" An earlier attempt was rejected: {fix.rstrip('.')}. Avoid exactly this." if fix else "")
    )


async def _draw(client: httpx.AsyncClient, prompt: str, uris: list[str]) -> str:
    if not images.FAL_KEY:  # Gemini is the only image provider configured
        data = await images.gemini_image(client, images.GEMINI_MODEL, prompt, "3:4", uris)
        return images._jpeg(data, 1024)
    r = await client.post(f"https://fal.run/{MODEL}", headers={"Authorization": f"Key {images.FAL_KEY}"}, json={
        "prompt": prompt, "image_urls": uris, "image_size": {"width": 768, "height": 1024},
        "output_format": "jpeg", "sync_mode": True})  # the image comes back inline; nothing is stored on fal's side
    if r.status_code >= 300:
        log.warning("try-on failed: status=%s body=%s", r.status_code, images._snippet(r.text))
        r.raise_for_status()
    url = r.json()["images"][0]["url"]
    if url.startswith("data:"):
        return url
    img = await client.get(url)
    img.raise_for_status()
    return "data:image/jpeg;base64," + base64.b64encode(img.content).decode()


def _faults(report: dict) -> list[str]:
    out = [f"{p['type']}: {p['problem'] or p['broken']}" for p in report["pieces"] if p["broken"] in SERIOUS]
    return out + ([report["body"]] if report["body"] else [])


async def try_on(pieces: list[TryOnPiece], fit: str, locale: str, describe=None, check=None
                 ) -> tuple[str | None, list[TryOnVerdict], int]:
    """(JPEG data URI, one verdict per piece, drawings made). The image is None when the body or framing is broken in
    every drawing. Raises when no image could be made at all.

    `describe(photos, pieces)` gives English details per piece; `check(photos, image, pieces, locale)` the comparison.
    Without a check (or when it fails) the verdicts are None: the app then says the result wasn't compared.
    """
    uris = [_uri(p.image_b64) for p in pieces]
    details = None
    if describe:
        try:
            details = await describe(uris, pieces)
        except Exception as exc:
            log.warning("try-on describe failed: %s", type(exc).__name__)
    best: tuple[int, str, dict] | None = None
    fix, drawn = "", 0
    async with _client() as client:
        for attempt in range(MAX_TRIES):
            try:
                shot = await _draw(client, build_prompt(pieces, fit, details, fix), uris)
            except Exception:
                if best:  # the second drawing failed: the first one is still there
                    break
                raise
            drawn += 1
            if check is None:
                return shot, [TryOnVerdict(id=p.id) for p in pieces], drawn
            try:
                report = await check(uris, shot, pieces, locale)
            except Exception as exc:
                log.warning("try-on check failed: %s", type(exc).__name__)
                if best and not best[2]["body"]:
                    break
                return shot, [TryOnVerdict(id=p.id) for p in pieces], drawn
            faults = _faults(report)
            score = len(faults) + (10 if report["body"] else 0)
            if best is None or score < best[0]:
                best = (score, shot, report)
            if not faults:
                break
            fix = "; ".join(faults)[:300]
            log.info("try-on fault (drawing %s): %s", attempt + 1, fix)
    assert best
    _, shot, report = best
    if report["body"]:
        return None, [], drawn
    return shot, [TryOnVerdict(id=p.id, verdict=r["verdict"], note=r["note"] or None)
                  for p, r in zip(pieces, report["pieces"])], drawn
