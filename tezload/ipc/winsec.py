"""Small Windows security calls: who owns a process, and who serves a pipe."""

import contextlib
import ctypes
import os
from ctypes import wintypes

PIPE_PREFIX = "\\\\.\\pipe\\"

_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_advapi = ctypes.WinDLL("advapi32", use_last_error=True)
_user = ctypes.WinDLL("user32")

_HANDLE_P = ctypes.POINTER(wintypes.HANDLE)
_DWORD_P = ctypes.POINTER(wintypes.DWORD)


def _declare(function, result, *args):
    function.restype, function.argtypes = result, args
    return function


_open_process = _declare(
    _kernel.OpenProcess, wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD
)
_close = _declare(_kernel.CloseHandle, wintypes.BOOL, wintypes.HANDLE)
_free = _declare(_kernel.LocalFree, ctypes.c_void_p, ctypes.c_void_p)
_server_pid = _declare(
    _kernel.GetNamedPipeServerProcessId, wintypes.BOOL, wintypes.HANDLE, _DWORD_P
)
_create_pipe = _declare(
    _kernel.CreateNamedPipeW,
    wintypes.HANDLE,
    wintypes.LPCWSTR,
    *[wintypes.DWORD] * 6,
    ctypes.c_void_p,
)
_open_token = _declare(
    _advapi.OpenProcessToken, wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD, _HANDLE_P
)
_token_info = _declare(
    _advapi.GetTokenInformation,
    wintypes.BOOL,
    wintypes.HANDLE,
    ctypes.c_int,
    ctypes.c_void_p,
    wintypes.DWORD,
    _DWORD_P,
)
_sid_to_text = _declare(
    _advapi.ConvertSidToStringSidW,
    wintypes.BOOL,
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_void_p),
)
_text_to_descriptor = _declare(
    _advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW,
    wintypes.BOOL,
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.POINTER(ctypes.c_void_p),
    ctypes.c_void_p,
)
_allow_foreground = _declare(_user.AllowSetForegroundWindow, wintypes.BOOL, wintypes.DWORD)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TOKEN_USER = 1
PIPE_ACCESS_DUPLEX = 0x3
FILE_FLAG_FIRST_PIPE_INSTANCE = 0x80000
FILE_FLAG_OVERLAPPED = 0x40000000
PIPE_UNLIMITED_INSTANCES = 255
INVALID_HANDLE = ctypes.c_void_p(-1).value


class _SecurityAttributes(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.DWORD),
        ("descriptor", ctypes.c_void_p),
        ("inherit", wintypes.BOOL),
    ]


def _check(ok) -> None:
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def process_sid(pid: int) -> str:
    """The user (SID) a process runs as. Raises OSError if we may not know."""
    process = _open_process(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    _check(process)
    token = wintypes.HANDLE()
    try:
        _check(_open_token(process, TOKEN_QUERY, ctypes.byref(token)))
    finally:
        _close(process)
    try:
        size = wintypes.DWORD()
        _token_info(token, TOKEN_USER, None, 0, ctypes.byref(size))
        info = ctypes.create_string_buffer(size.value)
        _check(_token_info(token, TOKEN_USER, info, size, ctypes.byref(size)))
        # TOKEN_USER starts with a pointer to the SID.
        sid = ctypes.cast(info, ctypes.POINTER(ctypes.c_void_p))[0]
        text = ctypes.c_void_p()
        _check(_sid_to_text(sid, ctypes.byref(text)))
        try:
            return ctypes.wstring_at(text.value)
        finally:
            _free(text)
    finally:
        _close(token)


def user_sid() -> str:
    return process_sid(os.getpid())


def pipe_server_pid(handle: int) -> int:
    pid = wintypes.DWORD()
    _check(_server_pid(handle, ctypes.byref(pid)))
    return pid.value


def allow_foreground(pid: int) -> None:
    """Without this, Windows does not let the running app bring its window to the front."""
    _allow_foreground(pid)


@contextlib.contextmanager
def reserve_pipe(name: str):
    """Hold a pipe name, for this user only. Raises OSError when anyone else already has it."""
    descriptor = ctypes.c_void_p()
    rule = f"D:P(A;;GA;;;{user_sid()})"
    _check(_text_to_descriptor(rule, 1, ctypes.byref(descriptor), None))
    try:
        security = _SecurityAttributes(ctypes.sizeof(_SecurityAttributes), descriptor, False)
        flags = PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED | FILE_FLAG_FIRST_PIPE_INSTANCE
        handle = _create_pipe(
            PIPE_PREFIX + name,
            flags,
            0,
            PIPE_UNLIMITED_INSTANCES,
            0,
            0,
            0,
            ctypes.byref(security),
        )
        _check(handle != INVALID_HANDLE)
    finally:
        _free(descriptor)
    try:
        yield
    finally:
        _close(handle)
