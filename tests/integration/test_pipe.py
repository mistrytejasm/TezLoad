"""The real pipe server and the real host program, with a fake engine behind them."""

import contextlib
import json
import os
import runpy
import socket
import struct
import subprocess
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import pytest

from tezload import config
from tezload.ipc import framing, pipe_client
from tezload.ipc.pipe_server import PipeServer, ask_to_show, pipe_name
from tezload.ipc.protocol import MAX_IN, MAX_OUT, success

HOST = Path(__file__).resolve().parents[2] / "native_host" / "host.py"


security = pipe_client.security


@contextlib.contextmanager
def foreign_pipe():
    """Somebody else already serves the name."""
    if config.WINDOWS:
        with security.reserve_pipe(pipe_name()):
            yield
        return
    path = security.address(pipe_name())
    with socket.socket(socket.AF_UNIX) as other:
        other.bind(path)
        other.listen()
        yield
    os.unlink(path)


@contextlib.contextmanager
def raw_pipe():
    if config.WINDOWS:
        with open(rf"\\.\pipe\{pipe_name()}", "r+b", buffering=0) as pipe:
            yield pipe
        return
    with socket.socket(socket.AF_UNIX) as connection:
        connection.connect(security.address(pipe_name()))
        with connection.makefile("rwb", buffering=0) as pipe:
            yield pipe


def request(kind="status", request_id="r1", **fields):
    return {"v": 1, "type": kind, "id": request_id, **fields}


def frame(obj) -> bytes:
    body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
    return struct.pack("=I", len(body)) + body


def frames(data: bytes) -> list:
    buffer, found = framing.FrameBuffer(), []
    buffer.feed(data)
    while (body := buffer.next()) is not None:
        found.append(json.loads(body))
    return found


def run_host(*messages, raw=None) -> list:
    data = raw if raw is not None else b"".join(frame(m) for m in messages)
    done = subprocess.run([sys.executable, str(HOST)], input=data, capture_output=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert done.stderr == b""
    return frames(done.stdout)


def exchange(obj, timeout=4.0):
    body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
    return json.loads(pipe_client.exchange(body, timeout))


class Engine:
    """Answers on its own thread, like the real one."""

    def __init__(self):
        self.pool = ThreadPoolExecutor(8)
        self.seen = []
        self.answer = lambda msg: success(msg["id"], {"type": msg["type"]})

    def handle(self, msg) -> Future:
        self.seen.append(msg)
        return self.pool.submit(self.answer, msg)


@pytest.fixture
def engine():
    result = Engine()
    yield result
    result.pool.shutdown(wait=False, cancel_futures=True)


@pytest.fixture
def app(qtbot, engine):
    server = PipeServer(engine.handle)
    assert server.start()
    yield server
    server.stop()


@pytest.fixture
def away(qtbot):
    """Runs a function on another thread while the Qt thread keeps working."""
    pool = ThreadPoolExecutor(24)

    def run(function, *args, count=1, **kwargs):
        jobs = [pool.submit(function, *args, **kwargs) for _ in range(count)]
        qtbot.waitUntil(lambda: all(j.done() for j in jobs), timeout=40_000)
        results = [j.result() for j in jobs]
        return results if count > 1 else results[0]

    yield run
    pool.shutdown(wait=False)


def code(reply):
    assert reply["ok"] is False
    return reply["error"]["code"]


# --- names -----------------------------------------------------------------


def test_the_name_follows_the_data_folder(monkeypatch, tmp_path):
    first = pipe_name()
    assert pipe_name() == first
    monkeypatch.setenv("TEZLOAD_HOME", str(tmp_path / "other"))
    assert pipe_name() != first


def test_a_taken_name_is_refused(qtbot, app, engine):
    assert PipeServer(engine.handle).start() is False


def test_a_name_taken_by_a_foreign_pipe_is_refused(qtbot, engine):
    with foreign_pipe():
        assert PipeServer(engine.handle).start() is False
    server = PipeServer(engine.handle)
    assert server.start()
    server.stop()


def test_stop_and_start_again(app, away):
    app.stop()
    assert app.start()
    assert away(exchange, request())["ok"]


# --- the pipe itself ---------------------------------------------------------


def test_request_and_reply(app, away, engine):
    assert away(exchange, request(extra=1)) == success("r1", {"type": "status"})
    assert engine.seen[0]["extra"] == 1


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (b"", "bad_request"),
        (b"garbage", "bad_request"),
        (b"\xff\xfe\x00", "bad_request"),
        (b"[" * 100_000, "bad_request"),
        (b"[]", "bad_request"),
        (request(v=2), "unsupported_version"),
        (request("format_disk"), "unsupported_type"),
        (request("add_download", url="file:///C:/x"), "unsupported_url"),
    ],
)
def test_bad_messages_never_reach_the_engine(app, away, engine, body, expected):
    assert code(away(exchange, body)) == expected
    assert engine.seen == []
    assert away(exchange, request())["ok"]


