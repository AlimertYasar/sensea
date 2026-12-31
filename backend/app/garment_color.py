"""The real fabric colour of a wardrobe piece: measured in the photo, and kept in the product shot.

Claude names a colour well but guesses its hex, and the image model then drifts further from that guess (a petrol
blue fleece became almost black). So Claude also points at the main fabric, the pixels there are measured, and a
product shot whose fabric came out in another shade is pulled back to that colour.
"""

from __future__ import annotations

import base64
import io
import math

from PIL import Image

from . import pictures
from .color_science import name_for
from .color_validation.harmony import delta_e, hue_distance, oklab, oklch

POINT_AGREE = 0.10   # OKLab distance within which two measured points are the same fabric colour
MAX_GAP = 0.32       # measured and named colour further apart than this: the points missed the garment
MAX_HUE_GAP = 70     # degrees, only when both really have a colour
TRUST, MISTRUST = 0.12, 0.30  # brightness gap up to which the photo counts fully, and from which it no longer counts
WASHED = 0.4         # a measured colour this much paler than the named one mixes the squares of a check
NEUTRAL = 0.022      # chroma below this is black, grey or white
LIGHT = 0.90
SHOT_DRIFT = 0.035   # a product shot closer than this to the wanted colour is left alone
HUE_CHROMA = 0.03    # below this a hue is too weak to compare
HUE_DRIFT = 15       # degrees; right drawings were within 9 of the wardrobe colour, a brown jacket drawn olive 19-22
BLACK, WHITE = 0.27, 0.95  # OKLab lightness of a black piece (about #262626 and darker) and of a white one
WHITE_CHROMA = 0.012  # more than this is cream or ivory
PLAIN_SHARE = 0.6    # share of the garment near its main colour for it to count as plain


def _hex(rgb) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(min(255, max(0, round(v))) for v in rgb))


def _rgb(hx: str) -> tuple[int, int, int]:
    return tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _from_oklab(L: float, a: float, b: float) -> str:
    l, m, s = ((L + ka * a + kb * b) ** 3 for ka, kb in
               ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728), (-0.0894841775, -1.2914855480)))
    lin = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    return _hex(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055) for c in (max(0.0, v) for v in lin))


def _median(im: Image.Image, mask: Image.Image | None = None) -> str:
    out = []
    hist = im.histogram(mask)
    for c in range(3):
        h = hist[c * 256:(c + 1) * 256]
        half, seen = sum(h) / 2, 0
        for v, n in enumerate(h):
            seen += n
            if seen >= half:
                break
        out.append(v)
    return _hex(out)


def _open(image: str) -> Image.Image:
    return pictures.load(base64.b64decode(image.split(",", 1)[1] if image.startswith("data:") else image)).convert("RGB")


