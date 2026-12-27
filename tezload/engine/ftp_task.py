"""One FTP or FTPS download. ftplib blocks, so it runs in its own thread."""

import asyncio
import ftplib
import socket
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from tezload.core.models import Download, ErrorCode, RequestContext, Status
from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError, FileChanged, LinkRefused, Temporary
from tezload.engine.net import name_from, tls_context
from tezload.engine.retry import Backoff
from tezload.engine.transfer import Env, Transfer, wait_until_done

BLOCK = 64 * 1024


@dataclass(slots=True)
class FtpProbe:
    size: int | None
    resumable: bool
    modified: str | None


@contextmanager
def _clear_errors():
    """Server texts are not repeated, because they can contain names or paths."""
    try:
        yield
    except ftplib.error_perm as err:
        code = str(err)[:3]
        if code in ("530", "532"):
            raise LinkRefused(ErrorCode.AUTH, "The FTP server needs a correct login") from err
        if code == "550":
            raise LinkRefused(ErrorCode.HTTP_STATUS, "The FTP server has no such file") from err
        raise DownloadError(ErrorCode.NETWORK, f"The FTP server refused (code {code})") from err
    except (ftplib.Error, EOFError, OSError) as err:
        if "CERTIFICATE_VERIFY_FAILED" in str(err):
            raise DownloadError(
                ErrorCode.NETWORK, "The site's security certificate is not trusted"
            ) from err
        raise Temporary(ErrorCode.NETWORK, "The FTP connection failed") from err
    except ValueError as err:  # line breaks or text that cannot be read
        raise DownloadError(ErrorCode.UNSUPPORTED, "The FTP link is not supported") from err


def _system_proxy(host: str) -> bool:
    """Windows may have a proxy set for FTP. Going around it quietly would be wrong."""
    proxies = urllib.request.getproxies()
    return bool(proxies.get("ftp") or proxies.get("all")) and not urllib.request.proxy_bypass(host)


class FtpConnection:
    def __init__(self, url: str, context: RequestContext, config: EngineConfig):
        self.parts = urlsplit(url)
        self.path = unquote(self.parts.path)[1:]
        self.login = context.credentials
        self.config = config
        self.stopped = threading.Event()
        self.ftp: ftplib.FTP | None = None
        self.data: socket.socket | None = None

    def open(self) -> FtpProbe:
        if self.config.proxy or _system_proxy(self.parts.hostname):
            raise DownloadError(ErrorCode.UNSUPPORTED, "FTP links do not work while a proxy is set")
        with _clear_errors():
            secure = self.parts.scheme.lower() == "ftps"
            self.ftp = ftplib.FTP_TLS(context=tls_context()) if secure else ftplib.FTP()
            try:
                self.ftp.connect(
                    self.parts.hostname, self.parts.port or 21, timeout=self.config.connect_timeout
                )
                if self.login:
                    self.ftp.login(self.login.username, self.login.password)
                else:
                    self.ftp.login()
                if secure:
                    self.ftp.prot_p()  # encrypt the file too, not only the commands
                if self.stopped.is_set():
                    raise EOFError
                self.ftp.sock.settimeout(self.config.read_timeout)
                self.ftp.timeout = self.config.read_timeout
                self.ftp.voidcmd("TYPE I")
                return self._ask()
            except BaseException:
                self.close()
                raise

    def _ask(self) -> FtpProbe:
        try:
            size = self.ftp.size(self.path)
        except ftplib.error_perm as err:
            if str(err).startswith("550"):
                raise
            size = None  # the server does not know SIZE
        try:
            modified = self.ftp.sendcmd(f"MDTM {self.path}")[4:].strip() or None
        except ftplib.error_perm:
            modified = None
        try:
            resumable = bool(size) and self.ftp.sendcmd("REST 1").startswith("350")
            self.ftp.sendcmd("REST 0")
        except ftplib.error_perm:
            resumable = False
        return FtpProbe(size, resumable, modified)

    def read(self, position: int, sink) -> None:
        """Send blocks to `sink` until it returns False or the file ends."""
        with _clear_errors():
            self.data = self.ftp.transfercmd(f"RETR {self.path}", rest=position or None)
        with self.data:
            while not self.stopped.is_set():
                with _clear_errors():
                    block = self.data.recv(BLOCK)
                # Stopping an encrypted connection can make recv return bytes that are still
                # encrypted, so nothing that arrives after the stop may be written.
                if not block or self.stopped.is_set():
                    break
                if not sink(block):
                    return
        if not self.stopped.is_set():
            with _clear_errors():
                self.ftp.voidresp()  # an error here means that the file is not complete

    def stop(self) -> None:
        """May be called from another thread. Wakes a blocked read."""
        self.stopped.set()
        for sock in (self.data, self.ftp.sock if self.ftp else None):
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def close(self) -> None:
        if self.ftp is not None:
            self.ftp.close()


