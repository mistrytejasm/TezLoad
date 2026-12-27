"""Native messaging host: passes checked messages from the browser to the app, and answers back.

The browser starts it, either for one message or for a longer connection. It ends when the browser
closes its input. Never print here: stray output breaks the protocol.
"""

import contextlib
import os
import sys
import threading
import time
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tezload import config
from tezload.ipc import framing, pipe_client
from tezload.ipc.protocol import TYPES, ProtocolError, failure, validate_request

REPLY_TIMEOUT = 4.0  # the extension gives up after 5 seconds
MAX_PARALLEL = 32
MAX_LOG = 256 * 1024
_log_lock = threading.Lock()

TEXTS = {
    "app_not_running": "TezLoad is not running.",
    "timeout": "TezLoad did not answer in time.",
    "internal": "Something went wrong in TezLoad.",
}


def write_log(kind: str, result: str) -> None:
    """Only the message type and an error code. Never links, cookies or ids."""
    with _log_lock, contextlib.suppress(OSError):
        path = config.log_dir() / "host.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > MAX_LOG:
            with contextlib.suppress(OSError):  # another host has it open; the next line retries
                os.replace(path, path.with_suffix(".old.log"))
        with open(path, "a", encoding="utf-8") as file:
            file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {kind} {result}\n")


class Host:
    def __init__(self, source, sink):
        self.source = source
        self.sink = sink
        self.write_lock = threading.Lock()
        self.slots = threading.Semaphore(MAX_PARALLEL)

    def run(self) -> None:
        jobs: list[threading.Thread] = []
        while True:
            try:
                body = framing.read_frame(self.source)
            except framing.TooLarge:
                self.refuse("", "unknown", "too_large", "The message is too large.")
                continue
            except OSError:
                break
            if body is None:
                break
            # One slow answer must not hold up the others, so each message gets its own thread.
            self.slots.acquire()
            jobs = [job for job in jobs if job.is_alive()]
            jobs.append(threading.Thread(target=self.serve, args=(body,), daemon=True))
            jobs[-1].start()
        for job in jobs:  # each one ends by itself within REPLY_TIMEOUT
            job.join()

    def serve(self, body: bytes) -> None:
        msg, kind = None, "unknown"
        try:
            msg = framing.decode(body)
            if isinstance(msg, dict) and isinstance(msg.get("type"), str) and msg["type"] in TYPES:
                kind = msg["type"]
            validate_request(msg)
            reply = pipe_client.exchange(body, REPLY_TIMEOUT)
            answer = framing.decode(reply)
            if not isinstance(answer, dict) or answer.get("id") != msg["id"]:
                raise pipe_client.PipeError("internal")
            self.send(reply)
            write_log(kind, "ok" if answer.get("ok") is True else "refused by the app")
        except ProtocolError as err:
            self.refuse(framing.request_id(msg), kind, err.code, err.message)
        except pipe_client.PipeError as err:
            self.refuse(framing.request_id(msg), kind, err.code, TEXTS[err.code])
        except ValueError:
            self.refuse("", kind, "bad_request", "The message is not valid JSON.")
        except Exception:
            self.refuse(framing.request_id(msg), kind, "internal", TEXTS["internal"])
        finally:
            self.slots.release()

    def refuse(self, request_id: str, kind: str, code: str, text: str) -> None:
        write_log(kind, code)
        self.send(framing.encode(failure(request_id, code, text)))

    def send(self, body: bytes) -> None:
        # An OSError means that the browser has closed the connection.
        with self.write_lock, contextlib.suppress(OSError):
            framing.write_frame(self.sink, body)


def main() -> int:
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    sys.stdout = sys.stderr  # a forgotten print() can no longer damage the protocol
    Host(source, sink).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
