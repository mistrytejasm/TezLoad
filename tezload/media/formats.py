"""Turns yt-dlp's answer into our own types. Shows only what the site really has."""

import math
import re
from urllib.parse import urlsplit

from tezload.core.models import ErrorCode, MediaFormat, MediaInfo, PlaylistEntry, Subtitle
from tezload.engine.errors import DownloadError

PROTECTED_TEXT = "This video is protected and can't be downloaded"
LIVE_TEXT = "Live streams can't be downloaded. Try again when the recording is ready."
_AUDIO_TYPES = {"mp3", "m4a", "aac", "ogg", "opus", "oga", "flac", "wav", "weba", "wma", "mka"}
# Some pages hold several videos under one address. This private mark remembers which one.
_ENTRY = "#tezload-item="


def protected() -> DownloadError:
    return DownloadError(ErrorCode.PROTECTED, PROTECTED_TEXT)


def is_live(info: dict) -> bool:
    return bool(info.get("is_live")) or info.get("live_status") in ("is_live", "is_upcoming")


def split_entry(url: str) -> tuple[str, int]:
    """(address, number of the video on that page)"""
    address, mark, number = url.rpartition(_ENTRY)
    return (address, int(number)) if mark and number.isdecimal() else (url, 1)


def media_info(info: dict, url: str) -> MediaInfo:
    title = _text(info.get("title")) or "Video"
    if info.get("_type") in ("playlist", "multi_video"):
        entries = info.get("entries") or []
        real = [entry for entry in entries if isinstance(entry, dict)]
        if len(entries) == 1 and real and real[0].get("formats"):
            return media_info(real[0], url)
        if not real:
            raise DownloadError(ErrorCode.UNSUPPORTED, "No videos were found in this list")
        return MediaInfo(url, title, entries=tuple(_entries(entries, info, url)))
    if is_live(info):
        raise DownloadError(ErrorCode.UNSUPPORTED, LIVE_TEXT)
    every = [f for f in info.get("formats") or [] if isinstance(f, dict)]
    duration = _number(info.get("duration"))
    formats = [made for f in every if (made := _format(f, duration))]
    if not formats:
        if info.get("_has_drm") or any(f.get("has_drm") for f in every):
            raise protected()
        raise DownloadError(ErrorCode.UNSUPPORTED, "No video or audio was found on this page")
    formats.sort(key=_order)
    return MediaInfo(url, title, duration, tuple(formats), tuple(_subtitles(info)))


def _entries(entries: list, info: dict, url: str):
    page = info.get("webpage_url") or url
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            continue  # yt-dlp could not read this one
        address = entry.get("url") if entry.get("_type") in ("url", "url_transparent") else None
        if not _is_web(address):
            address = f"{page if _is_web(page) else url}{_ENTRY}{number}"
        title = _text(entry.get("title")) or f"Video {number}"
        yield PlaylistEntry(address, title, _number(entry.get("duration")))


def _format(f: dict, duration: float | None) -> MediaFormat | None:
    name, ext = f.get("format_id"), _text(f.get("ext")) or ""
    if not isinstance(name, str) or not name or f.get("has_drm"):
        return None
    video, audio = f.get("vcodec"), f.get("acodec")
    if ext == "mhtml" or (video == "none" and audio == "none"):
        return None  # preview pictures, not a video
    if video == "none" or (video is None and ext in _AUDIO_TYPES):
        group = "audio"
    else:
        group = "video" if audio == "none" else "both"
    bitrate = _number(f.get("tbr")) or _number(f.get("abr")) or _number(f.get("vbr"))
    size, guess = _number(f.get("filesize")), False
    if size is None:
        size, guess = _number(f.get("filesize_approx")), True
        if size is None and bitrate and duration:
            size = bitrate * 1000 / 8 * duration
    hdr = _text(f.get("dynamic_range"))
    return MediaFormat(
        id=name,
        group=group,
        ext=ext,
        height=_whole(f.get("height")) if group != "audio" else None,
        width=_whole(f.get("width")) if group != "audio" else None,
        fps=_number(f.get("fps")) if group != "audio" else None,
        video_codec=_codec(video),
        audio_codec=_codec(audio),
        hdr=None if group == "audio" or hdr == "SDR" else hdr,
        bitrate=bitrate,
        size=_whole(size),
        size_is_guess=guess and size is not None,
        language=_text(f.get("language")),
        note=_text(f.get("format_note")) or "",
    )


