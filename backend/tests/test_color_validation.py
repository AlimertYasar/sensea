"""Deterministic colour validation and correction (app/color_validation)."""

import os

os.environ.pop("ANTHROPIC_API_KEY", None)

import pytest  # noqa: E402

from app.color_science import color_distance, family_of, in_tune_palette, lift_palette, name_fits, name_for  # noqa: E402
from app.color_validation import accents, correct, hue_distance, info, neutral_dominant, validate  # noqa: E402
from app.postprocess import finalize  # noqa: E402
from app.schemas import Outfit, OutfitItem, RecommendRequest  # noqa: E402

BLACK, WHITE, NAVY, BROWN, CAMEL, CHARCOAL = "#111111", "#F4F2EE", "#1F2A44", "#6B4A34", "#C19A6B", "#333333"
V_GREEN, V_PINK, V_BLUE, V_ORANGE, V_YELLOW = "#2ECC40", "#FF4FA3", "#3A6FD8", "#E8742C", "#F2C230"


def item(slot, hx, gtype=None, name=None, color_name=None, wid=None):
    gtype = gtype or {"top": "knit", "bottom": "trousers", "shoes": "sneakers", "outer": "jacket", "accessory": "bag"}[slot]
    return OutfitItem(slot=slot, type=gtype, name=name or gtype, color_hex=hx,
                      color_name=color_name or name_for(hx, "tr"), wardrobe_id=wid)


def look(*items):
    return Outfit(title="A", vibe="v", why="Renkler sakin.", tip="Kolları kıvır.", items=list(items))


def palette(emo, lift=False):
    f = lift_palette if lift else in_tune_palette
    return [s.hex for s in f([(emo, 1.0)], "tr")]


def codes(items, pal=(), **kw):
    return validate(list(items), list(pal), check_emotion=bool(pal), **kw).codes()


# ------------------------------------------------------------------ classic neutral pairs
@pytest.mark.parametrize("a,b", [(BLACK, WHITE), (WHITE, BROWN), (NAVY, WHITE), (CAMEL, BLACK)])
def test_classic_neutral_pairs_pass(a, b):
    assert codes([item("top", a), item("bottom", b), item("shoes", a)]) == []
    assert info(a).neutral and info(b).neutral


def test_denim_cream_grey_beige_are_neutral():
    for hx in ("#4A6A8F", "#EFE6D2", "#9A9AA0", "#D8C7A8"):
        assert info(hx).neutral, hx


def test_monochromatic_outfit_passes():
    assert codes([item("top", "#3A6FD8"), item("bottom", "#1E4BA8"), item("accessory", "#7FA4EE")]) == []


def test_analogous_vivid_pair_passes():
    assert codes([item("top", V_ORANGE), item("bottom", NAVY), item("accessory", V_YELLOW)]) == []
    assert hue_distance(350, 10) == 20  # circular, not plain subtraction


def test_balanced_complementary_pair_passes():
    soft_teal = "#00A0A0"  # vivid but low chroma: balances a strong red
    assert info(soft_teal).vivid and info(soft_teal).C < 0.15
    assert hue_distance(info("#C8323C").h, info(soft_teal).h) >= 150
    assert codes([item("top", "#C8323C"), item("bottom", WHITE), item("accessory", soft_teal)]) == []
    # a muted complement of blue (terracotta, camel) reads as a warm neutral: navy/blue + camel is a classic
    assert info("#B9714A").neutral


def test_vivid_green_and_vivid_pink_clash():
    assert "vivid_clash" in codes([item("top", V_GREEN), item("bottom", V_PINK), item("shoes", WHITE)])


def test_three_vivid_colours_flagged():
    assert "too_many_vivid" in codes([item("top", V_GREEN), item("bottom", V_BLUE), item("accessory", "#E0301E"),
                                      item("shoes", WHITE)])


