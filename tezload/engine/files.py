"""Safe file names and the unfinished ".tezpart" file."""

import ctypes
import errno
import hashlib
import os
import re
import secrets
import shutil
import sys
import threading
import time
import unicodedata
from pathlib import Path

from tezload import config
from tezload.branding import PART_SUFFIX
from tezload.core.models import ErrorCode
from tezload.engine.errors import DownloadError

PART = PART_SUFFIX
_RESERVED = re.compile(r"^(con|prn|aux|nul|conin\$|conout\$|com[0-9¹²³]|lpt[0-9¹²³])$", re.I)
# Control characters, and marks that reverse text and can disguise "exe" as another type.
_HIDDEN = re.compile("[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")
_FULL = {errno.ENOSPC, errno.EDQUOT} if hasattr(errno, "EDQUOT") else {errno.ENOSPC}


def _units(text: str) -> int:
    """Windows counts UTF-16 units. Linux counts bytes, and Hindi letters need three each."""
    return len(text.encode("utf-16-le")) // 2 if config.WINDOWS else len(os.fsencode(text))


LONGEST = 180 if config.WINDOWS else 230  # leaves room for " (9999)" and ".tezpart"


def split_name(name: str) -> tuple[str, str]:
    stem, ext = os.path.splitext(name)
    if stem.lower().endswith(".tar"):
        stem, ext = stem[:-4], stem[-4:] + ext
    return stem, ext


def clean_name(name: str, longest: int = LONGEST) -> str:
    """Turn any text from a server or web page into one harmless file name.

    The Windows rules are used everywhere, because files are often copied to a Windows disk."""
    name = name.encode("utf-8", "ignore").decode("utf-8")
    name = unicodedata.normalize("NFC", name)
    name = name.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    name = _HIDDEN.sub("", name)
    name = re.sub(r'[<>:"|?*]', "_", name).strip().rstrip(". ")
    if not name:
        return "download"
    if _RESERVED.match(name.split(".", 1)[0].rstrip()):
        name = "_" + name
    if _units(name) > longest:
        stem, ext = split_name(name)
        if _units(ext) > 20:
            stem, ext = name, ""
        while stem and _units(stem) + _units(ext) > longest:
            stem = stem[:-1]
        name = (stem.rstrip(". ") or "download") + ext
    return name


def _choices(folder: Path, name: str):
    """name.ext, then name (1).ext, name (2).ext and so on, all inside the folder."""
    if config.WINDOWS:
        room = min(LONGEST, 259 - _units(str(folder)) - 1 - len(PART) - len(" (9999)"))
    else:
        room = LONGEST  # each name may have 255 bytes, wherever its folder is
    name = clean_name(name, max(20, room))
    stem, ext = split_name(name)
    yield name
    for number in range(1, 10_000):
        yield f"{stem} ({number}){ext}"


def drive_ready(folder: Path) -> bool:
    """False when the drive or network share is not connected. (Linux: a missing disk only shows as
    a missing folder.)"""
    return Path(folder.anchor).exists()


