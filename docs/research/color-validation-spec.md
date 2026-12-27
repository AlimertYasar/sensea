# Colour validation and correction: technical specification

Code: `backend/app/color_validation/` (`harmony.py`, `validator.py`, `correction.py`, `models.py`, `metrics.py`).
Research background: `color-harmony-research.md`.

## Pipeline position

```
emotion palette (color_science.py, unchanged)
→ Claude outfit generation (llm.py) or the offline engine (fallback.py)
→ existing repair (postprocess._repair_outfit: types, slots, avoided colours/types, colour names)
→ weather rules (weather_rules.apply, inside _repair_outfit)
→ anchored wardrobe pieces put back (finalize)
→ colour validation and correction (color_validation.correct, per outfit, against that outfit's palette)
→ final check of colour + weather (logged; the outfit is never dropped)
→ API response (unchanged shape)
```

Colour runs after weather because weather can *add* pieces (coat, boots). Colour correction only changes
colours, never garment types, so it cannot undo a weather fix. Weather replacements keep the replaced piece's
colour, so they do not create new colour problems. Outfit 1 is checked against the "in tune" palette and outfit
2 against the "lift" palette.

## Colour model

- `color_science.color_distance()` (weighted RGB, "redmean") is **unchanged**. It is used only for the
  emotion-colour check, with the threshold the eval already uses for "on palette" (`CLOSE = 80`).
- New perceptual features use **OKLab / OKLCH**: lightness L (0–1), chroma C, hue h (degrees).
  ΔE is Euclidean distance in OKLab. Hue distance is circular (350° and 10° are 20° apart).

## Classification

| Class | Rule (OKLCH) |
|---|---|
| Neutral | C < 0.045 (black, white, greys); or warm earth tones (h 35–95°, C < 0.115: cream, beige, camel, brown); or denim (h 225–275°, C < 0.11, L 0.35–0.68); or navy (L < 0.40, h 210–275°) |
| Vivid | not neutral and C ≥ 0.10 |
| Muted | everything else (dusty rose, sage, olive): free, like neutrals |

Classic pairs (black + white, white + brown, navy + white, camel + black) are all neutral, so they never conflict.

## Rules

| Code | Rule |
|---|---|
| `emotion_missing` | At least one piece within redmean 80 of one of the palette's three accents. Exception: a **neutral-led** palette (lead accent neutral and ≥ 2 of 3 accents neutral, e.g. sad / anxious / tired "in tune") accepts an all-neutral outfit. This is decided from the actual palette, not the emotion name. |
| `too_many_vivid` | More than two vivid hue families. Shades of one hue (≤ 25° apart) count once. |
| `vivid_clash` | Two vivid families that are not: same family (≤ 25°), analogous (≤ 45°), or complementary (≥ 150°) with one side soft (C < 0.15). |
| `too_many_colours` | More than three colours in the outfit, neutrals included, counted the way a person would (`harmony.tone`): light (white to oat), black, grey, brown, blue (navy and denim), or a hue of its own. Jewellery, watches and eyewear don't count. A fourth colour that only comes from the user's own clothes is accepted (no safe fallback). |
| `dark_clash` | Two major garments (top, bottom, outer) both dark (L < 0.38) and 0.02 < ΔE < 0.16 apart: near-identical but different (black + charcoal, navy + black). The exact same tone is fine. Shoes and accessories are excluded. |
| `avoided_color` | A suggested piece in a colour family the user avoids. |
| `name_mismatch` | The colour name contradicts the hex (`color_science.name_fits`). |

The user's own wardrobe pieces are validated too, but they are never recoloured.

## Correction

1. If valid, return unchanged (zero cost, zero changes).
2. Rename mismatched colour names to `name_for(hex)` without recolouring.
3. Greedy minimal recolouring (at most 4 steps). Each step tries every (piece, colour) pair among the pieces
   involved in an issue (any piece for `emotion_missing`). Candidate colours are the outfit's palette first,
   then classic neutrals, never an avoided family. The step that most lowers the weighted issue count wins
   (`emotion_missing` and `avoided_color` weigh 3). Ties go to a piece already changed, then palette over
   neutral, then smaller pieces (accessory, shoes) over the big blocks that carry the mood, then the smallest
   colour change.
4. Every step re-runs the full validator.
5. Safe fallback if issues remain: keep (or create) one piece in the lead mood colour; other suggested pieces
   take the palette's light or dark neutral.
6. A changed piece gets a new hex and `color_name = name_for(hex)`. Colour words in its name that no longer fit
   are removed. The old colour name in `why` / `tip` is replaced. The garment type never changes.
7. Never discards an outfit. If own clothes make it unfixable, it is returned with the issues logged.

## Measurement

- `python -m evals.color_eval`: hand-labelled cases (`evals/color_cases.jsonl`). Reports validator agreement,
  emotion colour kept, harmony pass before and after, correction success and unnecessary corrections.
- `python -m evals.run --config fallback` (or AI configs) reports the same colour metrics on real outputs,
  plus outfits still wrong for the weather.
- Baseline on the offline engine (50 cases): 8% of outfits corrected, 100% correction success, 0% unnecessary.
  Tuning note: an early dark-tone limit (L < 0.42) flagged the sad / anxious palettes' own slate + near-black
  pairing in 16% of outfits, so it was lowered to L < 0.38.
