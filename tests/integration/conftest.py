import asyncio
import hashlib
from pathlib import Path

import pytest

from tezload.core import events as ev
from tezload.core.manager import DownloadManager
from tezload.core.models import Download, Status
from tezload.engine.config import EngineConfig
from tezload.storage.db import open_database
from tezload.storage.repositories import DownloadStore


class Rig:
    """A real manager with a real database, and short waits."""

    def __init__(self, tmp_path: Path):
        self.folder = tmp_path / "downloads"
        self.events: list = []
        self.db_path = tmp_path / "test.db"
        self.config = EngineConfig(
            retry_base=0.01,
            retry_cap=0.05,
            save_interval=0.1,
            progress_interval=0.05,
            min_split=64 * 1024,
            read_timeout=5,
        )
        self.logins = {}
        self.open()

    def open(self):
        self.db = open_database(self.db_path)
        self.store = DownloadStore(self.db)
        self.manager = DownloadManager(self.store, self.events.append, self.config, self.logins.get)

    async def add(self, url, name="", context=None, start_now=True, **fields) -> Download:
        item = Download(url, name, str(self.folder), **fields)
        await self.manager.add(item, context, start_now)
        return item

    async def get(self, url, name="", context=None, **fields) -> Download:
        item = await self.add(url, name, context, **fields)
        await self.manager.wait(item.id)
        return item

    async def reach(self, item, count, timeout=15):
        """Wait until the engine reports at least this many bytes."""
        async with asyncio.timeout(timeout):
            while self.progress(item) < count:
                assert item.status is not Status.FAILED, item.error_text
                await asyncio.sleep(0.01)

    def progress(self, item) -> int:
        for event in reversed(self.events):
            if isinstance(event, ev.ProgressChanged) and event.download_id == item.id:
                return event.done_bytes
        return 0

    def has(self, kind) -> bool:
        return any(isinstance(e, kind) for e in self.events)

    def path(self, item) -> Path:
        return Path(item.save_dir) / item.file_name

    def check(self, item, data: bytes):
        """The download is complete, identical, recorded, and left no part file behind."""
        assert item.status is Status.COMPLETED, (item.error_code, item.error_text)
        assert (
            hashlib.sha256(self.path(item).read_bytes()).digest() == hashlib.sha256(data).digest()
        )
        assert not list(self.folder.glob("*.tezpart"))
        saved = self.store.get(item.id)
        assert (saved.status, saved.done_bytes) == (Status.COMPLETED, len(data))


@pytest.fixture
async def rig(tmp_path):
    result = Rig(tmp_path)
    yield result
    await result.manager.close()
    result.db.close()
