"""What the UI may ask the engine to do. `core/service.py` implements it.

The UI never awaits these directly. It calls `service.call("name", *args)`, which runs the method
on the engine thread and returns a `concurrent.futures.Future`. Cancelling that future cancels the
work. Failures are raised as `DownloadError` (`code`, `message`). Results are copies.
"""

from dataclasses import dataclass, field
from typing import Protocol

from tezload.core.models import (
    Category,
    Credentials,
    Download,
    DuplicateInfo,
    GrabOptions,
    LinkInfo,
    MediaInfo,
    MediaOptions,
    OnDuplicate,
    Queue,
    RequestContext,
    Settings,
    ToolStatus,
)


@dataclass(slots=True)
class Snapshot:
    downloads: list[Download]
    categories: list[Category]
    queues: list[Queue]
    settings: Settings
    running_queues: set[int] = field(default_factory=set)


class Api(Protocol):
    async def snapshot(self) -> Snapshot: ...

    # Adding
    async def check_link(self, url: str, context: RequestContext | None = None) -> LinkInfo:
        """Ask the server for the name and size. Also chooses the category and folder."""

    async def check_duplicate(self, url: str, save_dir: str, file_name: str) -> DuplicateInfo: ...

    async def add(
        self,
        download: Download,
        context: RequestContext | None = None,
        start_now: bool = True,
        on_duplicate: OnDuplicate = OnDuplicate.RENAME,
    ) -> int | None:
        """start_now=False leaves it "queued" in its queue. None means it was skipped."""

    async def add_many(
        self, urls: list[str], queue_id: int, context: RequestContext | None = None
    ) -> int:
        """Batch, "all links" and grabber results. Sorted into categories. Returns the count."""

    async def confirm(self, download: Download, start_now: bool, on_duplicate: OnDuplicate) -> None:
        """Answer to ConfirmDownload, with the user's changes. To refuse, call remove()."""

    # Running
    async def pause(self, item_id: int) -> None: ...
    async def resume(self, item_id: int) -> None:
        """Starts at once, also when its queue is full."""

    async def restart(self, item_id: int) -> None: ...
    async def remove(self, item_id: int, delete_file: bool = False) -> None: ...
    async def refresh_link(self, item_id: int, url: str) -> None: ...
    async def pause_all(self) -> None: ...
    async def resume_all(self) -> None:
        """Puts every paused download back into its queue and starts those queues."""

    async def set_speed_limit(self, rate: int | None, item_id: int | None = None) -> None: ...
    async def edit(self, download: Download) -> None:
        """Change the name, folder, category, queue, connections or checksum while not running."""

    # Organising
    async def save_category(self, category: Category) -> int: ...
    async def delete_category(self, category_id: int) -> None: ...
    async def save_queue(self, queue: Queue) -> int: ...
    async def delete_queue(self, queue_id: int) -> None:
        """Its downloads move to the main queue."""

    async def start_queue(self, queue_id: int) -> None: ...
    async def stop_queue(self, queue_id: int) -> None:
        """Pauses its running downloads and leaves them queued."""

    async def move(self, item_ids: list[int], queue_id: int, before_id: int | None) -> None:
        """Drag and drop. before_id=None puts them at the end."""

    async def cancel_finish(self) -> None:
        """Stops the 60 second countdown."""

    async def save_settings(self, settings: Settings) -> None: ...
    async def save_login(self, address: str, login: Credentials | None) -> None:
        """For a site or a proxy. None deletes it."""

    async def export_list(self, path: str) -> int: ...
    async def import_list(self, path: str) -> int:
        """Returns how many were added. Links already in the list are skipped."""

    # Video
    async def probe_media(
        self, url: str, context: RequestContext | None = None, longest: int = 5000
    ) -> MediaInfo:
        """May take a minute. `longest` limits how many videos of a playlist are listed."""

    async def add_media(
        self,
        info: MediaInfo,
        options: MediaOptions,
        save_dir: str | None = None,
        entries: list[int] | None = None,
        start_now: bool = True,
        file_name: str = "",
        context: RequestContext | None = None,
        hold: bool = False,
    ) -> list[int]:
        """`entries` are positions in info.entries for a playlist: one download for each.
        `hold` keeps it waiting for confirm()."""

    async def tool_status(self, check: bool = False) -> list[ToolStatus]:
        """check=True asks the official release pages for the latest versions."""

    async def update_tool(self, name: str) -> ToolStatus: ...
    async def roll_back_tool(self, name: str) -> ToolStatus: ...

    # Grabber
    async def start_grab(self, options: GrabOptions) -> int: ...
    async def stop_grab(self, job_id: int) -> None: ...

    # Browser
    async def browser_state(self) -> dict[str, str]:
        """Browsers that said hello since the app started: name -> extension version."""

    async def register_browsers(self) -> list[str]:
        """Write the native host files and registry keys again. Returns the browser names."""
