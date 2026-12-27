"""Message rules shared by the native host and the app. See docs/PROTOCOL.md."""

from typing import Any
from urllib.parse import urlsplit

VERSION = 1
MAX_IN = 8 * 1024 * 1024
MAX_OUT = 1024 * 1024
MAX_URL = 32_768
MAX_LINKS = 5_000
SCHEMES = frozenset({"http", "https", "ftp", "ftps"})


class ProtocolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _bad(text: str) -> ProtocolError:
    return ProtocolError("bad_request", text)


def check_url(value: Any) -> str:
    if not isinstance(value, str) or not value or len(value) > MAX_URL:
        raise ProtocolError("unsupported_url", "The link is missing or too long.")
    if any(ord(c) < 33 or ord(c) == 127 for c in value):
        raise ProtocolError("unsupported_url", "The link contains invalid characters.")
    try:
        parts = urlsplit(value)
        host = parts.hostname
        _ = parts.port  # raises ValueError when the port is not valid
    except ValueError:
        raise ProtocolError("unsupported_url", "The link is not valid.") from None
    if parts.scheme.lower() not in SCHEMES or not host:
        raise ProtocolError("unsupported_url", "Only http, https, ftp and ftps links work.")
    return value


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _text(msg: dict, *names: str) -> None:
    for name in names:
        if msg.get(name) is not None and not isinstance(msg[name], str):
            raise _bad(f"'{name}' must be text.")


def _need_text(msg: dict, name: str) -> None:
    if not isinstance(msg.get(name), str) or not msg[name]:
        raise _bad(f"'{name}' is required.")


def _hello(msg: dict) -> None:
    _need_text(msg, "extVersion")
    _need_text(msg, "browser")


def _flag(msg: dict, name: str) -> None:
    if not isinstance(msg.get(name, False), bool):
        raise _bad(f"'{name}' must be true or false.")


def _add_download(msg: dict) -> None:
    check_url(msg.get("url"))
    _text(msg, "referrer", "fileName", "mime", "userAgent")
    # Browsers send -1 when they do not know the size.
    if msg.get("size") is not None and not _is_int(msg["size"]):
        raise _bad("'size' must be a whole number.")
    if msg.get("sentAt") is not None and not _is_int(msg["sentAt"]):
        raise _bad("'sentAt' must be a whole number.")
    _cookies(msg)
    _flag(msg, "private")


def _cookies(msg: dict) -> None:
    cookies = msg.get("cookies")
    if cookies is None:
        return
    if not isinstance(cookies, list):
        raise _bad("'cookies' must be a list.")
    for c in cookies:
        if not isinstance(c, dict) or not all(
            isinstance(c.get(k), str) for k in ("name", "value", "domain", "path")
        ):
            raise _bad("A cookie is not valid.")


def _add_links(msg: dict) -> None:
    links = msg.get("links")
    if not isinstance(links, list) or not 1 <= len(links) <= MAX_LINKS:
        raise _bad(f"'links' must have 1 to {MAX_LINKS} items.")
    for link in links:
        if not isinstance(link, dict):
            raise _bad("A link is not valid.")
        check_url(link.get("url"))
        _text(link, "text")
    _text(msg, "referrer", "userAgent")
    _cookies(msg)
    _flag(msg, "private")
    _flag(msg, "chosen")


def _probe_media(msg: dict) -> None:
    check_url(msg.get("url"))
    _text(msg, "title", "referrer", "userAgent")
    _cookies(msg)
    _flag(msg, "private")


def _cancel_probe(msg: dict) -> None:
    _need_text(msg, "probeId")


def _media_formats(msg: dict) -> None:
    _need_text(msg, "probeId")
    if not _is_int(msg.get("page")) or msg["page"] < 0:
        raise _bad("'page' must be 0 or more.")


def _add_media(msg: dict) -> None:
    _need_text(msg, "probeId")
    ids = msg.get("formatIds")
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= 2
        or not all(isinstance(i, str) and i for i in ids)
    ):
        raise _bad("'formatIds' must have 1 or 2 items.")
    _flag(msg, "audioOnly")
    if msg.get("convertAudio") not in (None, "mp3", "m4a", "flac", "wav"):
        raise _bad("'convertAudio' is not a known format.")


def _nothing(msg: dict) -> None:
    pass


_CHECKS = {
    "hello": _hello,
    "add_download": _add_download,
    "add_links": _add_links,
    "probe_media": _probe_media,
    "media_formats": _media_formats,
    "cancel_probe": _cancel_probe,
    "add_media": _add_media,
    "get_settings": _nothing,
    "status": _nothing,
}
TYPES = frozenset(_CHECKS)


def validate_request(msg: Any) -> dict:
    """Return the message if it is safe to use, otherwise raise ProtocolError."""
    if not isinstance(msg, dict):
        raise _bad("The message must be an object.")
    if not isinstance(msg.get("id"), str) or not 1 <= len(msg["id"]) <= 64:
        raise _bad("'id' must be 1 to 64 characters.")
    if not _is_int(msg.get("v")) or msg["v"] != VERSION:
        raise ProtocolError("unsupported_version", "The app and extension versions do not match.")
    kind = msg.get("type")
    if not isinstance(kind, str) or kind not in _CHECKS:
        raise ProtocolError("unsupported_type", "Unknown message type.")
    _CHECKS[kind](msg)
    return msg


def success(request_id: str, data: dict | None = None) -> dict:
    return {"v": VERSION, "id": request_id, "ok": True, "data": data or {}}


def failure(request_id: str, code: str, message: str) -> dict:
    error = {"code": code, "message": message}
    return {"v": VERSION, "id": request_id, "ok": False, "error": error}
