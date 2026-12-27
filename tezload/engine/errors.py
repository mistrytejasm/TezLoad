"""Errors used by the engine. Their texts are shown to the user, so they never contain URLs."""

from tezload.core.models import ErrorCode


class DownloadError(Exception):
    """The download has to stop."""

    def __init__(self, code: ErrorCode, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class FileChanged(DownloadError):
    """The server has a different file now. Old and new bytes must never be joined."""

    def __init__(self, message="The file changed on the server. Restart it or cancel it."):
        super().__init__(ErrorCode.FILE_CHANGED, message)


class LinkRefused(DownloadError):
    """The server answered 401, 403, 404 or 410 (or the FTP equivalent)."""


class Temporary(Exception):
    """Worth trying again after a wait."""

    def __init__(self, code: ErrorCode, message: str, wait: float | None = None, busy=False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.wait = wait  # what the server asked for, in seconds
        self.busy = busy  # the server may be refusing extra connections
