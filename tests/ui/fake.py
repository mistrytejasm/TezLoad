"""An engine that only remembers what it was asked. Answers come from another thread, as in the
real app, so the tests also cover the way back to the UI thread."""

import copy
import os
from concurrent.futures import Future, ThreadPoolExecutor

from tezload import config
from tezload.core.api import Snapshot
from tezload.core.models import (
    MAIN_QUEUE,
    Category,
    Download,
    DuplicateInfo,
    LinkInfo,
    MediaFormat,
    MediaInfo,
    PlaylistEntry,
    Queue,
    SegmentState,
    Settings,
    Status,
    Subtitle,
    ToolStatus,
)

MB = 1024 * 1024


def full(*parts: str) -> str:
    """A full path that is valid on this system: C:\\a\\b or /a/b."""
    return "C:\\" + "\\".join(parts) if config.WINDOWS else "/" + "/".join(parts)


FOLDER = full("Users", "Test", "Downloads", "TezLoad")


def make_download(item_id: int, name: str = "", **values) -> Download:
    name = name or f"file-{item_id:04}.zip"
    base = {
        "url": f"https://example.com/files/{name}",
        "save_dir": FOLDER,
        "queue_id": MAIN_QUEUE,
        "queue_order": item_id,
        "created_at": f"2026-12-{1 + item_id % 27:02}T{item_id % 24:02}:15:00+00:00",
        "total_bytes": 50 * MB,
    }
    return Download(file_name=name, id=item_id, **{**base, **values})


def make_segments(total: int, count: int, part: float) -> list[SegmentState]:
    step = total // count
    return [
        SegmentState(
            i, i * step, (i + 1) * step - 1, i * step + int(step * min(1, part * (1.3 - i / 12)))
        )
        for i in range(count)
    ]


def make_categories() -> list[Category]:
    return [
        Category("Compressed", ["zip", "rar", "7z"], "Compressed", 1),
        Category("Documents", ["pdf", "docx", "txt"], "Documents", 2),
        Category("Music", ["mp3", "m4a", "flac"], "Music", 3),
        Category("Video", ["mp4", "mkv", "webm"], "Video", 4),
        Category("Programs", ["exe", "msi"], "Programs", 5),
    ]


VIDEO = MediaInfo(
    "https://video.example/watch?v=1",
    "River walk in the early morning",
    754,
    formats=(
        MediaFormat("22", "both", "mp4", 720, 1280, 30, "avc1.64001F", "mp4a.40.2", size=88 * MB),
        MediaFormat("18", "both", "mp4", 360, 640, 30, "avc1.42001E", "mp4a.40.2", size=31 * MB),
        MediaFormat("401", "video", "mp4", 2160, 3840, 60, "av01.0.13M", size=890 * MB),
        MediaFormat("337", "video", "webm", 2160, 3840, 60, "vp09.02", None, "HDR10", None, 10**9),
        MediaFormat("137", "video", "mp4", 1080, 1920, 30, "avc1.640028", size=210 * MB),
        MediaFormat("248", "video", "webm", 1080, 1920, 30, "vp9", size=150 * MB),
        MediaFormat(
            "140",
            "audio",
            "m4a",
            audio_codec="mp4a.40.2",
            bitrate=129.6,
            size=12 * MB,
            language="en",
            note="original",
        ),
        MediaFormat(
            "251",
            "audio",
            "webm",
            audio_codec="opus",
            bitrate=142.1,
            size=13 * MB,
            size_is_guess=True,
            language="en",
            note="original",
        ),
        MediaFormat("140-1", "audio", "m4a", audio_codec="mp4a.40.2", bitrate=130, language="hi"),
    ),
    subtitles=(
        Subtitle("en", "English", False),
        Subtitle("hi", "Hindi", False),
        Subtitle("gu", "Gujarati", True),
    ),
)
PLAYLIST = MediaInfo(
    "https://video.example/list/1",
    "Three short films",
    entries=tuple(
        PlaylistEntry(f"https://video.example/watch?v={n}", f"Part {n}", 60.0 * n)
        for n in range(1, 4)
    ),
)


