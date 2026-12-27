"""Which pieces are worn together: learned from the outfits people wear (style_looks and seen_outfits, about 1,500).

`match` says how usual two garment types are together in a style. `settle` runs inside postprocess.finalize after the
weather, wardrobe and preference rules: a suggested piece nobody wears with the others in that style gives way to the one
most often worn with them. The user's own clothes never change. `starts` gives the built-in engine a whole worn outfit to
begin from, instead of pieces picked one by one.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations

from . import coverage, patterns, recents, taste
from .catalog import GARMENTS, MENSWEAR_BLOCK, WOMENS_CUT
from .garment_types import basic, family
from .schemas import OutfitItem
from .seen_outfits import SEEN
from .style_looks import LOOKS, season

CORE = ("top", "one_piece", "bottom", "outer", "shoes")
FREE = {"necklace", "earrings", "bracelet", "ring", "watch", "sunglasses", "eyeglasses"}  # go with anything
USUAL = 0.35  # below this two pieces are not worn together
SEEN_ENOUGH = 8  # a type noted in fewer outfits than this (men's sandals) says nothing about what it goes with
# which of two pieces that don't suit each other changes first: the smaller one
THIN_SHOES = family({"heels"}) | {"ballet_flats", "mules"}  # not the first idea on a cold day
CHANGE = {"accessory": 0, "shoes": 1, "outer": 2, "bottom": 3, "top": 4, "one_piece": 5}


def _outfits():
    """(style, section, types) of every outfit noted."""
    for style, by in LOOKS.items():
        for section, looks in by.items():
            for _, types in looks:
                yield style, section, types
    for style, by in SEEN.items():
        for section, looks in by.items():
            for look in looks:
                yield style, section, tuple(t for t, _ in look)


_PAIRS: Counter = Counter()  # (scope, pair) -> how many outfits
_TIMES: Counter = Counter()  # (section, basic type) -> how many outfits
for _style, _section, _types in _outfits():
    _TIMES.update({(_section, basic(_t)) for _t in _types})
    for _a, _b in combinations(sorted(set(_types)), 2):
        _pair, _rough = (_a, _b), tuple(sorted((basic(_a), basic(_b))))
        _PAIRS.update([(_style, _section, _pair), (_section, _pair)])
        if _rough != _pair:
            _PAIRS.update([(_style, _section, _rough), (_section, _rough)])


def section_of(req) -> str:
    return "womenswear" if req.fit == "womenswear" else "menswear"


def match(a: str, b: str, styles: list[str], section: str) -> float:
    """0 (never seen together) to 1 (a usual pair in this style). A detailed type also counts what its basic type is worn with."""
    if a in FREE or b in FREE:
        return 1.0
    pair, rough = tuple(sorted((a, b))), tuple(sorted((basic(a), basic(b))))
    here = max((_PAIRS[s, section, pair] for s in styles), default=0)
    like = max((_PAIRS[s, section, rough] for s in styles), default=0)
    unknown = USUAL if min(_TIMES[section, rough[0]], _TIMES[section, rough[1]]) < SEEN_ENOUGH else 0.0
    return max(unknown, min(1.0, 0.6 + 0.1 * here) if here else 0.0, min(0.7, 0.35 + 0.05 * _PAIRS[section, pair]) if _PAIRS[section, pair] else 0.0,
               min(0.6, 0.3 + 0.05 * like) if like else 0.0, min(0.3, 0.05 * _PAIRS[section, rough]))


def together(gtype: str, others: list[str], styles: list[str], section: str) -> float:
    """How well a piece goes with the rest: its weakest pair counts most."""
    scores = [match(gtype, o, styles, section) for o in others if o not in FREE and GARMENTS[o] != GARMENTS[gtype]]
    return 0.7 * min(scores) + 0.3 * sum(scores) / len(scores) if scores else 1.0


def _clashes(items: list[OutfitItem], styles: list[str], section: str) -> list[tuple[float, int, int]]:
    """Pairs of pieces nobody wears together, worst first. An accessory only has to go with one of the big pieces."""
    big = [n for n, i in enumerate(items) if i.slot in CORE]
    out = [(m, a, b) for a, b in combinations(big, 2) if (m := match(items[a].type, items[b].type, styles, section)) < USUAL]
    for n, i in enumerate(items):
        if i.slot == "accessory" and big:
            m, k = max((match(i.type, items[k].type, styles, section), k) for k in big)
            if m < USUAL:
                out.append((m, n, k))
    return sorted(out)


def options(items: list[OutfitItem], n: int, req, barred: set[str] = frozenset(), used: set[str] = frozenset()) -> list[tuple]:
    """Pieces of the user's styles that could take the place of items[n] today, the ones worn with the others first."""
    from .fallback import WARDROBE, _allowed  # imported late: it imports the engine that imports us
    from .wardrobe_first import type_ok

    it, styles, section, banned = items[n], req.style_mix, section_of(req), taste.avoided(req) | barred
    others = [i.type for k, i in enumerate(items) if k != n]
    pool = [p for s in styles for p in WARDROBE[s].get(it.slot, []) if p[0] not in banned and p[0] not in others and _allowed(p, req)
            and type_ok(p[0], req) and not (section != "womenswear" and p[0] in MENSWEAR_BLOCK)]
    if any(i.type in patterns.BUILT_IN or i.pattern for k, i in enumerate(items) if k != n):
        pool = [p for p in pool if p[0] not in patterns.BUILT_IN]
    pool = taste.prefer_cut(pool, it.slot, req)
    return sorted(pool, key=lambda p: 0.1 * (p[0] in used) - together(p[0], others, styles, section))


