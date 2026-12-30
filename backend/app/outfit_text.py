"""The outfit's words say what the outfit shows.

The stylist writes its texts together with its own colours and pieces. After that the rules settle both (weather, what is
worn together, the style's calm colours), so a text could praise grey and black under a camel outfit. Here every text that
names a colour or a piece the outfit no longer has is written again from the final pieces, or loses that sentence.
"""

from __future__ import annotations

import re

from .color_science import family_of
from .fallback import LIFT, TEXT, explain, pieces_text, tr_lower
from .fallback import own_texts as fallback_texts
from .postprocess import clean_text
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


# Said about an outfit that has no shoes or no outer layer, or about a feeling nobody wrote down, a sentence is not true.
_PLACES = {
    "shoes": re.compile(r"(?<!\w)(?:ayakkab|sneaker|bot(?!an)(?:lar|un|la|u|a)?(?!\w)|loafer|topuklu|sandalet|çizme|makosen|babet|terlik|shoe|boots?(?!\w)|heels?(?!\w)|sandal|trainer|footwear)", re.I),
    "outer": re.compile(r"(?<!\w)(?:mont|kaban|palto|ceket|blazer|trençkot|hırka|dış giyim|coat|jacket|cardigan|trench|outerwear|puffer)", re.I),
}
_FEELING = re.compile(r"(?<!\w)(?:duygu|hisse|hissi|hisle|ruh h[aâ]l|moral|mutlu|hüz|huzur|özgüven|kaygı|öfke|heyecan|feeling|you(?:.re| are)? feel|mood|emotion|happ[iy]|sadness|confiden|anxi|cheer)", re.I)


def _absent(outfit: Outfit, req) -> list[re.Pattern]:
    have = {i.slot for i in outfit.items}
    out = [_PLACES["shoes"]] if "shoes" not in have else []
    if getattr(req, "own_only", False) and "outer" not in have:
        out.append(_PLACES["outer"])
    if getattr(req, "plain", False):
        out.append(_FEELING)
    return out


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


def _kept(text: str | None, outfit: Outfit, gone: set[str], locale: str, never: list[re.Pattern] = ()) -> str:
    """The sentences of a text that are true of the outfit."""
    def true(s: str) -> bool:
        return not any(p.search(s) for p in never) and not _false_colour(s, outfit.items) and not any(_names(n, s, locale) for n in gone)
    return " ".join(s for s in _SENTENCE.split(text or "") if true(s))


def settle(rec: Recommendation, raw: dict, req) -> Recommendation:
    """The stylist's texts, true to the final outfits."""
    t = TEXT[req.locale]
    titles, vibes = (t["plain_titles"], [t["plain_vibe"]] * 2) if req.plain else (t["titles"], t["vibes"])
    out = []
    for n, o in enumerate(rec.outfits):
        gone, second, never = _gone(raw, o), n > 0, _absent(o, req)
        told = {"title": _kept(o.title, o, set(), req.locale, never) or titles[second],
                "vibe": _kept(o.vibe, o, set(), req.locale, never) or vibes[second],
                "why_pieces": _kept(o.why_pieces, o, gone, req.locale, never) or pieces_text(req, o.items),
                "tip": _kept(o.tip, o, gone, req.locale, never) or t["tip_plain"]}
        colours = o.why_colors
        if req.plain:
            colours = _kept(colours, o, gone, req.locale, never) or explain(o, None, "calm", [], req.locale)
        elif not colours or _false_colour(colours, o.items) or any(p.search(colours) for p in never):
            palette = [p.hex for p in (rec.lift_palette if second else rec.palette)]
            colours = explain(o, n, LIFT[rec.dominant] if second else rec.dominant, palette, req.locale)
        out.append(o.model_copy(update={**told, "why_colors": colours, "why": f"{colours} {told['why_pieces']}".strip()}))
    return rec.model_copy(update={"outfits": out})


def own_texts(said: dict, items: list, n: int, others: list[str], req) -> dict:
    """The stylist's words about a combination of the user's own clothes, each kept only where it is true of it.
    `others`: names of the pieces that were in other combinations."""
    plain = fallback_texts(None, items, n, req)
    o = Outfit(title="-", vibe="", items=items, why="", tip="")
    names, never = " ".join(_low(i.name) for i in items), _absent(o, req)
    gone = {x for x in map(_noun, others) if len(x) >= 3 and x not in names}
    return {k: (_kept(clean_text(said.get(k)), o, gone if k not in ("title", "vibe") else set(), req.locale, never) or v) for k, v in plain.items()}


def after_swap(outfit: Outfit, item, index: int, texts: dict, req) -> dict:
    """The rewritten texts of a swap (or, without any, the outfit's own ones), true to the outfit with its new piece."""
    now = outfit.model_copy(update={"items": [item if k == index else i for k, i in enumerate(outfit.items)]})
    old = outfit.items[index]
    gone = {n for n in [_noun(old.name)] if old.type != item.type and len(n) >= 3 and n not in " ".join(_low(i.name) for i in now.items)}
    never = _absent(now, req)
    colours, pieces, tip = (texts.get(k) or getattr(outfit, k) for k in ("why_colors", "why_pieces", "tip"))
    if not (texts.get("why_colors") or texts.get("why_pieces")) and (texts.get("why") or not (colours or pieces)):  # one paragraph
        return texts
    if colours and _false_colour(colours, now.items):
        colours = explain(now, None, req.dominant, [p.hex for p in req.palette], req.locale)
    elif colours and any(p.search(colours) for p in never):
        colours = _kept(colours, now, gone, req.locale, never) or explain(now, None, req.dominant, [p.hex for p in req.palette], req.locale)
    pieces = _kept(pieces, now, gone, req.locale, never) or pieces_text(req, now.items)
    tip = _kept(tip, now, gone, req.locale, never) or TEXT[req.locale]["tip_plain"]
    return {"why_colors": colours, "why_pieces": pieces, "tip": tip, "why": f"{colours or ''} {pieces}".strip()[:640]}
