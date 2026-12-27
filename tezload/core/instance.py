"""Only one engine may use the data folder at a time, or two could write the same file."""

import os
from pathlib import Path

from tezload import config


class AlreadyRunning(Exception):
    pass


class InstanceLock:
    """Windows releases the lock by itself when the process ends, even after a crash."""

    def __init__(self, path: Path):
        self.path = path
        self._file = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not config.WINDOWS:  # the list has links in it, so other users must not read it
            self.path.parent.chmod(0o700)
        self._file = open(self.path, "a+b")  # noqa: SIM115
        try:
            if os.name == "nt":
                import msvcrt

                self._file.seek(0)
                msvcrt.locking(self._file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as err:
            self._file.close()
            raise AlreadyRunning from err
        return self

    def __exit__(self, *exc):
        self._file.close()
