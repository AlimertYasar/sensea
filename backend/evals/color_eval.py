"""Colour validation eval on hand-labelled outfits (no API key, deterministic).

    python -m evals.color_eval

Each case in color_cases.jsonl lists pieces (slot, hex), the mood the palette comes from, and the issue
codes a stylist would expect. Reports how often the validator agrees, and how the correction performs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.color_science import in_tune_palette, lift_palette, name_for  # noqa: E402
from app.color_validation import correct  # noqa: E402
from app.color_validation.metrics import summarize  # noqa: E402
from app.schemas import Outfit, OutfitItem  # noqa: E402

TYPES = {"top": "knit", "bottom": "trousers", "shoes": "sneakers", "outer": "jacket", "accessory": "bag", "one_piece": "dress"}


def run(path: Path = Path(__file__).with_name("color_cases.jsonl")) -> dict:
    agree, rows, results = 0, [], []
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for c in cases:
        f = lift_palette if c.get("lift") else in_tune_palette
        pal = [s.hex for s in f([(c["emotion"], 1.0)], "tr")]
        items = [OutfitItem(slot=s, type=TYPES[s], name=TYPES[s], color_hex=h, color_name=name_for(h, "tr"))
                 for s, h in c["items"]]
        _, res = correct(Outfit(title="t", vibe="v", why="w", tip="t", items=items), pal, set(c.get("avoid", [])))
        got = res.before.codes()
        ok = got == sorted(c["expect"])
        agree += ok
        results.append(res)
        rows.append(f"{'ok ' if ok else 'XX '} {c['id']:16} expected {sorted(c['expect'])} got {got}"
                    + (f" -> after correction {res.after.codes()}" if res.corrected else ""))
    s = {"cases": len(cases), "validator agrees with labels %": round(100 * agree / max(1, len(cases)), 1),
         **summarize(results)}
    return {"summary": s, "rows": rows}


if __name__ == "__main__":
    out = run()
    print("\n".join(out["rows"]))
    print("\n" + "\n".join(f"{k}: {v}" for k, v in out["summary"].items()))
