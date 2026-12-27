"""How fast this PC is downloading right now, all programs together.

Windows and Linux count the bytes of every network adapter. This only reads those counters: it
makes no traffic, and it cannot see what the bytes are or which program they belong to.
"""

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

from tezload.engine.transfer import SpeedMeter

_UP = 1
_HARDWARE, _FILTER = 1, 2  # bits of InterfaceAndOperStatusFlags


class _Row(ctypes.Structure):  # MIB_IF_ROW2 in netioapi.h
    _fields_ = [
        ("luid", ctypes.c_uint64),
        ("index", ctypes.c_uint32),
        ("guid", ctypes.c_ubyte * 16),
        ("alias", ctypes.c_uint16 * 257),
        ("description", ctypes.c_uint16 * 257),
        ("address_length", ctypes.c_uint32),
        ("address", ctypes.c_ubyte * 32),
        ("permanent_address", ctypes.c_ubyte * 32),
        ("mtu", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("tunnel_type", ctypes.c_uint32),
        ("media_type", ctypes.c_uint32),
        ("physical_medium", ctypes.c_uint32),
        ("access_type", ctypes.c_uint32),
        ("direction_type", ctypes.c_uint32),
        ("flags", ctypes.c_ubyte),
        ("oper_status", ctypes.c_uint32),
        ("admin_status", ctypes.c_uint32),
        ("media_connect_state", ctypes.c_uint32),
        ("network_guid", ctypes.c_ubyte * 16),
        ("connection_type", ctypes.c_uint32),
        ("transmit_link_speed", ctypes.c_uint64),
        ("receive_link_speed", ctypes.c_uint64),
        ("in_octets", ctypes.c_uint64),
        ("other_counters", ctypes.c_uint64 * 17),
    ]


class _Table(ctypes.Structure):
    _fields_ = [("count", ctypes.c_uint32), ("rows", _Row * 1)]


def received() -> dict[int, int] | None:
    """Bytes received by each real adapter that is connected. None: the system does not say.

    Only real adapters count. The bytes of a VPN also pass a real one, and Windows lists helper
    entries with the same numbers again."""
    if sys.platform != "win32":
        return _received_linux()
    table = ctypes.POINTER(_Table)()
    try:
        library = ctypes.WinDLL("iphlpapi")
        library.GetIfTable2.restype = wintypes.DWORD
        library.FreeMibTable.argtypes = [ctypes.c_void_p]
        library.FreeMibTable.restype = None
        if library.GetIfTable2(ctypes.byref(table)):
            return None
    except (OSError, AttributeError):
        return None
    try:
        first = ctypes.addressof(table.contents) + _Table.rows.offset
        rows = (_Row * table.contents.count).from_address(first)
        return {
            row.luid: row.in_octets
            for row in rows
            if row.oper_status == _UP and row.flags & _HARDWARE and not row.flags & _FILTER
        }
    finally:
        library.FreeMibTable(table)


def _received_linux(root: Path = Path("/sys/class/net")) -> dict[int, int] | None:
    """Only real adapters have a "device"; VPNs, bridges and the loop inside the PC have none."""
    found = {}
    try:
        for adapter in root.iterdir():
            try:
                if (adapter / "device").exists():
                    number = int((adapter / "ifindex").read_text())
                    found[number] = int((adapter / "statistics" / "rx_bytes").read_text())
            except (OSError, ValueError):
                continue  # it was unplugged at this moment
    except OSError:
        return None
    return found


class NetworkMeter:
    """Bytes per second over the same few seconds as the speed of a download."""

    def __init__(self, read=received):
        self._read = read
        self._last: dict[int, int] | None = None
        self._total = 0
        self._meter = SpeedMeter()

    def update(self) -> float | None:
        now = self._read()
        if now is None:
            return None
        # An adapter that has just connected, or that counts from zero again, must not look like
        # one huge download.
        for adapter, count in now.items():
            if self._last and adapter in self._last:
                self._total += max(0, count - self._last[adapter])
        self._last = now
        return self._meter.update(self._total)
