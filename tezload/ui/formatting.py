"""Sizes, speeds, times and dates as short texts."""

import datetime as dt

from tezload.core.models import Status
from tezload.ui.i18n import tr

UNKNOWN = "–"


def size(count: int | float | None) -> str:
    if count is None:
        return UNKNOWN
    if count < 1024:
        return f"{int(count)} B"
    for unit in ("KB", "MB", "GB", "TB"):
        count /= 1024
        if count < 1000 or unit == "TB":
            break
    return f"{count:.1f} {unit}" if count < 100 else f"{count:.0f} {unit}"


def speed(rate: float | None) -> str:
    return f"{size(rate)}/s" if rate else UNKNOWN


def network(rate: float) -> str:
    """Also in Mbit/s, because internet providers sell their speed in that unit."""
    megabits = rate * 8 / 1_000_000
    shown = f"{megabits:.1f}" if megabits < 10 else f"{megabits:.0f}"
    return f"{speed(rate) if rate >= 1 else '0 KB/s'} ({shown} Mbit/s)"


def duration(seconds: float | None) -> str:
    if seconds is None:
        return UNKNOWN
    total = max(0, round(seconds))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if days > 99:
        return UNKNOWN
    if days:
        return tr("time.days", d=days, h=hours)
    if hours:
        return tr("time.hours", h=hours, m=minutes)
    if minutes:
        return tr("time.minutes", m=minutes, s=secs)
    return tr("time.seconds", s=secs)


def clock(seconds: float | None) -> str:
    """Length of a video: 1:02:03 or 4:05."""
    if seconds is None:
        return ""
    minutes, secs = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{secs:02}" if hours else f"{minutes}:{secs:02}"


def when(iso: str | None) -> str:
    """A saved UTC time, shown in local time."""
    if not iso:
        return UNKNOWN
    try:
        moment = dt.datetime.fromisoformat(iso)
    except ValueError:
        return iso
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.UTC)
    return moment.astimezone().strftime("%Y-%m-%d %H:%M")


def percent(done: int, total: int | None, status: Status | None = None) -> float | None:
    if status is Status.COMPLETED:
        return 100.0
    if not total:
        return None
    return min(100.0, done * 100 / total)
