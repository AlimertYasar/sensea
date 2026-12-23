"""Discover's ranking and filters: plain functions over plain dicts, no database and no clock of their own.

A share here is {"id", "user_id", "created", "emotion", "styles", "occasion", "fit", "temp", "condition",
"likes", "saves", "wears", ...}; temp and condition are None when the outfit was made without the weather.
"""

from __future__ import annotations

from collections.abc import Iterable

NEAR_C = 5  # "suits today's weather": at most this many degrees apart
SKY = {"rain": "wet", "storm": "wet", "snow": "snow"}  # everything else is dry
FILTERS = ("weather", "occasions", "styles", "emotions", "fit")  # the order in which to suggest letting go of them


def sky(condition: str | None) -> str:
    return SKY.get(condition or "", "dry")


def season(month: int) -> str:
    return ("winter", "spring", "summer", "autumn")[month % 12 // 3]


def matches(s: dict, f: dict, skip: str | None = None) -> bool:
    """Does the share pass every filter that is set? `skip` leaves one out (see `relax`)."""
    if skip != "emotions" and f.get("emotions") and s["emotion"] not in f["emotions"]:
        return False
    if skip != "styles" and f.get("styles") and not set(f["styles"]) & set(s["styles"]):
        return False
    if skip != "occasions" and f.get("occasions") and s["occasion"] not in f["occasions"]:
        return False
    if skip != "fit" and f.get("fit") in ("womenswear", "menswear") and s["fit"] not in (f["fit"], "unisex"):
        return False
    w = f.get("weather")
    if skip != "weather" and w:
        if s.get("temp") is None or abs(s["temp"] - w["temp_c"]) > NEAR_C or sky(s.get("condition")) != sky(w["condition"]):
            return False
    return True


def score(s: dict, now: float, weights: dict[str, float] | None = None, less: Iterable[str] = ()) -> float:
    """New and liked first. A save says more than a like and "I'll wear this" more than a save; both fade with age.

    `weights` (0-1 per style, the viewer's own) lifts a card by at most 35%; `less` = the styles of the shares the viewer
    asked to see less of (one entry per share), each lowers that style by 15%, never below half.
    """
    age_h = max(0.0, now - s["created"]) / 3600
    base = (1 + s["likes"] + 2 * s["saves"] + 3 * s["wears"]) / (age_h + 12) ** 1.2
    styles = s["styles"] or ["casual"]
    taste = 1 + 0.35 * max((weights or {}).get(x, 0.0) for x in styles)
    less = list(less)
    fewer = max(0.5, 0.85 ** max(less.count(x) for x in styles)) if less else 1.0
    return base * taste * fewer


def spread(shares: list[dict], gap: int = 2) -> list[dict]:
    """Same order, but nobody's cards sit next to each other (the feed has two columns, so two places are kept free)
    as long as someone else's card can go in between."""
    left, out = list(shares), []
    while left:
        for g in range(gap, -1, -1):
            recent = {s["user_id"] for s in out[-g:]} if g else set()
            k = next((i for i, s in enumerate(left) if s["user_id"] not in recent), None)
            if k is not None:
                out.append(left.pop(k))
                break
    return out


def rank(shares: list[dict], f: dict, now: float, weights: dict[str, float] | None = None, less: Iterable[str] = ()) -> list[dict]:
    less = list(less)
    found = [s for s in shares if matches(s, f)]
    found.sort(key=lambda s: (-score(s, now, weights, less), s["id"]))
    return spread(found)


def relax(shares: list[dict], f: dict) -> list[dict]:
    """Nothing matches: which single filter could go, and how many cards that would bring."""
    out = []
    for name in FILTERS:
        if f.get(name):
            n = sum(matches(s, f, skip=name) for s in shares)
            if n:
                out.append({"drop": name, "n": n})
    return out
