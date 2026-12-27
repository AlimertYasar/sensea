"""Aggregate numbers for the eval: how often the colour layer had to act and whether it worked."""

from __future__ import annotations

from .models import CorrectionResult

HARMONY = {"too_many_colours", "too_many_vivid", "vivid_clash", "dark_clash"}


def summarize(results: list[CorrectionResult]) -> dict:
    n = len(results)
    if not n:
        return {}
    corrected = [r for r in results if r.corrected]

    def harmony_ok(v) -> bool:
        return not any(i.code in HARMONY for i in v.issues)

    def unnecessary(r: CorrectionResult) -> bool:
        if any(i.code == "emotion_missing" for i in r.before.issues):
            return False  # any piece may carry the mood colour
        involved = {k for i in r.before.issues for k in i.items}
        return any(k not in involved for k in r.changed)

    pct = lambda k, d: round(100 * k / max(1, d), 1)  # noqa: E731
    return {
        "colour: emotion colour kept %": pct(sum(r.after.emotion_ok for r in results), n),
        "colour: harmony pass before correction %": pct(sum(harmony_ok(r.before) for r in results), n),
        "colour: harmony pass after correction %": pct(sum(harmony_ok(r.after) for r in results), n),
        "colour: outfits corrected %": pct(len(corrected), n),
        "colour: correction success %": pct(sum(r.ok for r in corrected), len(corrected)) if corrected else 100.0,
        "colour: unnecessary corrections %": pct(sum(unnecessary(r) for r in corrected), len(corrected)) if corrected else 0.0,
        "colour: safe fallback used": sum(r.used_fallback for r in results),
    }
