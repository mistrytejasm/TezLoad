"""Links from text, and batch patterns such as file[01-20].zip or part[a-f].bin. No Qt here."""

import itertools
import re
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from tezload import config
from tezload.ipc.protocol import ProtocolError, check_url

MAX_LINKS = 5000

# Only these two forms count, so an IPv6 address such as http://[::1]/ is left alone.
_RANGE = re.compile(r"\[(?:(\d{1,18})-(\d{1,18})|([a-z])-([a-z])|([A-Z])-([A-Z]))\]")
_LINK = re.compile(r"\b(?:https?|ftps?)://[^\s<>\"'`]+", re.I)


def is_full_folder(path: str) -> bool:
    """D:\\Downloads or \\\\server\\share, but not a folder relative to somewhere else.
    On Linux /home/me/Downloads."""
    if not config.WINDOWS:
        return path.startswith("/")
    return bool(re.match(r"^(?:[A-Za-z]:[\\/]|\\\\)", path))


class TooManyLinks(ValueError):
    """The pattern would make more links than the limit."""


def _values(match: re.Match) -> tuple[int, "itertools.chain | map"]:
    first, last = [g for g in match.groups() if g is not None]
    if first.isdigit():
        low, high = int(first), int(last)
        padded = (len(first) > 1 and first[0] == "0") or (len(last) > 1 and last[0] == "0")
        width = max(len(first), len(last)) if padded else 0

        def show(number):
            return str(number).zfill(width)
    else:
        low, high, show = ord(first), ord(last), chr
    step = 1 if high >= low else -1
    return abs(high - low) + 1, map(show, range(low, high + step, step))


def expand(link: str, limit: int = MAX_LINKS) -> list[str]:
    """Every link that a pattern stands for. A link without a pattern gives itself."""
    parts, choices, total, end = [], [], 1, 0
    for match in _RANGE.finditer(link):
        count, values = _values(match)
        total *= count
        if total > limit:
            raise TooManyLinks
        parts.append(link[end : match.start()])
        choices.append(values)
        end = match.end()
    tail = link[end:]
    return [
        "".join(itertools.chain.from_iterable(zip(parts, combo, strict=True))) + tail
        for combo in itertools.product(*choices)
    ]


@dataclass(slots=True)
class FoundLinks:
    urls: list[str]
    bad_lines: int = 0  # lines with text but without a link that works
    too_many: bool = False


def _trim(link: str) -> str:
    """Remove the punctuation of the sentence around a link."""
    link = link.rstrip(".,;!")
    while link.endswith(")") and link.count(")") > link.count("("):
        link = link[:-1].rstrip(".,;!")
    return link


def read_links(text: str, limit: int = MAX_LINKS) -> FoundLinks:
    """Find all links in pasted text or a text file, expand patterns and drop repeats."""
    found = FoundLinks([])
    seen: set[str] = set()
    for line in text.splitlines():
        if not line.strip():
            continue
        works = False
        for link in _LINK.findall(line):
            try:
                links = expand(_trim(link), limit)
                check_url(links[0])
            except TooManyLinks:
                found.too_many = works = True
                continue
            except ProtocolError:
                continue
            works = True
            for url in links:
                if url in seen:
                    continue
                if len(found.urls) >= limit:
                    found.too_many = True
                    return found
                seen.add(url)
                found.urls.append(url)
        found.bad_lines += not works
    return found


def name_of(url: str) -> str:
    """A first guess of the file name, until the server tells us the real one."""
    try:
        path = urlsplit(url).path
    except ValueError:
        return "download"
    return unquote(path.rstrip("/").rsplit("/", 1)[-1]) or "download"


def extension_of(url_or_name: str) -> str:
    name = name_of(url_or_name) if "://" in url_or_name else url_or_name
    stem, dot, ext = name.rpartition(".")
    return ext.lower() if dot and stem and re.fullmatch(r"\w{1,8}", ext) else ""


def clipboard_link(text: str, extensions: set[str]) -> str | None:
    """The copied link, but only when it is one supported link to a known kind of file."""
    text = text.strip()
    if len(text) > 4096 or not _LINK.fullmatch(text):
        return None
    try:
        check_url(text)
    except ProtocolError:
        return None
    return text if extension_of(text) in extensions else None


def with_scheme(text: str) -> str:
    """People type "example.com/file.zip" and mean https."""
    text = text.strip()
    return text if not text or "://" in text else f"https://{text}"


def site_of(url: str) -> str:
    """scheme://host:port without the path, for saving a login."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc.rpartition('@')[2]}"
