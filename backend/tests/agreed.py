"""The sign-up boxes, all ticked, as the app sends them."""
from app import consent

AGREED = {"terms": True, "notice": True, "age": True, "version": consent.TEXTS_VERSION, "ai": True, "ai_version": consent.AI_VERSION}