def measure(image_b64: str, points) -> str | None:
    """Main fabric colour at the points Claude gave ([{x, y}] in thousandths of the photo). None when they disagree
    (a check or stripe, or points that missed the garment)."""
    try:
        im = _open(image_b64)
    except pictures.TooBig:
        return None
    r = max(2, round(max(im.size) * 0.012))
    found = []
    for p in points if isinstance(points, list) else []:
        try:
            x, y = float(p["x"]) / 1000, float(p["y"]) / 1000
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 <= x <= 1 and 0 <= y <= 1):
            continue
        cx, cy = round(x * (im.width - 1)), round(y * (im.height - 1))
        found.append(_median(im.crop((max(0, cx - r), max(0, cy - r), min(im.width, cx + r + 1), min(im.height, cy + r + 1)))))
    if len(found) < 3:
        return None
    near = max(([h for h in found if delta_e(h, c) <= POINT_AGREE] for c in found), key=len)
    if len(near) < 3 or len(near) * 3 < len(found) * 2:
        return None
    labs = [oklab(h) for h in near]
    return _from_oklab(*(sorted(v[i] for v in labs)[len(labs) // 2] for i in range(3)))


def other_hue(wanted: str, drawn: str | None) -> bool:
    """A brown jacket drawn olive. Brightness doesn't count: studio light changes it."""
    if drawn is None:
        return False
    (_, wc, wh), (_, dc, dh) = oklch(wanted), oklch(drawn)
    return min(wc, dc) >= HUE_CHROMA and hue_distance(wh, dh) > HUE_DRIFT


def black_or_white(hx: str) -> str:
    """"black", "white" or "". Shop names call #1E1E1E charcoal and #FFFFFF off-white, and the image model draws just that."""
    L, c, _ = oklch(hx)
    return "black" if L <= BLACK and c < NEUTRAL else "white" if L >= WHITE and c < WHITE_CHROMA else ""


def colour_name(hx: str) -> str:
    """The English word for the image model and the checks."""
    return black_or_white(hx) or name_for(hx, "en").lower()


def nearly(wanted: str, drawn: str | None) -> bool:
    """A black piece drawn black or charcoal, a white one drawn white, cream or light grey: at most a small fault. False for
    every other wanted colour, and when it became another colour altogether or a middle grey."""
    if drawn is None or not (kind := black_or_white(wanted)):
        return False
    L, c, h = oklch(drawn)
    return L <= 0.45 and c < 0.03 if kind == "black" else L >= 0.75 and (c < NEUTRAL or (c < 0.07 and 50 <= h <= 115))


def faded(wanted: str, drawn: str | None) -> bool:
    """`nearly`, but far enough off to tell. The limits leave room for studio light on black cloth and shade on white cloth."""
    if not nearly(wanted, drawn):
        return False
    L, c, _ = oklch(drawn)
    return L > 0.32 if black_or_white(wanted) == "black" else L < 0.86 or c >= NEUTRAL


def true_colour(named: str, measured: str | None) -> str:
    """Hue from the photo, brightness between the photo and Claude's reading (which allows for a dark room). The further
    apart the two are in brightness, the dimmer the photo and the less it counts, so two readings of the same dark photo
    don't end in two different colours."""
    if measured is None:
        return named
    (nl, nc, nh), (ml, mc, mh) = oklch(named), oklch(measured)
    if nc < NEUTRAL and (mc < NEUTRAL * 1.6 or nl > LIGHT):  # black, grey, white: light in the room tints them
        return named
    if delta_e(named, measured) > MAX_GAP or (nc > 0.04 and mc > 0.04 and hue_distance(nh, mh) > MAX_HUE_GAP):
        return named
    if nc > 0.04 and mc < nc * WASHED:
        return named
    trust = min(1.0, max(0.0, (MISTRUST - abs(nl - ml)) / (MISTRUST - TRUST)))
    L = (nl + ml) / 2
    k = min(1.3, max(1.0, L / max(ml, 0.01)))  # a colour seen in more light is also a little stronger
    _, a, b = oklab(measured)
    _, na, nb = oklab(named)
    return _from_oklab(*(n + (m - n) * trust for n, m in ((nl, L), (na, a * k), (nb, b * k))))


def match_shot(im: Image.Image, target: str) -> Image.Image:
    """A product shot (on white) with its fabric brought to `target`. One curve per channel, so white backdrop, white
    logos and black details stay as they are. Patterned and very light pieces are left alone."""
    tl, tc, _ = oklch(target)
    if tl > LIGHT:
        return im
    fabric = im.convert("RGB")
    r, g, b = fabric.split()
    mask = Image.merge("RGB", [c.point(lambda v: 255 if v < 232 else 0) for c in (r, g, b)]).convert("L").point(
        lambda v: 255 if v > 0 else 0)
    size = mask.histogram()[255]
    if size < 0.03 * im.width * im.height:
        return im
    main = _median(fabric, mask)
    if delta_e(main, target) <= SHOT_DRIFT or (tc < NEUTRAL and oklch(main)[1] < NEUTRAL):
        return im
    small, small_mask = fabric.resize((96, 96)), mask.resize((96, 96), Image.NEAREST)
    pixels = [p for p, m in zip(small.getdata(), small_mask.getdata()) if m]
    if not pixels or sum(delta_e(_hex(p), main) <= 0.13 for p in pixels) < PLAIN_SHARE * len(pixels):
        return im
    channels = []
    for ch, have, want in zip((r, g, b), _rgb(main), _rgb(target)):
        have, want = min(max(have, 6), 249) / 255, min(max(want, 6), 249) / 255
        gamma = min(1.8, max(0.55, math.log(want) / math.log(have)))
        channels.append(ch.point([round(255 * (v / 255) ** gamma) for v in range(256)]))
    return Image.merge("RGB", channels)
