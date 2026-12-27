import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tezload.ipc.protocol import ProtocolError, failure, success, validate_request

URL = "https://example.com/a.zip"
GOOD = [
    {"type": "hello", "extVersion": "1", "browser": "chrome"},
    {"type": "add_download", "url": URL, "size": -1, "cookies": []},
    {"type": "add_links", "links": [{"url": URL, "text": "A"}]},
    {"type": "probe_media", "url": URL},
    {"type": "media_formats", "probeId": "p", "page": 0},
    {"type": "add_media", "probeId": "p", "formatIds": ["137", "140"]},
    {"type": "get_settings"},
    {"type": "status"},
]


def message(**fields):
    return {"v": 1, "id": "x", **fields}


@pytest.mark.parametrize("fields", GOOD, ids=lambda f: f["type"])
def test_good_messages(fields):
    assert validate_request(message(**fields))["type"] == fields["type"]


@pytest.mark.parametrize(
    "url",
    [
        "file:///C:/x",
        "javascript:alert(1)",
        "data:text/plain,a",
        "https://",
        "http://a:bad/",
        "http://a/\r\nX: 1",
        "http://[",
        "",
        None,
        5,
        "http://a/" + "a" * 40_000,
    ],
)
def test_bad_urls(url):
    with pytest.raises(ProtocolError) as err:
        validate_request(message(type="add_download", url=url))
    assert err.value.code == "unsupported_url"


@pytest.mark.parametrize(
    ("msg", "code"),
    [
        ([], "bad_request"),
        ({"v": 1, "type": "status"}, "bad_request"),
        ({"v": 2, "id": "x", "type": "status"}, "unsupported_version"),
        ({"v": True, "id": "x", "type": "status"}, "unsupported_version"),
        (message(type="nope"), "unsupported_type"),
        (message(type=["status"]), "unsupported_type"),
        (message(type="add_download", url=URL, cookies=[{"name": "a"}]), "bad_request"),
        (message(type="add_links", links=[]), "bad_request"),
        (message(type="media_formats", probeId="p", page=-1), "bad_request"),
        (message(type="add_media", probeId="p", formatIds=["1", "2", "3"]), "bad_request"),
    ],
)
def test_bad_messages(msg, code):
    with pytest.raises(ProtocolError) as err:
        validate_request(msg)
    assert err.value.code == code


values = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(max_size=20),
    lambda inner: (
        st.lists(inner, max_size=4) | st.dictionaries(st.text(max_size=8), inner, max_size=3)
    ),
    max_leaves=10,
)
names = st.sampled_from(["url", "links", "cookies", "size", "probeId", "page", "formatIds"])


@given(
    kind=st.sampled_from([f["type"] for f in GOOD]),
    fields=st.dictionaries(names, values, max_size=4),
)
def test_random_input_never_crashes(kind, fields):
    try:
        validate_request(message(type=kind, **fields))
    except ProtocolError:
        pass


def test_replies_are_json():
    assert json.loads(json.dumps(success("x")))["ok"] is True
    assert failure("x", "timeout", "Too slow")["error"]["code"] == "timeout"