def reserve(folder: Path, name: str, overwrite: bool = False) -> tuple[str, Path]:
    """Create an empty part file whose final name is also free. Never touches existing files.
    With `overwrite` the final name may exist: it is replaced only when the download is complete."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        wanted = None
        for choice in _choices(folder, name):
            wanted = wanted or choice
            part = folder / (choice + PART)
            if not overwrite and (folder / choice).exists():
                continue
            try:
                os.close(os.open(part, os.O_CREAT | os.O_EXCL | os.O_RDWR))
            except FileExistsError:
                continue
            return wanted if overwrite else choice, part
    except OSError as err:
        raise disk_error(err) from err
    raise DownloadError(ErrorCode.DISK_ERROR, "Could not find a free file name")


_PRIVATE = re.compile(r"~tezload-[0-9a-f]{12}" + re.escape(PART))


def private_name() -> str:
    """For unfinished files of private windows: says nothing about the content, and can be found
    again after a crash."""
    return f"~tezload-{secrets.token_hex(6)}{PART}"


def reserve_private(folder: Path) -> Path:
    part = folder / private_name()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        part.touch(exist_ok=False)
    except OSError as err:
        raise disk_error(err) from err
    return part


def private_parts(folders: list[Path]) -> list[Path]:
    found = []
    for folder in dict.fromkeys(folders):
        try:
            found += [path for path in folder.iterdir() if _PRIVATE.fullmatch(path.name)]
        except OSError:
            pass  # not there, or the drive is not connected
    return found


def delete_private(path: Path) -> None:
    if not _PRIVATE.fullmatch(path.name) or path.is_symlink() or path.is_junction():
        return
    try:
        shutil.rmtree(path) if path.is_dir() else path.unlink()
    except OSError:
        pass  # in use; the next start tries again


def copy_safely(old: Path, new: Path) -> None:
    """The copy is really on the disk when this returns."""
    shutil.copyfile(old, new)
    with open(new, "r+b") as file:
        os.fsync(file.fileno())


def move_to_final(part: Path, folder: Path, name: str, overwrite: bool = False) -> Path:
    """Rename. Never replaces another file unless `overwrite` was chosen by the user.
    Blocks; call it from a helper thread."""
    for choice in _choices(folder, name):
        target = folder / choice
        for attempt in range(25):
            if target.exists() and not overwrite:
                break
            try:
                (os.replace if overwrite else _rename_new)(part, target)
                return target
            except FileExistsError:
                break
            except PermissionError as err:  # often a virus scanner reading the file
                if attempt == 24:
                    raise disk_error(err) from err
                time.sleep(0.2)
            except OSError as err:
                raise disk_error(err) from err
    raise DownloadError(ErrorCode.DISK_ERROR, "Could not find a free file name")


def _rename_new(old: Path, new: Path) -> None:
    """Rename, but fail when the new name exists. Windows does that by itself. Linux would silently
    replace the other file, so there the name is first taken with an empty file."""
    if config.WINDOWS:
        os.rename(old, new)
        return
    os.close(os.open(new, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    try:
        os.replace(old, new)
    except BaseException:
        os.unlink(new)
        raise


def mark_from_internet(path: Path) -> None:
    """Windows then warns before opening the file. Disks without this feature are fine too."""
    if sys.platform == "win32":
        try:
            with open(f"{path}:Zone.Identifier", "w", encoding="ascii") as mark:
                mark.write("[ZoneTransfer]\nZoneId=3\n")
        except OSError:
            pass


def disk_error(err: OSError) -> DownloadError:
    if err.errno in _FULL or getattr(err, "winerror", None) in (39, 112):
        return DownloadError(ErrorCode.DISK_FULL, "The disk is full")
    reason = err.strerror or type(err).__name__
    return DownloadError(ErrorCode.DISK_ERROR, f"Could not write the file: {reason}")


def parse_checksum(text: str) -> tuple[str, str]:
    """Accepts "sha256:<hex>", "md5:<hex>" or only the hex digits."""
    kind, _, digits = text.strip().lower().rpartition(":")
    lengths = {"md5": 32, "sha256": 64}
    kind = kind or {n: k for k, n in lengths.items()}.get(len(digits), "")
    if len(digits) != lengths.get(kind) or not re.fullmatch("[0-9a-f]+", digits):
        raise ValueError("The checksum must be a full MD5 or SHA-256 value")
    return kind, digits


def file_hash(path: Path, kind: str, stop: threading.Event) -> str:
    result = hashlib.new(kind, usedforsecurity=False)
    with open(path, "rb") as file:
        while not stop.is_set() and (block := file.read(4 * 1024 * 1024)):
            result.update(block)
    return result.hexdigest()


class PartFile:
    """The unfinished file. `sync` may run in a helper thread while writes continue."""

    def __init__(self, path: Path):
        self.path = path
        self._closing = threading.Lock()
        try:
            self._file = open(path, "r+b", buffering=0)  # noqa: SIM115
        except OSError as err:
            raise disk_error(err) from err

    @property
    def size(self) -> int:
        return os.fstat(self._file.fileno()).st_size

    def set_size(self, size: int) -> None:
        try:
            _set_length(self._file, size)
        except OSError as err:
            raise disk_error(err) from err

    def write_at(self, position: int, data: bytes) -> None:
        try:
            self._file.seek(position)
            view = memoryview(data)
            while view:
                view = view[self._file.write(view) :]
        except OSError as err:
            raise disk_error(err) from err

    def sync(self) -> bool:
        """Force the data onto the disk. False means the file was already closed."""
        with self._closing:
            if self._file.closed:
                return False
            try:
                os.fsync(self._file.fileno())
            except OSError as err:
                raise disk_error(err) from err
            return True

    def close(self) -> None:
        with self._closing:
            self._file.close()


def _set_length(file, size: int) -> None:
    """Change the length without writing zeros.

    Python's truncate() writes every zero on Windows, which takes many seconds for a large file.
    Marking the file as sparse also stops Windows from filling gaps before a write near the end.
    """
    if sys.platform != "win32":
        file.truncate(size)
        return
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    pointer, number = ctypes.c_void_p, ctypes.c_uint32
    handle = pointer(msvcrt.get_osfhandle(file.fileno()))

    control = kernel.DeviceIoControl
    control.argtypes = [pointer, number, pointer, number, pointer, number, pointer, pointer]
    set_sparse = 0x900C4
    # A disk that does not support this (such as FAT32) just says no, and that is fine.
    control(handle, set_sparse, None, 0, None, 0, ctypes.byref(number()), None)

    set_info = kernel.SetFileInformationByHandle
    set_info.argtypes = [pointer, ctypes.c_int, pointer, number]
    end_of_file = 6
    length = ctypes.c_int64(size)
    if not set_info(handle, end_of_file, ctypes.byref(length), ctypes.sizeof(length)):
        raise ctypes.WinError(ctypes.get_last_error())
