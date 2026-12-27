"""Typed messages between the UI and the engine. Frozen, so threads can share them safely."""

from dataclasses import dataclass, field

from tezload.core.models import (
    AfterAction,
    Download,
    ErrorCode,
    LinkInfo,
    RequestContext,
    SegmentState,
    Status,
)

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


@dataclass(frozen=True, slots=True)
class DownloadChanged:
    """Name, folder, category, queue or order changed. `download` is a copy."""

    download: Download


@dataclass(frozen=True, slots=True)
class ConfirmDownload:
    """The browser sent this download. It waits until the UI calls confirm() or remove()."""

    download_id: int
    info: LinkInfo
    checking: bool = False  # the server was slow; LinkChecked follows


@dataclass(frozen=True, slots=True)
class LinkChecked:
    """The late answer of a slow server, for a download that still waits for the user."""

    download_id: int
    info: LinkInfo


@dataclass(frozen=True, slots=True)
class BrowserDownloadStarted:
    """It started at once, because the user does not want to be asked first."""

    download_id: int


@dataclass(frozen=True, slots=True)
class ChooseLinks:
    """The browser sent many links. The UI shows the list; nothing is added yet."""

    links: tuple[tuple[str, str], ...] = field(repr=False)  # (url, text)
    context: RequestContext = field(default_factory=RequestContext, repr=False)


@dataclass(frozen=True, slots=True)
class QueueStateChanged:
    queue_id: int
    running: bool


@dataclass(frozen=True, slots=True)
class ListsChanged:
    """Categories, queues or settings changed. Ask for a new snapshot."""


@dataclass(frozen=True, slots=True)
class FinishCountdown:
    """seconds counts down from 60. 0 means it happens now, None means it was cancelled."""

    action: AfterAction
    seconds: int | None


@dataclass(frozen=True, slots=True)
class ExitRequested:
    pass


@dataclass(frozen=True, slots=True)
class BrowserConnected:
    browser: str
    version: str


@dataclass(frozen=True, slots=True)
class ShowWindow:
    """A second copy of the app was started."""


@dataclass(frozen=True, slots=True)
class ScanFinished:
    download_id: int
    clean: bool | None  # None: the scan could not run
    text: str


@dataclass(frozen=True, slots=True)
class GrabFound:
    job_id: int
    url: str = field(repr=False)
    file_name: str
    size: int | None


@dataclass(frozen=True, slots=True)
class GrabProgress:
    job_id: int
    pages_done: int
    pages_waiting: int
    found: int


@dataclass(frozen=True, slots=True)
class GrabFinished:
    job_id: int
    stopped: bool = False
    error_text: str | None = None


@dataclass(frozen=True, slots=True)
class ToolProgress:
    name: str
    done_bytes: int
    total_bytes: int | None


@dataclass(frozen=True, slots=True)
class NetworkSpeed:
    """Bytes per second that the whole PC receives now, all programs together."""

    speed: float


Event = (
    DownloadAdded
    | DownloadChanged
    | ConfirmDownload
    | LinkChecked
    | BrowserDownloadStarted
    | ChooseLinks
    | QueueStateChanged
    | ListsChanged
    | FinishCountdown
    | ExitRequested
    | BrowserConnected
    | ShowWindow
    | ScanFinished
    | GrabFound
    | GrabProgress
    | GrabFinished
    | ToolProgress
    | NetworkSpeed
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