def _order(f: MediaFormat):
    group = ("both", "video", "audio").index(f.group)
    return (group, -(f.height or 0), -(f.fps or 0), -(f.bitrate or 0))


def _subtitles(info: dict):
    for key, automatic in (("subtitles", False), ("automatic_captions", True)):
        for language, files in (info.get(key) or {}).items():
            if language == "live_chat" or not files:
                continue
            name = _text(files[0].get("name")) if isinstance(files[0], dict) else None
            yield Subtitle(language, name or language, automatic)


def _text(value) -> str | None:
    return value if isinstance(value, str) and value else None


def _codec(value) -> str | None:
    return None if value == "none" else _text(value)


def _number(value) -> float | None:
    good = isinstance(value, int | float) and not isinstance(value, bool)
    return value if good and math.isfinite(value) and value > 0 else None


def _whole(value) -> int | None:
    value = _number(value)
    return None if value is None else round(value)


def _is_web(url) -> bool:
    try:
        parts = urlsplit(url) if isinstance(url, str) else None
        return bool(parts and parts.scheme in ("http", "https") and parts.hostname)
    except ValueError:
        return False


# ---- error texts ----

# The first match wins. Our own words are shown, because the original text can hold the link.
_REASONS = [
    (r"\bDRM\b", ErrorCode.PROTECTED, PROTECTED_TEXT),
    (r"private video|video is private", ErrorCode.AUTH, "This video is private"),
    (
        r"not a bot|captcha",
        ErrorCode.AUTH,
        "The site wants to check that you are a real person. Open the video in your browser, "
        "sign in there and send it from the browser.",
    ),
    (
        r"sign in|log ?in|logged.in|registered users|members.only|--cookies|subscri|paywall"
        r"|account|password",
        ErrorCode.AUTH,
        "This video needs you to sign in to the site",
    ),
    (r"live event|premieres? in|is upcoming|will begin", ErrorCode.UNSUPPORTED, LIVE_TEXT),
    (
        r"your country|your location|geo.?(restrict|block)",
        ErrorCode.UNSUPPORTED,
        "This video is not available in your country",
    ),
    (r"unsupported url", ErrorCode.UNSUPPORTED, "Videos from this site are not supported"),
    (
        r"requested format is not available",
        ErrorCode.UNSUPPORTED,
        "The site no longer offers this quality. Choose another one.",
    ),
    (r"no video formats|no video could be found", ErrorCode.UNSUPPORTED, "No video was found"),
    (r"no space left|errno 28|disk full", ErrorCode.DISK_FULL, "The disk is full"),
    (
        r"permission denied|errno 13|unable to (open|rename)",
        ErrorCode.DISK_ERROR,
        "Could not write the video file",
    ),
    (r"proxy", ErrorCode.NETWORK, "The proxy refused the connection"),
    (r"certificate", ErrorCode.NETWORK, "The site's security certificate is not trusted"),
    (r"error 429|too many requests", ErrorCode.HTTP_STATUS, "The site asks us to wait. Try later."),
    (
        r"video unavailable|not available|removed|no longer|does not exist|error 4(04|10)",
        ErrorCode.UNSUPPORTED,
        "This video is not available",
    ),
    (r"http error \d+", ErrorCode.HTTP_STATUS, "The site refused the request. Try again later."),
    (
        r"timed? ?out|getaddrinfo|connect|unable to download|fragment|incomplete|bytes read"
        r"|did not get any data|reset|transport",
        ErrorCode.NETWORK,
        "The connection to the site was lost",
    ),
    (r"ffmpeg|ffprobe|postprocess|conversion", ErrorCode.TOOL, "The video could not be processed"),
]


def explain(output: str) -> DownloadError:
    """Find the reason in yt-dlp's error output."""
    errors = [line for line in output.splitlines() if line.startswith("ERROR:")]
    # Words inside an address say nothing about the reason.
    text = re.sub(r"\w+://\S+", "", "\n".join(errors))
    for pattern, code, message in _REASONS:
        if re.search(pattern, text, re.I):
            return DownloadError(code, message)
    return DownloadError(
        ErrorCode.TOOL, "The video could not be read. Updating the video tools may help."
    )
