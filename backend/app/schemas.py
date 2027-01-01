from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .catalog import GARMENTS, STYLES, family

EmotionKey = Literal["happy", "excited", "calm", "confident", "tired", "sad", "anxious", "angry"]
Style = Literal["casual", "sporty", "old_money", "classic", "minimal", "streetwear", "clean", "stockholm", "downtown", "vintage",
                "starboy", "techwear", "y2k", "elegant", "coastal", "tomboy_chic", "boho_chic", "chic", "mob_wife", "frugal_chic",
                "romantic", "dark_academia"]
Fit = Literal["menswear", "womenswear", "unisex"]
Occasion = Literal["everyday", "work", "date", "sport", "night_out", "travel"]
Locale = Literal["tr", "en"]
Season = Literal["winter", "spring", "summer", "autumn"]
Condition = Literal["clear", "cloudy", "rain", "snow", "fog", "storm", "wind"]
Slot = Literal["top", "outer", "bottom", "one_piece", "shoes", "accessory"]
Tier = Literal["free", "premium", "plus"]
Warmth = Literal["light", "medium", "warm"]
Cut = Literal["slim", "regular", "relaxed"]
Coverage = Literal["covered", "balanced", "bold"]
# "covered": no strappy, sleeveless or cropped tops and nothing above the knee (the open pieces are in coverage.py)
NOT_COVERED = ["tank", "high_neck_tank", "camisole", "lace_cami", "bodysuit", "off_shoulder", "crop_tee", "mini_skirt", "ruffle_mini",
               "denim_mini", "wrap_skort", "dress", "maxi_dress", "mini_dress", "slip_dress", "jumpsuit"]

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _norm_hex(v: str) -> str:
    v = v.strip()
    if not v.startswith("#"):
        v = "#" + v
    if not HEX_RE.match(v):
        raise ValueError(f"invalid hex colour {v}")
    return v.upper()


class Weather(BaseModel):
    temp_c: float = Field(ge=-60, le=60)
    condition: Condition = "clear"


# A season instead of today's weather: the usual day the weather rules, the looks and the wardrobe then work with.
# Autumn is as cool as the jacket rule, spring stays above it, winter is coat weather, summer has no outer layer.
SEASON_DAY = {"winter": (3, "cloudy"), "spring": (17, "clear"), "summer": (29, "clear"), "autumn": (12, "cloudy")}


def _clip_to(n: int):
    """Validator that shortens text instead of failing: one long name must not block a whole request."""
    return classmethod(lambda cls, v: (str(v or "").strip()[:n]))


def _known_cut(v):
    """An unknown cut is dropped: it must never block a request."""
    return v if v in ("slim", "regular", "relaxed") else None


