"""A suggested piece is the same garment in the pieces view (the app's photo of its type) and in the realistic photo."""
import re

import pytest

from app.catalog import GARMENTS
from app.fallback import WARDROBE
from app.garment_looks import LOOKS, look, promises_kept, sleeves, true_name
from app.garment_types import MORE
from app.postprocess import shown
from app.schemas import OutfitItem, RecommendRequest


def piece(slot, gtype, name, **kw):
    return OutfitItem(slot=slot, type=gtype, name=name, color_hex="#46454F", color_name="Arduvaz", **kw)


def test_every_type_says_what_its_photo_shows():
    assert set(LOOKS) == set(GARMENTS)
    assert not any("green" in words for words in LOOKS.values())  # the shooting colour


@pytest.mark.parametrize("gtype,name,want", [
    ("knit_polo", "Kısa kollu örme polo", "Triko polo"), ("polo", "Uzun kollu polo", None), ("knit", "İnce balıkçı yaka kazak", None),
    ("coat", "Kısa yün palto", None), ("watch", "Çelik kol saati", None), ("steel_watch", "Deri kordonlu saat", None), ("half_zip", "Yarım fermuarlı ince örme", "Yarım fermuarlı ince örme"), ("tshirt", "Kısa kollu tişört", "Kısa kollu tişört")])
def test_a_name_never_promises_what_the_photo_does_not_show(gtype, name, want):
    got = true_name(gtype, name, "tr")
    assert promises_kept(gtype, got) and (got == want if want else got != name)
    req = RecommendRequest(text="iyiyim", all_types=True, types_version=3)
    assert shown([piece(GARMENTS[gtype], gtype, name)], req)[0].name == got
    assert shown([piece(GARMENTS[gtype], gtype, name, wardrobe_id="w1")], req)[0].name == name  # their own words stay


def test_the_catalogue_keeps_its_promises():
    names = [(p[0], n) for places in WARDROBE.values() for pieces in places.values() for p in pieces for n in p[1:3]]
    names += [(t, n) for t, spec in MORE.items() for n in spec[2:4]]
    assert not [x for x in names if not promises_kept(*x)]
    assert look("knit") and look("something_new") == "something new"


@pytest.mark.parametrize("gtype", [t for t, slot in GARMENTS.items() if slot in ("top", "outer", "one_piece")])
def test_every_piece_says_its_sleeves(gtype):
    words, arms = look(gtype), sleeves(gtype)
    said = {"long": r"long[- ]sleeve|long (\w+ )?sleeves", "short": r"short[- ]sleeve|short (\w+ )?sleeves|elbow-length", "none": r"sleeveless|thin straps"}
    assert re.search(said[arms], words), words
    if arms != "long" and gtype != "layered_tee":
        assert not re.search(said["long"], words), words