async def _open(pool: ThreadPoolExecutor, link: FtpConnection) -> FtpProbe:
    """Connecting writes nothing, so a cancelled one may simply end later by itself."""
    try:
        return await asyncio.get_running_loop().run_in_executor(pool, link.open)
    except asyncio.CancelledError:
        link.stop()
        raise


async def _in_thread(pool: ThreadPoolExecutor, link: FtpConnection, work, *args):
    """Run blocking work. When cancelled, stop it and wait, so it cannot write afterwards."""
    future = asyncio.get_running_loop().run_in_executor(pool, work, *args)
    try:
        return await asyncio.shield(future)
    except asyncio.CancelledError:
        link.stop()
        await wait_until_done(future)
        if not future.cancelled():
            future.exception()  # mark as seen
        raise


def _same(item: Download, found: FtpProbe) -> bool:
    return found.size == item.total_bytes and found.modified == item.last_modified


async def probe_ftp(url: str, context: RequestContext, env: Env) -> FtpProbe:
    backoff = Backoff(env.config)
    pool = ThreadPoolExecutor(1)
    try:
        while True:
            link = FtpConnection(url, context, env.config)
            try:
                return await _open(pool, link)
            except Temporary as err:
                problem = err
            finally:
                link.close()
            await backoff.wait(problem)
    finally:
        pool.shutdown(wait=False)


def check_same_ftp_file(item: Download, found: FtpProbe) -> None:
    if not _same(item, found):
        raise FileChanged()
    if not found.resumable:
        raise DownloadError(
            ErrorCode.UNSUPPORTED, "The server no longer allows resuming. Restart the download."
        )


class FtpTransfer(Transfer):
    async def run(self) -> None:
        item = self.download
        self.env.set_status(item, Status.PROBING)
        self.restore()
        backoff = Backoff(self.env.config)
        self.pool = ThreadPoolExecutor(1, "ftp")
        try:
            while not (self.map and self.map.done):
                before = self.done_bytes
                try:
                    await self._attempt()
                    break
                except Temporary as err:
                    if self.map and self.done_bytes > before:
                        backoff.reset()
                    await backoff.wait(err)
                except LinkRefused as err:
                    if err.code is not ErrorCode.AUTH and self.map and self.done_bytes:
                        raise DownloadError(
                            ErrorCode.LINK_EXPIRED, "The file is gone. Give a new link."
                        ) from err
                    raise
        finally:
            self.pool.shutdown(wait=False)  # waiting here would freeze the other downloads
        if item.status is not Status.DOWNLOADING:
            self.env.set_status(item, Status.DOWNLOADING)
        await self.finish()

    async def _attempt(self) -> None:
        item = self.download
        link = FtpConnection(item.url, self.env.context, self.env.config)
        try:
            found = await _open(self.pool, link)
            if self.map:
                check_same_ftp_file(item, found)
            else:
                name = name_from(item.url)
                self.start_fresh(name, found.size, found.resumable, modified=found.modified)
            if item.status is not Status.DOWNLOADING:
                self.env.set_status(item, Status.DOWNLOADING)
            await self.run_workers([self._pump(link)])
        finally:
            link.close()

    async def _pump(self, link: FtpConnection) -> None:
        loop = asyncio.get_running_loop()
        seg = self.map.segments[0] if self.map else None
        if seg is None:
            self.stream_bytes = 0
            self.file.set_size(0)

        def sink(block: bytes) -> bool:
            if seg:
                block = self.map.accept(seg, block)
                self.file.write_at(seg.pos, block)
                seg.pos += len(block)
            else:
                self.file.write_at(self.stream_bytes, block)
                self.stream_bytes += len(block)
            if any(bucket.rate for bucket in self.env.buckets):
                paid = asyncio.run_coroutine_threadsafe(self.throttle(len(block)), loop)
                while not link.stopped.is_set():
                    try:
                        paid.result(0.1)
                        break
                    except TimeoutError:
                        continue
                else:
                    paid.cancel()
            return seg is None or seg.remaining > 0

        self.connections = 1
        try:
            await _in_thread(self.pool, link, link.read, seg.pos if seg else 0, sink)
        finally:
            self.connections = 0
        if seg and seg.remaining:
            raise Temporary(ErrorCode.NETWORK, "The FTP connection closed too early")