class FakeService:
    """`calls` holds everything that was asked. `answers[name]` is a value, an exception,
    a function, or a Future that the test finishes itself."""

    def __init__(self, downloads=(), settings: Settings | None = None):
        self.calls: list[tuple] = []
        self.downloads = list(downloads)
        self.settings = settings or Settings(download_dir=FOLDER, wizard_done=True)
        self.queues = [Queue("Main", 3, id=MAIN_QUEUE), Queue("Night", 1, id=2)]
        self.categories = make_categories()
        self.running = {MAIN_QUEUE}
        self.stopped = 0
        self._pool = ThreadPoolExecutor(1)
        self.answers = {
            "snapshot": self._snapshot,
            "check_link": self._check_link,
            "check_duplicate": DuplicateInfo(None, False),
            "add": 99,
            "add_many": lambda urls, *_: len(urls),
            "save_settings": self._save_settings,
            "save_queue": lambda queue: queue.id or 77,
            "save_category": lambda category: category.id or 88,
            "probe_media": VIDEO,
            "add_media": [100],
            "browser_state": {},
            "register_browsers": ["Chrome", "Brave"],
            "tool_status": [
                ToolStatus("yt-dlp", "2026.12.01", "2026.12.20", True),
                ToolStatus("deno", "2.6.0", "2.6.0"),
                ToolStatus("ffmpeg", "8.0"),
            ],
            "update_tool": lambda name: ToolStatus(name, "2026.12.20", "2026.12.20", True),
            "roll_back_tool": lambda name: ToolStatus(name, "2026.12.01", "2026.12.20"),
            "start_grab": 5,
            "export_list": 3,
            "import_list": 2,
        }

    def _snapshot(self) -> Snapshot:
        return copy.deepcopy(
            Snapshot(self.downloads, self.categories, self.queues, self.settings, self.running)
        )

    def _check_link(self, url, _context=None) -> LinkInfo:
        return LinkInfo(url, "movie.zip", 700 * MB, True, 1, os.path.join(FOLDER, "Compressed"))

    def _save_settings(self, settings) -> None:
        self.settings = copy.deepcopy(settings)

    def call(self, name: str, *args) -> Future:
        self.calls.append((name, *args))
        answer = self.answers.get(name)
        if isinstance(answer, Future):
            return answer

        def work():
            if isinstance(answer, BaseException):
                raise answer
            return answer(*args) if callable(answer) else answer

        return self._pool.submit(work)

    def named(self, name: str) -> list[tuple]:
        return [call[1:] for call in self.calls if call[0] == name]

    def stop(self) -> None:
        self.stopped += 1


def sample_downloads() -> list[Download]:
    """A list with every status, for screenshots and tests."""
    big = 1430 * MB
    return [
        make_download(
            1,
            "ubuntu-26.04-desktop-amd64.iso",
            status=Status.DOWNLOADING,
            total_bytes=big,
            done_bytes=int(big * 0.46),
            resumable=True,
            segments=make_segments(big, 8, 0.46),
            category_id=1,
        ),
        make_download(
            2,
            "lecture-notes-operating-systems.pdf",
            status=Status.COMPLETED,
            total_bytes=8 * MB,
            done_bytes=8 * MB,
            category_id=2,
        ),
        make_download(3, "holiday-photos.zip", status=Status.QUEUED, category_id=1),
        make_download(
            4,
            "River walk in the early morning.mp4",
            status=Status.MERGING,
            total_bytes=310 * MB,
            done_bytes=310 * MB,
            category_id=4,
        ),
        make_download(
            5, "podcast-114.mp3", status=Status.PAUSED, done_bytes=30 * MB, category_id=3
        ),
        make_download(
            6,
            "driver-setup.exe",
            status=Status.FAILED,
            done_bytes=11 * MB,
            error_code="link_expired",
            error_text="The link has expired. Give a new link.",
            category_id=5,
        ),
        make_download(
            7,
            "live-recording.mkv",
            status=Status.DOWNLOADING,
            total_bytes=None,
            done_bytes=74 * MB,
            category_id=4,
        ),
    ]