def _raise(*_):
    raise RuntimeError("secret detail")


@pytest.mark.parametrize("answer", [_raise, lambda m: None, lambda m: {"x": object()}])
def test_engine_errors_have_no_details(app, away, engine, answer):
    engine.answer = answer
    reply = away(exchange, request())
    assert code(reply) == "internal"
    assert reply["id"] == "r1"
    assert "secret" not in json.dumps(reply)


def test_an_error_before_there_is_a_future(qtbot, away):
    server = PipeServer(_raise)
    assert server.start()
    assert code(away(exchange, request())) == "internal"
    server.stop()


def test_a_cancelled_future(qtbot, away):
    future = Future()
    future.cancel()
    server = PipeServer(lambda msg: future)
    assert server.start()
    assert code(away(exchange, request())) == "internal"
    server.stop()


def test_a_large_request_passes_and_a_large_reply_is_replaced(app, away, engine):
    cookie = {"name": "a", "value": "x" * (MAX_IN - 2000), "domain": "a.b", "path": "/"}
    big = request("add_download", url="https://a.b/", cookies=[cookie])
    assert away(exchange, big)["ok"]
    engine.answer = lambda msg: success(msg["id"], {"x": "y" * MAX_OUT})
    assert code(away(exchange, request())) == "too_large"


def raw_talk(chunks, wait=0.0, read=True):
    """Sends raw bytes in pieces, then returns the first reply (or None)."""
    with raw_pipe() as pipe:
        for chunk in chunks:
            pipe.write(chunk)
            time.sleep(wait)
        return json.loads(framing.read_frame(pipe)) if read else None


def test_a_message_in_small_pieces(app, away):
    data = frame(request())
    pieces = [data[i : i + 7] for i in range(0, len(data), 7)]
    assert away(raw_talk, pieces, wait=0.005)["ok"]


def test_a_length_that_is_too_large(app, away):
    assert code(away(raw_talk, [struct.pack("<I", MAX_IN + 1)])) == "too_large"
    assert away(exchange, request())["ok"]


def test_clients_that_leave_early(app, away, engine):
    engine.answer = lambda msg: time.sleep(0.2) or success(msg["id"])
    away(raw_talk, [b"\x10"], read=False)
    away(raw_talk, [frame(request())[:9]], read=False)
    away(raw_talk, [frame(request())], read=False)
    assert away(exchange, request())["ok"]


def test_a_silent_client_is_dropped_and_blocks_nobody(app, away, qtbot, monkeypatch):
    monkeypatch.setattr(PipeServer, "IDLE_MS", 300)
    ended = threading.Event()

    def silent():
        with raw_pipe() as pipe:
            pipe.write(b"\x10\0")
            try:
                pipe.read(1)
            except OSError:
                pass
        ended.set()

    threading.Thread(target=silent, daemon=True).start()
    assert away(exchange, request())["ok"]
    qtbot.waitUntil(ended.is_set, timeout=5000)


def test_a_client_that_never_reads_is_dropped(app, away, engine, qtbot):
    engine.answer = lambda msg: success(msg["id"], {"x": "y" * (MAX_OUT - 100)})
    stop = threading.Event()

    def greedy():
        with raw_pipe() as pipe:
            try:
                for i in range(200):
                    pipe.write(frame(request(request_id=str(i))))
            except OSError:
                return
            stop.wait(10)

    threading.Thread(target=greedy, daemon=True).start()
    assert away(exchange, request())["ok"]
    qtbot.waitUntil(lambda: not app._clients, timeout=5000)
    # Its unsent answers (1 MiB each), what was running, and the good request above.
    assert len(engine.seen) <= app.MAX_UNSENT // MAX_OUT + 1 + app.MAX_RUNNING + 1
    stop.set()


def test_stop_while_a_request_is_running(app, away, engine, qtbot):
    release = threading.Event()
    engine.answer = lambda msg: release.wait(5) and success(msg["id"])
    result = []

    def ask():
        try:
            exchange(request())
        except pipe_client.PipeError as err:
            result.append(err.code)

    threading.Thread(target=ask, daemon=True).start()
    qtbot.waitUntil(lambda: bool(engine.seen), timeout=5000)
    app.stop()
    release.set()
    qtbot.waitUntil(lambda: bool(result), timeout=5000)
    assert result == ["app_not_running"]


# --- show ----------------------------------------------------------------------


def test_ask_to_show(app, away, engine):
    shown = []
    app.show_requested.connect(lambda: shown.append(1))
    assert away(ask_to_show) is True
    assert shown == [1]
    assert engine.seen == []


