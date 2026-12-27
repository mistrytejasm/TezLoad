import pytest

from tezload.grabber.filters import Robots, clean_link, find_links, same_site


@pytest.mark.parametrize(
    ("link", "result"),
    [
        ("b.zip", "http://site.com/a/b.zip"),
        ("/x y.zip#part", "http://site.com/x%20y.zip"),
        ("HTTP://SITE.com:80", "http://site.com/"),
        ("//other.com/é", "http://other.com/%C3%A9"),
        ("a%20b?q=1&r=%2F", "http://site.com/a/a%20b?q=1&r=%2F"),
        ("../../../c", "http://site.com/c"),
        ("http://user:pass@site.com/", "http://site.com/"),
        ("javascript:alert(1)", None),
        ("mailto:a@b.c", None),
        ("file:///c:/x", None),
        ("ftp://site.com/x", None),
        ("http://site.com:99999/", None),
        ("http://[bad/", None),
        ("http:///x", "http://site.com/x"),
    ],
)
def test_clean_link(link, result):
    assert clean_link("http://site.com/a/", link) == result


def test_same_site():
    assert same_site("http://www.site.com/", "https://site.com/x")
    assert not same_site("http://site.com/", "http://sub.site.com/")
    assert not same_site("http://site.com/", "http://site.com.evil.org/")
    assert not same_site("http://site.com:8000/", "http://site.com:8001/")


def test_find_links():
    page = """<base href="/files/"><a href="p.html">x</a><A HREF='a&amp;b.zip'>
    <img src="i.png" srcset="i2.png 2x, i3.png 3x"><video src="v.mp4" poster="p.jpg">
    <source src="s.webm"><audio src="m.mp3"></audio><link href="style.css"><a>none</a>
    <script>var a = '<a href="no.zip">';</script><!-- <a href="no2.zip"> -->"""
    found = find_links(page, "http://site.com/dir/index.html")
    pages = [url.rsplit("/", 1)[1] for url, is_page in found if is_page]
    files = [url.rsplit("/", 1)[1] for url, is_page in found if not is_page]
    assert pages == ["p.html", "a&b.zip"]
    assert files == ["i.png", "i2.png", "i3.png", "v.mp4", "p.jpg", "s.webm", "m.mp3", "style.css"]
    assert all(url.startswith("http://site.com/files/") for url, _ in found)


ROBOTS = """
User-agent: *
Disallow: /private
Allow: /private/open
Disallow: /*.pdf$
Crawl-delay: 2

User-agent: OtherBot
User-agent: TezLoad
Disallow: /tez # only for us
Crawl-delay: 0.5
"""


def test_robots_uses_our_own_group():
    rules = Robots.parse(ROBOTS, "tezload")
    assert rules.delay == 0.5
    assert not rules.allows("http://s/tez/a")
    assert rules.allows("http://s/private")


def test_robots_longest_rule_and_wildcards():
    rules = Robots.parse(ROBOTS, "somebody")
    assert rules.delay == 2
    assert not rules.allows("http://s/private/x")
    assert rules.allows("http://s/private/open/x")
    assert not rules.allows("http://s/a/b.pdf")
    assert rules.allows("http://s/a/b.pdf?x")
    assert rules.allows("http://s/")


def test_robots_odd_files():
    assert Robots.parse("", "a").allows("http://s/")
    assert Robots.parse("User-agent: *\nDisallow:", "a").allows("http://s/x")
    assert not Robots.parse("\ufeffUser-agent: *\nDisallow: /", "a").allows("http://s/x")
    assert Robots.parse("User-agent: *\nCrawl-delay: nan", "a").delay == 0
    hard = Robots.parse("User-agent: *\nDisallow: /" + "*a" * 500 + "b", "a")
    assert hard.allows("http://s/" + "a" * 5000)
