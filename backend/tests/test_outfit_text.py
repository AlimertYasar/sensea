"""The texts say what the outfit shows, and men never get a handbag."""
import asyncio

import pytest

from app import llm, outfit_text
from app.catalog import GARMENTS, MENSWEAR_BLOCK, WOMENS_BAGS
from app.fallback import recommend_fallback
from app.postprocess import finalize, validate_swap
from app.schemas import OutfitItem, RecommendRequest, SwapRequest


def item(slot, gtype, name, hx, colour):
    return {"slot": slot, "type": gtype, "name": name, "color_hex": hx, "color_name": colour}


CAMEL = [OutfitItem(**i) for i in (item("outer", "coat", "Kısa yün palto", "#8A7A66", "Deve tüyü"), item("top", "half_zip", "Yarım fermuarlı", "#46454F", "Arduvaz"),
                                   item("shoes", "sneakers", "Deri sneaker", "#F4F2EE", "Kırık beyaz"), item("accessory", "tie", "İpek kravat", "#5A3A30", "Koyu kahve"))]


@pytest.mark.parametrize("text,false", [
    ("Gri ve siyah tonları gerginlikle ilişkilendirilir.", True), ("Morun yumuşak tonu.", True), ("Laciverdin sakinliği.", True), ("Yeşiller öne çıkıyor.", True),
    ("Deve tüyü ve arduvaz yan yana sakin durur.", False), ("Kahverengi kravat ve beyaz sneaker.", False), ("Griyle kahve dengede.", False),
    ("Moral veren, kumaşı yumuşak, altında rahat bir kombin.", False), ("Yumuşak tonlar.", False), ("Navy and burgundy.", True), ("A soft morning look.", False)])
def test_a_text_may_only_name_colours_of_the_outfit(text, false):
    assert outfit_text._false_colour(text, CAMEL) is false


def raw_outfit(accessory=("bag", "Saplı deri çanta")):
    items = [item("outer", "coat", "Siyah uzun palto", "#101014", "Siyah"), item("top", "knit", "Gri triko", "#8A8A90", "Gri"),
             item("bottom", "shorts", "Mor şort", "#6B4FA8", "Mor"), item("shoes", "loafers", "Siyah loafer", "#101014", "Siyah"),
             item("accessory", *accessory, "#3E5F95", "Mavi")]
    one = {"title": "Mor Gece", "vibe": "Pembe bir sakinlik", "items": items, "tip": "Şortun paçasını bir kez kıvır.",
           "why_colors": "Mor, pembe ve yeşil tonları gerginlikle ilişkilendirilir.",
           "why_pieces": "Şort hareket özgürlüğü verir. Kesim rahat ve düzenli."}
    return {"emotions": {"anxious": 1.0}, "outfits": [one, {**one, "items": [dict(i) for i in items]}]}


def test_the_stylists_texts_follow_the_final_outfit(monkeypatch):
    async def answer(req, **_):
        return raw_outfit(), {}
    monkeypatch.setattr(llm, "recommend_raw", answer)
    req = RecommendRequest(text="yarın sunumum var, gerginim", fit="menswear", style="old_money", all_types=True, types_version=3, weather={"temp_c": 6, "condition": "clear"})
    rec = asyncio.run(llm.recommend_with_llm(req))
    for o in rec.outfits:
        for text in (o.title, o.vibe, o.why_colors, o.why_pieces, o.tip, o.why):
            assert text and not outfit_text._false_colour(text, o.items), text
        assert "ort" not in o.why_pieces.split()[0] and "Kesim rahat" in o.why_pieces and "Şort" not in o.tip
        assert not {i.type for i in o.items} & WOMENS_BAGS
    assert rec.outfits[0].why_colors != rec.outfits[1].why_colors


@pytest.mark.parametrize("occasion,bag", [("everyday", "messenger_bag"), ("travel", "backpack")])
def test_a_handbag_for_a_man_becomes_a_bag_men_carry(occasion, bag):
    req = RecommendRequest(text="iyiyim", fit="menswear", style="old_money", occasion=occasion, all_types=True, types_version=3)
    rec = finalize(raw_outfit(), req, source="ai", rec_id="x")
    bags = [i for o in rec.outfits for i in o.items if i.type in ("messenger_bag", "backpack")]
    assert any(i.type == bag for i in bags) and all("Saplı" not in i.name for i in bags)
    old = finalize(raw_outfit(), req.model_copy(update={"all_types": False}), source="ai", rec_id="x")  # an app that can only draw a handbag
    assert not any(i.type == "bag" for o in old.outfits for i in o.items)
    woman = finalize(raw_outfit(), req.model_copy(update={"fit": "womenswear"}), source="ai", rec_id="x")
    assert any(i.type == "bag" for o in woman.outfits for i in o.items)


def test_men_never_get_womens_pieces_from_any_style():
    for style in ("old_money", "clean", "vintage", "stockholm", "streetwear", "minimal"):
        for n in range(12):
            rec = recommend_fallback(RecommendRequest(text=f"iyiyim {n}", fit="menswear", style=style, all_types=True, types_version=3))
            assert not {i.type for o in rec.outfits for i in o.items} & MENSWEAR_BLOCK


def test_swap_bag_and_texts():
    rec = recommend_fallback(RecommendRequest(text="iyiyim", fit="menswear", style="old_money", locale="tr"))
    o = rec.outfits[0].model_copy(update={"items": CAMEL, "why_colors": "Deve tüyü ve arduvaz sakin durur.", "why_pieces": "Kravat düzenli durur. Palto sıcak tutar.",
                                         "tip": "Kravatı gevşek bağla."})
    req = SwapRequest(outfit=o, index=3, palette=rec.palette, fit="menswear", style="old_money", all_types=True, types_version=3)
    new = validate_swap(item("accessory", "bag", "Saplı deri çanta", "#5A3A30", "Koyu kahve"), req)
    assert new.type == "messenger_bag" and GARMENTS[new.type] == "accessory"
    said = outfit_text.after_swap(o, new, 3, {"why": None, "why_colors": None, "why_pieces": None, "tip": None}, req)
    assert said["why_colors"] == o.why_colors and said["why_pieces"] == "Palto sıcak tutar." and "Kravat" not in said["tip"]
