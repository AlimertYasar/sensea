"""Patterns a suggested piece can have: pinstripe, tartan, polka dots, leopard, argyle and sailor stripes (breton).

The model may propose one; the code decides. A pattern needs an app that can draw it (`patterns` in the request), a
garment with an overlay of it (TYPES, twin of the app's garmentPatterns.ts), a style and an occasion it belongs to, and
the outfit has at most one. Owned pieces are never touched.
"""

from __future__ import annotations

import re

from .catalog import drawn, photo_level
from .color_science import family_of
from .schemas import OutfitItem
from .weather_rules import NAMES

# pattern: the garments the app has an overlay for (made by evals/build_patterns.py)
TYPES: dict[str, set[str]] = {
    "pinstripe": {"shirt", "blouse", "blazer", "trousers", "db_blazer", "wide_trousers", "pleated_trousers", "waistcoat", "shirt_dress",
                  "pencil_skirt"},
    "tartan": {"shirt", "scarf", "skirt", "coat", "blazer", "trousers", "mini_skirt", "pleated_skirt"},
    "dots": {"blouse", "dress", "skirt", "scarf", "camisole", "silk_scarf", "ruffle_blouse", "maxi_skirt", "mini_dress", "slip_dress"},
    "leopard": {"scarf", "skirt", "blouse", "coat", "dress", "silk_scarf", "mini_skirt", "maxi_skirt", "slip_dress", "camisole"},
    "argyle": {"sweater_vest", "vneck_knit", "knit", "cardigan"},
    "breton": {"tshirt", "longsleeve", "knit"},
}
LATER = {"argyle": 4, "breton": 4}  # the app's types_version that brought the overlay; an older app would show a plain piece
BUILT_IN = {"rugby_shirt", "flannel_shirt", "striped_polo"}  # striped or checked in their own photo: they count as the patterned piece
STYLES: dict[str, set[str]] = {
    "casual": {"tartan", "dots", "pinstripe", "breton"}, "sporty": set(), "old_money": {"pinstripe", "tartan", "argyle"}, "classic": {"pinstripe", "tartan", "dots", "argyle", "breton"},
    "minimal": {"pinstripe"}, "streetwear": {"tartan"}, "clean": {"pinstripe"}, "stockholm": {"pinstripe", "leopard", "breton"},
    "downtown": {"tartan", "leopard", "breton"}, "vintage": {"tartan", "pinstripe", "argyle", "breton"}, "starboy": {"pinstripe"}, "techwear": set(), "y2k": {"tartan"},
    "elegant": {"pinstripe"}, "coastal": {"pinstripe", "dots", "breton"}, "tomboy_chic": {"pinstripe", "tartan"}, "boho_chic": {"dots"},
    "chic": {"dots", "leopard", "pinstripe", "breton"}, "mob_wife": {"leopard", "dots"}, "frugal_chic": {"dots", "pinstripe", "breton"}, "romantic": {"dots"},
    "dark_academia": {"tartan", "pinstripe", "argyle"},
}
LEOPARD_HEX = "#C99C61"  # leopard comes in its own colours only
LEOPARD_NAME = {"tr": "Leopar tonları", "en": "Leopard tones"}
WORDS = {  # how a name says it; the first one is added when the name doesn't
    "breton": ("Denizci çizgili", "Breton-stripe", r"denizci\s+çizgili|breton(?:[\s-]?strip(?:e|ed))?|sailor[\s-]?strip(?:e|ed)"),
    "argyle": ("Baklava desenli", "Argyle", r"baklava(?:\s+desenli)?|argyle"),
    "pinstripe": ("İnce çizgili", "Pinstripe", r"ince\s+çizgili|çizgili|pin-?\s?strip(?:e|ed)|striped"),
    "tartan": ("Ekose", "Tartan", r"ekose(?:li)?|kareli|tartan|plaid|check(?:ed)?"),
    "dots": ("Puantiyeli", "Polka-dot", r"puantiye(?:li)?|benekli|polka[\s-]?dot(?:s|ted)?|dotted"),
    "leopard": ("Leopar desenli", "Leopard-print", r"leopar(?:\s+desenli)?|leopard(?:[\s-]?print)?"),
}
_SAYS = {p: re.compile(rf"\b(?:{w[2]})\b", re.IGNORECASE) for p, w in WORDS.items()}


