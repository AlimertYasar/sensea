"""Dress a model in the user's own wardrobe pieces, one tap at a time (Premium Plus).

It starts from our own model photo (assets/tryon/<fit>.jpg: an adult in a plain tank top and shorts) or from the look so
far, and an image-edit model puts the new pieces on, so the person stays the same. Pieces have layers: a sweater goes over
a T-shirt, a jacket over both. The edit models take four reference photos, the model being one of them: up to three pieces
are one drawing, more are put on in a second drawing, inner layers first.

Claude describes the pieces first (details for the prompt), then compares the drawing with the user's photos. The cheap,
fast model goes first; a serious fault (missing or different garment, wrong colour, broken body) is redrawn once by the
stronger one. Smaller differences are told to the user piece by piece instead. Image data is never logged.
"""

from __future__ import annotations

import base64
import logging
import os
from functools import lru_cache
from pathlib import Path

import httpx

from . import images
from .color_science import name_for
from .schemas import TryOnPiece, TryOnRequest, TryOnVerdict, TryOnWorn, tryon_layer

log = logging.getLogger("sensea.tryon")

MODELS = [m.strip() for m in os.getenv("SENSEA_TRYON_MODELS", "fal-ai/flux-2/flash/edit,fal-ai/flux-2/edit").split(",")
          if m.strip()]
MAX_TRIES = 2  # per drawing: the first one and one more after a serious fault
PER_DRAWING = 3  # pieces; the fourth reference photo is the model
SERIOUS = {"missing", "other_garment", "colour"}
INNER_FIRST = ["base", "bottom", "one_piece", "mid", "outer", "shoes", "accessory"]
ASSETS = Path(__file__).parent / "assets" / "tryon"

STOCK_WEAR = "a plain opaque light-grey crew-neck tank top and plain opaque light-grey mid-thigh shorts, barefoot"


def stock_prompt(fit: str) -> str:
    """How our own model photos were made (evals/tryon_models.py)."""
    who = {"menswear": "man", "womenswear": "woman"}.get(fit, "androgynous person with soft, gender-neutral facial features, a slim build and chin-length hair")
    return (
        f"Full-body e-commerce catalogue photograph of an adult {who} in their late twenties, a professional fashion "
        f"model, wearing only basic layers: {STOCK_WEAR}. No other clothing, no jewellery, no logos, no text. Neutral "
        "friendly expression, relaxed upright pose facing the camera, arms slightly away from the body, legs slightly "
        "apart. Head-to-toe framing with space above the head and below the feet. Plain seamless light warm-grey studio "
        "backdrop, soft even lighting, sharp focus, realistic skin and fabric. No watermark."
    )


@lru_cache(maxsize=4)
def stock_photo(fit: str) -> bytes | None:
    path = ASSETS / f"{fit}.jpg"
    return path.read_bytes() if path.exists() else None


def drawings(pieces: int) -> int:
    return -(-pieces // PER_DRAWING)


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=90)


def _uri(image_b64: str) -> str:
    return image_b64 if image_b64.startswith("data:") else f"data:image/jpeg;base64,{image_b64}"


def _order(p: TryOnPiece | TryOnWorn) -> int:
    return INNER_FIRST.index(tryon_layer(p.slot, p.type))


def _name(p: TryOnPiece | TryOnWorn) -> str:
    return f"{name_for(p.color_hex, 'en').lower()} {images._garment(p.type)}"


def _layering(pieces: list, worn: list) -> str:
    """"The grey hoodie goes over the white tshirt": every upper-body piece named with the one beneath it."""
    upper = sorted((p for p in [*pieces, *worn] if tryon_layer(p.slot, p.type) in ("base", "one_piece", "mid", "outer")), key=_order)
    return " ".join(f"The {_name(b)} is worn over the {_name(a)}, which stays on and shows only where it naturally would."
                    for a, b in zip(upper, upper[1:]))


def build_prompt(pieces: list[TryOnPiece], worn: list[TryOnWorn], replaced: list[TryOnWorn],
                 details: list[str] | None = None, fix: str = "") -> str:
    """The model is image 1, the pieces to put on are images 2, 3 and 4."""
    lines = []
    for n, p in enumerate(pieces):
        d = (details[n] if details else "").strip().rstrip(".")
        lines.append(f"Image {n + 2}: the {_name(p)}" + (f" ({d})" if d else "") + ".")
    layering = _layering(pieces, worn)
    return (
        "Dress the person in image 1 in the garments shown in the other images. " + " ".join(lines)
        + " Keep the same person: same face, hair, body, skin, pose, framing, light and studio background as image 1."
        + (f" Take off the {', the '.join(map(_name, replaced))}; the new garment takes its place." if replaced else "")
        + (f" Keep on, unchanged: the {', the '.join(map(_name, worn))}." if worn else "")
        + (f" {layering}" if layering else "")
        + " The plain grey tank top and shorts are only a base layer: they stay where nothing else is worn and never show "
        "under or below a garment that covers them."
        " Reproduce each new garment faithfully: same colour, cut, looseness, length, fabric, pattern, and the same logos "
        "and lettering in the same place and size. Do not add any logo, text, belt or accessory that is not listed. Take "
        "only the garments from the other images; ignore the beds, blankets, hangers, hands and people in them. The "
        "garments are clean, ironed and worn naturally. The whole body stays in frame, head to toe. Photorealistic fabric "
        "and skin. No watermark."
        + (f" An earlier attempt was rejected: {fix.rstrip('.')}. Avoid exactly this." if fix else "")
    )


