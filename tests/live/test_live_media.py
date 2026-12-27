"""Real sites. Not part of the normal tests: .venv/Scripts/python.exe -m pytest -m live tests/live

Uses "Big Buck Bunny" (c) Blender Foundation, Creative Commons Attribution 3.0.
"""

import json
import subprocess
from pathlib import Path

import pytest

from tezload.core.manager import DownloadManager
from tezload.core.models import Download, Kind, MediaOptions, RequestContext, Status
from tezload.media.probe import probe_media
from tezload.media.tools import find_tools
from tezload.storage.db import open_database
from tezload.storage.repositories import DownloadStore

pytestmark = pytest.mark.live

YOUTUBE = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"


async def test_youtube_qualities_and_smallest_download(tmp_path):
    info = await probe_media(YOUTUBE, RequestContext())
    assert "Big Buck Bunny" in info.title
    videos = [f for f in info.formats if f.group == "video" and f.height]
    assert {144, 1080} <= {f.height for f in videos}
    smallest = min(videos, key=lambda f: (f.height, f.size or 0))
    sound = min((f for f in info.formats if f.group == "audio"), key=lambda f: f.size or 1e12)

    database = open_database(tmp_path / "live.db")
    manager = DownloadManager(DownloadStore(database), lambda event: None)
    item = Download(YOUTUBE, "bunny", str(tmp_path), Kind.MEDIA)
    item.media_options = MediaOptions(format_ids=[smallest.id, sound.id]).to_dict()
    try:
        await manager.add(item)
        await manager.wait(item.id)
    finally:
        await manager.close()
        database.close()
    assert item.status is Status.COMPLETED, (item.error_code, item.error_text)
    command = [str(find_tools().ffprobe), "-v", "error", "-show_streams", "-of", "json"]
    done = subprocess.run(
        [*command, str(Path(item.save_dir) / item.file_name)], capture_output=True, timeout=30
    )
    streams = {s["codec_type"]: s for s in json.loads(done.stdout)["streams"]}
    assert streams["video"]["height"] == smallest.height and "audio" in streams
