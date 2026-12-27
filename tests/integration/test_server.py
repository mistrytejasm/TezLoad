"""Checks the test server itself: a wrong server would make the engine tests meaningless."""

import time

import httpx
import pytest


def test_full_and_range(server):
    res = server.add("/a", size=100_000)
    full = httpx.get(server.url("/a"))
    assert (full.status_code, full.content) == (200, res.data)
    part = httpx.get(server.url("/a"), headers={"Range": "bytes=500-999"})
    assert (part.status_code, part.content) == (206, res.data[500:1000])
    assert part.headers["content-range"] == "bytes 500-999/100000"


def test_bad_range_and_ranges_off(server):
    server.add("/a", size=10)
    assert httpx.get(server.url("/a"), headers={"Range": "bytes=10-"}).status_code == 416
    server.add("/b", size=10, ranges=False)
    reply = httpx.get(server.url("/b"), headers={"Range": "bytes=0-0"})
    assert (reply.status_code, len(reply.content)) == (200, 10)


def test_changed_etag_sends_whole_new_file(server):
    server.add("/a", size=1000)
    headers = {"Range": "bytes=10-", "If-Range": '"v1"'}
    assert httpx.get(server.url("/a"), headers=headers).status_code == 206
    server.replace("/a", b"new", '"v2"')
    reply = httpx.get(server.url("/a"), headers=headers)
    assert (reply.status_code, reply.content) == (200, b"new")


def test_drops_then_recovers(server):
    server.add("/a", size=50_000, drop_after=1000, drop_times=1)
    with pytest.raises(httpx.RemoteProtocolError):
        httpx.get(server.url("/a"))
    assert len(httpx.get(server.url("/a")).content) == 50_000


def test_wrong_length(server):
    server.add("/a", size=100, extra_length=50)
    with pytest.raises(httpx.RemoteProtocolError):
        httpx.get(server.url("/a"))


@pytest.mark.parametrize("status", [403, 429, 503])
def test_failures_then_success(server, status):
    server.add("/a", fail_status=status, fail_times=1, retry_after="2")
    first = httpx.get(server.url("/a"))
    assert (first.status_code, first.headers["retry-after"]) == (status, "2")
    assert httpx.get(server.url("/a")).status_code == 200


def test_redirect_cookie_login_expiry(server):
    server.add("/a", size=10, cookie="s=1")
    server.add("/go", redirect="/a")
    assert httpx.get(server.url("/go"), follow_redirects=True).status_code == 403
    # A cookie jar is needed: httpx drops a hand-written Cookie header on redirects.
    with httpx.Client(cookies={"s": "1"}, follow_redirects=True) as client:
        ok = client.get(server.url("/go"))
    assert ok.status_code == 200
    server.add("/login", login=("raj", "pw"))
    assert httpx.get(server.url("/login")).status_code == 401
    assert httpx.get(server.url("/login"), auth=("raj", "pw")).status_code == 200
    server.add("/old", expires_at=time.monotonic() - 1)
    assert httpx.get(server.url("/old")).status_code == 403


def test_slow_speed(server):
    server.add("/a", size=50_000, rate=100_000)
    began = time.monotonic()
    httpx.get(server.url("/a"))
    assert 0.4 < time.monotonic() - began < 2


def test_connection_limit(server):
    server.add("/a", size=200_000, rate=100_000, max_connections=1)
    with httpx.stream("GET", server.url("/a")) as first:
        assert first.status_code == 200
        assert httpx.get(server.url("/a")).status_code == 503


def test_unusual_file_name(server):
    server.add("/a", disposition="attachment; filename*=UTF-8''%E0%A4%97%E0%A4%BE.zip")
    assert "UTF-8''" in httpx.get(server.url("/a")).headers["content-disposition"]


def test_stream_folder(server, tmp_path):
    (tmp_path / "v").mkdir()
    (tmp_path / "v" / "main.m3u8").write_text("#EXTM3U\n")
    server.add_folder("/hls", tmp_path)
    reply = httpx.get(server.url("/hls/v/main.m3u8"))
    assert reply.headers["content-type"] == "application/vnd.apple.mpegurl"
