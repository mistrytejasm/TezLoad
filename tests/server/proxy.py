"""Small HTTP and SOCKS5 proxies for tests, both with an optional login."""

import base64
import socket
import socketserver
import struct
import threading
from urllib.parse import urlsplit


def _pump(source, target):
    try:
        while data := source.recv(65536):
            target.sendall(data)
    except OSError:
        pass
    for sock in (source, target):
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


class _Http(socketserver.StreamRequestHandler):
    """Handles plain http:// links, one request per connection."""

    def handle(self):
        srv = self.server.owner
        method, url, _ = self.rfile.readline().decode().split()
        headers = []
        while (line := self.rfile.readline()) not in (b"\r\n", b""):
            headers.append(line)
        sent = [h.split(b":", 1)[1].strip() for h in headers if h.lower().startswith(b"proxy-auth")]
        if srv.login:
            want = b"Basic " + base64.b64encode(":".join(srv.login).encode())
            if want not in sent:
                self.wfile.write(
                    b"HTTP/1.1 407 No\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                )
                return
        parts = urlsplit(url)
        srv.used.append(parts.path)
        with socket.create_connection((parts.hostname, parts.port or 80)) as out:
            path = parts.path + (f"?{parts.query}" if parts.query else "")
            keep = [h for h in headers if not h.lower().startswith((b"proxy-", b"connection"))]
            head = f"{method} {path} HTTP/1.1\r\n".encode() + b"".join(keep)
            out.sendall(head + b"Connection: close\r\n\r\n")
            _pump(out, self.connection)


class _Socks(socketserver.BaseRequestHandler):
    def exact(self, count):
        data = b""
        while len(data) < count:
            part = self.request.recv(count - len(data))
            if not part:
                raise ConnectionError
            data += part
        return data

    def handle(self):
        srv = self.server.owner
        _, count = self.exact(2)
        self.exact(count)
        self.request.sendall(b"\x05\x02" if srv.login else b"\x05\x00")
        if srv.login:
            _, size = self.exact(2)
            user = self.exact(size).decode()
            password = self.exact(self.exact(1)[0]).decode()
            good = (user, password) == srv.login
            self.request.sendall(b"\x01\x00" if good else b"\x01\x01")
            if not good:
                return
        _, _, _, kind = self.exact(4)
        if kind == 1:
            host = socket.inet_ntoa(self.exact(4))
        else:
            host = self.exact(self.exact(1)[0]).decode()
        (port,) = struct.unpack(">H", self.exact(2))
        srv.used.append(host)
        with socket.create_connection((host, port)) as out:
            self.request.sendall(b"\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00")
            threading.Thread(target=_pump, args=(self.request, out), daemon=True).start()
            _pump(out, self.request)


class _Tcp(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


class ProxyServer:
    def __init__(self, kind: str, login=None):
        self.kind = kind
        self.login = login
        self.used: list[str] = []
        self._tcp = _Tcp(("127.0.0.1", 0), _Http if kind == "http" else _Socks)
        self._tcp.owner = self
        self._thread = threading.Thread(target=self._tcp.serve_forever, args=(0.05,), daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._tcp.shutdown()
        self._tcp.server_close()

    @property
    def url(self) -> str:
        return f"{self.kind}://127.0.0.1:{self._tcp.server_address[1]}"