def test_ask_to_show_is_quick_without_an_app():
    start = time.perf_counter()
    assert ask_to_show() is False
    assert time.perf_counter() - start < 0.5


def test_a_server_of_another_user_is_not_trusted(app, away, engine, monkeypatch):
    monkeypatch.setattr(security, "process_sid", lambda pid: "S-1-5-21-1-2-3-1001")
    with pytest.raises(pipe_client.PipeError) as err:
        away(exchange, request())
    assert err.value.code == "app_not_running"
    assert away(ask_to_show) is False
    assert engine.seen == []


# --- the host program ------------------------------------------------------------


def test_host_one_message(app, away):
    assert away(run_host, request()) == [success("r1", {"type": "status"})]


def test_host_stays_open_for_many_messages(app, away):
    def talk():
        with subprocess.Popen(
            [sys.executable, str(HOST)], stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as host:
            for i in range(5):
                host.stdin.write(frame(request(request_id=f"m{i}")))
                host.stdin.flush()
                assert json.loads(framing.read_frame(host.stdout))["id"] == f"m{i}"
            host.stdin.close()
            assert host.stdout.read() == b""
            return host.wait(10)

    assert away(talk) == 0


def test_a_slow_request_does_not_hold_up_the_next(app, away, engine):
    engine.answer = lambda msg: time.sleep(1.0 if msg["id"] == "slow" else 0) or success(msg["id"])
    replies = away(run_host, request(request_id="slow"), request(request_id="fast"))
    assert [r["id"] for r in replies] == ["fast", "slow"]


def test_host_without_an_app():
    start = time.perf_counter()
    assert [code(r) for r in run_host(request())] == ["app_not_running"]
    assert time.perf_counter() - start < 3


def test_host_when_the_app_hangs(app, away, engine):
    release = threading.Event()
    engine.answer = lambda msg: release.wait(20)
    start = time.perf_counter()
    assert [code(r) for r in away(run_host, request())] == ["timeout"]
    assert 3.5 < time.perf_counter() - start < 5
    release.set()


def test_host_refuses_show_and_garbage(app, away, engine):
    shown = []
    app.show_requested.connect(lambda: shown.append(1))
    replies = away(
        run_host, {"type": "show"}, request("show"), b"garbage", b"[" * 100_000, request()
    )
    failed = [code(r) for r in replies if not r["ok"]]
    assert sorted(failed) == ["bad_request"] * 3 + ["unsupported_type"]
    assert [r["id"] for r in replies if r["ok"]] == ["r1"]
    assert shown == [] and len(engine.seen) == 1


def test_host_skips_a_message_that_is_too_large(app, away):
    replies = away(run_host, b"x" * (MAX_IN + 1), request())
    assert code(replies[0]) == "too_large"
    assert replies[1]["ok"]


def test_host_with_a_cut_message(app, away):
    assert away(run_host, raw=frame(request())[:-3]) == []


def test_twenty_hosts_at_once(app, away, engine):
    replies = away(run_host, request(), count=20)
    assert replies == [[success("r1", {"type": "status"})]] * 20
    assert len(engine.seen) == 20


def test_host_log_has_no_private_data_and_a_size_limit(app, away):
    log = config.log_dir() / "host.log"
    log.parent.mkdir(parents=True)
    log.write_text("old\n" * 200_000)
    cookie = {"name": "sid", "value": "SECRETCOOKIE", "domain": "a.b", "path": "/"}
    msg = request("add_download", url="https://a.b/f?token=SECRETTOKEN", cookies=[cookie])
    away(run_host, msg, request("SECRETTYPE", request_id="SECRETID"))
    text = log.read_text("utf-8")
    assert "add_download ok" in text
    assert "unsupported_type" in text
    assert "SECRET" not in text and "a.b" not in text
    assert len(text) < 1000


def test_no_log_line_is_lost_when_threads_write_together():
    host = runpy.run_path(str(HOST), run_name="check")
    log = config.log_dir() / "host.log"
    log.parent.mkdir(parents=True)
    for _ in range(20):
        log.write_text("old\n" * 100_000)
        threads = [
            threading.Thread(target=host["write_log"], args=("status", "ok")) for _ in range(8)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert log.read_text("utf-8").count("status ok") == 8


def test_host_starts_light():
    script = (
        "import runpy, sys; runpy.run_path(sys.argv[1], run_name='check');"
        "bad = {'PySide6', 'httpx', 'asyncio', 'keyring', 'sqlite3'} & set(sys.modules);"
        "sys.exit(str(bad) if bad else 0)"
    )
    done = subprocess.run([sys.executable, "-c", script, str(HOST)], capture_output=True)
    assert done.returncode == 0, done.stderr
