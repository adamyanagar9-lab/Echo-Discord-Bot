"""Small, testable helpers for deciding when spoken audio addresses Echo."""
import re

_WAKE_PATTERN = re.compile(r"\b(?:(?:hey|yo)\s+)?echo\b", re.IGNORECASE)


def extract_wake_prompt(text: str) -> str | None:
    """Return speech after the wake word, or None when Echo was not addressed."""
    match = _WAKE_PATTERN.search(text or "")
    if match is None:
        return None
    return (text[:match.start()] + " " + text[match.end():]).lstrip(" \t\r\n,.:;!?-").rstrip()
