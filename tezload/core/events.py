"""Typed messages between the UI and the engine. Frozen, so threads can share them safely."""

from dataclasses import dataclass, field

from tezload.core.models import Download, ErrorCode, RequestContext, SegmentState, Status

# ---- Events: engine -> UI ----


@dataclass(frozen=True, slots=True)
class DownloadAdded:
    download: Download


@dataclass(frozen=True, slots=True)
class DownloadRemoved:
    download_id: int


@dataclass(frozen=True, slots=True)
class StatusChanged:
    download_id: int
    status: Status
    error_code: ErrorCode | None = None
    error_text: str | None = None


@dataclass(frozen=True, slots=True)
class ProgressChanged:
    download_id: int
    done_bytes: int
    total_bytes: int | None
    speed: float  # bytes per second
    eta_seconds: float | None
    connections: int
    segments: tuple[SegmentState, ...] = ()  # copies, never the engine's live objects


@dataclass(frozen=True, slots=True)
class FileChangedOnServer:
    """The user must choose: restart from zero, or cancel."""

    download_id: int


@dataclass(frozen=True, slots=True)
class ResumeUnavailable:
    download_id: int


Event = (
    DownloadAdded
    | DownloadRemoved
    | StatusChanged
    | ProgressChanged
    | FileChangedOnServer
    | ResumeUnavailable
)

# ---- Commands: UI -> engine ----


@dataclass(frozen=True, slots=True)
class AddDownload:
    download: Download
    context: RequestContext = field(default_factory=RequestContext)
    start_now: bool = True


@dataclass(frozen=True, slots=True)
class PauseDownload:
    download_id: int


@dataclass(frozen=True, slots=True)
class ResumeDownload:
    download_id: int


@dataclass(frozen=True, slots=True)
class RestartDownload:
    download_id: int


@dataclass(frozen=True, slots=True)
class RemoveDownload:
    download_id: int
    delete_file: bool = False


@dataclass(frozen=True, slots=True)
class RefreshLink:
    download_id: int
    url: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class SetSpeedLimit:
    bytes_per_second: int | None
    download_id: int | None = None  # None means the global limit


Command = (
    AddDownload
    | PauseDownload
    | ResumeDownload
    | RestartDownload
    | RemoveDownload
    | RefreshLink
    | SetSpeedLimit
)
