"""The type read from a wardrobe photo: a long-sleeved half-zip sweater came back as a sleeveless "sweater_vest"."""
import asyncio

import pytest

import app.llm as llm
from app.catalog import BASIC, GARMENTS, garments_for
from tests.test_cutout import _photo_b64


def _tag(monkeypatch, *answers, level=3):
    """Tags a photo with these answers from the model, one per call; returns the result and the calls."""
    calls, left = [], list(answers)

    async def answer(**kw):
        calls.append(kw)
        a = left.pop(0)
        if isinstance(a, Exception):
            raise a
        return {"is_garment": True, "name": "Triko kazak", "color_hex": "#1F2A44", "color_name": "Lacivert", "patterned": True,
                "warmth": "warm", "cut": "regular", **a}, None

    monkeypatch.setattr(llm, "call_tool", answer)
    return asyncio.run(llm.tag_with_llm(_photo_b64(), "tr", level)), calls


def test_what_is_seen_is_asked_before_the_type_and_the_types_are_explained():
    for level in (0, 1, 3):
        schema = llm._tag_tool(level)["input_schema"]
        order = list(schema["properties"])
        assert order.index("name") < order.index("sleeves") < order.index("type")
        kind = schema["properties"]["type"]
        assert kind["enum"] == list(garments_for(level))
        told = [n.split(" = ")[0] for n in kind["description"].split(". ", 1)[1].split("; ")]
        assert told and set(told) <= set(kind["enum"])
    assert "sweater_vest = knitted vest WITHOUT sleeves" in kind["description"] and "half_zip = sweater" in kind["description"]
    assert "description" not in llm.TAG_TOOL["input_schema"]["properties"]["type"]  # the shared tool is not changed


def test_the_lists_only_name_known_types():
    assert (set(llm.TYPE_NOTES) | llm._NO_SLEEVES | llm._SLEEVED) <= set(GARMENTS)


def test_a_vest_with_long_sleeves_is_read_again(monkeypatch):
    res, calls = _tag(monkeypatch, {"type": "sweater_vest", "sleeves": "long"}, {"type": "half_zip", "sleeves": "long"})
    assert res.type == "half_zip" and res.cut == "regular" and len(calls) == 2
    assert "sweater_vest was answered before" in calls[1]["content"][1]["text"]


@pytest.mark.parametrize("second", [{"type": "sweater_vest", "sleeves": "long"}, RuntimeError("busy"), {"is_garment": False}])
def test_still_wrong_or_no_second_answer_falls_back_to_the_basic_type(monkeypatch, second):
    res, calls = _tag(monkeypatch, {"type": "sweater_vest", "sleeves": "long"}, second)
    assert res.type == "knit" and len(calls) == 2


def test_a_real_vest_over_a_shirt_stays_when_the_second_look_says_so(monkeypatch):
    res, _ = _tag(monkeypatch, {"type": "sweater_vest", "sleeves": "long"}, {"type": "sweater_vest", "sleeves": "none"})
    assert res.type == "sweater_vest"


@pytest.mark.parametrize("gtype,seen", [("sweater_vest", "none"), ("half_zip", "long"), ("half_zip", "unclear"), ("knit", "short"),
                                        ("blouse", "none"), ("shirt", "none"), ("jeans", "unclear"), ("knit", None)])
def test_no_second_call_when_nothing_clashes(monkeypatch, gtype, seen):
    res, calls = _tag(monkeypatch, {"type": gtype, "sleeves": seen})
    assert res.type == gtype and len(calls) == 1


def test_an_older_app_still_gets_basic_types_only(monkeypatch):
    res, calls = _tag(monkeypatch, {"type": "knit", "sleeves": "long"}, level=0)
    assert res.type == "knit" and calls[0]["tool"]["input_schema"]["properties"]["type"]["enum"] == list(BASIC)
