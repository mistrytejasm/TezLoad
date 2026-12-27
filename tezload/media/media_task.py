"""One video or audio download. yt-dlp does the work inside a private folder next to the target.

Nothing in that folder looks finished: its name ends in ".tezpart". Only a file that ffprobe has
checked is moved out of it.
"""

import asyncio
import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

from tezload.branding import PART_SUFFIX
from tezload.core.events import ProgressChanged
from tezload.core.models import Download, ErrorCode, MediaOptions, Status
from tezload.engine import files
from tezload.engine.errors import DownloadError
from tezload.engine.transfer import Env, SpeedMeter, run_to_end
from tezload.media.formats import LIVE_TEXT, explain, is_live, split_entry
from tezload.media.probe import check_web, common_args
from tezload.media.process import (
    ERROR_LIMIT,
    capture,
    delete_tree,
    private_folder,
    read_lines,
    running,
    stop_tasks,
    tool_env,
)
from tezload.media.tools import Tools, find_tools

_NOTE = "tezload.json"  # marks a folder as ours, and lists the parts that are complete
_FOLDER = re.compile(r"( \[[0-9a-f]{12}\]|^~tezload-[0-9a-f]{12})" + re.escape(PART_SUFFIX) + "$")
_HALF_PIECE = re.compile(r"-Frag\d+\.part$")
_MARK = "TEZLOAD-"
_CONVERT = {"mp3", "m4a", "flac", "wav"}
_CODECS = {"mp3": ("mp3",), "m4a": ("aac", "alac"), "flac": ("flac",), "wav": ("pcm_",)}
_ENDINGS = _CONVERT | {"mp4", "mkv", "webm", "mov", "opus", "ogg", "aac", "mka", "ts", "flv"}
_LIMIT_CHECK = 0.5
_NUMBERS = "{format_id,height,width,vcodec,acodec,tbr,filesize,filesize_approx}"


class _Replaced(Exception):
    """The site now has another version of a stream that was partly downloaded before."""


