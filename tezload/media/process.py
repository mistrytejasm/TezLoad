"""Runs yt-dlp, Deno and ffmpeg: no window, no shell, and nothing left behind.

Windows: every program is put into a job before its first instruction runs. Ending the job ends the
whole process tree, and Windows also does that by itself when TezLoad crashes.

Linux: every program gets its own process group, together with a small guard. The guard waits for
the end of a pipe that only TezLoad holds. When TezLoad crashes, the pipe ends, and the guard ends
the group.
"""

import asyncio
import contextlib
import ctypes
import os
import secrets
import shutil
import signal
import subprocess
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from tezload import config
from tezload.core.models import ErrorCode
from tezload.engine.errors import DownloadError
from tezload.engine.transfer import run_to_end, wait_until_done

ERROR_LIMIT = 64 * 1024  # how much error text is kept (the end of it)
LINE_LIMIT = 1024 * 1024
_CREATE_SUSPENDED = 0x4
_KILL_ON_JOB_CLOSE = 0x2000
_ACCOUNTING, _EXTENDED_LIMITS = 1, 9


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("times", ctypes.c_int64 * 2),
        ("flags", wintypes.DWORD),
        ("sizes", ctypes.c_size_t * 2),
        ("active", wintypes.DWORD),
        ("affinity", ctypes.c_size_t),
        ("classes", wintypes.DWORD * 2),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("basic", _BasicLimits),
        ("io", ctypes.c_uint64 * 6),
        ("memory", ctypes.c_size_t * 4),
    ]


class _Accounting(ctypes.Structure):
    _fields_ = [("times", ctypes.c_int64 * 4), ("counts", wintypes.DWORD * 4)]


