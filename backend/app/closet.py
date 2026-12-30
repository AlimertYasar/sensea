"""Outfits made of the user's own clothes only, with or without a feeling.

`warning` says before anything is counted why no outfit can be made: a half of it is missing, or the pieces don't suit the
weather or the occasion. `looks` lists the good combinations, best first; the stylist (or, without permission for AI, the
code) picks from those, so a suggested piece can never get in. The usual rules decide what is good: what is worn together,
at most three colours, coverage, the last outfits. Clothes are never recoloured.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Iterable
from itertools import product

from . import coverage, outfit_pairs, style_colors, taste, weather_rules
from .catalog import GARMENTS, family
from .color_science import color_distance
from .color_validation import MAX_TONES, delta_e, tones, validate
from .garment_types import basic
from .schemas import OutfitItem, WardrobeItem
from .wardrobe_first import HARMONY, OCCASION_BLOCK, _cut_cost, owned_item, piece_fits, recency_penalty, type_ok

SHOWN = 8  # how many outfits the stylist chooses from
CHECKED = 80  # good combinations looked at closely; a big wardrobe has thousands
COOL_C = 17  # an own jacket is added up to here even when the weather doesn't ask for one
SPORTY = family({"hoodie", "joggers"}) | {"jersey", "track_jacket", "athletic_shorts", "jersey_shorts", "zip_training_top", "windbreaker", "cap"}
LONG_TOPS = family({"hoodie", "knit", "longsleeve"}) - {"sweater_vest"}  # too much on a hot day, whatever the label says
EVENING = {"date", "night_out"}
# said where the stylist left a text empty
COLOURS = {"tr": "Renkler birbirini tamamlıyor; kombin en fazla üç renkte tutuldu.",
           "en": "The colours go well together, and the outfit stays within three of them."}
TIP = {"tr": "Aksesuarları sade tut; bütün görünüm toparlanır.", "en": "Keep the accessories simple so the look holds together."}
ORDER = {"outer": 0, "top": 1, "one_piece": 1, "bottom": 2, "shoes": 3, "accessory": 4}


class Look:
    """One outfit: its pieces, whether every rule holds, and its cost (lower is better)."""

    def __init__(self, pieces: list[WardrobeItem], items: list[OutfitItem], good: bool, cost: float):
        self.pieces, self.items, self.good, self.cost = pieces, items, good, cost

    @property
    def main(self) -> tuple[str, ...]:
        return main_ids(self.items)


def main_ids(items: Iterable) -> tuple[str, ...]:
    """What makes it the same outfit: its top and bottom, or the dress."""
    return tuple(sorted(i.wardrobe_id for i in items if i.slot in ("top", "bottom", "one_piece") and i.wardrobe_id))


def _anchors(req) -> set[str]:
    return set(getattr(req, "anchor_ids", None) or [])


def _by_slot(req) -> dict[str, list[WardrobeItem]]:
    """The wardrobe by place; a place somebody chose a piece for holds that piece alone."""
    out: dict[str, list[WardrobeItem]] = {s: [] for s in ORDER}
    for w in req.wardrobe or []:
        out[w.slot].append(w)
    chosen = [w for w in req.wardrobe or [] if w.id in _anchors(req)]
    for w in chosen:
        out[w.slot] = [w]
    if any(w.slot == "one_piece" for w in chosen):
        out["top"], out["bottom"] = [], []
    elif any(w.slot in ("top", "bottom") for w in chosen):
        out["one_piece"] = []
    return out


def _fits(w: WardrobeItem, req) -> bool:
    core = w.slot in ("top", "bottom", "one_piece")
    return w.id in _anchors(req) or (core and req.anyway) or piece_fits(w, req)


def _why_unfit(pieces: list[WardrobeItem], req) -> str:
    """"occasion", "thin" or "warm": what keeps every piece of this place out of the outfit."""
    if all(w.type in OCCASION_BLOCK.get(req.occasion, set()) for w in pieces) or not req.weather:
        return "occasion"
    return "thin" if req.weather.temp_c < 20 else "warm"


def warning(req) -> dict | None:
    """Why the wardrobe alone can't make an outfit (None: it can)."""
    own = _by_slot(req)
    halves = own["top"] and own["bottom"]
    if not halves and not own["one_piece"]:
        return {"code": "WARDROBE_MISSING", "missing": [s for s in ("top", "bottom") if not own[s]]}
    fit = {s: [w for w in own[s] if _fits(w, req)] for s in ("top", "bottom", "one_piece")}
    if (fit["top"] and fit["bottom"]) or fit["one_piece"]:
        return None
    slot = next(s for s in ("bottom", "top") if not fit[s]) if halves else "one_piece"
    return {"code": "WARDROBE_UNFIT", "slot": slot, "why": _why_unfit(own[slot], req)}


