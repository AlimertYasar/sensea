"""New outfits don't repeat the last ones."""

import pytest

from app import recents
from app.catalog import GARMENTS
from app.color_validation.shades import SHADES
from app.fallback import recommend_fallback
from app.llm import _user_prompt
from app.postprocess import finalize
from app.schemas import RecommendRequest


def req(recent=None, **kw):
    kw = {"text": "mutluyum", "locale": "en", "fit": "womenswear", "style": "casual", "all_types": True, "types_version": 2,
          "weather": {"temp_c": 18, "condition": "clear"}, **kw}
    return RecommendRequest(**{"styles": [kw["style"]], "recent": recent, **kw})


def sent(outfits):
    """The way the app sends them."""
    return [{"pieces": [{"type": i.type, "color_hex": i.color_hex} for i in o.items]} for o in outfits]


def main(o):
    return recents.main_pieces({i.slot: i.type for i in o.items if i.slot != "accessory"})


@pytest.mark.parametrize("style,fit", [("casual", "womenswear"), ("old_money", "menswear"), ("minimal", "womenswear"), ("streetwear", "menswear")])
def test_ten_outfits_in_a_row_with_the_same_words_differ(style, fit):
    last, seen = [], []
    for _ in range(5):
        rec = recommend_fallback(req(sent(last[:10]), style=style, fit=fit))
        for o in rec.outfits:
            assert main(o) not in [main(x) for x in last[:10]], (style, main(o))
        last = [*rec.outfits, *last]
        seen += [i.color_hex for i in rec.outfits[0].items if i.color_hex in SHADES][:1]
    assert len(set(seen)) >= 3, seen  # the coloured piece changes too


def test_a_repeat_from_the_model_changes():
    pieces = ("shirt", "jeans", "loafers")
    raw = {"emotions": {"happy": 1.0}, "outfits": [{"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [
        {"slot": GARMENTS[t], "type": t, "name": t, "color_hex": "#F6F5F1", "color_name": "white"} for t in pieces]}]}
    r = req([{"pieces": [{"type": t, "color_hex": "#F6F5F1"} for t in pieces]}])
    out = finalize(raw, r, source="ai", rec_id="x").outfits[0]
    assert main(out) and main(out) != ("shirt", "jeans")
    assert main(finalize(raw, req(), source="ai", rec_id="x").outfits[0]) == ("shirt", "jeans")


def test_the_prompt_lists_them_and_older_apps_send_none():
    assert "Suggested lately" not in _user_prompt(req())
    assert "- shirt #FFFFFF" in _user_prompt(req([{"pieces": [{"type": "shirt", "color_hex": "#ffffff"}]}]))


def test_unknown_types_are_harmless():
    assert recents.worn(req([{"pieces": [{"type": "spacesuit", "color_hex": "#FFFFFF"}]}, {"pieces": []}])) == set()
