"""One HTTP download: probe, several connections, retries and resume."""

import asyncio
import re
from dataclasses import dataclass, field

import httpx

from tezload.core.models import Download, ErrorCode, RequestContext, Status
from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError, FileChanged, LinkRefused, Temporary
from tezload.engine.net import HttpSession, name_from, split_login
from tezload.engine.retry import Backoff
from tezload.engine.segments import Segment
from tezload.engine.transfer import Env, Transfer

MAX_CONNECTIONS = 32
_RANGE = re.compile(r"^bytes (\d+)-(\d+)/(\d+)$")


@dataclass(slots=True)
class Probe:
    url: str = field(repr=False)  # after redirects
    size: int | None
    resumable: bool
    etag: str | None
    last_modified: str | None
    name: str


def read_range(reply: httpx.Response) -> tuple[int, int, int] | None:
    """(first byte, last byte, total) of a 206 answer, or None if it is unusable."""
    found = _RANGE.match(reply.headers.get("content-range", "").strip())
    return tuple(map(int, found.groups())) if found and reply.status_code == 206 else None


def _encoding(reply: httpx.Response) -> str:
    value = reply.headers.get("content-encoding", "").strip().lower()
    return "" if value == "identity" else value


def _length(reply: httpx.Response) -> int | None:
    value = reply.headers.get("content-length", "")
    return int(value) if value.isascii() and value.isdigit() and not _encoding(reply) else None


async def probe_once(session: HttpSession, url: str) -> Probe:
    """Ask for one byte. This is more reliable than HEAD, which many servers handle badly."""
    async with session.get(url, Range="bytes=0-0") as reply:
        headers = reply.headers
        size, resumable = None, False
        if found := read_range(reply):
            first, last, size = found
            resumable = (first, last) == (0, 0) and size > 0 and not _encoding(reply)
            size = size if not _encoding(reply) else None
        elif reply.status_code == 200:
            size = _length(reply)
        elif headers.get("content-range", "").strip() == "bytes */0":
            size = 0
        final = str(reply.url)
        return Probe(
            url=final,
            size=size,
            resumable=resumable,
            etag=headers.get("etag"),
            last_modified=headers.get("last-modified"),
            name=name_from(final, headers.get("content-disposition"), headers.get("content-type")),
        )


async def probe(session: HttpSession, url: str, config: EngineConfig) -> Probe:
    backoff = Backoff(config)
    while True:
        try:
            return await probe_once(session, url)
        except Temporary as err:
            await backoff.wait(err)


def same_validators(item: Download, etag: str | None, modified: str | None) -> bool:
    """Compare what we saved with what the server says now. If nothing can be compared
    although we saved something, the safe answer is "not the same"."""
    pairs = []
    if item.etag and etag:
        pairs.append((item.etag.removeprefix("W/"), etag.removeprefix("W/")))
    if item.last_modified and modified:
        pairs.append((item.last_modified, modified))
    if not pairs:
        return not (item.etag or item.last_modified)
    return all(old == new for old, new in pairs)


def check_same_file(item: Download, found: Probe) -> None:
    if found.size != item.total_bytes or not same_validators(item, found.etag, found.last_modified):
        raise FileChanged()
    if not found.resumable:
        raise DownloadError(
            ErrorCode.UNSUPPORTED, "The server no longer allows resuming. Restart the download."
        )


async def probe_link(url: str, context: RequestContext, env: Env) -> Probe:
    """Used to check a new link before it replaces an expired one."""
    async with HttpSession(url, context, env.config, env.proxy_login) as session:
        return await probe(session, url, env.config)


