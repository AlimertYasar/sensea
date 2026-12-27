"""The image models the one-off shoots can use, and the money ledger both shoots share.

One endpoint per model on fal.ai with its own request body and list price (checked 27 December 2026). `Ledger` writes a
shot down before it is paid for and refuses the next one when the budget would be passed, so a crash or a second
terminal can't spend more than agreed.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import httpx

# name: (endpoint, USD for a square shot, USD for an upright one)
MODELS: dict[str, tuple[str, float, float]] = {
    "flux2pro": ("fal-ai/flux-2-pro", 0.03, 0.03),
    "flux31": ("blackforestlabs/flux-3.1/text-to-image", 0.03, 0.03),
    "nano3": ("google/nano-banana-3", 0.041, 0.041),
    "gpt26": ("openai/gpt-image-2.6/sunburst/text-to-image", 0.0435, 0.034),
}
CUT_USD = 0.003  # taking the background away
BUDGET_USD = 9.6  # about 500 TL, what the owner agreed to for everything


def body(model: str, prompt: str, upright: bool, seed: int) -> dict:
    ratio = "3:4" if upright else "1:1"
    if model == "gpt26":
        size = {"width": 960, "height": 1280} if upright else {"width": 1024, "height": 1024}
        return {"prompt": prompt, "image_size": size, "quality": "medium", "background": "opaque", "output_format": "png", "sync_mode": True}
    if model == "nano3":
        return {"prompt": prompt, "aspect_ratio": ratio, "resolution": "1K", "output_format": "png", "safety_tolerance": "2", "seed": seed, "sync_mode": True}
    if model == "flux31":
        return {"prompt": prompt, "aspect_ratio": ratio, "resolution": "1k", "output_format": "png", "safety_tolerance": 2, "sync_mode": True}
    size = {"width": 768, "height": 1024} if upright else "square_hd"
    return {"prompt": prompt, "image_size": size, "seed": seed, "output_format": "png", "safety_tolerance": "2", "sync_mode": True}


class Ledger:
    """Every shot asked for, with its list price. A refused request stays counted: better to stop early than late."""

    def __init__(self, path: Path, budget: float = BUDGET_USD):
        self.path, self.budget = path, min(budget, BUDGET_USD)
        path.parent.mkdir(parents=True, exist_ok=True)

    def rows(self) -> list[dict]:
        return json.loads(self.path.read_text()) if self.path.exists() else []

    def spent(self) -> float:
        return round(sum(r["usd"] for r in self.rows()), 4)

    def book(self, name: str, model: str, usd: float) -> bool:
        rows = self.rows()
        if sum(r["usd"] for r in rows) + usd > self.budget:
            return False
        self.path.write_text(json.dumps([*rows, {"shot": name, "model": model, "usd": usd}], indent=0))
        return True


async def draw(client: httpx.AsyncClient, model: str, prompt: str, upright: bool, seed: int) -> bytes:
    """One picture. Raises RuntimeError with a short reason (never the key or picture data)."""
    r = await client.post(f"https://fal.run/{MODELS[model][0]}", json=body(model, prompt, upright, seed),
                          headers={"Authorization": f"Key {os.environ['FAL_KEY']}"})
    if r.status_code >= 300:
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    url = r.json()["images"][0]["url"]
    return base64.b64decode(url.split(",", 1)[1]) if url.startswith("data:") else (await client.get(url)).content