class _Job:
    """A Windows job object: a box that holds a program and everything it starts."""

    def __init__(self):
        kernel = self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel.SetInformationJobObject.argtypes = [
            *(wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        ]
        kernel.QueryInformationJobObject.argtypes = [
            *(wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
        ]
        kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimits()
        limits.basic.flags = _KILL_ON_JOB_CLOSE
        size = ctypes.sizeof(limits)
        if not kernel.SetInformationJobObject(
            self.handle, _EXTENDED_LIMITS, ctypes.byref(limits), size
        ):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def start(self, process: int) -> None:
        """Put the sleeping program into the job, then let it run."""
        if not self.kernel.AssignProcessToJobObject(self.handle, process):
            raise ctypes.WinError(ctypes.get_last_error())
        resume = ctypes.WinDLL("ntdll").NtResumeProcess
        resume.argtypes = [wintypes.HANDLE]
        if resume(process) != 0:
            raise OSError("The program could not be started")

    def active(self) -> int:
        info = _Accounting()
        size = ctypes.sizeof(info)
        good = self.kernel.QueryInformationJobObject(
            self.handle, _ACCOUNTING, ctypes.byref(info), size, None
        )
        return info.counts[2] if good else 0

    def kill(self) -> None:
        self.kernel.TerminateJobObject(self.handle, 1)

    def close(self) -> None:
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


# "$@" is the program with its arguments. They are passed on as they are, never read as commands.
_GUARD = '(read -r _; kill -KILL "-$$") <"/dev/fd/$0" >/dev/null 2>&1 & exec "$@"'


class _Group:
    """The same for Linux: a process group with a guard."""

    def __init__(self):
        self.end, self.hold = os.pipe()  # programs do not inherit `hold`
        self.leader: int | None = None

    def command(self, args: list[str]) -> list[str]:
        if not os.access(args[0], os.X_OK):
            raise OSError("The program cannot be started")
        return ["/bin/sh", "-c", _GUARD, str(self.end), *args]

    def start(self, leader: int) -> None:
        self.leader = leader

    def active(self) -> int:
        if self.leader is None:
            return 0
        try:
            os.killpg(self.leader, 0)
        except OSError:
            return 0
        return 1

    def kill(self) -> None:
        if self.leader is not None:
            with contextlib.suppress(OSError):
                os.killpg(self.leader, signal.SIGKILL)

    def close(self) -> None:
        for end in (self.end, self.hold):
            os.close(end)


async def _start(job, args: list[str], **options) -> asyncio.subprocess.Process:
    if config.WINDOWS:
        flags = subprocess.CREATE_NO_WINDOW | _CREATE_SUSPENDED
        return await asyncio.create_subprocess_exec(*args, creationflags=flags, **options)
    process = await asyncio.create_subprocess_exec(
        *job.command(args), start_new_session=True, pass_fds=[job.end], **options
    )
    job.start(process.pid)
    return process


@asynccontextmanager
async def running(
    args: list[str], cwd: Path | None = None, env: dict[str, str] | None = None
) -> AsyncIterator[asyncio.subprocess.Process]:
    """Start a program. When the block ends, for any reason, its whole tree is gone."""
    job = _Job() if config.WINDOWS else _Group()
    process = None
    try:
        try:
            process = await _start(
                job,
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                env=env if env is not None else tool_env(),
            )
            if config.WINDOWS:
                job.start(int(process._transport.get_extra_info("subprocess")._handle))
        except OSError as err:
            if process:
                process.kill()
            raise DownloadError(ErrorCode.TOOL, "A video tool could not be started") from err
        yield process
    finally:
        job.kill()
        try:
            if process:
                await run_to_end(_wait_for_end(process, job))
        finally:
            job.close()


async def _wait_for_end(process: asyncio.subprocess.Process, job: "_Job | _Group") -> None:
    async def drain(stream: asyncio.StreamReader) -> None:
        while await stream.read(65536):
            pass

    try:
        async with asyncio.timeout(10):
            await asyncio.gather(drain(process.stdout), drain(process.stderr))
            await process.wait()
            while job.active():  # its files stay locked until every child is gone
                await asyncio.sleep(0.01)
    except TimeoutError:
        pass


async def read_lines(stream: asyncio.StreamReader, use: Callable[[str], None]) -> None:
    """Call `use` for each line. Never stops reading, so the program can never get stuck."""
    rest = b""
    while block := await stream.read(65536):
        *lines, rest = (rest + block).split(b"\n")
        for line in lines:
            use(line.decode("utf-8", "replace").rstrip("\r"))
        if len(rest) > LINE_LIMIT:
            rest = b""
    if rest:
        use(rest.decode("utf-8", "replace"))


@dataclass
class Output:
    code: int
    out: bytes
    err: str


async def capture(
    args: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    limit: int = 64 * 1024 * 1024,
    timeout: float = 60,
) -> Output:
    """Run to the end and return what it printed."""
    out, err = bytearray(), bytearray()

    async def read_out(stream) -> None:
        while block := await stream.read(65536):
            out.extend(block)
            if len(out) > limit:
                raise DownloadError(ErrorCode.TOOL, "The answer of a video tool is too large")

    async def read_err(stream) -> None:
        while block := await stream.read(65536):
            err.extend(block)
            del err[:-ERROR_LIMIT]

    async with running(args, cwd, env) as process:
        readers = [
            asyncio.ensure_future(read_out(process.stdout)),
            asyncio.ensure_future(read_err(process.stderr)),
        ]
        try:
            async with asyncio.timeout(timeout):
                await asyncio.gather(*readers)
                code = await process.wait()
        except TimeoutError:
            raise DownloadError(ErrorCode.TOOL, "A video tool did not answer in time") from None
        finally:
            await stop_tasks(readers)
    return Output(code, bytes(out), err.decode("utf-8", "replace"))


async def stop_tasks(tasks: list[asyncio.Future]) -> None:
    for task in tasks:
        task.cancel()
    await wait_until_done(asyncio.gather(*tasks, return_exceptions=True))


def tool_env(temp: Path | None = None, proxy: str | None = None) -> dict[str, str]:
    """The environment for a tool. The proxy goes here, because other programs can easily see
    a command line, and the proxy address may hold a password."""
    env = {
        name: value
        for name, value in config.outside_env().items()
        if not name.upper().startswith(("_PYI", "_MEI", "PYTHON", "YTDLP"))
    }
    env["YTDLP_NO_PLUGINS"] = "1"
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # yt-dlp must not reuse our own unpacked files
    env["NoDefaultCurrentDirectoryInExePath"] = "1"
    if temp:
        env["DENO_DIR"] = str(temp / "deno")  # its cache is deleted together with the folder
        env["TEMP"] = env["TMP"] = env["TMPDIR"] = str(temp)
    if proxy:
        env = {name: value for name, value in env.items() if not name.upper().endswith("_PROXY")}
        env["HTTP_PROXY"] = env["HTTPS_PROXY"] = env["ALL_PROXY"] = proxy
    return env


# ---- private temporary folders ----

_live: set[Path] = set()
_cleaned: set[Path] = set()


def _temp_root() -> Path:
    return config.data_dir() / "media-temp"


@asynccontextmanager
async def private_folder() -> AsyncIterator[Path]:
    """A new folder for cookies and the tools' own temporary files. Always deleted afterwards."""
    root = _temp_root()
    if root not in _cleaned:
        await clean_leftovers()
    folder = root / secrets.token_hex(6)
    _live.add(folder)
    try:
        try:
            folder.mkdir(parents=True)
        except OSError as err:
            raise DownloadError(
                ErrorCode.DISK_ERROR, "Could not write to the TezLoad data folder"
            ) from err
        yield folder
    finally:
        try:
            await run_to_end(asyncio.to_thread(delete_tree, folder))
        finally:
            _live.discard(folder)


async def clean_leftovers() -> None:
    """Delete what a crash left behind. It can include a cookie file, so call this at start."""
    root = _temp_root()
    _cleaned.add(root)

    def work() -> None:
        if root.is_dir():
            for path in root.iterdir():
                if path not in _live:
                    delete_tree(path)

    await run_to_end(asyncio.to_thread(work))


def delete_tree(folder: Path) -> bool:
    """Files with secrets go first. Tries again, because virus scanners hold files for a moment."""
    for attempt in range(10):
        for file in folder.glob("*.txt"):
            with contextlib.suppress(OSError):
                file.unlink()
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return True
        time.sleep(0.05 * (attempt + 1))
    return False
