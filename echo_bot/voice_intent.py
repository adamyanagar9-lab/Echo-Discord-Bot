"""Helpers for deciding when spoken audio addresses Echo."""
import re

# Hindi spellings are accepted only as speech-recognition renderings of the
# same wake word, Echo; they are not separate wake phrases.
_WAKE_PATTERN = re.compile(
    r"(?<!\w)(?:(?:hey|yo|अरे)\s+)?(?:echo|इको|एको|ईको|ऐको|eko)(?!\w)",
    re.IGNORECASE,
)


def extract_wake_prompt(text: str) -> str | None:
    """Return speech after Echo, or None when Echo was not addressed."""
    text = text or ""
    match = _WAKE_PATTERN.search(text)
    if match is None:
        return None
    return (text[:match.start()] + " " + text[match.end():]).lstrip(" \t\r\n,.:;!?-\u0964\u0965").rstrip()
