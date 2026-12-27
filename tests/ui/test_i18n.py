import ast
import json
import re
from pathlib import Path

import pytest

from tezload.ui import formatting, i18n
from tezload.ui.i18n import FOLDER, LANGUAGES, set_language, tr, tr_error
from tezload.ui.main_window import ACTIONS, DATES
from tezload.ui.model import GROUPS, HEADERS
from tezload.ui.settings_dialog import PAGES, THEMES

TABLES = {
    code: json.loads((FOLDER / f"{code}.json").read_text(encoding="utf-8")) for code in LANGUAGES
}
UI = Path(i18n.__file__).parent


def holes(text: str) -> list[str]:
    return sorted(re.findall(r"\{(\w*)\}", text))


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("part", ["strings", "errors"])
def test_all_languages_have_the_same_keys_and_placeholders(code, part):
    english, other = TABLES["en"][part], TABLES[code][part]
    assert english.keys() == other.keys()
    for key, text in english.items():
        assert other[key].strip(), key
        assert holes(text) == holes(other[key]), key


@pytest.mark.parametrize("code", ["hi", "gu"])
def test_texts_are_really_translated(code):
    letters = {"hi": r"[\u0900-\u097f]", "gu": r"[\u0a80-\u0aff]"}[code]
    same = {"video.fps"}
    for part in ("strings", "errors"):
        for key, text in TABLES[code][part].items():
            assert key in same or re.search(letters, text), key


def used_keys() -> set[str]:
    """Every fixed text in the UI code that looks like a key."""
    known = {key.split(".")[0] for key in TABLES["en"]["strings"]}
    found = set()
    for path in UI.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if re.fullmatch(r"[a-z_]+\.[a-z_0-9]*[a-z0-9]", node.value):
                    if node.value.split(".")[0] in known:
                        found.add(node.value)
    return found


def test_every_key_in_the_code_exists():
    keys = used_keys() - {"tezload.ico", "tezload.svg"}
    assert len(keys) > 300
    keys |= {f"action.{name}" for name in ACTIONS} | {f"group.{name}" for name in GROUPS}
    keys |= {f"date.{name}" for name in DATES} | {f"settings.{name}" for name in PAGES}
    keys |= {f"theme.{name}" for name in THEMES} | set(HEADERS.values())
    assert keys <= TABLES["en"]["strings"].keys(), keys - TABLES["en"]["strings"].keys()


def test_engine_errors_are_translated():
    set_language("hi")
    assert tr_error("The disk is full") == "डिस्क भर गई है"
    assert tr_error("The server answered with error 503") == "सर्वर ने त्रुटि 503 दी"
    assert tr_error("Something new and unknown") == "Something new and unknown"
    set_language("en")
    assert tr_error("The server answered with error 503") == "The server answered with error 503"


def test_an_unknown_language_becomes_english():
    set_language("xx")
    assert tr("button.save") == "Save"


def test_formatting():
    assert formatting.size(None) == "–"
    assert formatting.size(900) == "900 B"
    assert formatting.size(1536) == "1.5 KB"
    assert formatting.size(5 * 1024**3) == "5.0 GB"
    assert formatting.size(1023.9 * 1024) == "1.0 MB"
    assert formatting.duration(59.7) == "1 min 0 s"
    assert formatting.duration(3700) == "1 h 1 min"
    assert formatting.clock(3723) == "1:02:03"
    assert formatting.when("not a date") == "not a date"
