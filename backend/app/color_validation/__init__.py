"""Deterministic colour validation and correction for outfits (runs after the model, in postprocess.finalize).

Generation (color_science palettes + the model) stays separate from validation: this package only judges
and minimally corrects what was generated. See docs/research/color-validation-spec.md.
"""

from .correction import NEUTRALS, correct, recolor, with_items
from .harmony import delta_e, hue_distance, info, oklch
from .models import CorrectionResult, Issue, ValidationResult
from .validator import ACCENT_CLOSE, MAX_TONES, UNCOUNTED, accents, neutral_dominant, tones, validate

__all__ = ["ACCENT_CLOSE", "MAX_TONES", "NEUTRALS", "UNCOUNTED", "CorrectionResult", "Issue", "ValidationResult", "accents", "correct",
           "delta_e", "hue_distance", "info", "neutral_dominant", "oklch", "recolor", "tones", "validate", "with_items"]