class WardrobeItem(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    slot: Slot
    type: str = Field(max_length=20)
    name: str
    color_hex: str
    color_name: str = ""
    warmth: Warmth = "medium"
    cut: Optional[Cut] = None  # trousers and everyday tops only (catalog.CUT_TYPES); None = not known
    days_since_worn: Optional[int] = Field(default=None, ge=0, le=3650)  # None = never worn
    wear_count: int = Field(default=0, ge=0, le=100000)

    _hex = field_validator("color_hex")(classmethod(lambda cls, v: _norm_hex(v)))
    _name = field_validator("name", mode="before")(_clip_to(60))
    _cname = field_validator("color_name", mode="before")(_clip_to(30))
    _cut = field_validator("cut", mode="before")(classmethod(lambda cls, v: _known_cut(v)))


ColorFamily = Literal["black", "white", "grey", "beige", "brown", "navy", "red", "orange", "yellow", "green", "blue", "purple", "pink"]


class Prefs(BaseModel):
    """Hard constraints (avoid_*) from the profile and soft taste learned from feedback."""
    avoid_colors: list[ColorFamily] = Field(default_factory=list, max_length=13)
    avoid_types: list[str] = Field(default_factory=list, max_length=len(GARMENTS))
    liked_colors: list[ColorFamily] = Field(default_factory=list, max_length=6)
    disliked_colors: list[ColorFamily] = Field(default_factory=list, max_length=6)
    liked_types: list[str] = Field(default_factory=list, max_length=8)
    disliked_types: list[str] = Field(default_factory=list, max_length=8)
    # "Add a coat or jacket when it's cold?" True = yes, False = never add one, None = not answered yet (= yes)
    outerwear: Optional[bool] = None

    @field_validator("avoid_types", mode="before")
    @classmethod
    def _known_types(cls, v):
        """Types this server doesn't know (a newer or older app) are ignored; "no skirts" also means no pleated skirt."""
        if not isinstance(v, list):
            return v
        known = [t for t in v if isinstance(t, str) and t in GARMENTS]
        return list(dict.fromkeys(known + sorted(family(set(known)))))


class FitPref(BaseModel):
    """Preferred cut of tops and bottoms; None = no preference."""
    top: Optional[Cut] = None
    bottom: Optional[Cut] = None

    @field_validator("top", "bottom", mode="before")
    @classmethod
    def _known_cut(cls, v):
        return v if v in ("slim", "regular", "relaxed") else None


class StyleMix(BaseModel):
    """The user's style in a request: one lead style, up to 3 to blend, and (newer apps) how much of each."""
    style: Style = "casual"
    styles: Optional[list[Style]] = Field(default=None, max_length=3)
    style_weights: Optional[dict[str, float]] = None  # 0-1 per style, from the style quiz
    fit_pref: Optional[FitPref] = None
    all_types: bool = False  # the app has a photo of every garment type, not only of the basic ones (catalog.BASIC)
    types_version: int = Field(default=1, ge=1, le=99)  # which detailed types that is: 1 the first 98, later batches: garment_types.BATCHES
    patterns: bool = False  # the app can draw patterned pieces (patterns.py)

    @field_validator("style_weights", mode="before")
    @classmethod
    def _known_weights(cls, v):
        """{style: 0..1}; unknown styles and unusable numbers are dropped, never an error."""
        if not isinstance(v, dict):
            return None
        ok = {s: min(1.0, max(0.0, float(w))) for s, w in v.items()
              if s in STYLES and isinstance(w, (int, float)) and not isinstance(w, bool) and w == w}
        return ok or None

    @property
    def style_mix(self) -> list[str]:
        """The styles to blend, in priority order (deduplicated)."""
        weights = self.style_weights or {}
        if self.styles:
            picked = list(dict.fromkeys(self.styles))
        else:
            picked = [s for s in sorted(weights, key=lambda s: -weights[s]) if weights[s] > 0][:3] or [self.style]
        return sorted(picked, key=lambda s: -weights.get(s, 0.0))  # stable: without weights the order stays


class Covered(BaseModel):
    """How much the outfit may show (coverage.py); only used for the women's section. None = the feeling decides."""
    coverage: Optional[Coverage] = None

    @field_validator("coverage", mode="before")
    @classmethod
    def _known_coverage(cls, v):
        return v if v in ("covered", "balanced", "bold") else None

    @model_validator(mode="after")
    def _covered_types(self):
        if self.coverage == "covered" and self.fit == "womenswear":
            prefs = self.prefs or Prefs()
            types = list(dict.fromkeys([*prefs.avoid_types, *NOT_COVERED, *sorted(family({"shorts"}))]))
            self.prefs = prefs.model_copy(update={"avoid_types": types})
        return self


class RecentPiece(BaseModel):
    type: str = Field(max_length=20)
    color_hex: str
    id: Optional[str] = Field(default=None, max_length=40)  # the user's own piece: two pairs of jeans are not the same outfit

    _hex = field_validator("color_hex")(classmethod(lambda cls, v: _norm_hex(v)))


class RecentOutfit(BaseModel):
    pieces: list[RecentPiece] = Field(max_length=8)
    worn_days: Optional[int] = Field(default=None, ge=0, le=3650)  # since "I wore this"; None = not worn


class Day(BaseModel):
    """What the outfit is dressed for: the weather right now, or a season (which then replaces the weather)."""
    weather: Optional[Weather] = None
    season: Optional[Season] = None  # picked by the user, or the calendar's when there is no weather

    @field_validator("season", mode="before")
    @classmethod
    def _known_season(cls, v):
        return v if v in SEASON_DAY else None

    @model_validator(mode="after")
    def _season_day(self):
        if self.season:
            temp, sky = SEASON_DAY[self.season]
            self.weather = Weather(temp_c=temp, condition=sky)
        return self


class RecommendRequest(Covered, Day, StyleMix):
    text: str = Field(default="", max_length=600)  # empty: no feeling, only with a wardrobe (`plain`)
    fit: Fit = "unisex"
    occasion: Occasion = "everyday"
    locale: Locale = "tr"
    wardrobe: Optional[list[WardrobeItem]] = Field(default=None, max_length=250)
    prefs: Optional[Prefs] = None
    anchor_ids: Optional[list[str]] = Field(default=None, max_length=2)  # wardrobe pieces that must be worn
    recent: Optional[list[RecentOutfit]] = Field(default=None, max_length=10)  # the last outfits suggested, newest first (recents.py)
    own_only: bool = False  # no suggested piece at all, only the user's own (closet.py)
    anyway: bool = False  # with own_only: wear them although they don't suit the weather or the occasion

    @field_validator("text")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def _feeling_or_wardrobe(self):
        if self.wardrobe is None:
            if not self.text:
                raise ValueError("text is empty")
            self.own_only = False
        return self

    @property
    def plain(self) -> bool:
        """No feeling was written: none is made up, and the colours come from the style alone."""
        return not self.text


class EmotionScore(BaseModel):
    key: EmotionKey
    score: float = Field(ge=0, le=1)


class Swatch(BaseModel):
    hex: str
    name: str

    _hex = field_validator("hex")(classmethod(lambda cls, v: _norm_hex(v)))


Pattern = Literal["pinstripe", "tartan", "dots", "leopard", "argyle", "breton"]


class OutfitItem(BaseModel):
    slot: Slot
    type: str
    name: str
    color_hex: str
    color_name: str
    wardrobe_id: Optional[str] = None  # set when the piece comes from the user's wardrobe
    # where the piece comes from: the user's wardrobe or a suggestion (None in answers from older servers)
    source: Optional[Literal["wardrobe", "ai"]] = None
    cut: Optional[Cut] = None  # how an owned piece fits, so the model photo is drawn that way
    pattern: Optional[Pattern] = None  # a suggested piece's pattern (patterns.py); None = plain

    _cut = field_validator("cut", mode="before")(classmethod(lambda cls, v: _known_cut(v)))
    _hex = field_validator("color_hex")(classmethod(lambda cls, v: _norm_hex(v)))


class Outfit(BaseModel):
    title: str
    vibe: str
    items: list[OutfitItem] = Field(min_length=1, max_length=7)  # one's own dress can be a whole outfit
    # "Why this outfit" in two parts: the colours (colour-emotion research) and the pieces (weather, occasion,
    # cut, comfort, colour balance). `why` = both joined, for app versions that only know one paragraph.
    why: str
    why_colors: Optional[str] = None
    why_pieces: Optional[str] = None
    tip: str


class Gap(BaseModel):
    """What an outfit of own clothes goes without: none owned, or none for this weather or occasion."""
    slot: Literal["shoes", "outer"]
    why: Literal["none", "weather", "occasion"]


class Recommendation(BaseModel):
    id: str
    source: Literal["ai", "fallback"]
    tier: Tier = "free"
    dominant: EmotionKey
    intensity: float = Field(ge=0, le=1)
    emotions: list[EmotionScore]
    mood_summary: str
    palette: list[Swatch] = Field(min_length=3, max_length=5)       # "in tune" palette
    lift_palette: list[Swatch] = Field(default_factory=list, max_length=5)
    color_notes: list[str] = Field(default_factory=list)            # research basis, shown in the app
    outfits: list[Outfit] = Field(min_length=1, max_length=2)
    uses_wardrobe: bool = False
    wellbeing_concern: bool = False
    # No feeling was written: `emotions` is empty, and `dominant` and `palette` (the outfits' colours) are there for older apps only.
    plain: bool = False
    own_only: bool = False
    gaps: list[Gap] = Field(default_factory=list)


# ---- premium: realistic render ---------------------------------------------------
class RenderRef(BaseModel):
    wardrobe_id: str = Field(max_length=40)
    image_b64: str = Field(max_length=1_500_000)  # the picture the app shows of it: a JPEG photo or a see-through PNG


class RenderRequest(BaseModel):
    outfit: Outfit
    fit: Fit = "unisex"
    dominant: EmotionKey = "calm"
    locale: Locale = "tr"
    refs: Optional[list[RenderRef]] = Field(default=None, max_length=7)
    pieces: bool = False  # also send a picture of each suggested piece (shop-style gallery)
    points: bool = False  # the person agreed to pay with a point once the plan's own images are gone
    redraw: Optional[str] = Field(default=None, max_length=40)  # the id of a broken image they reported: drawn again for free
    # after swapping one piece the app names the ones it has no picture of; every suggested piece is sent anyway
    piece_indexes: Optional[list[int]] = Field(default=None, max_length=8)


class RenderResponse(BaseModel):
    image: str  # data:image/jpeg;base64,...
    provider: str
    remaining: int
    extra: int = 0  # images earned with invites that are left
    points_left: Optional[int] = None  # None while points are off and the person has none
    image_id: Optional[str] = None  # to report a broken image with
    # one picture per outfit item (same order); None where the user's own wardrobe photo is used
    pieces: list[Optional[str]] = []


# ---- premium plus: try wardrobe pieces on a model ---------------------------------
MID_LAYER = family({"knit", "hoodie", "cardigan"}) | {"waistcoat"}
# Lists, not `family`: that would call a waistcoat a shirt and a rugby shirt a T-shirt. Twins of OVER / UNDER in the app
# (src/lib/tryon.ts); both sides are tested against mobile/tests/tryonLayers.json. Any other top takes the shirt's place.
SHIRTS = {"shirt", "camp_shirt", "denim_shirt", "linen_shirt", "flannel_shirt"}  # worn over a T-shirt, or alone
UNDER_SHIRT = {"tshirt", "oversize_tee", "crop_tee", "jersey", "tank", "longsleeve", "henley", "layered_tee",
               "camisole", "lace_cami", "bodysuit", "high_neck_tank"}


# Tops that are never tucked in, and what is by default: twins of NO_TUCK, TUCK_TOPS and tuckDefault in the app, held to the
# same file. The user's own choice always comes with the request; without one the prompt says nothing about the waist.
NO_TUCK = {"crop_tee", "bodysuit", "peplum_top", "zip_training_top"}
TUCK_TOPS = {"shirt", "denim_shirt", "linen_shirt", "blouse", "ruffle_blouse", "camisole"}
TUCK_BOTTOMS = family({"trousers", "skirt"})
Tuck = Literal["in", "out"]


def tuck_default(top: str, bottom: str) -> str:
    return "in" if top in TUCK_TOPS and bottom in TUCK_BOTTOMS else "out"


def tryon_layer(slot: str, type_: str) -> str:
    """Where a piece sits on the model, so a sweater goes over a T-shirt instead of replacing it. Twin of `layerOf` in
    the app (src/lib/tryon.ts)."""
    if type_ in MID_LAYER:
        return "mid"
    if type_ in SHIRTS:
        return "shirt"
    return "base" if slot == "top" else slot


class TryOnPiece(BaseModel):
    id: str = Field(max_length=40)
    slot: Slot
    type: str = Field(max_length=40)
    color_hex: str
    image_b64: str = Field(min_length=100, max_length=700_000)  # the user's own photo, not the product shot
    cut: Optional[Cut] = None  # what the user says about the fit; a photo of folded clothes doesn't show it
    worn_open: bool = False  # a shirt hanging open over a T-shirt; buttoned otherwise
    tuck: Optional[Tuck] = None  # set by TryOnRequest on the top seen at the waist, never by the app

    _cut = field_validator("cut", mode="before")(classmethod(lambda cls, v: _known_cut(v)))
    _hex = field_validator("color_hex")(classmethod(lambda cls, v: _norm_hex(v)))


def waist_top(pieces: list[TryOnPiece]) -> int | None:
    """The top (by index) that can be tucked in or left out: the one whose hem is seen at the waist. Twin of `waistTop` in the
    app. None with a dress, without trousers or a skirt, under a sweater, or for a top that is never tucked in."""
    at = {tryon_layer(p.slot, p.type): n for n, p in enumerate(pieces)}
    if "bottom" not in at or {"mid", "one_piece"} & set(at):
        return None
    shirt = at.get("shirt")
    top = shirt if shirt is not None and not pieces[shirt].worn_open else at.get("base")
    return top if top is not None and pieces[top].type not in NO_TUCK else None


class TryOnRequest(BaseModel):
    pieces: list[TryOnPiece] = Field(min_length=1, max_length=6)  # everything the model should wear, one per layer
    fit: Fit = "unisex"
    locale: Locale = "tr"
    early: bool = False  # the app can show a first drawing while it is being corrected (TryOnResponse.fixing)
    tuck: Optional[Tuck] = None  # the top inside or outside the trousers; older apps don't send it
    points: bool = False  # as in RenderRequest
    redraw: Optional[str] = Field(default=None, max_length=40)

    # an unknown choice, or one that doesn't apply to these pieces, is dropped without an error
    _tuck = field_validator("tuck", mode="before")(classmethod(lambda cls, v: v if v in ("in", "out") else None))

    @model_validator(mode="after")
    def _tuck_on_its_piece(self):
        top = waist_top(self.pieces)
        for n, p in enumerate(self.pieces):
            p.tuck = self.tuck if n == top else None
        self.tuck = self.tuck if top is not None else None
        return self

    @model_validator(mode="after")
    def _one_per_layer(self):
        layers = [tryon_layer(p.slot, p.type) for p in self.pieces]
        if len(set(layers)) != len(layers) or ("one_piece" in layers and {"base", "shirt", "bottom"} & set(layers)):
            raise ValueError("one piece per layer")
        if "shirt" in layers and any(x == "base" and p.type not in UNDER_SHIRT for x, p in zip(layers, self.pieces)):
            raise ValueError("a shirt can't go over this top")
        if any(p.worn_open and (x != "shirt" or "base" not in layers or "mid" in layers) for x, p in zip(layers, self.pieces)):
            raise ValueError("only a shirt over a T-shirt, with no sweater, is worn open")
        return self


class TryOnVerdict(BaseModel):
    id: str
    verdict: Optional[Literal["ok", "minor", "wrong"]] = None  # None: the result could not be compared
    note: Optional[str] = None  # what differs from the user's photo, in their language


class TryOnResponse(BaseModel):
    image: str
    provider: str
    pieces: list[TryOnVerdict] = []
    remaining: int  # try-ons left this month
    fixing: Optional[str] = None  # a fault was found and it is being drawn again: ask /v1/wardrobe/tryon/fixed with this
    points_left: Optional[int] = None
    image_id: Optional[str] = None


class TryOnFixedRequest(BaseModel):
    fixing: str = Field(min_length=16, max_length=64)


# ---- premium plus: wardrobe tagging -----------------------------------------------
class TagRequest(BaseModel):
    image_b64: str = Field(min_length=100, max_length=700_000)
    locale: Locale = "tr"
    remove_bg: bool = True  # False skips background removal (e.g. if a client already has a cutout)
    all_types: bool = False  # see StyleMix.all_types
    types_version: int = Field(default=1, ge=1, le=99)
    product: bool = True  # also turn the photo into a shop product shot (Plus, own monthly limit)


class ProductRequest(BaseModel):
    """Product shot alone: "try again", or an older wardrobe piece. The tag comes from the app."""
    image_b64: str = Field(min_length=100, max_length=700_000)
    type: str = Field(max_length=40)
    color_hex: str
    color_name: str = Field(default="", max_length=40)
    details: Optional[str] = Field(default=None, max_length=200)
    again: bool = False  # "try again" on a shot the user didn't like: start with the stronger model
    points: bool = False  # the person agreed to a point for three studio photos
    colour_chosen: bool = False  # picked by hand in the app: never replaced by a new reading of the photo

    _hex = field_validator("color_hex")(classmethod(lambda cls, v: _norm_hex(v)))


class ProductResponse(BaseModel):
    product_image: Optional[str] = None  # JPEG/PNG data URI, white or transparent background
    product_failed: bool = False
    remaining: int = 0
    credits: int = 0  # bought pack shots left
    today: Optional[int] = None  # attempts left today
    studio_left: int = 0  # photos that came with points or as a present
    points_left: Optional[int] = None


class CreditsResponse(BaseModel):
    added: int = 0  # shots credited by this call (new store purchases)
    credits: int = 0
    remaining: int = 0  # this month's Plus shots left


class CutoutRequest(BaseModel):
    image_b64: str = Field(min_length=100, max_length=700_000)
    shot: bool = False  # a saved product shot that may still have its white backdrop (not the user's own photo)
    color_hex: Optional[str] = None
    slot: Optional[Slot] = None

    _hex = field_validator("color_hex")(classmethod(lambda cls, v: _norm_hex(v) if v else None))


class CutoutResponse(BaseModel):
    cutout: Optional[str] = None
    cutout_failed: bool = False
    already_clear: bool = False  # nothing to do, nothing counted
    remaining: int = 0


class TagResponse(BaseModel):
    slot: Slot
    type: str
    name: str
    color_hex: str
    color_name: str
    warmth: Warmth = "medium"
    cut: Optional[Cut] = None  # Claude's guess from the photo; None = can't tell, or a type without a cut
    needs_review: bool = False
    cutout: Optional[str] = None  # data:image/png;base64 with the background removed (when available)
    cutout_failed: bool = False  # background removal was asked for but no model gave a clean cutout
    details: Optional[str] = None  # English: pattern, logo, notable details (feeds the product shot prompt)
    product_image: Optional[str] = None  # shop product shot of the piece (cutout is set to it as well)
    product_failed: bool = False  # a product shot was tried but no model passed the check
    product_limit: bool = False  # this month's product shots and bought credits are used up (tagging still worked)
    product_daily_limit: bool = False  # today's product shot attempts are used up
    product_remaining: Optional[int] = None
    product_credits: Optional[int] = None  # bought pack shots left (used after the monthly ones)

    _hex = field_validator("color_hex")(classmethod(lambda cls, v: _norm_hex(v)))


class MeResponse(BaseModel):
    tier: Tier
    daily_left: Optional[int]
    renders_left: int  # with the extra ones
    extra_images: int = 0  # earned with invites; used after the plan's own
    tags_left: int
    products_left: int = 0
    product_credits: int = 0
    tryons_left: int = 0
    # with points (points.py). `points_on`: the new plans apply
    points_on: bool = False
    points: int = 0
    studio_left: int = 0  # studio photos that came with points or as a present; used after the month's
    outfits_left: Optional[int] = None  # of the free plan's month
    outfits_limit: Optional[int] = None
    pieces: Optional[int] = None  # in the wardrobe, and how many the plan takes; more than that stay usable
    pieces_limit: Optional[int] = None
    # for the panel in Profile; earlier app versions don't know these
    daily_limit: Optional[int] = None
    renders_limit: Optional[int] = None  # of the plan itself: `renders_left` can be higher
    products_limit: Optional[int] = None
    renews_at: Optional[int] = None  # when the plan renews or ends (seconds); neither when the date isn't certain
    ends_at: Optional[int] = None
    invite_offer: Optional[bool] = None  # an invite sent now brings both sides images


# ---- swap a single piece ------------------------------------------------------------
class SwapRequest(Covered, Day, StyleMix):
    outfit: Outfit
    index: int = Field(ge=0, le=6)
    dominant: EmotionKey = "calm"
    palette: list[Swatch] = Field(min_length=1, max_length=5)
    fit: Fit = "unisex"
    occasion: Occasion = "everyday"
    locale: Locale = "tr"
    prefs: Optional[Prefs] = None
    wardrobe: Optional[list[WardrobeItem]] = Field(default=None, max_length=250)
    seed: int = 0  # changes on every tap so repeated swaps give different pieces
    plain: bool = False  # an outfit without a feeling
    own_only: bool = False  # only the user's own pieces

    @model_validator(mode="after")
    def _no_feeling(self):
        if self.plain:
            self.dominant, self.palette = "calm", []
        return self


class SwapResponse(BaseModel):
    item: OutfitItem
    # the outfit's explanation and tip rewritten for the new piece (None: keep the old ones)
    why: Optional[str] = None
    why_colors: Optional[str] = None
    why_pieces: Optional[str] = None
    tip: Optional[str] = None
