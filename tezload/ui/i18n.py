"""Texts in English, Hindi and Gujarati. The JSON files are read once, when the app starts."""

import functools
import json
import re
from pathlib import Path

from tezload import config

LANGUAGES = {"en": "English", "hi": "हिन्दी", "gu": "ગુજરાતી"}
FOLDER = Path(__file__).resolve().parent / "translations"

_language = "en"


@functools.lru_cache(maxsize=1)
def _tables() -> dict[str, dict]:
    return {
        code: json.loads((FOLDER / f"{code}.json").read_text(encoding="utf-8"))
        for code in LANGUAGES
    }


def language() -> str:
    return _language


def set_language(code: str) -> None:
    global _language
    _language = code if code in LANGUAGES else "en"


def tr(key: str, **values) -> str:
    tables = _tables()
    if not config.WINDOWS and f"{key}_linux" in tables["en"]["strings"]:
        key += "_linux"
    text = tables[_language]["strings"].get(key) or tables["en"]["strings"].get(key, key)
    return text.format(**values) if values else text


@functools.lru_cache(maxsize=1)
def _error_patterns() -> list[tuple[re.Pattern, str]]:
    """English texts that contain a number or a reason, such as "error {status}"."""
    found = []
    for english in _tables()["en"]["errors"]:
        if "{" in english:
            parts = re.split(r"\{(\w+)\}", english)
            pattern = "".join(
                f"(?P<{part}>.+?)" if i % 2 else re.escape(part) for i, part in enumerate(parts)
            )
            found.append((re.compile(pattern, re.S), english))
    return found


def tr_error(text: str | None) -> str:
    """Translate a message of the engine. A text we do not know is shown unchanged."""
    if not text:
        return tr("error.unknown")
    table = _tables()[_language]["errors"]
    for candidate in (text, text.rstrip("."), text + "."):
        if candidate in table:
            return table[candidate]
    for pattern, english in _error_patterns():
        if (match := pattern.fullmatch(text)) and english in table:
            return table[english].format(**match.groupdict())
    return text
