import datetime as dt
import email.utils
import sqlite3

import keyring
import keyring.backend
import keyring.credentials
import pytest

from tezload.core.models import Credentials, Download, SegmentState
from tezload.engine.config import EngineConfig
from tezload.engine.errors import Temporary
from tezload.engine.net import _Cookies, name_from, origin, parse_retry_after, split_login
from tezload.engine.retry import Backoff
from tezload.storage import logins
from tezload.storage.db import open_database
from tezload.storage.repositories import DownloadStore


def cookie(domain, **more):
    return {"name": "s", "value": "1", "domain": domain, "path": "/", **more}


@pytest.mark.parametrize(
    ("item", "url", "sent"),
    [
        (cookie("example.com"), "https://example.com/a", True),
        (cookie("example.com"), "https://sub.example.com/a", False),
        (cookie(".example.com"), "https://sub.example.com/a", True),
        (cookie(".example.com"), "https://badexample.com/a", False),
        (cookie("example.com", secure=True), "http://example.com/a", False),
        (cookie("example.com", path="/x"), "https://example.com/y", False),
        (cookie("localhost"), "http://localhost:8000/", True),
        (cookie("127.0.0.1"), "http://127.0.0.1:8000/", True),
    ],
)
def test_cookies_go_only_where_they_belong(item, url, sent):
    assert _Cookies([item], url).header(url) == ("s=1" if sent else None)


@pytest.mark.parametrize(
    ("url", "disposition", "mime", "name"),
    [
        ("http://e.com/a%20b.zip?x=1", None, None, "a b.zip"),
        ("http://e.com/", None, "application/pdf", "download.pdf"),
        ("http://e.com/x", 'attachment; filename="r.txt"', None, "r.txt"),
        ("http://e.com/x", "attachment; filename*=UTF-8''%E0%AA%95.txt", None, "ક.txt"),
        ("http://e.com/x", 'attachment; filename="a%20b.txt"', None, "a b.txt"),
        ("http://e.com/x.bin", "attachment; filename*=nonsense''%FF", None, None),
        ("http://e.com/x.bin", "attachment", None, "x.bin"),
    ],
)
def test_names(url, disposition, mime, name):
    found = name_from(url, disposition, mime)
    assert found if name is None else found == name


def test_origin_and_login():
    assert origin("HTTPS://Example.com/x") == "https://example.com:443"
    assert origin("http://[::1]:80/") == "http://[::1]:80"
    url, login = split_login("ftp://us%40er:p%3Aw@host:21/x")
    assert url == "ftp://host:21/x" and (login.username, login.password) == ("us@er", "p:w")


def test_retry_after():
    assert parse_retry_after("5") == 5
    soon = dt.datetime.now(dt.UTC) + dt.timedelta(seconds=60)
    assert 55 < parse_retry_after(email.utils.format_datetime(soon, usegmt=True)) <= 60
    assert parse_retry_after("Mon, 05 Jan 2015 10:00:00 GMT") == 0
    assert parse_retry_after("soon") is None and parse_retry_after(None) is None


def test_waits_grow_up_to_a_limit():
    backoff = Backoff(EngineConfig(retry_base=1, retry_cap=60))
    error = Temporary(None, "")
    for failures, most in ((0, 1), (1, 2), (3, 8), (20, 60)):
        backoff.failures = failures
        waits = {backoff.delay(error) for _ in range(50)}
        assert most / 2 <= min(waits) and max(waits) <= most and len(waits) > 1


def test_store_round_trip(tmp_path):
    db = open_database(tmp_path / "x.db")
    store = DownloadStore(db)
    item = Download("http://e.com/a", "a", "C:/x", total_bytes=10, media_options={"a": 1})
    item.created_at = "now"
    item.segments = [SegmentState(0, 0, 4, 2), SegmentState(1, 5, 9, 5)]
    store.add(item)
    assert store.get(item.id) == item
    store.save_progress(item.id, 3, [SegmentState(0, 0, 9, 3)])
    assert store.get(item.id).segments == [SegmentState(0, 0, 9, 3)]
    store.remove(item.id)
    assert db.execute("SELECT count(*) FROM segments").fetchone()[0] == 0
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE downloads SET queue_id = 99") if store.add(item) else None
    db.close()
    open_database(tmp_path / "x.db").close()  # opening again does not repeat the migration


class MemoryKeyring(keyring.backend.KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.data = {}

    def set_password(self, service, username, password):
        self.data[service] = (username, password)

    def get_password(self, service, username):
        return self.data[service][1]

    def delete_password(self, service, username):
        del self.data[service]

    def get_credential(self, service, username):
        found = self.data.get(service)
        return keyring.credentials.SimpleCredential(*found) if found else None


def test_saved_logins():
    before = keyring.get_keyring()
    keyring.set_keyring(MemoryKeyring())
    try:
        site = origin("https://e.com")
        logins.save_login(site, Credentials("old", "1"))
        logins.save_login(site, Credentials("raj", "2"))
        assert logins.find_login(site) == Credentials("raj", "2")
        assert logins.find_login(origin("http://e.com")) is None
        assert logins.delete_login(site) and not logins.delete_login(site)
    finally:
        keyring.set_keyring(before)