def _lately(req) -> dict[tuple[str, ...], float]:
    """Outfits of the last ones suggested -> how fresh they still are: the one not worn for the longest time costs least."""
    seen: dict[tuple[str, ...], tuple] = {}
    for n, o in enumerate(req.recent or []):  # newest first
        key = tuple(sorted(p.id for p in o.pieces if p.id and GARMENTS.get(p.type) in ("top", "bottom", "one_piece")))
        if key:
            worn = min((d for d in (o.worn_days, seen[key][1] if key in seen else None) if d is not None), default=None)
            seen[key] = (seen[key][0] if key in seen else n, worn)
    # not worn comes before worn, then the longest ago first; the steps are larger than anything else that counts
    order = sorted(seen, key=lambda k: (seen[k][1] is not None, -(seen[k][1] or 0), -seen[k][0]))
    return {k: 1000 + 400 * n for n, k in enumerate(order)}


def _harmony(items: list[OutfitItem]) -> int:
    """How many colour rules an outfit of own clothes breaks."""
    issues = [i for i in validate(items, [], check_emotion=False).issues if i.code in HARMONY]
    return len(issues) + max(0, len(tones(items)) - MAX_TONES) + (style_colors.crowded(items) and not issues)


def _way_gap(items: list[OutfitItem], ways: list) -> float:
    """How far the outfit is from the nearest colour way of its style."""
    return min(sum(delta_e(w.of(i.slot), i.color_hex) for i in items) for w in ways) / len(items)


def _day_cost(w: WardrobeItem, req) -> float:
    """What suits the day best among what is allowed: warm on a cold day, light on a hot one, no sportswear at night."""
    cost, temp = 0.0, req.weather.temp_c if req.weather else None
    if temp is not None:
        if temp <= weather_rules.JACKET_C:
            cost += {"light": 60, "medium": 15, "warm": 0}[w.warmth]
        elif temp >= 22:
            cost += {"light": 0, "medium": 40, "warm": 120}[w.warmth] + 120 * (w.type in LONG_TOPS)
    if req.occasion in EVENING and w.type in SPORTY:
        cost += 400
    if req.occasion == "sport" and w.type not in SPORTY and w.slot != "accessory":
        cost += 200 if w.type in weather_rules.OPEN_SHOES else 80 if w.type in style_colors.DENIM_TYPES else 40
    p = req.prefs
    if p:
        cost += 700 * (w.type in p.avoid_types) + 40 * (w.type in p.disliked_types) - 25 * (w.type in p.liked_types)
    return cost + recency_penalty(w)


def _style_cost(w: WardrobeItem, req) -> float:
    from .fallback import WARDROBE  # imported late: it imports the modules that import us

    known = {basic(p[0]) for s in req.style_mix for p in WARDROBE[s].get(w.slot, [])}
    return 0.0 if basic(w.type) in known else 30.0


def _feeling_cost(items: list[OutfitItem], palette: list[str]) -> float:
    """With a feeling, clothes near its colours come first; without one there is no palette and nothing to add."""
    return min((color_distance(i.color_hex, p) for i in items for p in palette[:3]), default=0.0) * 0.5


def _best_extra(slot: str, own: list[WardrobeItem], items: list[OutfitItem], req, need: bool) -> WardrobeItem | None:
    """The shoes, outer layer or accessory that goes best. Without `need` only one that breaks no rule."""
    styles, section, others = req.style_mix, outfit_pairs.section_of(req), [i.type for i in items]
    was, best = _harmony(items), None
    lately = Counter(p.id for o in (req.recent or [])[:6] for p in o.pieces if p.id)  # the same watch and shoes take turns too
    for w in own:
        it = owned_item(w)
        worse = _harmony([*items, it]) - was
        goes = outfit_pairs.together(it.type, others, styles, section)
        chosen = w.id in _anchors(req)
        if not need and not chosen and (worse > 0 or goes < outfit_pairs.USUAL):
            continue
        cost = _day_cost(w, req) * 0.5 + 25 * min(3, lately[w.id]) + 200 * max(0, worse) - 120 * goes - 10000 * chosen
        if best is None or cost < best[0]:
            best = (cost, w)
    return best and best[1]


def outer_needed(req) -> bool:
    return bool(weather_rules.needed_outer(req.weather, req.prefs))


def _outers(own: list[WardrobeItem], req) -> list[WardrobeItem]:
    """Own outer layers for today. In the cold a jacket that is a little thin is still better than none."""
    if not own or req.weather and req.weather.temp_c >= weather_rules.HOT_C:
        return [w for w in own if w.id in _anchors(req)]
    if not weather_rules.wants_outerwear(req.prefs) and not any(w.id in _anchors(req) for w in own):
        return []
    fit = [w for w in own if _fits(w, req)]
    if req.weather and req.weather.temp_c > weather_rules.JACKET_C:  # a winter coat is not for a mild day
        return [w for w in fit if w.id in _anchors(req) or w.warmth != "warm" and w.type not in weather_rules.HEAVY_OUTER]
    return fit or [w for w in own if outer_needed(req) and w.type not in OCCASION_BLOCK.get(req.occasion, set())]


