"""Result types of the colour validator."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Issue:
    """One colour problem. `items` are indexes into the outfit's item list."""
    code: str  # emotion_missing | too_many_vivid | too_many_colours | vivid_clash | dark_clash | avoided_color | name_mismatch
    items: tuple[int, ...] = ()
    detail: str = ""


@dataclass
class ValidationResult:
    issues: list[Issue] = field(default_factory=list)
    vivid_count: int = 0
    emotion_ok: bool = True
    neutral_dominant: bool = False

    @property
    def ok(self) -> bool:
        return not self.issues

    def codes(self) -> list[str]:
        return sorted({i.code for i in self.issues})


@dataclass
class CorrectionResult:
    before: ValidationResult
    after: ValidationResult
    changed: list[int] = field(default_factory=list)  # item indexes whose colour was changed
    used_fallback: bool = False

    @property
    def corrected(self) -> bool:
        return bool(self.changed)

    @property
    def ok(self) -> bool:
        return self.after.ok
