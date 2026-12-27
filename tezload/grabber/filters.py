"""Rules for the website grabber: which links to follow, and what robots.txt allows."""

import math
import posixpath
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit

PAGES = {"", "html", "htm", "xhtml", "shtml", "php", "asp", "aspx", "jsp", "jspx", "cgi", "do"}
_SAFE = "%/:=&?~#+!$,;'@()*[]"
_PORTS = {"http": 80, "https": 443}


def clean_link(base: str, link: str) -> str | None:
    """A full http(s) address without a login or #part, written in one standard way."""
    try:
        parts = urlsplit(urljoin(base, link.strip()))
        host, port = (parts.hostname or "").lower(), parts.port
    except ValueError:
        return None
    if parts.scheme not in _PORTS or not host or len(link) > 8000:
        return None
    host = f"[{host}]" if ":" in host else host
    if port is not None and port != _PORTS[parts.scheme]:
        host += f":{port}"
    path = quote(parts.path or "/", safe=_SAFE)
    # ".." must not hide a path from the robots.txt rules.
    pieces: list[str] = []
    for piece in path.split("/")[1:]:
        if unquote(piece) == "..":
            pieces = pieces[:-1]
        elif unquote(piece) != ".":
            pieces.append(piece)
    return urlunsplit(
        (parts.scheme, host, "/" + "/".join(pieces), quote(parts.query, safe=_SAFE), "")
    )


def same_site(one: str, two: str) -> bool:
    """The same host and port. "www." and http/https make no difference."""

    def key(url):
        parts = urlsplit(url)
        port = None if parts.port in (None, _PORTS.get(parts.scheme)) else parts.port
        return (parts.hostname or "").removeprefix("www."), port

    return key(one) == key(two)


def extension(url: str) -> str:
    name = unquote(urlsplit(url).path)
    return posixpath.splitext(name)[1][1:].lower()


def looks_like_page(url: str) -> bool:
    return extension(url) in PAGES


class _Links(HTMLParser):
    def __init__(self, page_url: str):
        super().__init__(convert_charrefs=True)
        self.base = page_url
        self.has_base = False
        self.found: dict[str, bool] = {}  # url -> may be a page

    def add(self, link: str | None, is_page: bool) -> None:
        if link and (url := clean_link(self.base, link)):
            self.found[url] = self.found.get(url, False) or is_page

    def handle_starttag(self, tag, attrs):
        values = dict(reversed(attrs))  # the first of two equal names wins, as in browsers
        if tag == "base" and not self.has_base and values.get("href"):
            self.base = clean_link(self.base, values["href"]) or self.base
            self.has_base = True
        elif tag in ("a", "area"):
            self.add(values.get("href"), True)
        elif tag == "link":
            self.add(values.get("href"), False)
        elif tag in ("img", "source", "video", "audio"):
            self.add(values.get("src"), False)
            for part in re.split(r",\s+", values.get("srcset") or ""):
                self.add(part.split()[0] if part.split() else None, False)
            self.add(values.get("poster"), False)


def find_links(page: str, url: str) -> list[tuple[str, bool]]:
    """(address, may be a page) for every different link, in page order."""
    parser = _Links(url)
    try:
        parser.feed(page)
        parser.close()
    except (AssertionError, ValueError):
        pass  # very broken HTML: keep what was found so far
    return list(parser.found.items())


@dataclass
class Robots:
    """robots.txt as described in RFC 9309, plus Crawl-delay."""

    rules: list[tuple[str, bool]] = field(default_factory=list)  # (path pattern, allowed)
    delay: float = 0.0

    @classmethod
    def everything(cls) -> "Robots":
        return cls()

    @classmethod
    def nothing(cls) -> "Robots":
        return cls([("/", False)])

    @classmethod
    def parse(cls, text: str, agent: str) -> "Robots":
        groups: dict[str, Robots] = {}
        names: list[str] = []
        in_rules = False
        for line in text.lstrip("\ufeff").splitlines():
            key, colon, value = line.split("#", 1)[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if not colon:
                continue
            if key == "user-agent":
                if in_rules:
                    names, in_rules = [], False
                name = "*" if value == "*" else value.split("/")[0].strip().lower()
                names.append(name)
                groups.setdefault(name, cls())
            elif key in ("allow", "disallow"):
                in_rules = True
                for name in names if value else ():
                    groups[name].rules.append((_same_form(value), key == "allow"))
            elif key == "crawl-delay":
                in_rules = True
                for name in names:
                    groups[name].delay = _seconds(value)
        return groups.get(agent.lower()) or groups.get("*") or cls()

    def allows(self, url: str) -> bool:
        parts = urlsplit(url)
        path = _same_form(parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        # The longest rule wins, and "allow" wins when two are equally long.
        hits = [(len(rule), allow) for rule, allow in self.rules if _matches(rule, path)]
        return max(hits)[1] if hits else True


def _same_form(path: str) -> str:
    return quote(unquote(path), safe="/*$?=&%:@!',;+~()[]")


def _matches(rule: str, path: str) -> bool:
    """ "*" is any text and "$" is the end. No regular expression, so no rule can be slow."""
    to_end = rule.endswith("$")
    first, *rest = rule.removesuffix("$").split("*")
    if not path.startswith(first):
        return False
    if not rest:
        return not to_end or path == first
    place = len(first)
    for piece in rest[:-1]:
        found = path.find(piece, place)
        if found < 0:
            return False
        place = found + len(piece)
    last = rest[-1]
    if to_end:
        return len(path) - len(last) >= place and path.endswith(last)
    return path.find(last, place) >= 0


def _seconds(value: str) -> float:
    try:
        number = float(value)
    except ValueError:
        return 0.0
    return min(number, 86_400) if math.isfinite(number) and number > 0 else 0.0
