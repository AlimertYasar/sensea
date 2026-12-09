# Colour harmony research behind Sensea's outfit colour validation

Sensea is an emotion-driven styling product. Colours come from the mood palette (`backend/app/color_science.py`,
based on Jonauskaite et al. 2020, Wilms & Oberfeld 2018, Valdez & Mehrabian 1994). This document covers the
second, separate question: once an outfit is generated, do its colours work *together*? The validator built for
this (`backend/app/color_validation/`) judges harmony without overriding the emotional palette.

Each section separates four things:

- **Finding:** what the paper reports.
- **Product decision:** a choice Sensea makes; the papers do not prescribe it.
- **Heuristic:** an engineering rule of thumb with a tuned threshold.
- **Future:** open research directions, not implemented.

---

## 1. Gray et al. (2014): moderate matching

Gray, K. et al. (2014). *The Science of Style: In Fashion, Colors Should Match Only Moderately.* PLOS ONE 9(7):
e102772. https://doi.org/10.1371/journal.pone.0102772

**Finding.** People rated outfits whose colours matched only moderately as more attractive than outfits that
matched completely or not at all. Preference followed an inverted U over colour similarity. Both "everything the
same" and "nothing related" scored lower.

**How Sensea uses it**
- **Heuristic:** two vivid colours must be related (same hue family, analogous, or a complementary pair with one
  soft side). Unrelated strong contrasts are flagged.
- **Product decision:** neutrals (black, white, cream, grey, navy, beige, camel, brown, denim) are free. This
  lets an outfit hold one or two accents with calm surroundings, which is controlled contrast rather than uniformity.
- **Heuristic:** two near-identical dark tones (black with charcoal, navy with black) are flagged. They read as
  an accidental mismatch, not as an intentional tonal look. Exactly repeated tones are fine.

**Limitation.** The study does not establish a universal maximum of two vivid colours. Sensea's two-vivid
limit is a product decision for a calm, wearable look. The study also used a specific stimulus set and population.

## 2. Perrett & Sprengelmeyer (2021): skin tone and colour choice

Perrett, D. I. & Sprengelmeyer, R. (2021). *Clothing Aesthetics: Consistent Colour Choices to Match Fair and
Tanned Skin Tones.* i-Perception 12(6). https://doi.org/10.1177/20416695211053361

**Finding.** Participants chose clothing colours that consistently differed by the wearer's skin tone (fair vs.
tanned). Colour preference in clothing depends partly on the wearer, not only on the garments.

**How Sensea uses it**
- **Future:** personal colour compatibility (skin tone, hair, eyes) is a possible future feature. It would need
  explicit consent and would be kept separate from the emotion palette engine.
- **Product decision:** nothing in the current validator depends on skin tone.

**Limitation.** The study population and stimuli don't justify universal rules for all users or skin tones.

## 3. Li et al. (2025): computational harmony evaluation

*Establishing colour harmony evaluation and recommendation model for clothing colour matching based on machine
learning and deep learning.* Fashion and Textiles (2025). https://doi.org/10.1186/s40691-025-00433-y

**Finding.** Clothing colour harmony can be evaluated computationally from structured colour features, with
models trained on human harmony ratings.

**How Sensea uses it**
- **Product decision:** generation (palette + model) and validation (this package) are separate steps.
- **Heuristic:** structured features in a perceptual space (OKLab / OKLCH: lightness, chroma, hue angle,
  circular hue distance, ΔE).
- **Product decision:** the first validator is deterministic and rule-based, so results are explainable, testable and
  free (no extra model calls).

**Limitation.** We do not assume the paper provides a ready-made library or model. Nothing from it is copied,
and none of its trained weights are used.

---

## What the research does *not* prove

The papers support the *direction* of the rules: moderate coordination, controlled contrast, and harmony that can
be computed. They do not experimentally validate Sensea's exact thresholds (hue angles, chroma cut-offs, the
two-vivid limit, the dark-tone window). Those thresholds are heuristics, tuned on Sensea's own palettes and the
labelled cases in `backend/evals/color_cases.jsonl`. They should be revisited with user feedback (likes,
dislikes, "worn").

## Future research opportunities

- A user study: harmony and liking ratings for corrected vs. uncorrected outfits.
- Learning thresholds from in-app feedback (anonymous, aggregated).
- Personal colour compatibility (Perrett & Sprengelmeyer 2021), opt-in.
- A learned harmony score (in the spirit of Li et al. 2025) as a second opinion next to the rules.
