"""Shared data types. The values match the CHECK rules in the database."""

from dataclasses import dataclass, field
from enum import StrEnum


class Kind(StrEnum):
    HTTP = "http"
    FTP = "ftp"
    MEDIA = "media"


class Status(StrEnum):
    QUEUED = "queued"
    PROBING = "probing"
    DOWNLOADING = "downloading"
    PAUSED = "paused"
    MERGING = "merging"
    COMPLETED = "completed"
    FAILED = "failed"


ACTIVE = frozenset({Status.PROBING, Status.DOWNLOADING, Status.MERGING})

_STOP = {Status.PAUSED, Status.FAILED}
_NEXT: dict[Status, set[Status]] = {
    Status.QUEUED: {Status.PROBING, *_STOP},
    Status.PROBING: {Status.DOWNLOADING, Status.QUEUED, *_STOP},
    Status.DOWNLOADING: {Status.MERGING, Status.COMPLETED, Status.QUEUED, *_STOP},
    Status.MERGING: {Status.COMPLETED, Status.QUEUED, *_STOP},
    Status.PAUSED: {Status.QUEUED, Status.FAILED},
    Status.FAILED: {Status.QUEUED},
    Status.COMPLETED: {Status.QUEUED},  # "download again"
}


def can_change(old: Status, new: Status) -> bool:
    return new in _NEXT[old]


class ErrorCode(StrEnum):
    NETWORK = "network"
    HTTP_STATUS = "http_status"
    FILE_CHANGED = "file_changed"
    LINK_EXPIRED = "link_expired"
    DISK_FULL = "disk_full"
    DISK_ERROR = "disk_error"
    CHECKSUM = "checksum"
    AUTH = "auth"
    PROTECTED = "protected"
    TOOL = "tool"
    UNSUPPORTED = "unsupported"
    INTERNAL = "internal"


@dataclass(slots=True)
class SegmentState:
    id: int
    start: int
    end: int  # last byte, included
    pos: int  # next byte to write


@dataclass(slots=True)
class Credentials:
    """Never saved in the database. repr hides the password so it cannot reach a log."""

    username: str
    password: str = field(repr=False)


@dataclass(slots=True)
class RequestContext:
    """Secrets for one request. Kept in memory only, and hidden from repr."""

    referrer: str | None = None
    user_agent: str | None = None
    cookies: list[dict] = field(default_factory=list, repr=False)
    credentials: Credentials | None = field(default=None, repr=False)


@dataclass(slots=True)
class Download:
    url: str = field(repr=False)
    file_name: str
    save_dir: str
    kind: Kind = Kind.HTTP
    id: int | None = None
    final_url: str | None = field(default=None, repr=False)
    referrer: str | None = field(default=None, repr=False)
    temp_path: str | None = None
    total_bytes: int | None = None
    done_bytes: int = 0
    status: Status = Status.QUEUED
    resumable: bool = False
    etag: str | None = None
    last_modified: str | None = None
    category_id: int | None = None
    queue_id: int | None = None
    queue_order: int | None = None
    max_connections: int = 8
    speed_limit: int | None = None  # bytes per second
    media_options: dict | None = None
    checksum: str | None = None  # "sha256:..." or "md5:..."
    error_code: ErrorCode | None = None
    error_text: str | None = None
    created_at: str = ""
    completed_at: str | None = None
    segments: list[SegmentState] = field(default_factory=list)
