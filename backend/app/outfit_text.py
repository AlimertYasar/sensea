"""The outfit's words say what the outfit shows.

The stylist writes its texts together with its own colours and pieces. After that the rules settle both (weather, what is
worn together, the style's calm colours), so a text could praise grey and black under a camel outfit. Here every text that
names a colour or a piece the outfit no longer has is written again from the final pieces, or loses that sentence.
"""

from __future__ import annotations

import re

from .color_science import family_of
from .fallback import LIFT, TEXT, explain, pieces_text, tr_lower
from .schemas import Outfit, Recommendation

# colour word -> the families (color_science.family_of) it may stand for. A word in a piece's own colour name always fits.
_WORDS: dict[str, set[str]] = {}
for _words, _families in (
    ("siyah black mürekkep", {"black"}), ("antrasit charcoal", {"black", "grey"}), ("gri grey gray arduvaz slate füme", {"grey"}),
    ("beyaz white", {"white"}), ("krem cream ekru ecru", {"white", "beige", "yellow"}),
    ("bej beige kum sand yulaf oat", {"beige", "white", "grey", "orange", "yellow"}), ("vizon taupe", {"grey", "beige", "brown", "orange"}),
    ("kahve kahverengi brown espresso çikolata chocolate", {"brown", "orange", "black"}),
    ("camel taba cognac konyak", {"brown", "orange", "beige", "yellow"}), ("lacivert laciverd navy", {"navy", "blue"}),
    ("mavi blue çivit indigo", {"blue", "navy"}), ("turkuaz turquoise camgöbeği teal petrol", {"blue", "green"}),
    ("yeşil green zeytin olive haki khaki adaçayı nane mint", {"green", "yellow"}), ("kırmızı red kızıl", {"red"}),
    ("bordo burgundy vişne", {"red", "brown", "pink"}), ("pembe pink pudra blush fuşya", {"pink", "red"}),
    ("mor purple lila lilac lavanta lavender eflatun violet", {"purple", "pink"}), ("turuncu orange mercan coral", {"orange", "red"}),
    ("kiremit terracotta rust", {"orange", "red", "brown"}), ("sarı yellow hardal mustard tereyağı butter", {"yellow", "orange"}),
):
    for _w in _words.split():
        _WORDS[_w] = _families

# Turkish endings a colour word takes ("siyahın", "griyle", "yeşiller", "morda"), so "moral" and "kumaş" are not colours
_END = r"(?:l[ae]r)?(?:s?[ıiuü])?(?:[yn]?(?:[ıiuüae]|[ıiuü]n|[dt][ae]n?|l[ae]))?(?:s|ish)?"
_COLOUR = re.compile(r"(?<!\w)(" + "|".join(sorted(_WORDS, key=len, reverse=True)) + r")" + _END + r"(?!\w)")
_CAMEL = re.compile(r"deve tüy\w*")
_SENTENCE = re.compile(r"(?<=[.!?…])\s+")


def _low(text: str) -> str:
    return tr_lower(text or "")


def _false_colour(text: str | None, items) -> bool:
    """Whether a text names a colour no piece has."""
    low = _CAMEL.sub("camel", _low(text))
    real = {family_of(i.color_hex) for i in items}
    names = _CAMEL.sub("camel", " ".join(_low(i.color_name) for i in items))
    said = {m.group(1) for m in _COLOUR.finditer(low)}
    return any(not _WORDS[w] & real and w not in names for w in said)


def _noun(name: str) -> str:
    """The noun of a piece's name, without its ending: "Deri spor ayakkabısı" -> "ayakkab", "Wool coat" -> "coat"."""
    words = re.findall(r"\w+", _low(name))
    word = words[-1] if words else ""
    return re.sub(r"(?:s?[ıiuü]|[kğ])$", "", word) if len(word) > 5 else word


def _names(noun: str, text: str, locale: str) -> bool:
    """Whether a text speaks of this kind of piece ("palto" also in "paltonun")."""
    return bool(re.search(rf"(?<!\w){re.escape(noun)}" + (r"\w{0,7}" if locale == "tr" else r"(?:s|es)?") + r"(?!\w)", _low(text)))


def _gone(raw: dict, outfit: Outfit) -> set[str]:
    """Nouns of the pieces the stylist suggested that this outfit doesn't have."""
    have = {i.type for i in outfit.items}
    names = " ".join(_low(i.name) for i in outfit.items)
    pieces = [p for o in raw.get("outfits") or [] if isinstance(o, dict) for p in o.get("items") or [] if isinstance(p, dict)]
    nouns = {_noun(str(p.get("name") or "")) for p in pieces if p.get("type") not in have}
    return {n for n in nouns if len(n) >= 3 and n not in names}


def _kept(text: str | None, outfit: Outfit, gone: set[str], locale: str) -> str:
    """The sentences of a text that are true of the outfit."""
    def true(s: str) -> bool:
        return not _false_colour(s, outfit.items) and not any(_names(n, s, locale) for n in gone)
    return " ".join(s for s in _SENTENCE.split(text or "") if true(s))


def settle(rec: Recommendation, raw: dict, req) -> Recommendation:
    """The stylist's texts, true to the final outfits."""
    t = TEXT[req.locale]
    out = []
    for n, o in enumerate(rec.outfits):
        gone, second = _gone(raw, o), n > 0
        told = {"title": o.title if not _false_colour(o.title, o.items) else t["titles"][second],
                "vibe": o.vibe if not _false_colour(o.vibe, o.items) else t["vibes"][second],
                "why_pieces": _kept(o.why_pieces, o, gone, req.locale) or pieces_text(req),
                "tip": _kept(o.tip, o, gone, req.locale) or t["tip_plain"]}
        colours = o.why_colors
        if not colours or _false_colour(colours, o.items):
            palette = [p.hex for p in (rec.lift_palette if second else rec.palette)]
            colours = explain(o, n, LIFT[rec.dominant] if second else rec.dominant, palette, req.locale)
        out.append(o.model_copy(update={**told, "why_colors": colours, "why": f"{colours} {told['why_pieces']}".strip()}))
    return rec.model_copy(update={"outfits": out})


def after_swap(outfit: Outfit, item, index: int, texts: dict, req) -> dict:
    """The rewritten texts of a swap (or, without any, the outfit's own ones), true to the outfit with its new piece."""
    now = outfit.model_copy(update={"items": [item if k == index else i for k, i in enumerate(outfit.items)]})
    old = outfit.items[index]
    gone = {n for n in [_noun(old.name)] if old.type != item.type and len(n) >= 3 and n not in " ".join(_low(i.name) for i in now.items)}
    colours, pieces, tip = (texts.get(k) or getattr(outfit, k) for k in ("why_colors", "why_pieces", "tip"))
    if not (texts.get("why_colors") or texts.get("why_pieces")) and (texts.get("why") or not (colours or pieces)):  # one paragraph
        return texts
    if colours and _false_colour(colours, now.items):
        colours = explain(now, None, req.dominant, [p.hex for p in req.palette], req.locale)
    pieces = _kept(pieces, now, gone, req.locale) or pieces_text(req)
    tip = _kept(tip, now, gone, req.locale) or TEXT[req.locale]["tip_plain"]
    return {"why_colors": colours, "why_pieces": pieces, "tip": tip, "why": f"{colours or ''} {pieces}".strip()[:640]}