def gaps(req) -> list[dict]:
    """What the outfits go without: shoes, and in the cold an outer layer. "none" = they own none, else why none fits."""
    own, out = _by_slot(req), []
    if not any(_fits(w, req) for w in own["shoes"]):
        why = "none" if not own["shoes"] else "occasion" if _why_unfit(own["shoes"], req) == "occasion" else "weather"
        out.append({"slot": "shoes", "why": why})
    if outer_needed(req) and not any(_fits(w, req) for w in own["outer"]):
        why = "none" if not own["outer"] else "occasion" if _why_unfit(own["outer"], req) == "occasion" else "weather"
        out.append({"slot": "outer", "why": why})
    return out


def _dressed(core: tuple[WardrobeItem, ...], own: dict[str, list[WardrobeItem]], req) -> list[WardrobeItem]:
    """The top and bottom (or dress) with the user's own shoes, outer layer and one accessory that go with them."""
    pieces, items = list(core), [owned_item(w) for w in core]

    def add(slot: str, need: bool) -> None:
        if own[slot] and (w := _best_extra(slot, own[slot], items, req, need)):
            pieces.append(w)
            items.append(owned_item(w))

    add("shoes", True)
    temp = req.weather.temp_c if req.weather else None
    cool = temp is not None and (temp <= COOL_C or req.weather.condition in ("rain", "wind", "storm"))
    if cool or any(w.id in _anchors(req) for w in own["outer"]):
        add("outer", outer_needed(req))
    add("accessory", False)
    return pieces


def _accessory_ok(w: WardrobeItem, req) -> bool:
    warm = w.warmth == "warm" or basic(w.type) in ("scarf", "beanie")
    if warm and req.weather and req.weather.temp_c > 14:
        return False
    return type_ok(w.type, req) and w.type not in taste.avoided(req) or w.id in _anchors(req)


def looks(req, palette: list[str] = (), dominant: str = "calm", like: Iterable[str] = ()) -> list[Look]:
    """Outfits from the user's own clothes, best first; [] when `warning` has something to say.

    Every one that isn't `good` breaks a rule: it is only there when no good one is, and then alone. `like`: pieces the
    stylist chose for this feeling, taken when they are as good.
    """
    own = _by_slot(req)
    ready = {s: [w for w in own[s] if _fits(w, req)] for s in ("top", "bottom", "one_piece", "shoes")}
    ready["outer"] = _outers(own["outer"], req)
    ready["accessory"] = [w for w in own["accessory"] if _accessory_ok(w, req)]
    styles, section, like = req.style_mix, outfit_pairs.section_of(req), set(like)
    lately, room = _lately(req), coverage.limit(req, dominant) if req.fit == "womenswear" else 9
    alone = {w.id: _day_cost(w, req) + _style_cost(w, req) - 80 * (w.id in like) for w in req.wardrobe or []}
    salt = "|".join(".".join(k) for k in lately)

    rough = []
    for core in [*product(ready["top"], ready["bottom"]), *((d,) for d in ready["one_piece"])]:
        goes = outfit_pairs.match(core[0].type, core[1].type, styles, section) if len(core) == 2 and all(w.type in GARMENTS for w in core) else 0.8
        key = tuple(sorted(w.id for w in core))
        broken = (goes < outfit_pairs.USUAL) + max(0, coverage.shows([w.type for w in core], req) - room)
        cost = sum(alone[w.id] for w in core) / len(core) - 100 * goes + lately.get(key, 0)
        cost += 0.4 * sum(_cut_cost(w, [owned_item(x) for x in core], req) for w in core if w.cut)
        cost += int(hashlib.sha256(f"{salt}{key}".encode()).hexdigest()[:4], 16) / 0xFFFF * 25  # equals take turns
        rough.append((broken, cost, core))
    rough.sort(key=lambda r: (r[0] > 0, r[1]))

    ways = [w for s in styles for w in style_colors.ways_of(s, req.fit)]
    found: list[Look] = []
    poor: list[Look] = []
    for broken, cost, core in rough:
        if len(found) >= CHECKED or broken and (found or len(poor) >= CHECKED):
            break
        core_items = [owned_item(w) for w in core]
        faults = broken + _harmony(core_items)
        if faults and found:
            continue
        cost += 150 * _way_gap(core_items, ways) + _feeling_cost(core_items, palette)
        pieces = _dressed(core, ready, req)
        items = sorted((owned_item(w) for w in pieces), key=lambda i: ORDER[i.slot])
        faults += _harmony(items) if not faults else 0
        good = not faults and not any(w.type in taste.avoided(req) and w.id not in _anchors(req) for w in core)
        (found if good else poor).append(Look(pieces, items, good, cost + 500 * faults))
    if not found:
        return sorted(poor, key=lambda x: x.cost)[:1]
    # the best one, then the ones that differ most from those already there
    out = [found.pop(found.index(min(found, key=lambda x: x.cost)))]
    while found and len(out) < SHOWN:
        def shared(x: Look) -> float:
            return sum(70 for o in out for i in x.main if i in o.main) / len(out) + 60 * bool(set(x.main) & set(out[0].main))
        out.append(found.pop(found.index(min(found, key=lambda x: x.cost + shared(x)))))
    return out
