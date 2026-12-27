"""Asks yt-dlp what a page offers, and builds the options that every yt-dlp run shares."""

import asyncio
import json
import shlex
from pathlib import Path
from urllib.parse import urlsplit

from tezload.core.models import ErrorCode, MediaInfo, RequestContext
from tezload.engine.errors import DownloadError
from tezload.media.formats import explain, media_info, split_entry
from tezload.media.process import capture, private_folder, tool_env
from tezload.media.tools import Tools, find_tools

PROBE_SECONDS = 180


async def probe_media(
    url: str, context: RequestContext, proxy: str | None = None, longest: int = 5000
) -> MediaInfo:
    """Cancelling this ends yt-dlp and everything it started."""
    check_web(url)
    info = await _ask(url, context, proxy, longest)
    if not isinstance(info, dict):
        raise DownloadError(ErrorCode.UNSUPPORTED, "No video or audio was found on this page")
    return await asyncio.to_thread(media_info, info, url)


async def _ask(url: str, context: RequestContext, proxy: str | None, longest: int):
    tools = await asyncio.to_thread(find_tools)
    page, number = split_entry(url)
    items = str(number) if page != url else f"1:{longest}"
    async with private_folder() as private:
        args = [
            *common_args(tools, private, page, context),
            *("--dump-single-json", "--flat-playlist", "--no-playlist"),
            *("--playlist-items", items, "--", page),
        ]
        done = await capture(args, cwd=private, env=tool_env(private, proxy), timeout=PROBE_SECONDS)
    if done.code != 0:
        raise explain(done.err)
    try:
        return await asyncio.to_thread(json.loads, done.out)
    except ValueError:
        raise explain(done.err) from None


def check_web(url: str) -> None:
    try:
        parts = urlsplit(url)
        good = parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:
        good = False
    if not good:
        raise DownloadError(ErrorCode.UNSUPPORTED, "Only http and https links work for videos")


def common_args(tools: Tools, private: Path, url: str, context: RequestContext) -> list[str]:
    """Secrets go into a private file, because other programs can see a command line."""
    secret = private / "options.txt"
    _write(secret, _secret_options(private, url, context))
    return [
        str(tools.ytdlp),
        *("--ignore-config", "--config-locations", str(secret)),
        *("--no-plugin-dirs", "--no-remote-components"),
        *("--no-js-runtimes", "--js-runtimes", f"deno:{tools.deno}"),
        *("--ffmpeg-location", str(tools.ffmpeg.parent)),
        "--no-cache-dir",  # a private download must not leave traces in a lasting cache
        *("--encoding", "utf-8", "--color", "never", "--no-warnings"),
        *("--socket-timeout", "30"),
    ]


def _secret_options(private: Path, url: str, context: RequestContext) -> str:
    pairs = []
    if context.cookies:
        cookies = private / "cookies.txt"
        _write(cookies, netscape(context.cookies, url))
        pairs.append(("--cookies", str(cookies)))
    if context.credentials:
        pairs.append(("--username", context.credentials.username))
        pairs.append(("--password", context.credentials.password))
    if context.user_agent:
        pairs.append(("--user-agent", context.user_agent))
    if context.referrer and context.referrer.startswith(("http://", "https://")):
        # Only the site, because yt-dlp also sends this to other servers.
        parts = urlsplit(context.referrer)
        host = parts.netloc.rpartition("@")[2]
        pairs.append(("--add-headers", f"Referer:{parts.scheme}://{host}/"))
    lines = [f"{name} {shlex.quote(_plain(value))}" for name, value in pairs]
    return "\n".join(["# coding: utf-8", *lines, ""])


def _plain(text: str) -> str:
    return "".join(char for char in text if char.isprintable())


def _write(path: Path, text: str) -> None:
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as file:
            file.write(text)
    except OSError as err:
        raise DownloadError(
            ErrorCode.DISK_ERROR, "Could not write to the TezLoad data folder"
        ) from err


def netscape(cookies: list[dict], url: str) -> str:
    """The text format that yt-dlp reads. A cookie that could break the lines is left out."""
    lines = ["# Netscape HTTP Cookie File"]
    for item in cookies:
        name, value = str(item.get("name", "")), str(item.get("value", ""))
        domain = str(item.get("domain") or urlsplit(url).hostname or "").lower()
        path = str(item.get("path") or "/")
        fields = [
            domain,
            "TRUE" if domain.startswith(".") else "FALSE",
            path,
            "TRUE" if item.get("secure") else "FALSE",
            "0",  # only for this run, whatever the browser says
            name,
            value,
        ]
        if not name or not domain or any(ord(c) < 32 or ord(c) == 127 for c in "".join(fields)):
            continue
        lines.append("\t".join(fields))
    return "\n".join(lines) + "\n"
