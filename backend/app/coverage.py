"""How much an outfit shows (neckline, shoulders, length), for the women's section.

The user picks "covered", "balanced" or "bold"; without a choice the feeling and the occasion decide: covered and soft on a
low day, a little more on a confident evening. `BARE` pieces count towards a limit per outfit, so a strappy top is not
worn with a mini skirt unless they asked for bold. "covered" also rules out sleeveless and above-knee pieces altogether:
the request turns those into avoided types (schemas), so every path that suggests a piece already respects them.
The user's own clothes are never replaced, but they count.
"""

from __future__ import annotations

from .catalog import GARMENTS
from .schemas import OutfitItem

NECK = {"camisole", "lace_cami", "bodysuit", "off_shoulder", "crop_tee", "slip_dress"}
LEGS = {"mini_skirt", "ruffle_mini", "denim_mini", "wrap_skort", "mini_dress", "denim_shorts", "athletic_shorts", "jersey_shorts"}
BARE = NECK | LEGS
LOW = {"tired", "sad", "anxious"}
SURE = {"confident", "excited"}
EVENING = {"date", "night_out"}
MILD_C = 18  # "bold" adds an open piece from here up

PROMPT = {
    "covered": "Coverage: covered. Tops with sleeves and a modest neckline, hems below the knee, nothing sheer or clinging.",
    "balanced": "Coverage: balanced. At most ONE open piece per outfit (neckline or shoulders, or legs, never both); the rest is covered.",
    "bold": "Coverage: bold. One open piece per outfit when the weather and occasion allow it (an open neckline, bare shoulders or a "
            "short hem), at most two; elegant, never vulgar.",
    None: "Coverage: let the feeling decide. Tired, sad or anxious: covered and soft. Confident or excited on a date or a night out: a "
          "more open neckline or a shorter hem is welcome. Otherwise at most ONE open piece per outfit (neckline or legs, never both).",
}


def _applies(req) -> bool:
    return req.fit == "womenswear"


def limit(req, dominant: str) -> int:
    """How many open pieces one outfit may have."""
    level = req.coverage
    if level == "covered":
        return 0
    if level == "bold":
        return 1 if req.occasion == "work" else 2
    if req.occasion == "work":
        return 0
    if level == "balanced" or req.weather and req.weather.temp_c >= 26:
        return 1
    if req.occasion in EVENING:
        return 2 if dominant in SURE else 1
    return 0 if dominant in LOW else 1


def _bare(types, req) -> int:
    counted = NECK if req.occasion == "sport" and req.coverage != "covered" else BARE  # shorts are what sport is done in
    return sum(t in counted for t in types)


def shows(types, req) -> int:
    """How many open pieces these are, by the same count as the limit."""
    return _bare(types, req) if _applies(req) else 0


def barred(others: list[str], req, dominant: str) -> set[str]:
    """Types that would show too much beside these pieces."""
    if not _applies(req):
        return set()
    if _bare(others, req) < limit(req, dominant):
        return set()
    return NECK if req.occasion == "sport" and req.coverage != "covered" else BARE


def excess(items: list[OutfitItem], req, dominant: str) -> set[str]:
    """Open types of the outfit that have to go: suggested ones only, the lower half first."""
    if not _applies(req):
        return set()
    over = _bare([i.type for i in items], req) - limit(req, dominant)
    free = sorted((i for i in items if not i.wardrobe_id and i.type in barred([i.type], req, dominant) | BARE), key=lambda i: i.slot != "bottom")
    return {i.type for i in free[:over]} if over > 0 else set()


def wants_open(items: list[OutfitItem], req) -> bool:
    """They asked for bold, the day allows it, and nothing about the outfit is."""
    return bool(_applies(req) and req.coverage == "bold" and req.occasion not in ("work", "sport")
                and (not req.weather or req.weather.temp_c >= MILD_C) and not any(i.type in BARE for i in items))


def prompt_line(req) -> str:
    return PROMPT[req.coverage] if _applies(req) else ""


assert BARE <= set(GARMENTS)
