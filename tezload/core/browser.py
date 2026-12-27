"""Answers messages from the browser extension. They were already checked by ipc/protocol.py."""

import asyncio
import logging
import secrets
import time
from dataclasses import dataclass, replace

from tezload.branding import APP_VERSION
from tezload.core import events as ev
from tezload.core.models import (
    MAIN_QUEUE,
    Download,
    ErrorCode,
    LinkInfo,
    MediaFormat,
    MediaInfo,
    MediaOptions,
    RequestContext,
    Status,
)
from tezload.engine.errors import DownloadError
from tezload.engine.files import clean_name
from tezload.engine.net import name_from
from tezload.ipc.protocol import VERSION, ProtocolError, failure, success, validate_request

log = logging.getLogger(__name__)
PAGE = 100
MAX_PROBES = 20
PROBE_LIFE = 30 * 60
TOO_LATE = 3500  # milliseconds; after 5 seconds the browser downloads the file itself
CHECK_TIME = 3  # seconds to look up a size before the dialog opens anyway
LONG_CHECK = 60  # after that the size stays unknown


@dataclass
class _Probe:
    task: asyncio.Task
    context: RequestContext
    began: float


class BrowserRequests:
    def __init__(self, engine):
        self.engine = engine
        self.browsers: dict[str, str] = {}
        self._probes: dict[str, _Probe] = {}
        self._checks: set[asyncio.Task] = set()

    async def handle(self, msg: dict) -> dict:
        request_id = msg.get("id") if isinstance(msg, dict) else None
        request_id = request_id if isinstance(request_id, str) else ""
        try:
            validate_request(msg)
            data = await getattr(self, "_" + msg["type"])(msg)
            return success(request_id, data)
        except ProtocolError as err:
            return failure(request_id, err.code, err.message)
        except DownloadError as err:
            code = {
                ErrorCode.UNSUPPORTED: "unsupported_url",
                ErrorCode.PROTECTED: "protected",
            }.get(err.code, "internal")
            return failure(request_id, code, err.message)
        except Exception as err:
            log.error("Browser request failed: %s", type(err).__name__)
            return failure(request_id, "internal", "Something went wrong in the app.")

    def close(self) -> None:
        for task in [*self._checks, *(p.task for p in self._probes.values())]:
            task.cancel()

    async def _hello(self, msg: dict) -> dict:
        browser, version = msg["browser"][:40], msg["extVersion"][:20]
        self.browsers[browser] = version
        self.engine.emit(ev.BrowserConnected(browser, version))
        return {"appVersion": APP_VERSION, "protocol": VERSION}

    async def _get_settings(self, msg: dict) -> dict:
        return {"captureEnabled": self.engine.settings.capture_enabled}

    async def _status(self, msg: dict) -> dict:
        items = self.engine.manager.items.values()
        active = [i.id for i in items if self.engine.manager.is_running(i.id)]
        return {
            "active": len(active),
            "queued": sum(i.status is Status.QUEUED for i in items),
            "speed": round(sum(self.engine.speeds.get(i, 0) for i in active)),
        }

    @staticmethod
    def _context(msg: dict) -> RequestContext:
        return RequestContext(
            msg.get("referrer") or None,
            msg.get("userAgent") or None,
            msg.get("cookies") or [],
            private=msg.get("private", False),
        )

    async def _add_download(self, msg: dict) -> dict:
        engine = self.engine
        # Both clocks are on this PC. A late "yes" would download the file twice.
        if msg.get("sentAt") and time.time() * 1000 - msg["sentAt"] > TOO_LATE:
            raise ProtocolError("timeout", "The app was too slow.")
        # The size and type stay useful when the server cannot be asked again.
        name = clean_name(msg.get("fileName") or name_from(msg["url"], mime=msg.get("mime")))
        size = msg.get("size")
        info = engine.describe(
            msg["url"], name, size if size and size > 0 else None, True, msg.get("mime")
        )
        item = Download(msg["url"], name, info.save_dir)
        item.category_id = info.category_id
        item.max_connections = engine.settings.max_connections
        context = self._context(msg)
        ask = engine.settings.confirm_browser_downloads
        await engine.manager.add(item, context, start_now=not ask, hold=ask)
        if ask:
            task = asyncio.create_task(self._ask_user(item, info, context))
            self._checks.add(task)
            task.add_done_callback(self._checks.discard)
        else:
            engine.emit(ev.BrowserDownloadStarted(item.id))
        return {"accepted": True}

    async def _ask_user(self, item: Download, info: LinkInfo, context: RequestContext) -> None:
        if info.size is not None:
            self._tell(item, ev.ConfirmDownload(item.id, info))
            return
        check = asyncio.create_task(self._look_up(info, context))
        try:
            done, _ = await asyncio.wait([check], timeout=CHECK_TIME)
            if done:
                self._tell(item, ev.ConfirmDownload(item.id, check.result()))
                return
            self._tell(item, ev.ConfirmDownload(item.id, info, checking=True))
            self._tell(item, ev.LinkChecked(item.id, await check))
        finally:
            check.cancel()

    def _tell(self, item: Download, event) -> None:
        if item.id in self.engine.manager.held:
            self.engine.emit(event)

    async def _look_up(self, info: LinkInfo, context: RequestContext) -> LinkInfo:
        try:
            async with asyncio.timeout(LONG_CHECK):
                found = await self.engine.check_link(info.url, context)
            return replace(info, size=found.size, resumable=found.resumable)
        except Exception as err:  # the dialog works without a size, and must always open
            log.info("A new download could not be checked: %s", type(err).__name__)
            return info

    async def _add_links(self, msg: dict) -> dict:
        links = {x["url"]: (x.get("text") or "")[:300] for x in msg["links"]}
        if msg.get("chosen"):  # the user already picked them in the extension
            # When an answer came too late, the user may send the same list again.
            there = {
                i.url
                for i in self.engine.manager.items.values()
                if i.status is not Status.COMPLETED
            }
            fresh = [url for url in links if url not in there]
            await self.engine.add_many(fresh, MAIN_QUEUE, self._context(msg))
            await self.engine.start_queue(MAIN_QUEUE)
        else:
            self.engine.emit(ev.ChooseLinks(tuple(links.items()), self._context(msg)))
        return {"count": len(links)}

    async def _probe_media(self, msg: dict) -> dict:
        now = time.monotonic()
        for key, old in list(self._probes.items()):
            if now - old.began > PROBE_LIFE or len(self._probes) >= MAX_PROBES:
                old.task.cancel()
                del self._probes[key]
        context = self._context(msg)
        task = asyncio.create_task(self._find_formats(msg["url"], msg.get("title"), context))
        # Reading the exception here stops asyncio from logging it. It could hold a URL.
        task.add_done_callback(lambda t: t.cancelled() or t.exception())
        key = secrets.token_urlsafe(16)
        self._probes[key] = _Probe(task, context, now)
        return {"probeId": key}

    async def _find_formats(self, url: str, title: str | None, context: RequestContext):
        # The extension shows one video, so a long playlist would only cost time.
        info = await self.engine.probe_media(url, context, longest=1)
        # A stream has no title of its own, only the name in its address, like "master".
        nameless = info.title == "Video" or info.title == name_from(url).rpartition(".")[0]
        return replace(info, title=title[:300]) if title and nameless else info

    async def _cancel_probe(self, msg: dict) -> dict:
        if found := self._probes.pop(msg["probeId"], None):
            found.task.cancel()
        return {}

    def _probe(self, msg: dict) -> _Probe:
        if found := self._probes.get(msg["probeId"]):
            return found
        raise ProtocolError("not_found", "This list is too old. Open it again.")

    async def _media_formats(self, msg: dict) -> dict:
        task = self._probe(msg).task
        empty = {"title": "", "formats": [], "page": msg["page"], "pages": 0}
        if not task.done():
            return {"state": "working", **empty}
        error = None if task.cancelled() else task.exception()
        if task.cancelled() or error:
            known = isinstance(error, DownloadError)
            code = "protected" if known and error.code is ErrorCode.PROTECTED else "internal"
            text = error.message if known else "The video could not be checked."
            return {"state": "failed", **empty, "code": code, "message": text}
        info: MediaInfo = task.result()
        first = msg["page"] * PAGE
        return {
            "state": "ready",
            "title": info.title[:300],
            "formats": [format_message(f) for f in info.formats[first : first + PAGE]],
            "page": msg["page"],
            "pages": max(1, -(-len(info.formats) // PAGE)),
        }

    async def _add_media(self, msg: dict) -> dict:
        probe = self._probe(msg)
        if not probe.task.done() or probe.task.cancelled() or probe.task.exception():
            raise ProtocolError("not_found", "The qualities are not ready yet.")
        info: MediaInfo = probe.task.result()
        if not set(msg["formatIds"]) <= {f.id for f in info.formats}:
            raise ProtocolError("bad_request", "This quality does not exist.")
        options = MediaOptions(
            format_ids=msg["formatIds"],
            audio_only=msg.get("audioOnly", False),
            convert_audio=msg.get("convertAudio"),
        )
        ask = self.engine.settings.confirm_browser_downloads
        added = await self.engine.add_media(info, options, context=probe.context, hold=ask)
        if ask:
            item = self.engine.manager.items[added[0]]
            self.engine.emit(ev.ConfirmDownload(item.id, _describe(item, info, options)))
        else:
            self.engine.emit(ev.BrowserDownloadStarted(added[0]))
        return {"accepted": True, "asking": ask}


def _describe(item: Download, info: MediaInfo, options: MediaOptions) -> LinkInfo:
    known = {f.id: f for f in info.formats}
    picked = tuple(known[name] for name in options.format_ids)
    sizes = [f.size for f in picked]
    return LinkInfo(
        item.url,
        item.file_name,
        sum(sizes) if all(sizes) else None,
        True,
        item.category_id,
        item.save_dir,
        picked,
        options.convert_audio,
    )


def format_message(f: MediaFormat) -> dict:
    return {
        "id": f.id,
        "group": f.group,
        "ext": f.ext,
        "height": f.height,
        "width": f.width,
        "fps": f.fps,
        "videoCodec": f.video_codec,
        "audioCodec": f.audio_codec,
        "hdr": f.hdr,
        "bitrate": f.bitrate,
        "size": f.size,
        "sizeIsGuess": f.size_is_guess,
        "language": f.language,
        "note": f.note,
    }
