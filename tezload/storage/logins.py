"""Saved logins for sites and proxies, kept in Windows Credential Manager or, on Linux, in the
keyring of the desktop.

Each login belongs to one exact origin (such as https://example.com:443), so a password saved
for a secure site is never sent to an insecure page or to a different server.
"""

import keyring
import keyring.errors

from tezload import config
from tezload.branding import APP_NAME
from tezload.core.models import Credentials


class NoStore(Exception):
    """Linux: the desktop has no keyring, or the user did not unlock it."""


def _service(origin: str) -> str:
    return f"{APP_NAME}:{origin}"


def save_login(origin: str, login: Credentials) -> None:
    try:
        delete_login(origin)
        keyring.set_password(_service(origin), login.username, login.password)
    except keyring.errors.KeyringError as err:
        raise NoStore from err


def find_login(origin: str) -> Credentials | None:
    try:
        found = keyring.get_credential(_service(origin), None)
    except keyring.errors.KeyringError:
        if config.WINDOWS:
            raise
        return None  # Linux: no keyring, or the user did not unlock it
    return Credentials(found.username, found.password) if found else None


def delete_login(origin: str) -> bool:
    found = keyring.get_credential(_service(origin), None)
    if found is None:
        return False
    keyring.delete_password(_service(origin), found.username)
    return True
