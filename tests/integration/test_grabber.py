"""E7: the website grabber never leaves its scope and follows robots.txt."""

import asyncio
import gzip
import time

import pytest

from tests.server.server import TestServer
from tezload.core import events as ev
from tezload.core.models import GrabOptions
from tezload.engine.config import EngineConfig
from tezload.grabber import crawler
from tezload.grabber.crawler import Grabber

HTML = "text/html; charset=utf-8"


def put(server, path, *links, **options):
    body = "".join(f'<a href="{link}">x</a>' for link in links)
    return server.add(path, body.encode(), content_type=HTML, **options)


async def grab(server, path="/", **options):
    events = []
    config = EngineConfig(retry_base=0.01, retry_cap=0.02, read_timeout=5)
    chosen = GrabOptions(server.url(path), **{"delay": 0, **options})
    await Grabber(7, chosen, events.append, config).run()
    ends = [e for e in events if isinstance(e, ev.GrabFinished)]
    assert len(ends) == 1 and events[-1] is ends[0] and all(e.job_id == 7 for e in events)
    return [e for e in events if isinstance(e, ev.GrabFound)], ends[0], events


def names(found):
    return sorted(e.file_name for e in found)


def pages(server):
    return [hit.path for hit in server.hits if hit.path != "/robots.txt"]


@pytest.mark.parametrize(("depth", "result"), [(0, ["a.zip"]), (1, ["a.zip", "b.zip"])])
async def test_depth(server, depth, result):
    put(server, "/", "a.zip", "one.html")
    put(server, "/one.html", "b.zip", "two.html")
    put(server, "/two.html", "c.zip")
    found, end, _ = await grab(server, depth=depth)
    assert names(found) == result
    assert (end.stopped, end.error_text) == (False, None)


async def test_types_duplicates_and_loops(server):
    put(server, "/", "a.zip", "a.zip#x", "/a.zip", "b.PDF", "c.jpg", "/", "x.html", "x.html#2")
    put(server, "/x.html", "/", "x.html", "a.zip", "my%20file.zip")
    found, _, _ = await grab(server, depth=5, extensions=[".ZIP", "pdf"])
    assert names(found) == ["a.zip", "b.PDF", "my file.zip"]
    assert sorted(pages(server)) == ["/", "/x.html"]


async def test_never_leaves_the_site(server):
    with TestServer() as other:
        put(other, "/", "out.zip")
        other.add("/file.zip")
        put(server, "/", other.url("/"), other.url("/file.zip"), "jump", "in.zip")
        server.add("/jump", redirect=other.url("/"))
        found, _, _ = await grab(server, depth=3)
        assert names(found) == ["in.zip"]
        assert other.hits == []
        found, _, _ = await grab(server, depth=3, same_site=False)
        assert names(found) == ["file.zip", "in.zip", "out.zip"]
        assert other.hits[0].path == "/robots.txt"


async def test_redirect_inside_the_site_and_redirect_loop(server):
    put(server, "/", "old", "loop")
    server.add("/old", redirect="/new/")
    put(server, "/new/", "n.zip")
    server.add("/loop", redirect="/loop2")
    server.add("/loop2", redirect="/loop")
    found, end, _ = await grab(server)
    assert ([e.url for e in found], end.error_text) == ([server.url("/new/n.zip")], None)


async def test_file_without_an_ending(server):
    put(server, "/", "/get?id=1")
    server.add("/get", b"x" * 500, disposition='attachment; filename="Real name.zip"')
    found, _, _ = await grab(server, extensions=["zip"])
    assert [(e.file_name, e.size) for e in found] == [("Real name.zip", 500)]


async def test_robots_rules_and_name(server):
    server.add("/robots.txt", b"User-agent: tezload\nDisallow: /private\nCrawl-delay: 0.3\n")
    put(server, "/", "/private/", "/private/x.zip", "ok.zip", "p.html", "to-private")
    put(server, "/private/", "secret.zip")
    server.add("/to-private", redirect="/private/")
    put(server, "/p.html")
    began = time.monotonic()
    found, _, _ = await grab(server)
    assert names(found) == ["ok.zip"]
    assert "/private/" not in pages(server)
    assert time.monotonic() - began >= 0.6
    assert all(hit.headers["user-agent"].startswith("TezLoad/") for hit in server.hits)
    assert not any("cookie" in hit.headers for hit in server.hits)


@pytest.mark.parametrize("status", [500, 503, 429, 403])
async def test_robots_that_cannot_be_read_stops_everything(server, status):
    server.add("/robots.txt", fail_status=status, fail_times=-1)
    put(server, "/", "a.zip")
    found, end, _ = await grab(server)
    assert (found, pages(server)) == ([], [])
    assert "robots.txt" in end.error_text


async def test_start_page_not_allowed_or_missing(server):
    _, end, _ = await grab(server, "/nothing")
    assert end.error_text and "http" not in end.error_text
    server.add("/robots.txt", b"User-agent: *\nDisallow: /")
    put(server, "/", "a.zip")
    found, end, _ = await grab(server)
    assert found == [] and "robots.txt" in end.error_text


async def test_page_limit(server):
    put(server, "/", *(f"p{n}.html" for n in range(20)))
    for n in range(20):
        put(server, f"/p{n}.html")
    _, end, events = await grab(server, max_pages=5)
    assert len(pages(server)) == 5
    last = [e for e in events if isinstance(e, ev.GrabProgress)][-1]
    assert (last.pages_done, end.error_text) == (5, None)


async def test_huge_page_is_cut(server, monkeypatch):
    monkeypatch.setattr(crawler, "PAGE_LIMIT", 100_000)
    body = b'<a href="a.zip">' + b" " * 30_000_000 + b'<a href="b.zip">'
    server.add("/", body, content_type=HTML)
    found, _, _ = await grab(server)
    assert names(found) == ["a.zip"]
    # The same trick with compression.
    server.add("/", body, content_type=HTML)
    packed = server.resources["/"]
    packed.data = gzip.compress(body)
    found, _, _ = await grab(server)
    assert len(found) <= 1


async def test_delay_between_requests(server):
    put(server, "/", "a.html", "b.html")
    put(server, "/a.html")
    put(server, "/b.html")
    began = time.monotonic()
    await grab(server, delay=0.3)
    assert time.monotonic() - began >= 0.9  # robots.txt and three pages


async def test_stop(server):
    put(server, "/", "a.zip", "slow.html")
    put(server, "/slow.html", rate=1)
    server.resources["/slow.html"].data = b" " * 100_000
    events = []
    options = GrabOptions(server.url("/"), delay=0)
    task = asyncio.create_task(Grabber(1, options, events.append, EngineConfig()).run())
    async with asyncio.timeout(10):
        while "/slow.html" not in pages(server):
            await asyncio.sleep(0.01)
    task.cancel()
    await asyncio.wait({task}, timeout=5)
    assert task.done()
    assert events[-1] == ev.GrabFinished(1, stopped=True)


async def test_endless_redirects_end(server):
    put(server, "/", "r0")
    for n in range(60):
        server.add(f"/r{n}", redirect=f"/r{n + 1}")
    _, end, _ = await grab(server, max_pages=10)
    assert len(pages(server)) <= 21
    assert end.error_text is None


async def test_start_page_that_leads_away(server):
    server.add("/", redirect="http://other.invalid/")
    found, end, _ = await grab(server)
    assert found == [] and "another site" in end.error_text