async def _draw(client: httpx.AsyncClient, model: str, prompt: str, uris: list[str]) -> str:
    if not images.FAL_KEY:  # Gemini is the only image provider configured
        data = await images.gemini_image(client, images.GEMINI_MODEL, prompt, "3:4", uris)
        return images._jpeg(data, 1024)
    r = await client.post(f"https://fal.run/{model}", headers={"Authorization": f"Key {images.FAL_KEY}"}, json={
        "prompt": prompt, "image_urls": uris, "image_size": {"width": 768, "height": 1024}, "num_images": 1,
        "output_format": "jpeg", "enable_safety_checker": True,
        "sync_mode": True})  # the image comes back inline; nothing is stored on fal's side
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


def _faults(report: dict) -> list[str]:
    out = [f"{p['type']}: {p['problem'] or p['broken']}" for p in report["pieces"] if p["broken"] in SERIOUS]
    return out + [report[k] for k in ("lost", "body") if report[k]]


UPPER = ["base", "one_piece", "mid", "outer"]  # inner to outer


def _visible(worn: list[TryOnWorn], pieces: list[TryOnPiece]) -> list[TryOnWorn]:
    """The worn pieces no new piece goes over: a shirt under a sweater can be out of sight without being gone."""
    top = max((UPPER.index(x) for x in (tryon_layer(p.slot, p.type) for p in pieces) if x in UPPER), default=-1)
    layers = [(w, tryon_layer(w.slot, w.type)) for w in worn]
    return [w for w, x in layers if x not in UPPER or UPPER.index(x) > top]


async def _dress(client: httpx.AsyncClient, base: str, pieces: list[TryOnPiece], worn: list[TryOnWorn],
                 replaced: list[TryOnWorn], locale: str, describe, check) -> tuple[str | None, list[TryOnVerdict], int]:
    """One drawing (redrawn once at most): (image, a verdict per piece, drawings made)."""
    photos = [_uri(p.image_b64) for p in pieces]
    unknown = [TryOnVerdict(id=p.id) for p in pieces]
    details = None
    if describe:
        try:
            details = await describe(photos, pieces)
        except Exception as exc:
            log.warning("try-on describe failed: %s", type(exc).__name__)
    best: tuple[int, str, dict] | None = None
    fix, drawn, error = "", 0, None
    for attempt in range(MAX_TRIES):
        model = MODELS[min(attempt, len(MODELS) - 1)]
        try:
            shot = await _draw(client, model, build_prompt(pieces, worn, replaced, details, fix), [base, *photos])
        except Exception as exc:
            error = exc
            continue
        drawn += 1
        if check is None:
            return shot, unknown, drawn
        try:
            report = await check(photos, shot, pieces, locale, ", ".join(map(_name, _visible(worn, pieces))))
        except Exception as exc:
            log.warning("try-on check failed: %s", type(exc).__name__)
            if best and not best[2]["body"]:
                break
            return shot, unknown, drawn
        faults = _faults(report)
        score = len(faults) + (10 if report["body"] else 0)
        if best is None or score < best[0]:
            best = (score, shot, report)
        if not faults:
            break
        fix = "; ".join(faults)[:300]
        log.info("try-on fault: model=%s %s", model, fix)
    if best is None:
        raise error or RuntimeError("no drawing")
    _, shot, report = best
    if report["body"]:
        return None, [], drawn
    return shot, [TryOnVerdict(id=p.id, verdict=r["verdict"], note=r["note"] or None)
                  for p, r in zip(pieces, report["pieces"])], drawn


async def try_on(req: TryOnRequest, describe=None, check=None) -> tuple[str | None, list[TryOnVerdict], int]:
    """(JPEG data URI, one verdict per new piece, drawings made). The image is None when every try came out broken;
    raises when no image could be made at all.

    `describe(photos, pieces)` gives English details per piece; `check(photos, image, pieces, locale, worn)` the
    comparison. Without a check (or when it fails) the verdicts are None: the app says the piece wasn't compared.
    """
    if req.base_b64:
        image = _uri(req.base_b64)
    else:
        stock = stock_photo(req.fit)
        if not stock:
            raise RuntimeError(f"model photo missing: {req.fit}")
        image = "data:image/jpeg;base64," + base64.b64encode(stock).decode()
    pieces, worn, replaced = sorted(req.pieces, key=_order), list(req.worn), list(req.replaced)
    verdicts: list[TryOnVerdict] = []
    total = 0
    async with _client() as client:
        for i in range(0, len(pieces), PER_DRAWING):
            group = pieces[i:i + PER_DRAWING]
            shot, some, drawn = await _dress(client, image, group, worn, replaced, req.locale, describe, check)
            total += drawn
            if shot is None:
                return None, [], total
            image, replaced = shot, []
            verdicts += some
            worn += [TryOnWorn(slot=p.slot, type=p.type, color_hex=p.color_hex) for p in group]
    return image, verdicts, total
