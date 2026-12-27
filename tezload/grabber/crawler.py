"""The website grabber: walks through pages and reports the files that they link to."""

import asyncio
import logging
import re
import time
import traceback
from collections import deque
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx

from tezload.branding import APP_ID
from tezload.core.events import Event, GrabFinished, GrabFound, GrabProgress
from tezload.core.models import ErrorCode, GrabOptions, RequestContext
from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError, Temporary
from tezload.engine.files import clean_name, split_name
from tezload.engine.net import HttpSession, name_from, origin
from tezload.engine.retry import Backoff
from tezload.grabber.filters import (
    Robots,
    clean_link,
    extension,
    find_links,
    looks_like_page,
    same_site,
)

log = logging.getLogger(__name__)

PAGE_LIMIT = 2 * 1024 * 1024  # bytes read from one page
ROBOTS_LIMIT = 512 * 1024
MOST_LINKS = 100_000  # keeps the memory use small on endless sites
_HTML = ("text/html", "application/xhtml+xml")


class _Moved(Exception):
    """The server sent us to another address. It must pass all checks before we go there."""

    def __init__(self, url: str):
        super().__init__("moved")
        self.url = url


class _Session(HttpSession):
    """An HttpSession that asks before it follows a redirect."""

    def __init__(self, url: str, config: EngineConfig):
        super().__init__(url, RequestContext(), config)
        self.wanted = url
        self.status = 0  # of the last answer
        self.client.event_hooks = {"response": [self._note]}

    async def _note(self, reply: httpx.Response) -> None:
        self.status = reply.status_code

    def _headers(self, url: str, extra: dict[str, str]) -> dict[str, bytes]:
        # HttpSession calls this before every single request, also after a redirect.
        if url != self.wanted:
            raise _Moved(url)
        return super()._headers(url, extra)

    def fetch(self, url: str):
        self.wanted, self.status = url, 0
        return self.get(url)


