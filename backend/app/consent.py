"""What people agreed to: the versions of the texts, and the gate in front of every AI provider.

The gate is asked right before data leaves for Anthropic (`llm.call_tool`) or fal.ai (`images.fal_post`, `_fal_upload`),
so an endpoint that forgets to check still can't send anything.
"""
from __future__ import annotations

import contextvars

MIN_AGE = 15  # said in the terms of use; nobody is asked for a birth date

# Change a version together with the words people see; the app holds the same two values (mobile/src/lib/consent.ts,
# compared in tests/test_legal_texts.py). A version missing from the *_OK set is asked again.
TEXTS_VERSION = "2027-01-02"  # terms of use and privacy notice: accepted together
AI_VERSION = "2026-12-30"     # the explicit consent for AI
TEXTS_OK = {TEXTS_VERSION, "2027-01-01", "2026-12-31", "2026-12-30"}  # app versions that show an earlier text (before outfits without a feeling, invites, blocking) still sign up
AI_OK = {AI_VERSION}

GUEST_HEADER = "x-ai-consent"  # a guest has no account yet: the app sends the version they allowed with the request


class NoPermission(RuntimeError):
    """This person hasn't allowed AI: nothing may be sent."""


# None = not a request (evals, scripts). Every /v1 request starts with False; it becomes True only for a person who allowed it.
_allowed: contextvars.ContextVar[bool | None] = contextvars.ContextVar("ai_allowed", default=None)


def allow(on: bool) -> None:
    _allowed.set(on)


def allowed() -> bool:
    return _allowed.get() is not False


def check() -> None:
    if not allowed():
        raise NoPermission("AI_CONSENT_REQUIRED")


def ai_state(u: dict) -> bool | None:
    """True = allowed, False = refused or taken back, None = never answered (or answered for an older text)."""
    if u.get("ai_v") in AI_OK:
        return True
    return False if u.get("ai_off") else None