class HttpTransfer(Transfer):
    def __init__(self, download: Download, env: Env):
        super().__init__(download, env)
        self.session: HttpSession | None = None
        self.url = download.url
        self.living = 0

    async def run(self) -> None:
        item = self.download
        self.env.set_status(item, Status.PROBING)
        if self.restore() and self.map.done:
            self.env.set_status(item, Status.DOWNLOADING)
            await self.finish()
            return
        async with HttpSession(
            item.url, self.env.context, self.env.config, self.env.proxy_login
        ) as self.session:
            while True:
                before = self.done_bytes
                try:
                    await self._attempt()
                    return
                except LinkRefused as err:
                    # A redirect target can expire while the original link still works.
                    if self.map and self.url != item.url and self.done_bytes > before:
                        continue
                    if err.code is not ErrorCode.AUTH and self.map and self.done_bytes:
                        raise DownloadError(
                            ErrorCode.LINK_EXPIRED, "The link has expired. Give a new link."
                        ) from err
                    raise

    async def _attempt(self) -> None:
        item = self.download
        found = await probe(self.session, item.url, self.env.config)
        self.url = found.url
        connections = max(1, min(item.max_connections, MAX_CONNECTIONS))
        if self.map:
            check_same_file(item, found)
        else:
            self.start_fresh(
                found.name,
                found.size,
                found.resumable,
                found.etag,
                found.last_modified,
                connections,
            )
        item.final_url = split_login(found.url)[0]
        if item.status is not Status.DOWNLOADING:
            self.env.set_status(item, Status.DOWNLOADING)
        if self.map:
            self.living = connections
            await self.run_workers([self._worker() for _ in range(connections)])
        elif item.total_bytes != 0:
            await self.run_workers([self._single()])
        await self.finish()

    # ---- several connections ----

    async def _worker(self) -> None:
        backoff = Backoff(self.env.config)
        try:
            while (seg := self.map.next_work()) is not None:
                before = seg.pos
                try:
                    await self._fetch(seg)
                    backoff.reset()
                    continue
                except (Temporary, LinkRefused) as err:
                    problem = err
                finally:
                    seg.active = False  # now a free connection may take it over
                if seg.pos > before:
                    backoff.reset()
                # Servers may refuse extra connections. Then this one stops and the others go
                # on. The last connection never gives up its work this way.
                if self.living > 1 and self._should_leave(problem, backoff):
                    return
                if isinstance(problem, LinkRefused):
                    raise problem
                me = asyncio.current_task()
                self.sleeping.add(me)
                try:
                    await backoff.wait(problem)
                finally:
                    self.sleeping.discard(me)
        finally:
            self.living -= 1

    @staticmethod
    def _should_leave(problem: Exception, backoff: Backoff) -> bool:
        if isinstance(problem, LinkRefused) or backoff.exhausted:
            return True
        return problem.busy and backoff.failures >= 1

    async def _fetch(self, seg: Segment) -> None:
        item = self.download
        first = seg.pos
        extra = {"Range": f"bytes={first}-{seg.end}"}
        if item.etag and not item.etag.startswith("W/"):
            extra["If_Range"] = item.etag
        elif item.last_modified:
            extra["If_Range"] = item.last_modified
        async with self.session.get(self.url, **extra) as reply:
            self._check_part(reply, first)
            self.connections += 1
            try:
                async for chunk in reply.aiter_raw():
                    data = self.map.accept(seg, chunk)
                    # No await between here and the new position, so a split cannot get between.
                    self.file.write_at(seg.pos, data)
                    seg.pos += len(data)
                    await self.throttle(len(data))
                    if seg.remaining == 0:
                        return
            finally:
                self.connections -= 1
        raise Temporary(ErrorCode.NETWORK, "The connection closed too early")

    def _check_part(self, reply: httpx.Response, first: int) -> None:
        """Accept only bytes that surely belong to the same file at the right place."""
        item = self.download
        headers = reply.headers
        if not same_validators_if_sent(item, headers.get("etag"), headers.get("last-modified")):
            raise FileChanged()
        if reply.status_code == 206:
            found = read_range(reply)
            if found and found[2] != item.total_bytes:
                raise FileChanged()
            if found and found[0] == first and not _encoding(reply):
                return
            raise Temporary(ErrorCode.NETWORK, "The server sent the wrong part of the file")
        # 200 (the whole file) or 416 (this part does not exist).
        if reply.status_code == 200 and _length(reply) == item.total_bytes:
            if same_validators(item, headers.get("etag"), headers.get("last-modified")):
                raise Temporary(ErrorCode.NETWORK, "The server ignored the resume request")
        raise FileChanged()

    # ---- one connection, no resume ----

    async def _single(self) -> None:
        backoff = Backoff(self.env.config)
        while True:
            self.stream_bytes = 0
            self.file.set_size(0)
            try:
                await self._stream_all()
                return
            except Temporary as err:
                await backoff.wait(err)

    async def _stream_all(self) -> None:
        item = self.download
        async with self.session.get(self.url) as reply:
            if reply.status_code != 200:
                raise Temporary(ErrorCode.NETWORK, "The server sent the wrong part of the file")
            item.total_bytes = _length(reply)
            self.connections = 1
            try:
                async for chunk in self._body(reply):
                    self.file.write_at(self.stream_bytes, chunk)
                    self.stream_bytes += len(chunk)
                    await self.throttle(len(chunk))
            finally:
                self.connections = 0

    def _body(self, reply: httpx.Response):
        """Undo compression that we did not ask for, as browsers do."""
        kind = _encoding(reply)
        packed_file = self.download.file_name.lower().endswith((".gz", ".tgz", ".svgz"))
        if not kind or (kind in ("gzip", "x-gzip") and packed_file):
            return reply.aiter_raw()
        if kind not in ("gzip", "deflate"):
            raise DownloadError(
                ErrorCode.UNSUPPORTED, "The server uses a compression that is not supported"
            )
        return reply.aiter_bytes()


def same_validators_if_sent(item: Download, etag: str | None, modified: str | None) -> bool:
    """Like same_validators, but a 206 answer may leave the validators out."""
    if not etag and not modified:
        return True
    return same_validators(item, etag or item.etag, modified or item.last_modified)
