"""Tiny language helpers for Malayalam / English / Manglish."""
import re

_MALAYALAM = re.compile(r"[ഀ-ൿ]")


def has_malayalam(text: str) -> bool:
    return bool(_MALAYALAM.search(text or ""))


def detect_language(text: str) -> str:
    """Returns 'ml' if any Malayalam script is present, else 'en'."""
    return "ml" if has_malayalam(text) else "en"
