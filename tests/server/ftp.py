"""A tiny FTP server for tests: passive mode, resume, login, slow speed and dropped files."""

import socket
import socketserver
import threading
import time


class _Handler(socketserver.StreamRequestHandler):
    def say(self, text):
        self.wfile.write((text + "\r\n").encode())

    def handle(self):
        srv = self.server.owner
        user, allowed, rest, passive, private = "", srv.login is None, 0, None, False
        self.say("220 ready")
        try:
            while line := self.rfile.readline():
                command, _, value = line.decode().rstrip("\r\n").partition(" ")
                command = command.upper()
                srv.commands.append((command, "" if command == "PASS" else value))
                if command == "USER":
                    user = value
                    self.say("331 password please")
                elif command == "PASS":
                    allowed = srv.login is None or (user, value) == srv.login
                    self.say("230 welcome" if allowed else "530 wrong login")
                elif command == "AUTH" and srv.tls:
                    self.say("234 go on")
                    self.wfile.flush()
                    self.secure(srv.tls.wrap_socket(self.connection, server_side=True))
                elif command in ("PBSZ", "PROT") and srv.tls:
                    private = private or value == "P"
                    self.say("200 ok")
                elif command == "QUIT":
                    self.say("221 bye")
                    return
                elif not allowed:
                    self.say("530 log in first")
                elif command == "TYPE":
                    self.say("200 ok")
                elif command == "REST":
                    if srv.can_resume:
                        rest = int(value)
                        self.say("350 ok")
                    else:
                        self.say("502 not supported")
                elif command in ("SIZE", "MDTM", "RETR") and value not in srv.files:
                    self.say("550 no such file")
                elif command == "SIZE":
                    if srv.has_size:
                        self.say(f"213 {len(srv.files[value])}")
                    else:
                        self.say("502 not supported")
                elif command == "MDTM":
                    self.say(f"213 {srv.modified}")
                elif command in ("EPSV", "PASV"):
                    passive = socket.create_server(("127.0.0.1", 0))
                    port = passive.getsockname()[1]
                    if command == "EPSV":
                        self.say(f"229 ok (|||{port}|)")
                    else:
                        self.say(f"227 ok (127,0,0,1,{port >> 8},{port & 255})")
                elif command == "RETR":
                    self.send_file(srv, srv.files[value][rest:], passive, private)
                    rest = 0
                else:
                    self.say("502 not supported")
        except (ConnectionError, OSError):
            pass

    def secure(self, sock):
        self.connection = self.request = sock
        self.rfile, self.wfile = sock.makefile("rb"), sock.makefile("wb", 0)

    def send_file(self, srv, data, passive, private):
        self.say("150 here it comes")
        conn, _ = passive.accept()
        if private:
            conn = srv.tls.wrap_socket(conn, server_side=True)
            srv.encrypted_files += 1
        passive.close()
        limit = len(data)
        if srv.drop_times > 0 and srv.drop_after < limit:
            srv.drop_times -= 1
            limit = srv.drop_after
        with conn:
            began, sent = time.monotonic(), 0
            while sent < limit and not srv.stopping.is_set():
                piece = data[sent : min(sent + 16_384, limit)]
                conn.sendall(piece)
                sent += len(piece)
                if srv.rate:
                    srv.stopping.wait(max(0, began + sent / srv.rate - time.monotonic()))
        self.say("226 done" if sent == len(data) else "426 connection lost")


class _Tcp(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


class FtpServer:
    def __init__(self, login=None, tls=None):
        self.tls = tls  # an ssl.SSLContext makes AUTH TLS available
        self.encrypted_files = 0
        self.files: dict[str, bytes] = {}
        self.login = login
        self.can_resume = self.has_size = True
        self.modified = "20260101120000"
        self.rate = None
        self.drop_after = self.drop_times = 0
        self.commands: list[tuple[str, str]] = []
        self.stopping = threading.Event()
        self._tcp = _Tcp(("127.0.0.1", 0), _Handler)
        self._tcp.owner = self
        self._thread = threading.Thread(target=self._tcp.serve_forever, args=(0.05,), daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self.stopping.set()
        self._tcp.shutdown()
        self._tcp.server_close()

    def url(self, path: str, login: str = "") -> str:
        return f"ftp://{login}127.0.0.1:{self._tcp.server_address[1]}/{path}"