class Grabber:
    def __init__(
        self,
        job_id: int,
        options: GrabOptions,
        emit: Callable[[Event], None],
        config: EngineConfig,
    ):
        self.job_id = job_id
        self.options = options
        self.emit = emit
        self.config = config
        self.start = clean_link(options.url, options.url)
        self.types = {e.strip().lower().lstrip(".") for e in options.extensions} - {""}
        self.waiting: deque[tuple[str, int]] = deque()  # (page, depth)
        self.seen: set[str] = set()
        self.robots: dict[str, Robots] = {}  # for each server
        self.unread: set[str] = set()  # servers whose robots.txt could not be read
        self.pages = self.moves = self.found = 0
        self.next_request = 0.0
        self.session: _Session | None = None

    async def run(self) -> None:
        """Cancelling this stops the grabber. GrabFinished is always the last event."""
        error, stopped = None, False
        try:
            error = await self._crawl()
        except asyncio.CancelledError:
            stopped = True
            raise
        except Exception as err:
            # The error text could contain a link, so only its type and place are logged.
            place = "".join(traceback.format_tb(err.__traceback__))
            log.error("Unexpected %s\n%s", type(err).__name__, place)
            error = "Something went wrong"
        finally:
            self.emit(GrabFinished(self.job_id, stopped, error))

    async def _crawl(self) -> str | None:
        if self.start is None:
            return "Only http and https pages can be searched"
        self.seen.add(self.start)
        self.waiting.append((self.start, 0))
        problem = None
        async with _Session(self.start, self.config) as self.session:
            while self.waiting and self.pages < self.options.max_pages:
                url, depth = self.waiting.popleft()
                text = await self._visit(url, depth)
                if self.pages <= 1:
                    problem = problem or text
                self._progress()
        # Other pages may fail, but without the first one there is nothing to show.
        return problem if not self.found and self.pages <= 1 else None

    async def _visit(self, url: str, depth: int) -> str | None:
        """Read one page. Returns the reason when that did not work."""
        if not await self._allowed(url):
            if origin(url) in self.unread:
                return "The site's robots.txt could not be read, so nothing was searched"
            return "The site's robots.txt does not allow this page"
        self.pages += 1
        try:
            page = await self._read_page(url)
        except _Moved as moved:
            self.moves += 1
            if self.moves <= self.options.max_pages:  # some sites send visitors on for ever
                self.pages -= 1  # the target is counted instead
            before = len(self.seen)
            self._offer(moved.url, url, True, depth)
            return "The page leads to another site" if len(self.seen) == before else None
        except DownloadError as err:
            return err.message
        if page is not None:
            for link, may_be_page in await asyncio.to_thread(find_links, page, url):
                self._offer(link, url, may_be_page, depth + 1)
        return None

    def _offer(self, link: str, base: str, may_be_page: bool, depth: int) -> None:
        """Decide what to do with an address: a file to report, a page to read, or nothing."""
        url = clean_link(base, link)
        if url is None or url in self.seen or len(self.seen) >= MOST_LINKS:
            return
        if self.options.same_site and not same_site(url, self.start):
            return
        page = may_be_page and looks_like_page(url)
        if page and depth > self.options.depth and extension(url) not in self.types:
            return  # not marked as seen: another page may link to it at a lower depth
        self.seen.add(url)
        if not page or extension(url) in self.types:
            self._report(url, name_from(url), None)
        if page and depth <= self.options.depth:
            self.waiting.append((url, depth))

    def _report(self, url: str, name: str, size: int | None) -> None:
        name = clean_name(name)
        ending = split_name(name)[1].rpartition(".")[2].lower()
        if self.types and ending not in self.types:
            return
        rules = self.robots.get(origin(url))
        if rules and not rules.allows(url):
            return
        self.found += 1
        self.emit(GrabFound(self.job_id, url, name, size))

    def _progress(self) -> None:
        self.emit(GrabProgress(self.job_id, self.pages, len(self.waiting), self.found))

    # ---- requests ----

    async def _read_page(self, url: str) -> str | None:
        """The text of an HTML page, or None when it is something else."""
        backoff = Backoff(self.config)
        while True:
            await self._wait_for_turn(url)
            try:
                async with self.session.fetch(url) as reply:
                    kind = reply.headers.get("content-type", "").split(";")[0].strip().lower()
                    if kind not in _HTML:
                        # A file after all. Its content is not read.
                        size = reply.headers.get("content-length", "")
                        name = name_from(url, reply.headers.get("content-disposition"), kind)
                        self._report(url, name, int(size) if size.isdecimal() else None)
                        return None
                    return _decode(await _read(reply, PAGE_LIMIT), reply)
            except Temporary as err:
                if backoff.failures >= 2:
                    raise DownloadError(err.code, err.message) from err
                await backoff.wait(err)

    async def _wait_for_turn(self, url: str) -> None:
        rules = self.robots.get(origin(url))
        delay = max(0.0, self.options.delay, rules.delay if rules else 0.0)
        wait = self.next_request - time.monotonic()
        if wait > 0:
            await asyncio.sleep(wait)
        self.next_request = time.monotonic() + delay

    async def _allowed(self, url: str) -> bool:
        server = origin(url)
        if server not in self.robots:
            self.robots[server] = await self._read_robots(url, server)
            # The site's own delay also counts for the very next request.
            delay = max(0.0, self.options.delay, self.robots[server].delay)
            self.next_request = time.monotonic() + delay
        return self.robots[server].allows(url)

    async def _read_robots(self, url: str, server: str) -> Robots:
        """A missing file allows everything. When we cannot know the rules, nothing is allowed."""
        parts = urlsplit(url)
        address = f"{parts.scheme}://{parts.netloc}/robots.txt"
        for _ in range(6):  # first try, and up to 5 redirects or repeats
            await self._wait_for_turn(address)
            try:
                async with self.session.fetch(address) as reply:
                    text = _decode(await _read(reply, ROBOTS_LIMIT), reply)
                    return Robots.parse(text, APP_ID)
            except _Moved as moved:
                target = clean_link(address, moved.url)
                if not target or self.options.same_site and not same_site(target, self.start):
                    break
                address = target
            except Temporary as err:
                if err.busy or self.session.status:
                    break
                await asyncio.sleep(self.config.retry_base)
            except DownloadError as err:
                status = self.session.status
                if err.code is ErrorCode.HTTP_STATUS and 400 <= status < 500 and status != 403:
                    return Robots.everything()
                break
        self.unread.add(server)
        return Robots.nothing()


async def _read(reply: httpx.Response, limit: int) -> bytes:
    data = bytearray()
    async for chunk in reply.aiter_bytes():
        data += chunk[: limit - len(data)]
        if len(data) >= limit:
            break
    return bytes(data)


def _decode(data: bytes, reply: httpx.Response) -> str:
    charset = reply.charset_encoding
    if not charset and (
        found := re.search(rb"<meta[^>]{0,200}charset=[\"']?([\w-]+)", data[:4096])
    ):
        charset = found[1].decode("ascii")
    try:
        return data.decode(charset or "utf-8", "replace")
    except LookupError:
        return data.decode("utf-8", "replace")