def test_same_vivid_colour_twice_counts_once():
    assert validate([item("top", V_BLUE), item("accessory", V_BLUE)], [], check_emotion=False).vivid_count == 1


# ------------------------------------------------------------------ dark tones
@pytest.mark.parametrize("a,b", [(BLACK, CHARCOAL), (NAVY, BLACK)])
def test_similar_dark_major_pieces_clash(a, b):
    assert "dark_clash" in codes([item("top", a), item("bottom", b), item("shoes", WHITE)])


def test_dark_tones_that_are_the_same_or_on_shoes_are_fine():
    assert codes([item("top", BLACK), item("bottom", BLACK), item("shoes", WHITE)]) == []  # tonal on purpose
    assert codes([item("top", WHITE), item("bottom", CHARCOAL), item("shoes", BLACK)]) == []  # shoes aren't major
    assert codes([item("top", "#464A53"), item("bottom", "#23272F")]) == []  # slate over near-black: separated enough


# ------------------------------------------------------------------ emotion colour
def test_emotion_colour_required():
    pal = palette("happy")
    assert "emotion_missing" in codes([item("top", WHITE), item("bottom", NAVY), item("shoes", WHITE)], pal)
    assert codes([item("top", pal[0]), item("bottom", NAVY), item("shoes", WHITE)], pal) == []


@pytest.mark.parametrize("emo", ["sad", "anxious", "tired"])
def test_neutral_led_palettes_accept_all_neutral_outfits(emo):
    pal = palette(emo)
    assert neutral_dominant(pal)
    assert codes([item("top", "#9A9AA0"), item("bottom", BLACK), item("shoes", WHITE)], pal) == []


def test_neutral_dominance_comes_from_the_palette_not_the_emotion_name():
    assert not neutral_dominant(palette("happy"))
    assert not neutral_dominant(palette("sad", lift=True))  # the sad lift palette leads with a warm yellow
    assert not neutral_dominant(palette("angry"))


def test_correction_adds_the_emotion_colour_to_one_piece():
    pal = palette("excited")
    o = look(item("top", WHITE), item("bottom", NAVY), item("shoes", WHITE), item("accessory", "#9A9AA0"))
    fixed, res = correct(o, pal, locale="tr")
    assert res.before.codes() == ["emotion_missing"] and res.ok and len(res.changed) == 1
    assert any(color_distance(i.color_hex, a) < 80 for i in fixed.items for a in accents(pal))
    assert [i.type for i in fixed.items] == [i.type for i in o.items]


# ------------------------------------------------------------------ correction
def test_correction_changes_the_fewest_pieces_and_keeps_the_accent():
    pal = palette("confident")  # blue accent first
    o = look(item("top", pal[0]), item("bottom", V_GREEN), item("shoes", WHITE), item("accessory", V_ORANGE))
    fixed, res = correct(o, pal, locale="tr")
    assert res.ok and res.corrected
    assert fixed.items[0].color_hex == pal[0]  # the mood colour stays
    assert len(res.changed) <= 2 and 0 not in res.changed


def test_valid_outfit_is_left_alone():
    pal = palette("calm")
    o = look(item("top", pal[0]), item("bottom", WHITE), item("shoes", BROWN))
    fixed, res = correct(o, pal, locale="tr")
    assert fixed == o and not res.corrected


def test_correction_never_uses_an_avoided_colour():
    pal = palette("happy")
    avoid = {"yellow", "orange", "pink", "beige"}
    o = look(item("top", V_GREEN), item("bottom", V_PINK), item("shoes", WHITE))
    fixed, res = correct(o, pal, avoid, locale="tr")
    for n in res.changed:
        assert family_of(fixed.items[n].color_hex) not in avoid
    assert "vivid_clash" not in res.after.codes()


