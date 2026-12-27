"""Shared data types. The values match the CHECK rules in the database."""

from dataclasses import asdict, dataclass, field, fields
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
    private: bool = False  # from a private window: never written to the database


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
    overwrite: bool = False  # replace an existing file with the same name when finished
    error_code: ErrorCode | None = None
    error_text: str | None = None
    created_at: str = ""
    completed_at: str | None = None
    segments: list[SegmentState] = field(default_factory=list)

    @property
    def private(self) -> bool:
        """Private downloads have negative ids and are forgotten when the app closes."""
        return self.id is not None and self.id < 0


# ---- organising ----


@dataclass(slots=True)
class Category:
    name: str
    extensions: list[str]  # without a dot, lower case
    folder: str  # a full path, or a name inside the download folder
    id: int | None = None


class AfterAction(StrEnum):
    EXIT = "exit"
    SLEEP = "sleep"
    SHUTDOWN = "shutdown"


@dataclass(slots=True)
class Schedule:
    start: str  # "HH:MM", local time
    stop: str | None = None  # "HH:MM"; earlier than start means the next day
    days: list[int] = field(default_factory=list)  # 0 = Monday; used when `date` is None
    date: str | None = None  # "YYYY-MM-DD" for a one-time schedule


@dataclass(slots=True)
class Queue:
    name: str
    max_active: int = 3
    schedule: Schedule | None = None
    after_action: AfterAction | None = None
    id: int | None = None


MAIN_QUEUE = 1  # always exists and cannot be deleted


@dataclass(slots=True)
class Settings:
    """Everything the user can change. Unknown saved names are ignored."""

    download_dir: str = ""  # filled in by the engine when empty
    theme: str = "system"  # system, light, dark
    language: str = "en"  # en, hi, gu
    max_connections: int = 8
    speed_limit: int | None = None  # bytes per second, for all downloads together
    proxy: str | None = None  # None follows Windows
    start_with_windows: bool = False
    close_to_tray: bool = True
    notifications: bool = True
    watch_clipboard: bool = False
    scan_after_download: bool = False
    capture_enabled: bool = True  # downloads from the browser
    confirm_browser_downloads: bool = True  # show the "Add download" dialog for them
    show_progress: bool = True  # a window for each download that the user starts
    wizard_done: bool = False

    @classmethod
    def from_dict(cls, data: dict) -> "Settings":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class LinkInfo:
    """What a check of a link found, for the "Add download" dialog."""

    url: str = field(repr=False)
    file_name: str
    size: int | None
    resumable: bool
    category_id: int | None
    save_dir: str
    formats: tuple["MediaFormat", ...] = ()  # a video: the qualities that were picked
    convert_audio: str | None = None


class OnDuplicate(StrEnum):
    RENAME = "rename"
    OVERWRITE = "overwrite"
    RESUME = "resume"  # continue the download that is already in the list
    SKIP = "skip"


@dataclass(frozen=True, slots=True)
class DuplicateInfo:
    download_id: int | None  # the same link is already in the list
    file_exists: bool  # a file with this name is already in the folder

    def __bool__(self) -> bool:
        return self.download_id is not None or self.file_exists


# ---- video and audio ----


@dataclass(frozen=True, slots=True)
class MediaFormat:
    id: str
    group: str  # "both" (video + audio), "video", "audio"
    ext: str
    height: int | None = None
    width: int | None = None
    fps: float | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    hdr: str | None = None  # None means normal (SDR)
    bitrate: float | None = None  # kbit/s
    size: int | None = None
    size_is_guess: bool = False
    language: str | None = None
    note: str = ""


@dataclass(frozen=True, slots=True)
class Subtitle:
    language: str
    name: str
    automatic: bool


@dataclass(frozen=True, slots=True)
class PlaylistEntry:
    url: str = field(repr=False)
    title: str
    duration: float | None = None


@dataclass(frozen=True, slots=True)
class MediaInfo:
    url: str = field(repr=False)
    title: str
    duration: float | None = None
    formats: tuple[MediaFormat, ...] = ()
    subtitles: tuple[Subtitle, ...] = ()
    entries: tuple[PlaylistEntry, ...] = ()  # filled only for a playlist


@dataclass(slots=True)
class MediaOptions:
    """Saved in Download.media_options as a dict."""

    format_ids: list[str] = field(default_factory=list)  # 1 or 2 exact IDs
    max_height: int | None = None  # playlists: best quality up to this height
    audio_only: bool = False
    convert_audio: str | None = None  # mp3, m4a, flac, wav; None keeps the original
    subtitles: list[str] = field(default_factory=list)  # languages
    automatic_subtitles: bool = False
    thumbnail: bool = False
    tags: bool = False

    @classmethod
    def from_dict(cls, data: dict | None) -> "MediaOptions":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in (data or {}).items() if k in known})

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ToolStatus:
    name: str  # yt-dlp, deno, ffmpeg
    installed: str | None  # version
    latest: str | None = None  # None: not checked yet
    can_roll_back: bool = False


# ---- website grabber ----


@dataclass(slots=True)
class GrabOptions:
    url: str = field(repr=False)
    depth: int = 1  # 0: only the start page
    extensions: list[str] = field(default_factory=list)  # empty: every non-page file
    same_site: bool = True
    delay: float = 0.5  # seconds between requests
    max_pages: int = 500