def retyped(it: OutfitItem, piece: tuple, req) -> OutfitItem:
    return it.model_copy(update={"type": piece[0], "name": piece[2 if req.locale == "tr" else 1], "cut": None, "pattern": None})


def renew(items: list[OutfitItem], req, dominant: str, used: set[str] = frozenset()) -> list[OutfitItem]:
    """An outfit suggested lately changes its top (or dress), else its bottom or shoes, for one worn with the rest."""
    if not recents.repeats(items, req):
        return items
    for slot in ("top", "one_piece", "bottom", "shoes"):
        for n, it in enumerate(items):
            if it.slot != slot or it.wardrobe_id:
                continue
            others = [i.type for k, i in enumerate(items) if k != n]
            for p in options(items, n, req, coverage.barred(others, req, dominant), used):
                new = [*items[:n], retyped(it, p, req), *items[n + 1:]]
                if together(p[0], others, req.style_mix, section_of(req)) >= USUAL and not recents.repeats(new, req):
                    return new
    return items


def open_up(items: list[OutfitItem], req, dominant: str, used: set[str] = frozenset()) -> list[OutfitItem]:
    """"Bold" with nothing open about it: the top, else the bottom or the dress, becomes a piece that is."""
    if not coverage.wants_open(items, req):
        return items
    for slot in ("top", "bottom", "one_piece"):
        for n, it in enumerate(items):
            if it.slot != slot or it.wardrobe_id:
                continue
            others = [i.type for k, i in enumerate(items) if k != n]
            for p in options(items, n, req, used=used):
                if p[0] in coverage.BARE and together(p[0], others, req.style_mix, section_of(req)) >= USUAL:
                    return [*items[:n], retyped(it, p, req), *items[n + 1:]]
    return items