def test_names_follow_the_new_colour():
    pal = palette("calm")
    o = look(item("top", V_PINK, name="Pembe triko", color_name="Pembe"), item("bottom", V_GREEN), item("shoes", WHITE))
    o.why = "Pembe triko enerjini yansıtıyor."
    fixed, res = correct(o, pal, locale="tr")
    for n in res.changed:
        it = fixed.items[n]
        assert it.color_name == name_for(it.color_hex, "tr")
        assert name_fits(it.name, it.color_hex)
        assert it.type == o.items[n].type
    if 0 in res.changed:
        assert fixed.items[0].name == "Triko" and "Pembe" not in fixed.why


def test_mismatched_colour_name_is_renamed_without_recolouring():
    pal = palette("calm")
    o = look(item("top", pal[0], color_name="Turuncu"), item("bottom", WHITE), item("shoes", BROWN))
    fixed, res = correct(o, pal, locale="tr")
    assert fixed.items[0].color_hex == pal[0] and fixed.items[0].color_name == name_for(pal[0], "tr")


def test_failed_correction_keeps_the_outfit_and_own_clothes():
    pal = palette("calm")
    o = look(item("top", V_GREEN, wid="a"), item("bottom", V_PINK, wid="b"), item("shoes", WHITE, wid="c"))
    fixed, res = correct(o, pal, locale="tr")
    assert not res.ok and fixed.items == o.items  # real wardrobe pieces are never recoloured
    assert res.used_fallback


def test_safe_fallback_resolves_a_hopeless_suggested_outfit():
    pal = palette("excited")
    o = look(item("top", V_GREEN), item("bottom", V_PINK), item("outer", V_BLUE), item("shoes", "#7B4FC9"),
             item("accessory", "#E0301E"))
    fixed, res = correct(o, pal, locale="tr")
    assert len(fixed.items) == 5 and res.after.vivid_count <= 2
    assert res.after.emotion_ok


# ------------------------------------------------------------------ pipeline
def _raw(items):
    return {"emotions": {"excited": 1}, "intensity": 0.7, "mood_summary": "ok", "outfits": [
        {"title": "A", "vibe": "v", "why": "w", "tip": "t",
         "items": [{"slot": s, "type": t, "name": t, "color_hex": c, "color_name": "x"} for t, s, c in items]}]}


def test_weather_and_colour_fixes_do_not_undo_each_other():
    req = RecommendRequest(text="heyecanlıyım", locale="tr", weather={"temp_c": -2, "condition": "snow"})
    raw = _raw([("tshirt", "top", V_GREEN), ("jeans", "bottom", V_PINK), ("sandals", "shoes", WHITE)])
    d = {}
    o = finalize(raw, req, source="ai", rec_id="x", diagnostics=d).outfits[0]
    types = [i.type for i in o.items]
    assert types[0] in {"coat", "puffer"} and types[-1] == "boots"
    assert d["color"][0].ok and d["weather"] == [[]]


def test_well_formed_outfit_keeps_the_mood_colour_on_a_quiet_base():
    pal = palette("excited")
    raw = _raw([("tshirt", "top", pal[0]), ("jeans", "bottom", "#4A6A8F"), ("sneakers", "shoes", "#F4F2EE")])
    req = RecommendRequest(text="heyecanlıyım", locale="tr")
    o = finalize(raw, req, source="ai", rec_id="x").outfits[0]
    from app.color_validation.validator import carries_emotion
    assert carries_emotion(o.items[0].color_hex, pal) and info(o.items[0].color_hex).C < info(pal[0]).C and all(info(i.color_hex).neutral for i in o.items[1:])


def test_existing_colour_distance_is_unchanged():
    assert round(color_distance("#000000", "#FFFFFF"), 1) == 764.8


def test_labelled_colour_eval_cases_all_agree():
    from evals.color_eval import run
    s = run()["summary"]
    assert s["validator agrees with labels %"] == 100.0
    assert s["colour: correction success %"] == 100.0 and s["colour: unnecessary corrections %"] == 0.0
