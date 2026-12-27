"""A local test server that can misbehave on purpose. Standard library only.

with TestServer() as srv:
    srv.add("/a.bin", size=5_000_000, drop_after=100_000, drop_times=2)
    download(srv.url("/a.bin"))
"""

import base64
import hashlib
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

BLOCK = 64 * 1024


def make_data(size: int, seed: int = 0) -> bytes:
    """Repeatable data in which every 32-byte piece differs, so misplaced bytes are found."""
    out = bytearray()
    counter = 0
    while len(out) < size:
        out += hashlib.sha256(f"{seed}:{counter}".encode()).digest()
        counter += 1
    return bytes(out[:size])


@dataclass
class Resource:
    data: bytes
    etag: str | None = '"v1"'
    last_modified: str | None = None
    content_type: str = "application/octet-stream"
    disposition: str | None = None
    ranges: bool = True
    rate: int | None = None  # bytes per second, for each connection
    slow_from: int | None = None  # use `rate` only for ranges starting at or after this byte
    drop_after: int | None = None  # close the connection after this many bytes...
    drop_times: int = 0  # ...for this many responses
    extra_length: int = 0  # lie about Content-Length
    fail_status: int | None = None
    fail_times: int = 0  # -1 means always
    retry_after: str | None = None
    redirect: str | None = None
    expires_at: float | None = None  # time.monotonic() value; 403 afterwards
    cookie: str | None = None  # required "name=value"
    login: tuple[str, str] | None = None
    max_connections: int | None = None  # 503 above this
    active: int = 0
    peak: int = 0


@dataclass(frozen=True)
class Hit:
    method: str
    path: str
    headers: dict = field(repr=False)
    status: int


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    owner: "TestServer"

    def log_message(self, *args):
        pass

    def do_GET(self):
        self._serve(True)

    def do_HEAD(self):
        self._serve(False)

    def _reply(self, status, headers=None, length=0):
        with self.owner.lock:
            self.owner.hits.append(
                Hit(
                    self.command, self.path, {k.lower(): v for k, v in self.headers.items()}, status
                )
            )
        self.send_response(status)
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(length))
        self.end_headers()

    def _serve(self, body):
        res = self.owner.resources.get(urlsplit(self.path).path)
        if res is None:
            return self._reply(404)
        with self.owner.lock:
            over = res.max_connections is not None and res.active >= res.max_connections
            fail = not over and res.fail_status and res.fail_times != 0
            if fail and res.fail_times > 0:
                res.fail_times -= 1
            res.active += 1
            res.peak = max(res.peak, res.active)
        try:
            if over or fail:
                extra = {"Retry-After": res.retry_after} if res.retry_after else {}
                return self._reply(503 if over else res.fail_status, extra)
            self._send(res, body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True
        finally:
            with self.owner.lock:
                res.active -= 1

    def _send(self, res, body):
        if res.redirect:
            return self._reply(302, {"Location": res.redirect})
        if res.expires_at is not None and time.monotonic() >= res.expires_at:
            return self._reply(403)
        if res.cookie:
            sent = [c.strip() for c in self.headers.get("Cookie", "").split(";")]
            if res.cookie not in sent:
                return self._reply(403)
        if res.login:
            want = "Basic " + base64.b64encode(":".join(res.login).encode()).decode()
            if self.headers.get("Authorization") != want:
                return self._reply(401, {"WWW-Authenticate": 'Basic realm="test"'})

        # Take one snapshot, so replace() during a response cannot mix two versions.
        data, etag, modified = res.data, res.etag, res.last_modified
        total = len(data)
        start, end, status = 0, total - 1, 200
        wanted = self._range(total) if res.ranges else None
        condition = self.headers.get("If-Range")
        if wanted and condition is not None:
            strong = etag is not None and not etag.startswith("W/") and condition == etag
            if not strong and condition != modified:
                wanted = None
        if wanted == "bad":
            return self._reply(416, {"Content-Range": f"bytes */{total}"})
        headers = {"Content-Type": res.content_type}
        if wanted:
            start, end = wanted
            status = 206
            headers["Content-Range"] = f"bytes {start}-{end}/{total}"
        if res.ranges:
            headers["Accept-Ranges"] = "bytes"
        if etag:
            headers["ETag"] = etag
        if modified:
            headers["Last-Modified"] = modified
        if res.disposition:
            headers["Content-Disposition"] = res.disposition
        length = end - start + 1
        self._reply(status, headers, length + res.extra_length)
        if res.extra_length:
            self.close_connection = True
        if body:
            self._body(res, data, start, length)

    def _range(self, total):
        """None: no usable range. "bad": cannot be satisfied. Otherwise (start, end)."""
        value = self.headers.get("Range", "")
        if not value.startswith("bytes=") or "," in value:
            return None
        first, _, last = value[6:].partition("-")
        try:
            if not first:
                count = int(last)
                return (max(0, total - count), total - 1) if count > 0 and total else "bad"
            start = int(first)
            end = min(int(last), total - 1) if last else total - 1
        except ValueError:
            return None
        return (start, end) if start <= end else "bad"

    def _body(self, res, data, start, length):
        limit = length
        with self.owner.lock:
            if res.drop_times > 0 and res.drop_after is not None and res.drop_after < length:
                res.drop_times -= 1
                limit = res.drop_after
        rate = res.rate if res.slow_from is None or start >= res.slow_from else None
        block = min(BLOCK, max(1024, rate // 20)) if rate else BLOCK
        began = time.monotonic()
        sent = 0
        while sent < limit and not self.owner.stopping.is_set():
            piece = data[start + sent : start + min(sent + block, limit)]
            self.wfile.write(piece)
            sent += len(piece)
            if rate:
                wait = began + sent / rate - time.monotonic()
                if wait > 0:
                    self.owner.stopping.wait(wait)
        if sent < length:
            self.close_connection = True


class _Http(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def handle_error(self, request, client_address):
        pass  # clients disconnect on purpose in many tests


class TestServer:
    __test__ = False  # not a pytest class

    def __init__(self):
        self.resources: dict[str, Resource] = {}
        self.hits: list[Hit] = []
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        handler = type("Handler", (_Handler,), {"owner": self})
        self._http = _Http(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._http.serve_forever, args=(0.05,), daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self.stopping.set()
        self._http.shutdown()
        self._http.server_close()
        self._thread.join(5)

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self._http.server_port}{path}"

    def add(self, path, data=None, *, size=None, seed=0, **options) -> Resource:
        if data is None:
            data = make_data(size if size is not None else 1024, seed)
        self.resources[path] = Resource(data, **options)
        return self.resources[path]

    def add_folder(self, prefix: str, folder: Path) -> None:
        """Serve generated HLS and DASH files with the right types."""
        types = {
            ".m3u8": "application/vnd.apple.mpegurl",
            ".mpd": "application/dash+xml",
            ".ts": "video/mp2t",
            ".m4s": "video/iso.segment",
            ".mp4": "video/mp4",
            ".html": "text/html; charset=utf-8",
        }
        for file in sorted(Path(folder).rglob("*")):
            if file.is_file():
                path = f"{prefix.rstrip('/')}/{file.relative_to(folder).as_posix()}"
                kind = types.get(file.suffix, "application/octet-stream")
                self.add(path, file.read_bytes(), content_type=kind)

    def replace(self, path: str, data: bytes, etag: str) -> None:
        """Pretend that the file changed on the server."""
        with self.lock:
            old = self.resources[path]
            old.data, old.etag = data, etag
