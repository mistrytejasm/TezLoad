"""The Linux side of winsec.py: who owns a process, and who serves a socket.

The socket is in a folder that only this user can open, so no other user can reach it at all.
"""

import contextlib
import errno
import os
import socket
import stat
import struct
from pathlib import Path

LONGEST_WAIT = 0.5


def _folder() -> Path:
    """/run/user/<id> exists while the user is signed in. The path does not come from the
    environment, because the browser and the app must always find the same one."""
    usual = Path(f"/run/user/{os.getuid()}")
    if _is_private(usual):
        return usual
    other = Path(f"/tmp/tezload-{os.getuid()}")
    with contextlib.suppress(FileExistsError):
        other.mkdir(mode=0o700)
    if not _is_private(other):
        raise PermissionError(errno.EPERM, "another user owns the socket folder")
    return other


def _is_private(folder: Path) -> bool:
    try:
        info = folder.lstat()
    except OSError:
        return False
    return stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077


def address(name: str) -> str:
    return str(_folder() / f"{name}.sock")


def process_sid(pid: int) -> str:
    """The user that a process runs as. Raises OSError if we may not know."""
    return str(os.stat(f"/proc/{pid}").st_uid)


def user_sid() -> str:
    return str(os.getuid())


def pipe_server_pid(connection: socket.socket) -> int:
    data = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    return struct.unpack("3i", data)[0]


def allow_foreground(pid: int) -> None:
    """Linux has no such permission: the desktop decides which window comes to the front."""


@contextlib.contextmanager
def reserve_pipe(name: str):
    """Make sure that nobody serves this name. Raises OSError when somebody does.

    After a crash the file of the socket is still there, but nobody answers. Only then is it
    deleted. Two apps cannot do this at the same time, because of core/instance.py."""
    path = address(name)
    with contextlib.closing(socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)) as probe:
        probe.settimeout(LONGEST_WAIT)
        try:
            probe.connect(path)
        except FileNotFoundError:
            pass
        except ConnectionRefusedError:
            os.unlink(path)
        else:
            raise OSError(errno.EADDRINUSE, "the name is taken")
    yield