def womens(items: list[OutfitItem], req, dominant: str, used: set[str] = frozenset()) -> list[OutfitItem]:
    """In the women's section an outfit has at least one piece of women's cut (own clothes count), unless the style is a
    masculine one: the suggested piece that suits the rest best takes the place of one anybody wears."""
    from .fallback import WARDROBE, _allowed
    from .wardrobe_first import type_ok

    if req.fit != "womenswear" or req.occasion == "sport" or req.style_mix[0] == "tomboy_chic" or any(i.type in WOMENS_CUT for i in items):
        return items
    cold, section, styles = bool(req.weather and req.weather.temp_c <= 10), section_of(req), req.style_mix
    banned = taste.avoided(req) | (set(req.prefs.disliked_types) if req.prefs else set())
    best, clashes = None, len(_clashes(items, styles, section))
    # the user's styles first, then any style, and at last a piece that is only seldom worn with the rest
    for own_style, least in ((True, USUAL), (False, USUAL), (False, 0.0)):
        for n, it in enumerate(items):
            if it.wardrobe_id or it.slot not in CORE and it.slot != "shoes":
                continue
            others = [i.type for k, i in enumerate(items) if k != n]
            barred = banned | coverage.barred(others, req, dominant)
            pool = options(items, n, req, barred, used) if own_style else [
                p for s in WARDROBE for p in WARDROBE[s].get(it.slot, []) if p[0] not in barred and _allowed(p, req) and type_ok(p[0], req)]
            for p in pool:
                if p[0] not in WOMENS_CUT or cold and (p[0] in THIN_SHOES or it.slot == "bottom" and p[0] not in ("leggings", "flared_jeans")):
                    continue
                turn = sum(map(ord, p[0] + req.text)) % 7 / 25  # not always the same piece
                score = together(p[0], others, styles, section) + turn - 0.3 * (p[0] in used)
                new = [*items[:n], retyped(it, p, req), *items[n + 1:]]
                goes = together(p[0], others, styles, section) >= least and (not least or len(_clashes(new, styles, section)) <= clashes)
                if goes and (best is None or score > best[0]) and not recents.repeats(new, req):
                    best = (score, new)
        if best:
            return best[1]
    return items


def settle(items: list[OutfitItem], req, used: set[str] = frozenset(), dominant: str = "calm") -> list[OutfitItem]:
    """Suggested pieces that don't go with the rest become the piece of that place people do wear with it.

    `used`: types of the other outfit, taken only when nothing else goes as well.
    """
    items, styles, section = list(items), req.style_mix, section_of(req)
    tried: set[int] = set()
    for _ in range(3):
        clash = next(((a, b) for _, a, b in _clashes(items, styles, section) if not {a, b} <= tried), None)
        if clash is None:
            break
        for n in sorted(clash, key=lambda k: CHANGE[items[k].slot]):
            it = items[n]
            if n in tried or it.wardrobe_id:
                continue
            tried.add(n)
            others = [i.type for k, i in enumerate(items) if k != n]
            pool = options(items, n, req, coverage.barred(others, req, dominant), used)
            if not pool:
                continue
            best = pool[0]
            if together(best[0], others, styles, section) <= together(it.type, others, styles, section) + 0.05:
                continue
            items[n] = retyped(it, best, req)
            break
    return items


def starts(req, style: str) -> list[dict[str, list[str]]]:
    """Worn outfits of a style that suit the day, as types by place."""
    from .wardrobe_first import type_ok

    section, now = section_of(req), season(req.weather, req.season)
    banned = taste.avoided(req) | (set(req.prefs.disliked_types) if req.prefs else set()) | (MENSWEAR_BLOCK if req.fit != "womenswear" else set())
    looks = [types for when, types in LOOKS.get(style, {}).get(section, []) if when == now]
    looks += [tuple(t for t, _ in look) for look in SEEN.get(style, {}).get(section, [])]
    out = []
    for types in looks:
        if any(t in banned or not type_ok(t, req) for t in types):
            continue
        by: dict[str, list[str]] = {}
        for t in types:
            by.setdefault(GARMENTS[t], []).append(t)
        if ("one_piece" in by or {"top", "bottom"} <= set(by)) and "shoes" in by:
            out.append(by)
    return out


def swap_line(req, allowed) -> list[str]:
    """For a replaced piece: the types of its place most often worn with what stays."""
    others = [i.type for n, i in enumerate(req.outfit.items) if n != req.index]
    score = {t: together(t, others, req.style_mix, section_of(req)) for t in allowed}
    best = sorted((t for t in score if score[t] >= USUAL), key=lambda t: -score[t])[:6]
    return [f"Usually worn with the other pieces in this style: {', '.join(best)}."] if best else []