class MediaTransfer:
    def __init__(self, download: Download, env: Env):
        self.download = download
        self.env = env
        self.options = MediaOptions.from_dict(download.media_options)
        self.work = Path()
        self.complete: list[str] = []  # names of parts that are fully downloaded
        self.exact: dict[
            str, float
        ] = {}  # stream id (or "length") -> its exact size, as first seen
        self.meter = SpeedMeter()
        self._begin()

    def _begin(self) -> None:
        """Forget what the last yt-dlp run said."""
        self.info: dict = {}
        self.parts: list[dict] = []  # the chosen streams
        self.sizes: dict[str, float | None] = {}  # stream id -> full size
        self.errors: list[str] = []
        self.result: str | None = None
        self.before = dict(self.exact)  # what the runs before this one have seen
        self.last_report = self.last_save = 0.0

    async def run(self) -> None:
        item = self.download
        self.env.set_status(item, Status.PROBING)
        check_web(item.url)
        self._check_options()
        tools = await asyncio.to_thread(find_tools)
        await run_to_end(asyncio.to_thread(self._open_folder))
        self.env.store.update(item)
        ready = False
        while not ready:  # again when the speed limit has changed
            try:
                ready = await self._download(tools)
            except _Replaced:
                # Old and new bytes must never be joined, so this starts from zero.
                self.complete, self.exact = [], {}
                await run_to_end(asyncio.to_thread(self._empty_folder))
        final = self.work / Path(self.result).name
        await self._verify(tools, final)
        # Never stopped halfway, so the file cannot be moved without being recorded.
        await run_to_end(self._move(final))

    def _check_options(self) -> None:
        opt = self.options
        if opt.convert_audio not in (None, *_CONVERT):
            raise DownloadError(ErrorCode.UNSUPPORTED, "This audio type is not supported")
        names = [*opt.format_ids, *opt.subtitles]
        if len(opt.format_ids) > 2 or not all(isinstance(n, str) and n for n in names):
            raise DownloadError(ErrorCode.UNSUPPORTED, "The chosen quality is not valid")

    # ---- the private folder ----

    def _open_folder(self) -> None:
        item = self.download
        folder = Path(item.save_dir)
        if item.temp_path and not files.drive_ready(folder):
            raise DownloadError(ErrorCode.DISK_ERROR, "The drive of this download is not connected")
        if item.temp_path and self._reopen(Path(item.temp_path)):
            return
        discard(item)
        name = files.clean_name(item.file_name or "Video", 40)
        # Even the title stays out of the name when it comes from a private window.
        own = f"{name} [{secrets.token_hex(6)}]{PART_SUFFIX}"
        self.work = folder / (files.private_name() if item.private else own)
        self.exact = {}
        try:
            self.work.mkdir(parents=True)
            self._save_note()
        except OSError as err:
            raise files.disk_error(err) from err
        item.temp_path = str(self.work)
        item.done_bytes, item.total_bytes = 0, None

    def _reopen(self, work: Path) -> bool:
        """Continue with the old folder, but only with parts that can be trusted."""
        try:
            note = json.loads((work / _NOTE).read_text("utf-8"))
            if not _is_ours(work) or note["choice"] != self._choice():
                return False
            complete = [str(name) for name in note["complete"]]
            exact = {str(name): float(size) for name, size in note["exact"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return False
        self.work, self.complete, self.exact = work, complete, exact
        return True

    def _tidy(self) -> None:
        """Before every run: keep only what yt-dlp can safely continue with."""
        try:
            for file in self.work.iterdir():
                name = file.name
                if _HALF_PIECE.search(name):
                    # yt-dlp gives up for good when such a piece is in fact complete.
                    file.unlink()
                elif ".part" in name or name.endswith(".ytdl") or name in (_NOTE, *self.complete):
                    continue
                else:
                    file.unlink()  # perhaps half converted; yt-dlp would think that it is ready
        except OSError as err:
            raise files.disk_error(err) from err

    def _empty_folder(self) -> None:
        try:
            for file in self.work.iterdir():
                file.unlink()
            self._save_note()
        except OSError as err:
            raise files.disk_error(err) from err

    def _remember(self, name: str, size) -> None:
        """Compare a size with the one from before the pause."""
        if not isinstance(size, int | float) or size <= 0:
            return
        old = self.before.get(name, size)
        if abs(old - size) > (0.5 if name == "length" else 0):
            raise _Replaced
        if self.exact.get(name) != size:
            self.exact[name] = size
            try:
                self._save_note()
            except OSError as err:
                raise files.disk_error(err) from err

    def _choice(self) -> dict:
        return {"page": split_entry(self.download.url)[1], **self.options.to_dict()}

    def _save_note(self) -> None:
        note = json.dumps(
            {"choice": self._choice(), "complete": self.complete, "exact": self.exact}
        )
        fresh = self.work / f"{_NOTE}.part"
        fresh.write_text(note, "utf-8")
        os.replace(fresh, self.work / _NOTE)

    # ---- running yt-dlp ----

    def _limit(self) -> int | None:
        rates = [bucket.rate for bucket in self.env.buckets if bucket.rate]
        return min(rates) if rates else None

    async def _download(self, tools: Tools) -> bool:
        """False when yt-dlp was stopped to use a new speed limit."""
        self._begin()
        await run_to_end(asyncio.to_thread(self._tidy))
        limit = self._limit()
        async with private_folder() as private:
            page, number = split_entry(self.download.url)
            args = common_args(tools, private, page, self.env.context)
            args += self._arguments(limit) + ["--playlist-items", str(number), "--", page]
            env = tool_env(private, self.env.proxy_url)
            async with running(args, self.work, env) as process:
                # Progress arrives on one pipe and merging messages on the other.
                readers = [
                    asyncio.ensure_future(read_lines(process.stdout, self._line)),
                    asyncio.ensure_future(read_lines(process.stderr, self._line)),
                ]
                reading = asyncio.gather(*readers)
                watching = asyncio.ensure_future(self._wait_for_new_limit(limit))
                try:
                    await asyncio.wait({reading, watching}, return_when=asyncio.FIRST_COMPLETED)
                    if not reading.done():
                        self.env.store.update(self.download)
                        return False
                    await reading
                    code = await process.wait()
                finally:
                    await stop_tasks([*readers, reading, watching])
        if code != 0 or not self.result:
            raise explain("\n".join(self.errors))
        self.env.store.update(self.download)
        return True

    async def _wait_for_new_limit(self, used: int | None) -> None:
        """Ends when the limit has really changed and stayed so for a moment."""
        before = used
        while True:
            await asyncio.sleep(_LIMIT_CHECK)
            now = self._limit()
            changed = now != used and (not now or not used or abs(now - used) > used * 0.2)
            if changed and now == before and self.download.status is Status.DOWNLOADING:
                return
            before = now

    def _arguments(self, limit: int | None) -> list[str]:
        cfg, opt = self.env.config, self.options
        wait = f"exp={cfg.retry_base:g}:{cfg.retry_cap:g}"
        args = [
            *("--quiet", "--progress", "--newline", "--progress-delta", "0.25", "--no-simulate"),
            *("--continue", "--no-playlist", "--output", "media.%(ext)s"),
            # Without this, a missing piece would silently give a shorter video.
            "--abort-on-unavailable-fragments",
            # The parts stay until the end, so a stop while merging loses nothing.
            "--keep-video",
            *("--retries", str(cfg.max_retries), "--fragment-retries", str(cfg.max_retries)),
            *("--retry-sleep", f"http:{wait}", "--retry-sleep", f"fragment:{wait}"),
            *("--print", f"before_dl:{_MARK}INFO %(.{{title,is_live,live_status,ext,duration}})j"),
            *("--print", f"before_dl:{_MARK}ONE %(.{_NUMBERS})j"),
            *("--print", f"before_dl:{_MARK}PARTS %(requested_formats.:.{_NUMBERS})j"),
            *("--print", f"before_dl:{_MARK}COUNT %(.{{playlist_count}})j"),
            "--progress-template",
            f"download:{_MARK}DOWN %(info.{{format_id}})j %(progress."
            "{status,downloaded_bytes,total_bytes,total_bytes_estimate,filename})j",
            *("--progress-template", f"postprocess:{_MARK}AFTER %(progress.{{postprocessor}})j"),
            *("--print", f"after_move:{_MARK}FILE %(.{{filepath}})j"),
            *self._quality(),
        ]
        if limit:
            args += ["--limit-rate", str(limit)]
        else:
            # With several pieces at once the limit would count for each of them.
            pieces = max(1, min(self.download.max_connections, 4))
            args += ["--concurrent-fragments", str(pieces)]
        if opt.audio_only:
            args += ["--extract-audio", "--audio-format", opt.convert_audio or "best"]
            args += ["--audio-quality", "0"]
        elif opt.subtitles:
            args += ["--write-subs", "--sub-langs", ",".join(map(_exactly, opt.subtitles))]
            args += ["--sub-format", "vtt/srt/ass/best", "--convert-subs", "vtt", "--embed-subs"]
            args += ["--write-auto-subs"] if opt.automatic_subtitles else []
        if opt.thumbnail and not (opt.audio_only and opt.convert_audio == "wav"):
            args.append("--embed-thumbnail")
            if not opt.audio_only:  # WebM cannot hold a picture
                args += ["--merge-output-format", "mp4/mkv", "--remux-video", "webm>mkv"]
        if opt.tags:
            args += ["--embed-metadata", "--no-embed-info-json"]
            # yt-dlp would also write the full link into the file, and a link can hold secrets.
            args += ["--parse-metadata", ":(?P<meta_comment>)"]
            args += ["--parse-metadata", ":(?P<meta_purl>)"]
        return args

    def _quality(self) -> list[str]:
        opt = self.options
        open_only = "[has_drm!=?maybe]"
        if opt.format_ids:
            # An id can look like a rule: a plain file has the id "mp4", which alone would mean
            # "the best mp4". A filter compares the exact text.
            return ["--format", "+".join(f"b*[format_id={_quoted(i)}]" for i in opt.format_ids)]
        if opt.audio_only:
            return ["--format", f"ba{open_only}/b{open_only}"]
        rule = ["--format", f"bv*{open_only}+ba{open_only}/b{open_only}"]
        if opt.max_height:
            # The best one up to this size, or the smallest one when all are larger.
            rule += ["--format-sort", f"res:{int(opt.max_height)}"]
        return rule

    # ---- what yt-dlp says ----

    def _line(self, line: str) -> None:
        if not line.startswith(_MARK):
            if line.startswith("ERROR:") and len(self.errors) < 50:
                self.errors.append(line[: ERROR_LIMIT // 50])
            return
        kind, _, text = line.removeprefix(_MARK).partition(" ")
        try:
            if kind == "DOWN":
                first, end = json.JSONDecoder().raw_decode(text)
                self._progress(first.get("format_id"), json.loads(text[end:]))
            elif text != "NA":
                self._message(kind, json.loads(text))
        except (ValueError, AttributeError, TypeError, KeyError):
            pass  # not in the form that we asked for; the final checks still decide

    def _message(self, kind: str, data) -> None:
        if kind == "INFO":
            self.info = data
            if is_live(data):
                raise DownloadError(ErrorCode.UNSUPPORTED, LIVE_TEXT)
        elif kind == "ONE":
            self.parts = [data]
        elif kind == "PARTS":
            self.parts = data or self.parts
        elif kind == "COUNT":
            whole = split_entry(self.download.url)[0] == self.download.url
            if whole and (data.get("playlist_count") or 1) > 1:
                raise DownloadError(
                    ErrorCode.UNSUPPORTED, "This link holds several videos. Choose them first."
                )
            self._downloading()
        elif kind == "AFTER":
            name = str(data.get("postprocessor"))
            working = name in (
                "Merger",
                "ExtractAudio",
                "VideoRemuxer",
                "Metadata",
                "EmbedSubtitle",
            )
            if working or name.startswith(("Fixup", "EmbedThumbnail")):
                self._merging()
        elif kind == "FILE":
            self.result = data["filepath"]

    def _downloading(self) -> None:
        item = self.download
        length = self.info.get("duration") or 0
        self._remember("length", length)
        for part in self.parts:
            self._remember(f"said {part.get('format_id')}", part.get("filesize"))
            size = part.get("filesize") or part.get("filesize_approx")
            guess = (part.get("tbr") or 0) * 1000 / 8 * length
            self.sizes[str(part.get("format_id"))] = size or guess or None
        self.done = dict.fromkeys(self.sizes, 0)
        item.file_name = item.file_name or files.clean_name(self.info.get("title") or "Video")
        item.resumable = True
        self._count()
        need = (item.total_bytes or 0) - item.done_bytes
        # Merging and converting write a second copy before the parts are deleted.
        if len(self.parts) > 1 or self.options.audio_only:
            need += item.total_bytes or 0
        if shutil.disk_usage(self.work).free < need:
            raise DownloadError(ErrorCode.DISK_FULL, "There is not enough free disk space")
        self.env.store.update(item)
        if item.status is Status.PROBING:
            self.env.set_status(item, Status.DOWNLOADING)

    def _progress(self, part: str | None, data: dict) -> None:
        if part not in self.sizes:
            return  # a subtitle or a picture
        self.done[part] = int(data.get("downloaded_bytes") or 0)
        self._remember(f"real {part}", data.get("total_bytes"))
        if size := data.get("total_bytes") or data.get("total_bytes_estimate"):
            self.sizes[part] = size
        self._count()
        finished = data.get("status") == "finished"
        if finished:
            name = Path(data["filename"]).name
            if name not in self.complete:
                self.complete.append(name)
                try:
                    self._save_note()
                except OSError as err:
                    raise files.disk_error(err) from err
        now = time.monotonic()
        if finished or now - self.last_report >= self.env.config.progress_interval:
            self.last_report = now
            self._report()
        if now - self.last_save >= max(1.0, self.env.config.save_interval):
            self.last_save = now
            self.env.store.update(self.download)

    def _count(self) -> None:
        item = self.download
        done, sizes = sum(self.done.values()), list(self.sizes.values())
        item.done_bytes = done
        item.total_bytes = max(done, round(sum(sizes))) if sizes and all(sizes) else None

    def _report(self) -> None:
        item = self.download
        done, total = item.done_bytes, item.total_bytes
        speed = self.meter.update(done)
        eta = (total - done) / speed if total and speed > 0 else None
        self.env.emit(ProgressChanged(item.id, done, total, speed, eta, 1))

    def _merging(self) -> None:
        if self.download.status is Status.DOWNLOADING:
            self.env.set_status(self.download, Status.MERGING)

    # ---- finishing ----

    async def _verify(self, tools: Tools, file: Path) -> None:
        """Look at the real file, whatever yt-dlp or the site said about it."""
        broken = DownloadError(ErrorCode.TOOL, "The finished file is not a working video or audio")
        args = [str(tools.ffprobe), "-v", "error", "-protocol_whitelist", "file"]
        args += ["-show_entries", "stream=codec_type,codec_name,width,height:stream_disposition"]
        args += ["-of", "json", str(file)]
        done = await capture(args, cwd=self.work, limit=4 * 1024 * 1024)
        try:
            streams = json.loads(done.out)["streams"]
        except (ValueError, KeyError):
            raise broken from None
        if done.code != 0:
            raise broken
        pictures = [s for s in streams if s.get("codec_type") == "video"]
        videos = [s for s in pictures if not s.get("disposition", {}).get("attached_pic")]
        sounds = [s for s in streams if s.get("codec_type") == "audio"]
        if self.options.audio_only:
            wanted = _CODECS.get(self.options.convert_audio or "", ("",))
            if videos or not sounds or not sounds[0].get("codec_name", "").startswith(wanted):
                raise broken
            return
        known = [part.get("vcodec") for part in self.parts], [p.get("acodec") for p in self.parts]
        need_video, need_sound = (any(c and c != "none" for c in codecs) for codecs in known)
        # A stream without video is sound, also when the site does not name its codec.
        need_sound = need_sound or any(part.get("vcodec") == "none" for part in self.parts)
        if need_video and not videos or need_sound and not sounds or not (videos or sounds):
            raise broken
        promised = next((part for part in self.parts if part.get("height")), None)
        if promised and videos:
            _check_height(promised, videos[0])

    async def _move(self, file: Path) -> None:
        item = self.download
        stem, dot, ending = item.file_name.rpartition(".")
        stem = stem if dot and stem and ending.lower() in _ENDINGS else item.file_name

        def work() -> tuple[Path, int]:
            try:
                with open(file, "r+b") as data:
                    os.fsync(data.fileno())
                    size = os.fstat(data.fileno()).st_size
            except OSError as err:
                raise files.disk_error(err) from err
            final = files.move_to_final(
                file, Path(item.save_dir), stem + file.suffix, item.overwrite
            )
            files.mark_from_internet(final)
            delete_tree(self.work)
            return final, size

        final, size = await asyncio.to_thread(work)
        item.file_name = final.name
        item.total_bytes = item.done_bytes = size
        item.temp_path = None
        self.env.set_status(item, Status.COMPLETED)


def _check_height(promised: dict, real: dict) -> None:
    """Sites name wide films by their width: 1920x800 is sold as 1080p. That is fine, but a
    much smaller picture than promised is not."""
    height, width = promised["height"], promised.get("width")
    width = width or height * 16 / 9
    sides = sorted((real.get("width") or 0, real.get("height") or 0))
    wanted = sorted((width, height))
    if sides[0] < wanted[0] * 0.95 and sides[1] < wanted[1] * 0.95:
        raise DownloadError(
            ErrorCode.UNSUPPORTED,
            f"The site sent {real.get('height')}p instead of the promised {height}p",
        )


def _quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _exactly(language: str) -> str:
    """yt-dlp reads languages as patterns separated by commas."""
    return re.escape(language).replace(",", "\\x2c")


def _is_ours(folder: Path) -> bool:
    if not _FOLDER.search(folder.name) or folder.is_symlink() or folder.is_junction():
        return False
    return folder.is_dir() and ((folder / _NOTE).is_file() or not any(folder.iterdir()))


def discard(item: Download) -> None:
    """Delete our own unfinished folder, and nothing else."""
    if item.temp_path:
        folder = Path(item.temp_path)
        try:
            ours = _is_ours(folder)
        except OSError as err:
            raise files.disk_error(err) from err
        if ours and not delete_tree(folder):
            raise DownloadError(
                ErrorCode.DISK_ERROR, "The unfinished video is in use and could not be deleted"
            )
    item.temp_path = None
