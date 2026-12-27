"""The outfits suggested lately: new ones don't repeat them, and the coloured piece changes from day to day.

The app sends the last ten as garment types and colours only. "The same outfit" is the same top and bottom (or the same
dress with the same shoes); colours of neutral pieces may well come back.
"""

from __future__ import annotations

from .schemas import OutfitItem


def main_pieces(types_by_slot: dict[str, str]) -> tuple[str, ...] | None:
    if dress := types_by_slot.get("one_piece"):
        return (dress, types_by_slot.get("shoes", ""))
    if "top" in types_by_slot and "bottom" in types_by_slot:
        return (types_by_slot["top"], types_by_slot["bottom"])
    return None


def _by_slot(types: list[str]) -> dict[str, str]:
    from .catalog import GARMENTS

    return {GARMENTS[t]: t for t in types if t in GARMENTS and GARMENTS[t] != "accessory"}


def worn(req) -> set[tuple[str, ...]]:
    """What the last outfits were made of."""
    found = (main_pieces(_by_slot([p.type for p in o.pieces])) for o in req.recent or [])
    return {f for f in found if f}


def repeats(items: list[OutfitItem], req) -> bool:
    return main_pieces({i.slot: i.type for i in items if i.slot != "accessory"}) in worn(req)


def is_repeat(types: list[str], lately: set[tuple[str, ...]]) -> bool:
    return main_pieces(_by_slot(types)) in lately


def colours(req) -> list[str]:
    """Colours of the last outfits, newest first (one entry per outfit and colour)."""
    return [c for o in req.recent or [] for c in dict.fromkeys(p.color_hex for p in o.pieces)]


def prompt_line(req) -> str:
    if not req.recent:
        return ""
    rows = [" + ".join(f"{p.type} {p.color_hex}" for p in o.pieces) for o in req.recent]
    return ("Suggested lately, newest first. Don't repeat any of them: use another top and bottom (or dress) together, and give the "
            "coloured piece another colour of the palette than the newest ones had.\n" + "\n".join(f"- {r}" for r in rows))