def said(name: str) -> str | None:
    return next((p for p, rx in _SAYS.items() if rx.search(name)), None)


def allowed(pattern: str | None, gtype: str, req) -> bool:
    if not pattern or pattern not in TYPES or not getattr(req, "patterns", False):
        return False
    if drawn(gtype, req) not in TYPES[pattern] or not any(pattern in STYLES[s] for s in req.style_mix) or req.occasion == "sport":
        return False
    if photo_level(req) < LATER.get(pattern, 0):
        return False
    if pattern == "leopard":
        avoid = set(req.prefs.avoid_colors) if req.prefs else set()
        return req.fit != "menswear" and req.occasion != "work" and family_of(LEOPARD_HEX) not in avoid
    return True


def options(req) -> dict[str, list[str]]:
    """The patterns this request may use, each with its garments (for the prompt)."""
    out = {p: sorted(t for t in types if allowed(p, t, req)) for p, types in TYPES.items()}
    return {p: t for p, t in out.items() if t}


def _named(item: OutfitItem, pattern: str | None, locale: str) -> OutfitItem:
    """The name says exactly the pattern the picture shows."""
    name = item.name
    if said(name) != pattern:
        for rx in _SAYS.values():
            name = rx.sub("", name)
        name = re.sub(r"\s+", " ", name).strip(" -,") or NAMES[item.type][0 if locale == "tr" else 1]
        if pattern:
            word = WORDS[pattern][0 if locale == "tr" else 1]
            name = f"{word} {name[:1].lower() if locale == 'en' else name[:1].replace('İ', 'i').replace('I', 'ı').lower()}{name[1:]}"
        else:
            name = name[:1].upper() + name[1:]
    changes = {"name": name[:48], "pattern": pattern}
    if pattern == "leopard":
        changes |= {"color_hex": LEOPARD_HEX, "color_name": LEOPARD_NAME[locale]}
    return item.model_copy(update=changes)


def _own(item: OutfitItem, req) -> bool:
    return drawn(item.type, req) in BUILT_IN


def settle(items: list[OutfitItem], req) -> list[OutfitItem]:
    """At most one suggested piece keeps its pattern. An app without patterns gets the pieces as they are."""
    if not getattr(req, "patterns", False):
        return [i.model_copy(update={"pattern": None}) if i.pattern else i for i in items]
    used = any((i.wardrobe_id and said(i.name)) or _own(i, req) for i in items)  # an owned striped shirt counts too
    out = []
    for it in items:
        if it.wardrobe_id:
            out.append(it.model_copy(update={"pattern": None}) if it.pattern else it)
            continue
        if _own(it, req):
            out.append(it.model_copy(update={"pattern": None}))
            continue
        want = it.pattern or said(it.name)
        if want == "pinstripe" and drawn(it.type, req) in TYPES["breton"]:  # a "striped tee" has sailor stripes
            want = "breton"
        ok = not used and allowed(want, it.type, req)
        used = used or ok
        out.append(_named(it, want if ok else None, req.locale))
    return out


def plain(item: OutfitItem, req) -> OutfitItem:
    return _named(item, None, req.locale) if getattr(req, "patterns", False) and not _own(item, req) else item


def prompt_line(req) -> str:
    can = options(req)
    if not can:
        return ""
    return ("Patterns: ONE piece in at most one of the two outfits may have a pattern (set \"pattern\"; every other piece is plain, pattern "
            "null), when it lifts the look. Only these: " + "; ".join(f"{p} on {', '.join(t)}" for p, t in can.items())
            + ". Never name a pattern you did not set.")


# how the image models are told
IMAGE_WORDS = {"pinstripe": "fine vertical pinstripes", "tartan": "a tartan check", "dots": "small polka dots", "leopard": "a leopard print",
               "argyle": "a classic argyle diamond knit pattern", "breton": "even horizontal sailor stripes"}


def described(items, descs: list[str]) -> list[str]:
    return [f"{d} with {IMAGE_WORDS[i.pattern]}" if i.pattern in IMAGE_WORDS and not said(d) else d for i, d in zip(items, descs)]
